"""Skit Performance Suite: Audio-to-MMD/VRM Lipsync, Auto-Blink, and Micro-Idle."""

from __future__ import annotations

import math
import os
import random
import shutil
import struct
import subprocess
import tempfile
import wave
from typing import Callable, Dict, List, Optional, Set, Tuple

# Vowel viseme candidates ordered by priority (MMD JP, MMD EN, VRM 0/1, VRChat)
VISEME_CANDIDATES: Dict[str, Tuple[str, ...]] = {
    "A": ("あ", "あ２", "A", "a", "aa", "Fcl_MTH_A", "viseme_a", "vrc.v_aa", "mouth_a"),
    "I": ("い", "い２", "I", "i", "ih", "Fcl_MTH_I", "viseme_i", "vrc.v_ih", "mouth_i"),
    "U": ("う", "う２", "U", "u", "ou", "Fcl_MTH_U", "viseme_u", "vrc.v_ou", "mouth_u"),
    "E": ("え", "え２", "E", "e", "ee", "Fcl_MTH_E", "viseme_e", "vrc.v_ee", "mouth_e"),
    "O": ("お", "お２", "O", "o", "oh", "Fcl_MTH_O", "viseme_o", "vrc.v_oh", "mouth_o"),
}

BLINK_CANDIDATES: Tuple[str, ...] = (
    "まばたき",
    "Blink",
    "blink",
    "eye_blink",
    "Fcl_EYE_Close",
    "Close",
    "close",
)

# Bones driven by Micro-Idle generator (cleared cleanly by clear_micro_idle_keys)
IDLE_CTRL_BONES: Tuple[str, ...] = (
    "CTRL_Chest",
    "CTRL_Neck",
    "CTRL_Head",
    "CTRL_Shoulder.L",
    "CTRL_Shoulder.R",
    "CTRL_Eye_Target",
)

# Representative frequencies (Hz) for pure-Python Goertzel fallback per band
_BAND_RANGES: Tuple[Tuple[float, float], ...] = (
    (260.0, 620.0),    # Low: U / O fundamental & F1 (skips rumble/BGM bass)
    (620.0, 1250.0),   # Low-Mid: A / O F1
    (1250.0, 2300.0),  # Mid-High: E / A F2
    (2300.0, 4500.0),  # High: I / sibilants F2-F3
)
_BAND_PROBES: Tuple[Tuple[float, ...], ...] = (
    (280.0, 380.0, 500.0, 600.0),
    (720.0, 880.0, 1020.0, 1180.0),
    (1400.0, 1650.0, 1950.0, 2180.0),
    (2500.0, 2900.0, 3400.0, 4000.0),
)


def _match_morph(available_names: List[str], candidates: Tuple[str, ...]) -> Optional[str]:
    avail_set = set(available_names)
    for c in candidates:
        if c in avail_set:
            return c
    low_map = {n.lower(): n for n in available_names}
    for c in candidates:
        hit = low_map.get(c.lower())
        if hit is not None:
            return hit
    # Also support bilingual labels like "A (あ)" or "Blink (まばたき)"
    for name in available_names:
        for c in candidates:
            if name.endswith(f"({c})") or name.startswith(f"{c} ("):
                return name
    return None


def match_viseme_morphs(available_names: List[str]) -> Dict[str, str]:
    """Return mapping of {'A': morph_name, ...} for all matched vowel visemes."""
    matched: Dict[str, str] = {}
    for vowel, candidates in VISEME_CANDIDATES.items():
        hit = _match_morph(available_names, candidates)
        if hit is not None:
            matched[vowel] = hit
    return matched


def match_blink_morph(available_names: List[str]) -> Optional[str]:
    """Return the best matching blink shape key name, or None."""
    return _match_morph(available_names, BLINK_CANDIDATES)


