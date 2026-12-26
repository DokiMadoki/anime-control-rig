"""Matrix-based 1-click IK <-> FK snapping and zero-pop Space-Switch snapping."""

from __future__ import annotations

from typing import Tuple

from .constants import (
    PROP_FOOT_SPACE_L,
    PROP_FOOT_SPACE_R,
    PROP_HAND_SPACE_L,
    PROP_HAND_SPACE_R,
    PROP_IK_ARM_L,
    PROP_IK_ARM_R,
    PROP_IK_LEG_L,
    PROP_IK_LEG_R,
)


def compute_pole_vector_point(root_pos, mid_pos, end_pos, distance: float = 0.35) -> Tuple[float, float, float]:
    """Pure-Python pole vector calculation from the shoulder-elbow-wrist triangle."""
    rx, ry, rz = root_pos
    mx, my, mz = mid_pos
    ex, ey, ez = end_pos

    lx, ly, lz = ex - rx, ey - ry, ez - rz
    ll_sq = lx * lx + ly * ly + lz * lz
    if ll_sq < 1e-10:
        return (mx, my + distance, mz)

    # Project mid onto root->end line
    t = ((mx - rx) * lx + (my - ry) * ly + (mz - rz) * lz) / ll_sq
    px, py, pz = rx + t * lx, ry + t * ly, rz + t * lz
    bx, by, bz = mx - px, my - py, mz - pz
    blen = (bx * bx + by * by + bz * bz) ** 0.5
    if blen < 1e-5:
        return (mx, my + distance, mz)
    bx, by, bz = bx / blen, by / blen, bz / blen
    return (mx + bx * distance, my + by * distance, mz + bz * distance)


def _limb_names(limb_type: str, side: str):
    sfx = "L" if side.lower() == "l" else "R"
    if limb_type == "arm":
        return {
            "fk0": f"CTRL_UpperArm_FK.{sfx}",
            "fk1": f"CTRL_Forearm_FK.{sfx}",
            "fk2": f"CTRL_Hand_FK.{sfx}",
            "ik0": f"MCH_UpperArm_IK.{sfx}",
            "ik1": f"MCH_Forearm_IK.{sfx}",
            "ik_ctrl": f"CTRL_Hand_IK.{sfx}",
            "pole": f"CTRL_Elbow_Pole.{sfx}",
            "prop": PROP_IK_ARM_L if side.lower() == "l" else PROP_IK_ARM_R,
        }
    return {
        "fk0": f"CTRL_Thigh_FK.{sfx}",
        "fk1": f"CTRL_Shin_FK.{sfx}",
        "fk2": f"CTRL_Foot_FK.{sfx}",
        "ik0": f"MCH_Thigh_IK.{sfx}",
        "ik1": f"MCH_Shin_IK.{sfx}",
        "ik_ctrl": f"CTRL_Foot_IK.{sfx}",
        "pole": f"CTRL_Knee_Pole.{sfx}",
        "prop": PROP_IK_LEG_L if side.lower() == "l" else PROP_IK_LEG_R,
    }


def _set_world_matrix(arm_obj, pb, target_world_mat):
    """Assign a pose bone's transform to match target_world_mat cleanly."""
    pb.matrix = arm_obj.matrix_world.inverted() @ target_world_mat


def snap_fk_to_ik(arm_obj, limb_type: str, side: str) -> bool:
    """Snap FK limb controls to match the current evaluated IK pose, then switch to FK."""
    import bpy

    n = _limb_names(limb_type, side)
    pbones = arm_obj.pose.bones
    fk0 = pbones.get(n["fk0"])
    fk1 = pbones.get(n["fk1"])
    fk2 = pbones.get(n["fk2"])
    ik0 = pbones.get(n["ik0"])
    ik1 = pbones.get(n["ik1"])
    ik_ctrl = pbones.get(n["ik_ctrl"])
    if not (fk0 and fk1 and fk2 and ik0 and ik1 and ik_ctrl):
        return False

    bpy.context.view_layer.update()
    mw = arm_obj.matrix_world
    m0 = mw @ ik0.matrix
    m1 = mw @ ik1.matrix
    m2 = mw @ ik_ctrl.matrix

    _set_world_matrix(arm_obj, fk0, m0)
    bpy.context.view_layer.update()
    _set_world_matrix(arm_obj, fk1, m1)
    bpy.context.view_layer.update()
    # Preserve fk2 location at fk1 tail while matching ik_ctrl rotation
    fk2_mat = m2.copy()
    fk2_mat.translation = mw @ fk2.head
    _set_world_matrix(arm_obj, fk2, fk2_mat)

    arm_obj[n["prop"]] = 0.0
    bpy.context.view_layer.update()
    return True


