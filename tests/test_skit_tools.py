"""Pure-Python unit tests for Skit Performance Suite (lipsync, auto-blink, micro-idle)."""

import math
import os
import struct
import tempfile
import unittest
import wave

from anime_control_rig.skit_tools import (
    analyze_audio_lipsync,
    compute_blink_keyframes,
    compute_micro_idle_tracks,
    load_audio_mono_float,
    match_blink_morph,
    match_viseme_morphs,
)


def _write_test_wav(path: str, sample_rate: int = 16000) -> None:
    """Create a 1.0s mono 16-bit WAV: silence -> low (U/O) -> mid (A) -> high (I)."""
    seg = sample_rate // 4
    samples = []
    # 0.00 - 0.25s: silence
    samples.extend([0.0] * seg)
    # 0.25 - 0.50s: 320 Hz (low band -> U/O)
    for i in range(seg):
        samples.append(0.75 * math.sin(2.0 * math.pi * 320.0 * i / sample_rate))
    # 0.50 - 0.75s: 900 Hz (low-mid band -> A)
    for i in range(seg):
        samples.append(0.75 * math.sin(2.0 * math.pi * 900.0 * i / sample_rate))
    # 0.75 - 1.00s: 2800 Hz (high band -> I)
    for i in range(seg):
        samples.append(0.75 * math.sin(2.0 * math.pi * 2800.0 * i / sample_rate))

    raw = struct.pack(f"<{len(samples)}h", *[int(max(-1.0, min(1.0, s)) * 32767) for s in samples])
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(raw)


class TestSkitTools(unittest.TestCase):
    def test_match_viseme_morphs_mmd_and_vrm(self):
        mmd = ["Basis", "あ", "い", "う", "え", "お", "まばたき"]
        vmap = match_viseme_morphs(mmd)
        self.assertEqual(vmap, {"A": "あ", "I": "い", "U": "う", "E": "え", "O": "お"})
        self.assertEqual(match_blink_morph(mmd), "まばたき")

        vrm = ["Basis", "Fcl_MTH_A", "Fcl_MTH_I", "Fcl_MTH_U", "Fcl_MTH_E", "Fcl_MTH_O", "Fcl_EYE_Close"]
        self.assertEqual(
            match_viseme_morphs(vrm),
            {"A": "Fcl_MTH_A", "I": "Fcl_MTH_I", "U": "Fcl_MTH_U", "E": "Fcl_MTH_E", "O": "Fcl_MTH_O"},
        )
        self.assertEqual(match_blink_morph(vrm), "Fcl_EYE_Close")

        vrc = ["vrc.v_aa", "vrc.v_ih", "vrc.v_ou", "vrc.v_ee", "vrc.v_oh", "Blink"]
        self.assertEqual(len(match_viseme_morphs(vrc)), 5)
        self.assertEqual(match_blink_morph(vrc), "Blink")

    def test_wav_load_and_lipsync_analysis(self):
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            _write_test_wav(tmp, sample_rate=16000)
            samples, sr = load_audio_mono_float(tmp)
            self.assertEqual(sr, 16000)
            self.assertEqual(len(samples), 16000)

            res = analyze_audio_lipsync(samples, sr, fps=24.0, start_frame=1, smoothing=0.0)
            self.assertGreaterEqual(len(res), 23)

            # Silence segment should be closed (0.0)
            silence_frame = res[2][1]
            self.assertTrue(all(v == 0.0 for v in silence_frame.values()))

            # Low freq segment (around 0.37s -> frame ~9) should favor U/O
            low_w = res[8][1]
            self.assertGreater(max(low_w["U"], low_w["O"]), 0.3)

            # Mid freq segment (around 0.62s -> frame ~15) should favor A
            mid_w = res[14][1]
            self.assertGreater(mid_w["A"], 0.3)

            # High freq segment (around 0.87s -> frame ~21) should favor I
            high_w = res[20][1]
            self.assertGreater(high_w["I"], 0.3)

            # On-twos mode holds consecutive pairs identically
            res_twos = analyze_audio_lipsync(samples, sr, fps=24.0, start_frame=1, on_twos=True)
            for i in range(0, len(res_twos) - 1, 2):
                self.assertEqual(res_twos[i][1], res_twos[i + 1][1])
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def test_compute_blink_keyframes_deterministic_and_bounded(self):
        k1 = compute_blink_keyframes(1, 240, fps=24.0, interval_sec=2.5, duration_frames=5, seed=123)
        k2 = compute_blink_keyframes(1, 240, fps=24.0, interval_sec=2.5, duration_frames=5, seed=123)
        self.assertEqual(k1, k2)
        self.assertGreater(len(k1), 4)
        self.assertTrue(any(v == 1.0 for _, v in k1))
        for frame, val in k1:
            self.assertTrue(1 <= frame <= 240)
            self.assertTrue(0.0 <= val <= 1.0)

    def test_compute_micro_idle_tracks(self):
        t1 = compute_micro_idle_tracks(1, 120, fps=24.0, intensity=1.0, seed=7)
        t2 = compute_micro_idle_tracks(1, 120, fps=24.0, intensity=2.0, seed=7)
        for key in ("chest", "shoulder_l", "shoulder_r", "neck", "head", "eye_target"):
            self.assertIn(key, t1)
            self.assertGreater(len(t1[key]), 2)
        # Higher intensity produces larger max chest breathing angle
        max1 = max(abs(rot[0]) for _, rot in t1["chest"])
        max2 = max(abs(rot[0]) for _, rot in t2["chest"])
        self.assertGreater(max2, max1 * 1.8)


if __name__ == "__main__":
    unittest.main()