def _read_wav_mono_float(wav_path: str) -> Tuple[List[float], int]:
    """Read an uncompressed PCM WAV file into mono float samples in [-1.0, 1.0]."""
    with wave.open(wav_path, "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if n_frames == 0 or n_channels == 0:
        return [], sample_rate

    samples: List[float] = []
    if sampwidth == 1:
        # 8-bit unsigned PCM
        for i in range(0, len(raw), n_channels):
            acc = 0.0
            for ch in range(n_channels):
                acc += (raw[i + ch] - 128) / 128.0
            samples.append(acc / n_channels)
    elif sampwidth == 2:
        # 16-bit signed little-endian PCM
        total = len(raw) // 2
        vals = struct.unpack(f"<{total}h", raw)
        inv = 1.0 / 32768.0
        if n_channels == 1:
            samples = [v * inv for v in vals]
        else:
            for i in range(0, total, n_channels):
                samples.append(sum(vals[i:i + n_channels]) * inv / n_channels)
    elif sampwidth == 3:
        # 24-bit signed little-endian PCM
        frame_bytes = 3 * n_channels
        inv = 1.0 / 8388608.0
        for i in range(0, len(raw) - frame_bytes + 1, frame_bytes):
            acc = 0.0
            for ch in range(n_channels):
                b0 = raw[i + ch * 3]
                b1 = raw[i + ch * 3 + 1]
                b2 = raw[i + ch * 3 + 2]
                val = b0 | (b1 << 8) | (b2 << 16)
                if val & 0x800000:
                    val -= 0x1000000
                acc += val * inv
            samples.append(acc / n_channels)
    elif sampwidth == 4:
        # 32-bit signed little-endian PCM
        total = len(raw) // 4
        vals = struct.unpack(f"<{total}i", raw)
        inv = 1.0 / 2147483648.0
        if n_channels == 1:
            samples = [v * inv for v in vals]
        else:
            for i in range(0, total, n_channels):
                samples.append(sum(vals[i:i + n_channels]) * inv / n_channels)
    else:
        raise RuntimeError(f"Unsupported WAV sample width: {sampwidth * 8}-bit")

    return samples, sample_rate


def _read_with_blender_aud(filepath: str, target_sr: int = 22050) -> Tuple[List[float], int]:
    """Decode any audio/video container supported by Blender's built-in aud library."""
    import aud  # type: ignore

    snd = aud.Sound.file(filepath).rechannel(1).resample(target_sr, False)
    arr = snd.data()
    if hasattr(arr, "reshape"):
        samples = arr.reshape(-1).astype(float).tolist()
    else:
        samples = [float(x[0] if isinstance(x, (list, tuple)) else x) for x in arr]
    return samples, target_sr


def load_audio_mono_float(filepath: str) -> Tuple[List[float], int]:
    """Load WAV natively, or decode MP3/OGG/M4A/Opus/WebM/MP4 via Blender `aud` or ffmpeg."""
    if not filepath or not os.path.isfile(filepath):
        raise FileNotFoundError(f"Audio file not found: {filepath}")

    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".wav":
        return _read_wav_mono_float(filepath)

    # Prefer Blender's built-in aud/FFmpeg decoder when running inside Blender (zero external deps)
    try:
        import aud as _aud  # noqa: F401
    except ImportError:
        _aud = None
    if _aud is not None:
        return _read_with_blender_aud(filepath)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(
            f"Unsupported format '{ext}' without ffmpeg installed. "
            "Run inside Blender (uses built-in audio decoder), convert to .wav, or install ffmpeg."
        )

    fd, tmp_wav = tempfile.mkstemp(prefix="acr_lip_", suffix=".wav")
    os.close(fd)
    try:
        proc = subprocess.run(
            [ffmpeg, "-y", "-i", filepath, "-ac", "1", "-ar", "22050", "-f", "wav", tmp_wav],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"ffmpeg conversion failed: {proc.stderr.strip()[-300:]}")
        return _read_wav_mono_float(tmp_wav)
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)