def snap_ik_to_fk(arm_obj, limb_type: str, side: str) -> bool:
    """Snap IK target + Pole Vector to match the current evaluated FK pose, then switch to IK."""
    import bpy
    from mathutils import Matrix, Vector

    n = _limb_names(limb_type, side)
    pbones = arm_obj.pose.bones
    fk0 = pbones.get(n["fk0"])
    fk1 = pbones.get(n["fk1"])
    fk2 = pbones.get(n["fk2"])
    ik_ctrl = pbones.get(n["ik_ctrl"])
    pole = pbones.get(n["pole"])
    if not (fk0 and fk1 and fk2 and ik_ctrl):
        return False

    bpy.context.view_layer.update()
    mw = arm_obj.matrix_world

    # Match IK target transform to fk2
    fk2_world = mw @ fk2.matrix
    _set_world_matrix(arm_obj, ik_ctrl, fk2_world)

    # Place pole vector along the exact FK bend plane
    if pole is not None:
        r_w = mw @ fk0.head
        m_w = mw @ fk1.head
        e_w = mw @ fk2.head
        dist = max(0.30, (fk0.bone.length + fk1.bone.length) * 0.65)
        px, py, pz = compute_pole_vector_point(r_w, m_w, e_w, distance=dist)
        pole_mat = mw @ pole.matrix
        pole_mat.translation = Vector((px, py, pz))
        _set_world_matrix(arm_obj, pole, pole_mat)

    arm_obj[n["prop"]] = 1.0
    bpy.context.view_layer.update()
    return True


def snap_space_switch(arm_obj, control_name: str, prop_name: str, new_space_value: int) -> bool:
    """Zero-pop space switch: capture world transform, flip space prop, restore world transform."""
    import bpy

    pb = arm_obj.pose.bones.get(control_name)
    if pb is None or prop_name not in arm_obj:
        return False

    bpy.context.view_layer.update()
    mw = arm_obj.matrix_world
    saved_world = (mw @ pb.matrix).copy()
    arm_obj[prop_name] = int(new_space_value)
    bpy.context.view_layer.update()
    _set_world_matrix(arm_obj, pb, saved_world)
    bpy.context.view_layer.update()
    return True


def _key_pb(pb, frame: int, loc: bool = True, rot: bool = True):
    if loc:
        pb.keyframe_insert(data_path="location", frame=frame)
    if rot:
        if pb.rotation_mode == "QUATERNION":
            pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        else:
            pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def snap_fk_to_ik_range(arm_obj, limb_type: str, side: str, frame_start: int, frame_end: int) -> int:
    """Snap FK to IK across frame_start..frame_end and keyframe affected FK bones + switch."""
    import bpy

    scene = bpy.context.scene
    orig = scene.frame_current
    n = _limb_names(limb_type, side)
    pbones = arm_obj.pose.bones
    count = 0
    for f in range(int(frame_start), int(frame_end) + 1):
        scene.frame_set(f)
        if snap_fk_to_ik(arm_obj, limb_type, side):
            for k in ("fk0", "fk1", "fk2"):
                pb = pbones.get(n[k])
                if pb:
                    _key_pb(pb, f, loc=False, rot=True)
            arm_obj.keyframe_insert(data_path=f'["{n["prop"]}"]', frame=f)
            count += 1
    scene.frame_set(orig)
    bpy.context.view_layer.update()
    return count


def snap_ik_to_fk_range(arm_obj, limb_type: str, side: str, frame_start: int, frame_end: int) -> int:
    """Snap IK (+ pole) to FK across frame_start..frame_end and keyframe IK controls + switch."""
    import bpy

    scene = bpy.context.scene
    orig = scene.frame_current
    n = _limb_names(limb_type, side)
    pbones = arm_obj.pose.bones
    count = 0
    for f in range(int(frame_start), int(frame_end) + 1):
        scene.frame_set(f)
        if snap_ik_to_fk(arm_obj, limb_type, side):
            ik_pb = pbones.get(n["ik_ctrl"])
            if ik_pb:
                _key_pb(ik_pb, f, loc=True, rot=True)
            pole_pb = pbones.get(n["pole"])
            if pole_pb:
                _key_pb(pole_pb, f, loc=True, rot=False)
            arm_obj.keyframe_insert(data_path=f'["{n["prop"]}"]', frame=f)
            count += 1
    scene.frame_set(orig)
    bpy.context.view_layer.update()
    return count


def snap_space_switch_range(
    arm_obj,
    control_name: str,
    prop_name: str,
    new_space_value: int,
    frame_start: int,
    frame_end: int,
) -> int:
    """Zero-pop space switch baked across frame_start..frame_end."""
    import bpy

    scene = bpy.context.scene
    orig = scene.frame_current
    pb = arm_obj.pose.bones.get(control_name)
    if pb is None or prop_name not in arm_obj:
        return 0
    count = 0
    for f in range(int(frame_start), int(frame_end) + 1):
        scene.frame_set(f)
        if snap_space_switch(arm_obj, control_name, prop_name, new_space_value):
            _key_pb(pb, f, loc=True, rot=True)
            arm_obj.keyframe_insert(data_path=f'["{prop_name}"]', frame=f)
            count += 1
    scene.frame_set(orig)
    bpy.context.view_layer.update()
    return count


def get_space_prop_and_ctrl(target_key: str):
    mapping = {
        "HAND_L": ("CTRL_Hand_IK.L", PROP_HAND_SPACE_L),
        "HAND_R": ("CTRL_Hand_IK.R", PROP_HAND_SPACE_R),
        "FOOT_L": ("CTRL_Foot_IK.L", PROP_FOOT_SPACE_L),
        "FOOT_R": ("CTRL_Foot_IK.R", PROP_FOOT_SPACE_R),
    }
    return mapping.get(target_key, ("", ""))
