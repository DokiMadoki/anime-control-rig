"""Non-destructive Pivot Guide system for fine-tuning heel/ball/toe/pole/eye pivots."""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Tuple

from .constants import GUIDE_COLLECTION_NAME


def _vec_to_list(v) -> List[float]:
    return [float(v[0]), float(v[1]), float(v[2])]


def _find_armature_meshes(armature_obj):
    import bpy

    meshes = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if obj.parent == armature_obj:
            meshes.append(obj)
            continue
        for mod in obj.modifiers:
            if mod.type == "ARMATURE" and mod.object == armature_obj:
                meshes.append(obj)
                break
    return meshes


def _compute_foot_bounds_local(
    armature_obj,
    foot_bone_name: str,
    toe_bone_name: Optional[str],
    floor_z: float,
) -> Dict[str, List[float]]:
    """Compute heel, ball, toe_tip, bank_in, bank_out pivots in armature local space."""
    from mathutils import Vector

    arm = armature_obj.data
    fb = arm.bones.get(foot_bone_name)
    if fb is None:
        return {}
    fhead = fb.head_local.copy()
    tb = arm.bones.get(toe_bone_name) if toe_bone_name else None
    if tb is not None:
        ball = tb.head_local.copy()
        toe_front = tb.tail_local.copy()
    else:
        ball = fhead + Vector((0.0, -0.09, -(fhead.z - floor_z) * 0.65))
        toe_front = fhead + Vector((0.0, -0.15, -(fhead.z - floor_z)))

    # Default geometric estimates
    foot_dir_y = (toe_front.y - fhead.y)
    if abs(foot_dir_y) < 0.02:
        foot_dir_y = -0.14
    sign_y = -1.0 if foot_dir_y < 0 else 1.0

    heel = Vector((fhead.x, fhead.y - sign_y * 0.055, floor_z))
    toe_tip = Vector((ball.x, toe_front.y + sign_y * 0.035, floor_z))
    half_width = 0.042
    # In Blender X+: .L is positive X, .R is negative X
    is_left = fhead.x >= 0.0
    if is_left:
        bank_in = Vector((fhead.x - half_width, ball.y, floor_z))
        bank_out = Vector((fhead.x + half_width, ball.y, floor_z))
    else:
        bank_in = Vector((fhead.x + half_width, ball.y, floor_z))
        bank_out = Vector((fhead.x - half_width, ball.y, floor_z))

    # Refine from actual mesh vertices weighted to foot/toe if available
    meshes = _find_armature_meshes(armature_obj)
    inv_arm = armature_obj.matrix_world.inverted()
    foot_vgroups = {foot_bone_name}
    if toe_bone_name:
        foot_vgroups.add(toe_bone_name)

    xs, ys, zs = [], [], []
    for mesh_obj in meshes:
        vg_indices = {
            mesh_obj.vertex_groups[name].index
            for name in foot_vgroups
            if name in mesh_obj.vertex_groups
        }
        if not vg_indices:
            continue
        mw = mesh_obj.matrix_world
        for v in mesh_obj.data.vertices:
            if any(g.group in vg_indices and g.weight > 0.25 for g in v.groups):
                co_arm = inv_arm @ (mw @ v.co)
                if co_arm.z <= fhead.z + 0.03:
                    xs.append(co_arm.x)
                    ys.append(co_arm.y)
                    zs.append(co_arm.z)

    if len(xs) >= 8:
        min_z = min(zs)
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        mid_x = 0.5 * (min_x + max_x)
        heel.x = fhead.x
        heel.y = max_y if sign_y < 0 else min_y
        heel.z = min_z
        toe_tip.x = mid_x
        toe_tip.y = min_y if sign_y < 0 else max_y
        toe_tip.z = min_z
        ball.z = max(min_z + 0.005, min(ball.z, fhead.z))
        if is_left:
            bank_in = Vector((min_x, ball.y, min_z))
            bank_out = Vector((max_x, ball.y, min_z))
        else:
            bank_in = Vector((max_x, ball.y, min_z))
            bank_out = Vector((min_x, ball.y, min_z))

    return {
        "heel": _vec_to_list(heel),
        "ball": _vec_to_list(ball),
        "toe_tip": _vec_to_list(toe_tip),
        "bank_in": _vec_to_list(bank_in),
        "bank_out": _vec_to_list(bank_out),
    }