def _goertzel_power(window: List[float], sample_rate: int, freq: float) -> float:
    if not window or freq >= sample_rate * 0.5:
        return 0.0
    omega = 2.0 * math.pi * freq / sample_rate
    coeff = 2.0 * math.cos(omega)
    s0 = 0.0
    s1 = 0.0
    s2 = 0.0
    for x in window:
        s0 = x + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    return max(0.0, power)


def _band_energies(window: List[float], sample_rate: int) -> Tuple[float, float, float, float]:
    """Compute Hann-windowed energy in 4 formant bands."""
    n = len(window)
    if n < 8:
        return (0.0, 0.0, 0.0, 0.0)

    denom = max(1, n - 1)
    hann = [window[i] * (0.5 - 0.5 * math.cos(2.0 * math.pi * i / denom)) for i in range(n)]

    try:
        import numpy as np  # type: ignore

        arr = np.asarray(hann, dtype=np.float64)
        spec = np.abs(np.fft.rfft(arr)) ** 2
        freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate)
        out = []
        for lo, hi in _BAND_RANGES:
            mask = (freqs >= lo) & (freqs < hi)
            out.append(float(spec[mask].sum()) if np.any(mask) else 0.0)
        return (out[0], out[1], out[2], out[3])
    except ImportError:
        out_py = []
        for probes in _BAND_PROBES:
            total = sum(_goertzel_power(hann, sample_rate, f) for f in probes)
            out_py.append(total / max(1, len(probes)))
        return (out_py[0], out_py[1], out_py[2], out_py[3])


def _formants_to_vowels(bands: Tuple[float, float, float, float]) -> Dict[str, float]:
    """Map (low, low_mid, mid_high, high) energies to soft vowel weights."""
    b_low, b_lmid, b_mhigh, b_high = bands
    total = b_low + b_lmid + b_mhigh + b_high
    if total <= 1e-12:
        return {"A": 0.0, "I": 0.0, "U": 0.0, "E": 0.0, "O": 0.0}

    r_low = b_low / total
    r_lmid = b_lmid / total
    r_mhigh = b_mhigh / total
    r_high = b_high / total

    # Spectral formant heuristic tuned for speech & anime dialogue
    scores = {
        "A": r_lmid * 1.25 + r_mhigh * 0.45,
        "O": r_low * 0.75 + r_lmid * 0.75,
        "U": r_low * 0.85 + r_high * 0.05,
        "E": r_mhigh * 1.15 + r_lmid * 0.25 + r_high * 0.25,
        "I": r_high * 1.30 + r_mhigh * 0.35,
    }
    peak = max(scores.values())
    if peak <= 1e-9:
        return {"A": 0.0, "I": 0.0, "U": 0.0, "E": 0.0, "O": 0.0}

    # Sharpen toward dominant vowel while keeping subtle co-articulation
    weights: Dict[str, float] = {}
    for v, s in scores.items():
        norm = s / peak
        if norm >= 0.999:
            weights[v] = 1.0
        elif norm >= 0.55:
            weights[v] = (norm - 0.35) * 0.6
        else:
            weights[v] = 0.0
    return weights


