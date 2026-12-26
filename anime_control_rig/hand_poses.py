"""One-click Hand Pose Presets and Armature-Space Mirror Pose (FLIP / L->R / R->L)."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from .constants import FINGER_NAMES

# Preset format: {preset_id: {finger_name: (curl_x_deg, spread_z_deg)}}
HAND_POSE_PRESETS: Dict[str, Dict[str, Tuple[float, float]]] = {
    "OPEN": {
        "thumb": (-8.0, 14.0),
        "index": (0.0, 10.0),
        "middle": (0.0, 2.0),
        "ring": (0.0, -5.0),
        "pinky": (0.0, -12.0),
    },
    "RELAX": {
        "thumb": (14.0, 4.0),
        "index": (18.0, 2.0),
        "middle": (26.0, 0.0),
        "ring": (34.0, -2.0),
        "pinky": (42.0, -4.0),
    },
    "FIST": {
        "thumb": (42.0, -8.0),
        "index": (78.0, 0.0),
        "middle": (82.0, 0.0),
        "ring": (84.0, 0.0),
        "pinky": (86.0, 0.0),
    },
    "POINT": {
        "thumb": (38.0, -6.0),
        "index": (0.0, 0.0),
        "middle": (80.0, 0.0),
        "ring": (84.0, 0.0),
        "pinky": (86.0, 0.0),
    },
    "PEACE": {
        "thumb": (40.0, -8.0),
        "index": (0.0, 14.0),
        "middle": (0.0, -12.0),
        "ring": (82.0, 0.0),
        "pinky": (85.0, 0.0),
    },
    "HOLD_MIC": {
        "thumb": (28.0, 12.0),
        "index": (58.0, 2.0),
        "middle": (62.0, 0.0),
        "ring": (66.0, -1.0),
        "pinky": (70.0, -3.0),
    },
    "FINGER_GUN": {
        "thumb": (-12.0, 18.0),
        "index": (0.0, 0.0),
        "middle": (80.0, 0.0),
        "ring": (84.0, 0.0),
        "pinky": (86.0, 0.0),
    },
}

HAND_POSE_ITEMS: List[Tuple[str, str]] = [
    ("RELAX", "Relax"),
    ("OPEN", "Open"),
    ("FIST", "Fist"),
    ("POINT", "Point"),
    ("PEACE", "Peace"),
    ("HOLD_MIC", "Hold Mic"),
    ("FINGER_GUN", "Gun"),
]


def apply_hand_pose(arm_obj, side: str = "BOTH", preset_id: str = "RELAX", intensity: float = 1.0) -> int:
    """Apply a hand pose preset onto CTRL_Finger_Curl_*.L/.R (zeroing Fist to prevent double curl)."""
    import bpy

    preset = HAND_POSE_PRESETS.get(preset_id.upper())
    if not preset:
        return 0

    sides = ("L", "R") if side.upper() == "BOTH" else (side.upper(),)
    pbones = arm_obj.pose.bones
    changed = 0

    for sfx in sides:
        fist_pb = pbones.get(f"CTRL_Hand_Fist.{sfx}")
        if fist_pb is not None:
            fist_pb.rotation_mode = "XYZ"
            fist_pb.rotation_euler = (0.0, 0.0, 0.0)

        # Mirror Z spread sign between L and R so fingers fan outward on both hands
        z_sign = 1.0 if sfx == "L" else -1.0
        for fname in FINGER_NAMES:
            macro_pb = pbones.get(f"CTRL_Finger_Curl_{fname.title()}.{sfx}")
            if macro_pb is None:
                continue
            curl_deg, spread_deg = preset[fname]
            macro_pb.rotation_mode = "XYZ"
            macro_pb.rotation_euler = (
                math.radians(curl_deg * intensity),
                0.0,
                math.radians(spread_deg * intensity * z_sign),
            )
            changed += 1

    arm_obj.update_tag()
    bpy.context.view_layer.update()
    return changed


def _mirror_matrix_x(mat):
    """Mirror a 4x4 armature-local matrix across the X=0 symmetry plane."""
    from mathutils import Matrix

    m = mat.copy()
    # Flip X translation and mirror basis axes across YZ plane
    mirror = Matrix.Scale(-1.0, 4, (1.0, 0.0, 0.0))
    return mirror @ m @ mirror


def _set_pb_basis_from_arm_mat(pb, arm_target_mat):
    """Write a pose bone's local transform from a desired armature-space 4x4 matrix."""
    if pb.parent is not None:
        rest_rel = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
        parent_cur = pb.parent.matrix
        pb.matrix_basis = rest_rel.inverted() @ parent_cur.inverted() @ arm_target_mat
    else:
        pb.matrix_basis = pb.bone.matrix_local.inverted() @ arm_target_mat


def mirror_pose(arm_obj, mode: str = "FLIP") -> int:
    """Mirror pose across X=0 in armature space (FLIP, L_TO_R, or R_TO_L).

    Uses armature-space matrix mirroring so asymmetric MMD bone rolls flip cleanly.
    """
    import bpy

    pbones = arm_obj.pose.bones
    mode = mode.upper()
    changed = 0

    # Snapshot current armature-space matrices before modifying
    ctrl_pbs = [pb for pb in pbones if pb.name.startswith("CTRL_") and not pb.name.startswith("CTRL_Expr_")]
    snap = {pb.name: pb.matrix.copy() for pb in ctrl_pbs}

    # Handle paired .L / .R controls
    seen_pairs = set()
    for pb in ctrl_pbs:
        if pb.name.endswith(".L"):
            base = pb.name[:-2]
            r_name = f"{base}.R"
            if r_name not in snap or base in seen_pairs:
                continue
            seen_pairs.add(base)
            l_pb = pb
            r_pb = pbones[r_name]
            l_mat = snap[l_pb.name]
            r_mat = snap[r_name]

            if mode == "FLIP":
                _set_pb_basis_from_arm_mat(l_pb, _mirror_matrix_x(r_mat))
                _set_pb_basis_from_arm_mat(r_pb, _mirror_matrix_x(l_mat))
                changed += 2
            elif mode == "L_TO_R":
                _set_pb_basis_from_arm_mat(r_pb, _mirror_matrix_x(l_mat))
                changed += 1
            elif mode == "R_TO_L":
                _set_pb_basis_from_arm_mat(l_pb, _mirror_matrix_x(r_mat))
                changed += 1
        elif mode == "FLIP" and not pb.name.endswith((".L", ".R")):
            _set_pb_basis_from_arm_mat(pb, _mirror_matrix_x(snap[pb.name]))
            changed += 1

    arm_obj.update_tag()
    bpy.context.view_layer.update()
    return changed