def compute_pole_position_local(
    root_pos,
    mid_pos,
    end_pos,
    distance: float = 0.35,
    fallback_dir=(0.0, 1.0, 0.0),
):
    """Compute a pole vector position lying cleanly on the limb bend plane."""
    from mathutils import Vector

    r = Vector(root_pos)
    m = Vector(mid_pos)
    e = Vector(end_pos)
    line = e - r
    if line.length < 1e-6:
        return m + Vector(fallback_dir).normalized() * distance
    line_n = line.normalized()
    proj = r + line_n * (m - r).dot(line_n)
    bend = m - proj
    if bend.length < 0.01:
        bend = Vector(fallback_dir)
    else:
        bend.normalize()
    return m + bend * distance


def detect_eye_forward_axis(bone) -> Tuple[str, object]:
    """Find which local axis of an eye bone aligns closest to character forward (-Y world).

    Handles both MMD (bone tail points forward +Y) and VRM (bone tail often points straight up +Z).
    Returns (damped_track_axis_enum, unit_vector_in_armature_local_space).
    """
    from mathutils import Vector

    fwd_world = Vector((0.0, -1.0, 0.0))
    m = bone.matrix_local.to_3x3()
    candidates = [
        ("TRACK_Y", m.col[1].normalized()),
        ("TRACK_NEGATIVE_Y", -m.col[1].normalized()),
        ("TRACK_Z", m.col[2].normalized()),
        ("TRACK_NEGATIVE_Z", -m.col[2].normalized()),
        ("TRACK_X", m.col[0].normalized()),
        ("TRACK_NEGATIVE_X", -m.col[0].normalized()),
    ]
    best_enum, best_vec = max(candidates, key=lambda kv: kv[1].dot(fwd_world))
    return best_enum, best_vec


def compute_height_scale(armature_obj, mapping: Dict[str, str], floor_z: float = 0.0) -> float:
    """Compute character height scale relative to a standard ~1.45m head-base anime rig."""
    arm = armature_obj.data
    head_b = arm.bones.get(mapping.get("head", ""))
    if head_b is not None:
        return max(0.45, min(2.2, (head_b.head_local.z - floor_z) / 1.45))
    return 1.0


def compute_default_guides(armature_obj, mapping: Dict[str, str]) -> Tuple[Dict[str, List[float]], float]:
    """Compute smart default pivot guides in armature local space and detected floor Z."""
    from mathutils import Vector

    arm = armature_obj.data
    floor_z = 0.0
    meshes = _find_armature_meshes(armature_obj)
    if meshes:
        inv_arm = armature_obj.matrix_world.inverted()
        min_z = None
        for m in meshes:
            mw = m.matrix_world
            for corner in m.bound_box:
                z = (inv_arm @ (mw @ Vector(corner))).z
                if min_z is None or z < min_z:
                    min_z = z
        if min_z is not None:
            floor_z = float(min_z)

    # Guard against wildly offset meshes
    if abs(floor_z) > 0.25:
        floor_z = 0.0

    height_scale = compute_height_scale(armature_obj, mapping, floor_z)
    guides: Dict[str, List[float]] = {}

    for side, sfx in (("l", "L"), ("r", "R")):
        # Foot guides
        fb_name = mapping.get(f"foot_{side}")
        tb_name = mapping.get(f"toe_{side}")
        if fb_name and fb_name in arm.bones:
            fp = _compute_foot_bounds_local(armature_obj, fb_name, tb_name, floor_z)
            for k, v in fp.items():
                guides[f"foot_{k}_{sfx}"] = v

        # Arm pole
        ua = arm.bones.get(mapping.get(f"upper_arm_{side}", ""))
        fa = arm.bones.get(mapping.get(f"forearm_{side}", ""))
        ha = arm.bones.get(mapping.get(f"hand_{side}", ""))
        if ua and fa and ha:
            p_arm = compute_pole_position_local(
                ua.head_local, fa.head_local, ha.head_local,
                distance=max(0.28, (ua.length + fa.length) * 0.7),
                fallback_dir=(0.0, 1.0, 0.0),  # Behind elbow (+Y in Blender front=-Y)
            )
            guides[f"elbow_pole_{sfx}"] = _vec_to_list(p_arm)

        # Leg pole
        th = arm.bones.get(mapping.get(f"thigh_{side}", ""))
        sh = arm.bones.get(mapping.get(f"shin_{side}", ""))
        ft = arm.bones.get(mapping.get(f"foot_{side}", ""))
        if th and sh and ft:
            p_leg = compute_pole_position_local(
                th.head_local, sh.head_local, ft.head_local,
                distance=max(0.32, (th.length + sh.length) * 0.65),
                fallback_dir=(0.0, -1.0, 0.0),  # In front of knee (-Y)
            )
            guides[f"knee_pole_{sfx}"] = _vec_to_list(p_leg)

        # Eye aim target along exact character-forward local axis (handles both MMD & VRM!)
        eye = arm.bones.get(mapping.get(f"eye_{side}", ""))
        if eye:
            _track_enum, fwd_dir = detect_eye_forward_axis(eye)
            guides[f"eye_target_{sfx}"] = _vec_to_list(eye.head_local + fwd_dir * (0.35 * height_scale))

    return guides, floor_z