def analyze_audio_lipsync(
    samples: List[float],
    sample_rate: int,
    fps: float,
    start_frame: int = 1,
    gain: float = 1.0,
    threshold: float = 0.06,
    smoothing: float = 0.35,
    on_twos: bool = False,
) -> List[Tuple[int, Dict[str, float]]]:
    """Analyze mono float audio into per-frame A/I/U/E/O viseme weights."""
    if not samples or sample_rate <= 0 or fps <= 0:
        return []

    win_size = max(16, int(round(sample_rate / fps)))
    n_frames = max(1, int(math.ceil(len(samples) / win_size)))
    rms_list: List[float] = []
    windows: List[List[float]] = []
    for i in range(n_frames):
        s0 = i * win_size
        s1 = min(len(samples), s0 + win_size)
        chunk = samples[s0:s1]
        if not chunk:
            rms_list.append(0.0)
            windows.append([])
            continue
        rms = math.sqrt(sum(x * x for x in chunk) / len(chunk))
        rms_list.append(rms)
        # Pad analysis window slightly for better low-freq resolution
        pad_start = max(0, s0 - win_size // 2)
        pad_end = min(len(samples), s1 + win_size // 2)
        windows.append(samples[pad_start:pad_end])

    # Normalize against 95th percentile RMS so stray clicks don't squash speech
    sorted_rms = sorted(rms_list)
    idx_95 = min(len(sorted_rms) - 1, int(len(sorted_rms) * 0.95))
    ref_peak = sorted_rms[idx_95] if sorted_rms else 0.0
    if ref_peak <= 1e-6:
        return [
            (start_frame + i, {"A": 0.0, "I": 0.0, "U": 0.0, "E": 0.0, "O": 0.0})
            for i in range(n_frames)
        ]

    smooth = max(0.0, min(0.9, smoothing))
    prev = {"A": 0.0, "I": 0.0, "U": 0.0, "E": 0.0, "O": 0.0}
    results: List[Tuple[int, Dict[str, float]]] = []

    for i in range(n_frames):
        amp = rms_list[i] / ref_peak
        if amp < threshold:
            target = {"A": 0.0, "I": 0.0, "U": 0.0, "E": 0.0, "O": 0.0}
        else:
            # Remap above threshold smoothly to [0.0, 1.0]
            scaled_amp = min(1.0, ((amp - threshold) / max(1e-4, 1.0 - threshold)) * gain)
            vowels = _formants_to_vowels(_band_energies(windows[i], sample_rate))
            target = {v: round(min(1.0, vowels[v] * scaled_amp), 4) for v in VISEME_CANDIDATES}

        cur: Dict[str, float] = {}
        for v in VISEME_CANDIDATES:
            if target[v] == 0.0 and prev[v] < 0.08:
                val = 0.0
            else:
                val = prev[v] * smooth + target[v] * (1.0 - smooth)
            cur[v] = round(max(0.0, min(1.0, val)), 4)
        prev = cur

        if on_twos and i % 2 == 1 and results:
            results.append((start_frame + i, dict(results[-1][1])))
        else:
            results.append((start_frame + i, dict(cur)))

    return results


def compute_blink_keyframes(
    frame_start: int,
    frame_end: int,
    fps: float,
    interval_sec: float = 3.2,
    duration_frames: int = 5,
    double_blink_chance: float = 0.18,
    seed: int = 42,
) -> List[Tuple[int, float]]:
    """Generate deterministic asymmetric anime blink keyframes [(frame, value), ...]."""
    if frame_end <= frame_start or fps <= 0:
        return []

    rng = random.Random(seed)
    dur = max(2, int(duration_frames))
    close_len = max(1, int(round(dur * 0.35)))
    hold_len = 1 if dur >= 5 else 0
    open_len = max(1, dur - close_len - hold_len)
    base_interval = max(dur + 4, int(round(max(0.5, interval_sec) * fps)))

    keys: Dict[int, float] = {frame_start: 0.0}

    def _emit_blink(t0: int) -> int:
        peak_start = t0 + close_len
        peak_end = peak_start + hold_len
        t_end = peak_end + open_len
        if t_end > frame_end:
            return frame_end + 1
        keys[t0] = 0.0
        keys[peak_start] = 1.0
        if hold_len > 0:
            keys[peak_end] = 1.0
        keys[t_end] = 0.0
        return t_end

    # First blink roughly 0.45..0.85 intervals into the clip
    cursor = frame_start + max(4, int(round(base_interval * rng.uniform(0.45, 0.85))))
    while cursor + dur <= frame_end:
        t_end = _emit_blink(cursor)
        if rng.random() < double_blink_chance:
            gap = rng.randint(2, 4)
            if t_end + gap + dur <= frame_end:
                t_end = _emit_blink(t_end + gap)
        jitter = rng.uniform(0.6, 1.4)
        cursor = t_end + max(dur + 3, int(round(base_interval * jitter)))

    keys[frame_end] = keys.get(frame_end, 0.0)
    return sorted(keys.items(), key=lambda kv: kv[0])


def compute_micro_idle_tracks(
    frame_start: int,
    frame_end: int,
    fps: float,
    intensity: float = 1.0,
    breathing: bool = True,
    head_sway: bool = True,
    eye_saccades: bool = True,
    seed: int = 42,
) -> Dict[str, List[Tuple[int, Tuple[float, float, float]]]]:
    """Compute subtle breathing, head/neck sway, and eye saccade tracks."""
    if frame_end < frame_start or fps <= 0:
        return {}

    rng = random.Random(seed)
    scale = max(0.0, intensity)
    step = 2
    frames = list(range(frame_start, frame_end + 1, step))
    if not frames or frames[-1] != frame_end:
        frames.append(frame_end)

    tracks: Dict[str, List[Tuple[int, Tuple[float, float, float]]]] = {}

    if breathing:
        chest: List[Tuple[int, Tuple[float, float, float]]] = []
        sh_l: List[Tuple[int, Tuple[float, float, float]]] = []
        sh_r: List[Tuple[int, Tuple[float, float, float]]] = []
        breath_omega = 2.0 * math.pi / 3.6  # ~3.6 s calm breath cycle
        for f in frames:
            t = (f - frame_start) / fps
            phase = math.sin(breath_omega * t)
            pitch = math.radians(1.1 * scale) * phase
            sh_lift = math.radians(0.65 * scale) * max(-0.2, phase)
            chest.append((f, (pitch, 0.0, 0.0)))
            sh_l.append((f, (sh_lift, 0.0, 0.0)))
            sh_r.append((f, (sh_lift, 0.0, 0.0)))
        tracks["chest"] = chest
        tracks["shoulder_l"] = sh_l
        tracks["shoulder_r"] = sh_r

    if head_sway:
        neck: List[Tuple[int, Tuple[float, float, float]]] = []
        head: List[Tuple[int, Tuple[float, float, float]]] = []
        p1 = rng.uniform(0.0, 2.0 * math.pi)
        p2 = rng.uniform(0.0, 2.0 * math.pi)
        p3 = rng.uniform(0.0, 2.0 * math.pi)
        for f in frames:
            t = (f - frame_start) / fps
            yaw = math.radians(1.4 * scale) * (0.65 * math.sin(0.95 * t + p1) + 0.35 * math.sin(0.41 * t + p2))
            pitch = math.radians(0.8 * scale) * math.sin(0.73 * t + p2)
            roll = math.radians(0.7 * scale) * math.sin(0.57 * t + p3)
            neck.append((f, (pitch * 0.4, roll * 0.35, yaw * 0.4)))
            head.append((f, (pitch * 0.6, roll * 0.65, yaw * 0.6)))
        tracks["neck"] = neck
        tracks["head"] = head

    if eye_saccades:
        eye_keys: List[Tuple[int, Tuple[float, float, float]]] = []
        cursor = frame_start
        cur_offset = (0.0, 0.0, 0.0)
        amp_x = 0.018 * scale
        amp_z = 0.012 * scale
        while cursor <= frame_end:
            eye_keys.append((cursor, cur_offset))
            hold = max(4, int(round(rng.uniform(1.2, 3.0) * fps)))
            next_f = cursor + hold
            if next_f <= frame_end:
                # Hold position until 1 frame before snap
                if next_f - 1 > cursor:
                    eye_keys.append((next_f - 1, cur_offset))
                cur_offset = (
                    round(rng.uniform(-amp_x, amp_x), 5),
                    0.0,
                    round(rng.uniform(-amp_z, amp_z), 5),
                )
            cursor = next_f
        if eye_keys and eye_keys[-1][0] != frame_end:
            eye_keys.append((frame_end, cur_offset))
        tracks["eye_target"] = eye_keys

    return tracks


# ---------------------------------------------------------------------------
# Blender helpers (safe across Blender 4.x and 5.x slotted Actions)
# ---------------------------------------------------------------------------


def _find_character_meshes(arm_obj) -> List[object]:
    import bpy

    meshes = []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        if obj.parent == arm_obj or any(
            m.type == "ARMATURE" and m.object == arm_obj for m in obj.modifiers
        ):
            meshes.append(obj)
    return meshes


def _iter_fcurve_collections(action):
    """Yield fcurve collections for both Blender 4.x Actions and Blender 5.x slotted Actions."""
    if action is None:
        return
    if hasattr(action, "fcurves") and not hasattr(action, "layers"):
        yield action.fcurves
        return
    # Blender 5.x layered/slotted Action
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    yield bag.fcurves
    if hasattr(action, "fcurves"):
        try:
            yield action.fcurves
        except Exception:
            pass


def _remove_fcurves_matching(anim_data, predicate: Callable[[str], bool]) -> int:
    if not anim_data or not anim_data.action:
        return 0
    removed = 0
    seen = set()
    for fcurves in _iter_fcurve_collections(anim_data.action):
        fid = id(fcurves)
        if fid in seen:
            continue
        seen.add(fid)
        to_remove = [fc for fc in list(fcurves) if predicate(fc.data_path)]
        for fc in to_remove:
            fcurves.remove(fc)
            removed += 1
    return removed


def _set_interpolation(anim_data, data_paths: Set[str], mode: str) -> None:
    if not anim_data or not anim_data.action:
        return
    for fcurves in _iter_fcurve_collections(anim_data.action):
        for fc in fcurves:
            if fc.data_path in data_paths:
                for kp in fc.keyframe_points:
                    kp.interpolation = mode


def _clear_shapekey_fcurves(mesh_obj, key_names: Set[str]) -> int:
    sk = mesh_obj.data.shape_keys
    if not sk:
        return 0
    targets = {f'key_blocks["{name}"].value' for name in key_names}
    removed = _remove_fcurves_matching(sk.animation_data, lambda dp: dp in targets)
    for name in key_names:
        kb = sk.key_blocks.get(name)
        if kb is not None and not getattr(kb, "mute", False):
            kb.value = 0.0
    return removed


def _add_vse_audio_strip(scene, filepath: str, start_frame: int) -> bool:
    if not scene.sequence_editor:
        scene.sequence_editor_create()
    se = scene.sequence_editor
    strips = getattr(se, "strips", None)
    if strips is None:
        strips = getattr(se, "sequences", None)
    if strips is None:
        return False

    abs_path = os.path.abspath(filepath)
    for st in strips:
        if st.type == "SOUND" and os.path.abspath(getattr(st, "filepath", "")) == abs_path:
            if int(st.frame_start) == int(start_frame):
                return False

    name = os.path.basename(abs_path)[:40]
    strips.new_sound(name=name, filepath=abs_path, channel=1, frame_start=int(start_frame))
    return True


def apply_lipsync_to_rig(
    arm_obj,
    scene,
    filepath: str,
    start_frame: int = 1,
    gain: float = 1.0,
    threshold: float = 0.06,
    smoothing: float = 0.35,
    on_twos: bool = False,
    add_audio_strip: bool = True,
) -> Dict[str, object]:
    """Generate vowel lipsync keyframes on matched MMD/VRM shape keys from an audio file."""
    import bpy

    resolved = bpy.path.abspath(filepath) if filepath else ""
    samples, sample_rate = load_audio_mono_float(resolved)
    fps = float(scene.render.fps) / max(1e-6, float(scene.render.fps_base))
    timeline = analyze_audio_lipsync(
        samples,
        sample_rate,
        fps=fps,
        start_frame=start_frame,
        gain=gain,
        threshold=threshold,
        smoothing=smoothing,
        on_twos=on_twos,
    )
    if not timeline:
        raise RuntimeError("Audio clip appears empty.")

    meshes = _find_character_meshes(arm_obj)
    if not meshes:
        raise RuntimeError("No mesh with shape keys found on this armature.")

    total_keys = 0
    matched_summary: Dict[str, str] = {}
    meshes_keyed = 0

    for mesh_obj in meshes:
        sk = mesh_obj.data.shape_keys
        avail = [kb.name for kb in sk.key_blocks if kb.name != "Basis"]
        vmap = match_viseme_morphs(avail)
        if not vmap:
            continue
        meshes_keyed += 1
        matched_summary.update(vmap)
        _clear_shapekey_fcurves(mesh_obj, set(vmap.values()))
        data_paths = {f'key_blocks["{mname}"].value' for mname in vmap.values()}
        for frame, weights in timeline:
            for vowel, mname in vmap.items():
                kb = sk.key_blocks.get(mname)
                if kb is None:
                    continue
                kb.value = weights.get(vowel, 0.0)
                kb.keyframe_insert(data_path="value", frame=frame)
                total_keys += 1
        interp = "CONSTANT" if on_twos else "BEZIER"
        _set_interpolation(sk.animation_data, data_paths, interp)

    if meshes_keyed == 0:
        raise RuntimeError("No A/I/U/E/O (あ/い/う/え/お) viseme shape keys found on character meshes.")

    end_frame = timeline[-1][0]
    strip_added = False
    if add_audio_strip:
        try:
            strip_added = _add_vse_audio_strip(scene, resolved, start_frame)
            scene.sync_mode = "AUDIO_SYNC"
            scene.use_audio = False  # Blender RNA AUDIO_MUTE flag: False = unmuted (play audio)
            scene.use_audio_scrub = True
        except Exception:
            strip_added = False

    if end_frame > scene.frame_end:
        scene.frame_end = end_frame

    return {
        "frames": len(timeline),
        "start_frame": start_frame,
        "end_frame": end_frame,
        "visemes": matched_summary,
        "meshes": meshes_keyed,
        "keyframes": total_keys,
        "audio_strip": strip_added,
    }


def clear_lipsync_keys(arm_obj) -> int:
    removed = 0
    for mesh_obj in _find_character_meshes(arm_obj):
        sk = mesh_obj.data.shape_keys
        avail = [kb.name for kb in sk.key_blocks if kb.name != "Basis"]
        vmap = match_viseme_morphs(avail)
        if vmap:
            removed += _clear_shapekey_fcurves(mesh_obj, set(vmap.values()))
    return removed


def apply_auto_blink_to_rig(
    arm_obj,
    frame_start: int,
    frame_end: int,
    fps: float,
    interval_sec: float = 3.2,
    duration_frames: int = 5,
    double_blink_chance: float = 0.18,
    seed: int = 42,
) -> Dict[str, object]:
    keys = compute_blink_keyframes(
        frame_start=frame_start,
        frame_end=frame_end,
        fps=fps,
        interval_sec=interval_sec,
        duration_frames=duration_frames,
        double_blink_chance=double_blink_chance,
        seed=seed,
    )
    if not keys:
        raise RuntimeError("Invalid frame range for Auto-Blink.")

    meshes = _find_character_meshes(arm_obj)
    blinks = sum(1 for _, val in keys if val >= 0.999)
    total_keys = 0
    matched_name = ""
    meshes_keyed = 0

    for mesh_obj in meshes:
        sk = mesh_obj.data.shape_keys
        avail = [kb.name for kb in sk.key_blocks if kb.name != "Basis"]
        bname = match_blink_morph(avail)
        if not bname:
            continue
        meshes_keyed += 1
        matched_name = bname
        _clear_shapekey_fcurves(mesh_obj, {bname})
        kb = sk.key_blocks[bname]
        for frame, val in keys:
            kb.value = val
            kb.keyframe_insert(data_path="value", frame=frame)
            total_keys += 1
        _set_interpolation(sk.animation_data, {f'key_blocks["{bname}"].value'}, "BEZIER")

    if meshes_keyed == 0:
        raise RuntimeError("No blink shape key (まばたき / Blink / Fcl_EYE_Close) found.")

    return {
        "morph": matched_name,
        "meshes": meshes_keyed,
        "blinks": blinks,
        "keyframes": total_keys,
    }


def clear_auto_blink_keys(arm_obj) -> int:
    removed = 0
    for mesh_obj in _find_character_meshes(arm_obj):
        sk = mesh_obj.data.shape_keys
        avail = [kb.name for kb in sk.key_blocks if kb.name != "Basis"]
        bname = match_blink_morph(avail)
        if bname:
            removed += _clear_shapekey_fcurves(mesh_obj, {bname})
    return removed


def apply_micro_idle_to_rig(
    arm_obj,
    frame_start: int,
    frame_end: int,
    fps: float,
    intensity: float = 1.0,
    breathing: bool = True,
    head_sway: bool = True,
    eye_saccades: bool = True,
    seed: int = 42,
) -> Dict[str, object]:
    tracks = compute_micro_idle_tracks(
        frame_start=frame_start,
        frame_end=frame_end,
        fps=fps,
        intensity=intensity,
        breathing=breathing,
        head_sway=head_sway,
        eye_saccades=eye_saccades,
        seed=seed,
    )
    if not tracks:
        raise RuntimeError("Enable at least one Micro-Idle layer and use a valid frame range.")

    role_to_bone = {
        "chest": "CTRL_Chest",
        "neck": "CTRL_Neck",
        "head": "CTRL_Head",
        "shoulder_l": "CTRL_Shoulder.L",
        "shoulder_r": "CTRL_Shoulder.R",
        "eye_target": "CTRL_Eye_Target",
    }

    pbones = arm_obj.pose.bones
    clear_micro_idle_keys(arm_obj)

    bones_keyed = 0
    total_keys = 0
    constant_paths: Set[str] = set()

    for role, samples in tracks.items():
        bname = role_to_bone.get(role)
        pb = pbones.get(bname) if bname else None
        if pb is None:
            continue
        bones_keyed += 1
        if role == "eye_target":
            dp = f'pose.bones["{bname}"].location'
            constant_paths.add(dp)
            for frame, loc in samples:
                pb.location = loc
                pb.keyframe_insert(data_path="location", frame=frame)
                total_keys += 1
        else:
            pb.rotation_mode = "XYZ"
            for frame, eul in samples:
                pb.rotation_euler = eul
                pb.keyframe_insert(data_path="rotation_euler", frame=frame)
                total_keys += 1

    if constant_paths:
        _set_interpolation(arm_obj.animation_data, constant_paths, "CONSTANT")

    return {"bones": bones_keyed, "keyframes": total_keys}


def clear_micro_idle_keys(arm_obj) -> int:
    rot_targets = {f'pose.bones["{bn}"].rotation_euler' for bn in IDLE_CTRL_BONES if bn != "CTRL_Eye_Target"}
    loc_targets = {'pose.bones["CTRL_Eye_Target"].location'}
    all_targets = rot_targets | loc_targets
    removed = _remove_fcurves_matching(arm_obj.animation_data, lambda dp: dp in all_targets)
    pbones = arm_obj.pose.bones
    for bn in IDLE_CTRL_BONES:
        pb = pbones.get(bn)
        if pb is None:
            continue
        if bn == "CTRL_Eye_Target":
            pb.location = (0.0, 0.0, 0.0)
        else:
            pb.rotation_euler = (0.0, 0.0, 0.0)
    return removed