def load_guides(armature_obj, mapping: Dict[str, str]) -> Tuple[Dict[str, List[float]], float]:
    """Load saved guides merged over computed defaults so new/missing pivots always exist."""
    settings = armature_obj.data.acr_settings
    defaults, floor_z = compute_default_guides(armature_obj, mapping)
    raw = settings.guides_json.strip()
    if raw:
        try:
            saved = json.loads(raw)
            if isinstance(saved, dict):
                for k, v in saved.items():
                    if isinstance(v, list) and len(v) == 3:
                        defaults[k] = [float(v[0]), float(v[1]), float(v[2])]
        except (ValueError, TypeError):
            pass
    return defaults, floor_z


def save_guides(armature_obj, guides: Dict[str, List[float]], floor_z: float) -> None:
    settings = armature_obj.data.acr_settings
    settings.guides_json = json.dumps(guides)
    settings.floor_z = float(floor_z)


def create_guide_empties(armature_obj, mapping: Dict[str, str]) -> int:
    """Spawn editable guide empties in ACR_Guides collection for interactive fine-tuning."""
    import bpy
    from mathutils import Vector

    guides, floor_z = load_guides(armature_obj, mapping)
    save_guides(armature_obj, guides, floor_z)

    col = bpy.data.collections.get(GUIDE_COLLECTION_NAME)
    if col is None:
        col = bpy.data.collections.new(GUIDE_COLLECTION_NAME)
        bpy.context.scene.collection.children.link(col)
    col.hide_viewport = False

    # Clear existing guide empties for this armature
    for obj in list(col.objects):
        if obj.get("acr_guide_armature") == armature_obj.name:
            bpy.data.objects.remove(obj, do_unlink=True)

    mw = armature_obj.matrix_world
    count = 0
    for key, pos in sorted(guides.items()):
        empty = bpy.data.objects.new(f"ACR_Guide_{key}", None)
        empty.empty_display_type = "SPHERE" if "pole" in key or "eye" in key else "PLAIN_AXES"
        empty.empty_display_size = 0.035 if "eye" in key else 0.025
        empty.location = mw @ Vector(pos)
        empty["acr_guide_key"] = key
        empty["acr_guide_armature"] = armature_obj.name
        col.objects.link(empty)
        count += 1

    return count


def apply_guide_empties(armature_obj) -> int:
    """Read edited guide empty positions back into guides_json and remove the empties."""
    import bpy

    col = bpy.data.collections.get(GUIDE_COLLECTION_NAME)
    if col is None:
        return 0

    settings = armature_obj.data.acr_settings
    saved: Dict[str, List[float]] = {}
    if settings.guides_json.strip():
        try:
            saved = json.loads(settings.guides_json)
        except (ValueError, TypeError):
            saved = {}

    inv_mw = armature_obj.matrix_world.inverted()
    updated = 0
    for obj in list(col.objects):
        if obj.get("acr_guide_armature") != armature_obj.name:
            continue
        key = obj.get("acr_guide_key", "")
        if key:
            local = inv_mw @ obj.matrix_world.translation
            saved[key] = _vec_to_list(local)
            updated += 1
        bpy.data.objects.remove(obj, do_unlink=True)

    settings.guides_json = json.dumps(saved)
    if not col.objects:
        bpy.data.collections.remove(col)
    return updated
