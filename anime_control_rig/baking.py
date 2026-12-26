"""Bake VMD/Mocap Actions -> Control Rig and Bake/Clear Physics -> Keyframes."""

from __future__ import annotations

from typing import Dict, List

from .constants import (
    ACR_CONSTRAINT_PREFIX,
    PROP_PHYSICS_ACCESSORIES,
    PROP_PHYSICS_HAIR,
    PROP_PHYSICS_SKIRT_COAT,
)
from .rig_builder import get_active_mapping_dict
from .snapping import compute_pole_vector_point


def _set_pb_world_matrix(arm_obj, pb, world_mat):
    pb.matrix = arm_obj.matrix_world.inverted() @ world_mat


def _keyframe_pb(pb, frame: int, loc: bool = True, rot: bool = True):
    if loc:
        pb.keyframe_insert(data_path="location", frame=frame)
    if rot:
        if pb.rotation_mode == "QUATERNION":
            pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        else:
            pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def _iter_action_fcurves(action):
    """Yield all fcurves across legacy Blender 4.x and slotted Blender 5.x actions."""
    if action is None:
        return
    if hasattr(action, "fcurves"):
        for fc in list(action.fcurves):
            yield fc, action.fcurves
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", []):
                for cbag in getattr(strip, "channelbags", []):
                    fcs = getattr(cbag, "fcurves", None)
                    if fcs is not None:
                        for fc in list(fcs):
                            yield fc, fcs


def bake_action_to_control_rig(
    arm_obj,
    frame_start: int,
    frame_end: int,
    clear_def_keys: bool = True,
) -> Dict[str, int]:
    """Bake an imported VMD/mocap animation on DEF bones onto CTRL_* controls.

    1. Temporarily mutes ACR_* constraints on mapped DEF bones.
    2. Samples world matrices of DEF bones across frame_start..frame_end.
    3. Unmutes constraints, resets DEF local transforms, and snaps + keys CTRL_* controls.
    4. Optionally strips raw DEF bone fcurves from the active Action.
    """
    import bpy
    from mathutils import Vector

    scene = bpy.context.scene
    mapping = get_active_mapping_dict(arm_obj)
    pbones = arm_obj.pose.bones
    orig_frame = scene.frame_current

    # 1. Mute ACR_* constraints on DEF bones so imported keys evaluate cleanly
    muted_cons = []
    mapped_bone_names = set(mapping.values())
    for bname in mapped_bone_names:
        pb = pbones.get(bname)
        if pb is None:
            continue
        for c in pb.constraints:
            if c.name.startswith(ACR_CONSTRAINT_PREFIX) and not c.mute:
                c.mute = True
                muted_cons.append(c)

    # Also disable physics during DEF bake
    saved_phys = {k: arm_obj.get(k, 0.0) for k in (PROP_PHYSICS_HAIR, PROP_PHYSICS_SKIRT_COAT, PROP_PHYSICS_ACCESSORIES)}
    for k in saved_phys:
        if k in arm_obj:
            arm_obj[k] = 0.0

    # 2. Sample world matrices per frame
    frames = list(range(int(frame_start), int(frame_end) + 1))
    samples: Dict[int, Dict[str, object]] = {}
    mw = arm_obj.matrix_world
    for f in frames:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        samples[f] = {
            cid: (mw @ pbones[bname].matrix).copy()
            for cid, bname in mapping.items()
            if bname in pbones
        }

    # 3. Restore ACR_* constraints and clear raw DEF keys if requested
    for c in muted_cons:
        c.mute = False

    removed_fcurves = 0
    if clear_def_keys and arm_obj.animation_data and arm_obj.animation_data.action:
        act = arm_obj.animation_data.action
        for fc, container in list(_iter_action_fcurves(act)):
            for bname in mapped_bone_names:
                if f'pose.bones["{bname}"]' in fc.data_path:
                    try:
                        container.remove(fc)
                        removed_fcurves += 1
                    except Exception:
                        pass
                    break
        # Reset raw DEF pose transforms so constraints take full control
        for bname in mapped_bone_names:
            pb = pbones.get(bname)
            if pb:
                pb.location = (0, 0, 0)
                pb.rotation_euler = (0, 0, 0)
                pb.rotation_quaternion = (1, 0, 0, 0)
                pb.scale = (1, 1, 1)

    # Set arms/legs to IK mode for editing baked motion cleanly
    for prop in ("IK_Arm_L", "IK_Arm_R", "IK_Leg_L", "IK_Leg_R"):
        if prop in arm_obj:
            arm_obj[prop] = 1.0

    # 4. Write sampled matrices onto CTRL_* hierarchy top-down per frame
    direct_map = [
        ("cog", "CTRL_COG", True),
        ("hips", "CTRL_Hips", False),
        ("pelvis", "CTRL_Pelvis", False),
        ("spine", "CTRL_Spine", False),
        ("chest", "CTRL_Chest", False),
        ("upper_chest", "CTRL_UpperChest", False),
        ("neck", "CTRL_Neck", False),
        ("head", "CTRL_Head", False),
        ("shoulder_l", "CTRL_Shoulder.L", False),
        ("shoulder_r", "CTRL_Shoulder.R", False),
    ]
    keyed_bones = set()
    for f in frames:
        scene.frame_set(f)
        s = samples[f]
        for cid, cname, use_loc in direct_map:
            if cid in s and cname in pbones:
                pb = pbones[cname]
                _set_pb_world_matrix(arm_obj, pb, s[cid])
                _keyframe_pb(pb, f, loc=use_loc, rot=True)
                keyed_bones.add(cname)

        # Limbs: Hand IK / Foot IK + Poles
        for ltype, cids, ik_name, pole_name in (
            ("arm", ("upper_arm_l", "forearm_l", "hand_l"), "CTRL_Hand_IK.L", "CTRL_Elbow_Pole.L"),
            ("arm", ("upper_arm_r", "forearm_r", "hand_r"), "CTRL_Hand_IK.R", "CTRL_Knee_Pole.R" if False else "CTRL_Elbow_Pole.R"),
            ("leg", ("thigh_l", "shin_l", "foot_l"), "CTRL_Foot_IK.L", "CTRL_Knee_Pole.L"),
            ("leg", ("thigh_r", "shin_r", "foot_r"), "CTRL_Foot_IK.R", "CTRL_Knee_Pole.R"),
        ):
            ik_pb = pbones.get(ik_name)
            if ik_pb and cids[2] in s:
                _set_pb_world_matrix(arm_obj, ik_pb, s[cids[2]])
                _keyframe_pb(ik_pb, f, loc=True, rot=True)
                keyed_bones.add(ik_name)
            pole_pb = pbones.get(pole_name)
            if pole_pb and all(c in s for c in cids):
                px, py, pz = compute_pole_vector_point(
                    s[cids[0]].translation, s[cids[1]].translation, s[cids[2]].translation, distance=0.35
                )
                pmat = (mw @ pole_pb.matrix).copy()
                pmat.translation = Vector((px, py, pz))
                _set_pb_world_matrix(arm_obj, pole_pb, pmat)
                _keyframe_pb(pole_pb, f, loc=True, rot=False)
                keyed_bones.add(pole_name)

        bpy.context.view_layer.update()

    # Restore physics props and original frame
    for k, v in saved_phys.items():
        if k in arm_obj:
            arm_obj[k] = v
    scene.frame_set(orig_frame)
    arm_obj.update_tag()
    bpy.context.view_layer.update()

    return {"frames": len(frames), "controls_keyed": len(keyed_bones), "removed_fcurves": removed_fcurves}


def bake_physics_to_keyframes(arm_obj, frame_start: int, frame_end: int) -> Dict[str, int]:
    """Simulate MMD rigid-body/wiggle physics and bake secondary bone motion to keyframes."""
    import bpy

    scene = bpy.context.scene
    pbones = arm_obj.pose.bones
    orig_frame = scene.frame_current

    # Identify physics-driven secondary bones
    phys_bones = [
        pb for pb in pbones
        if any(c.name.startswith("mmd_tools_rigid_track") for c in pb.constraints)
    ]
    if not phys_bones:
        return {"frames": 0, "bones": 0}

    # Switch to Sim Mode (1.0) and evaluate forward frame-by-frame
    for k in (PROP_PHYSICS_HAIR, PROP_PHYSICS_SKIRT_COAT, PROP_PHYSICS_ACCESSORIES):
        if k in arm_obj:
            arm_obj[k] = 1.0
    arm_obj.update_tag()

    frames = list(range(int(frame_start), int(frame_end) + 1))
    recorded: Dict[int, Dict[str, object]] = {}
    for f in frames:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        recorded[f] = {pb.name: pb.matrix.copy() for pb in phys_bones}

    # Switch back to Pose Mode (0.0) so keyframes drive the bones without Bullet re-simulating
    for k in (PROP_PHYSICS_HAIR, PROP_PHYSICS_SKIRT_COAT, PROP_PHYSICS_ACCESSORIES):
        if k in arm_obj:
            arm_obj[k] = 0.0
    arm_obj.update_tag()

    for f in frames:
        scene.frame_set(f)
        for pb in phys_bones:
            arm_mat = recorded[f][pb.name]
            if pb.parent is not None:
                rest_rel = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
                pb.matrix_basis = rest_rel.inverted() @ pb.parent.matrix.inverted() @ arm_mat
            else:
                pb.matrix_basis = pb.bone.matrix_local.inverted() @ arm_mat
            _keyframe_pb(pb, f, loc=False, rot=True)

    scene.frame_set(orig_frame)
    arm_obj.update_tag()
    bpy.context.view_layer.update()
    return {"frames": len(frames), "bones": len(phys_bones)}


def clear_physics_keyframes(arm_obj) -> int:
    """Remove baked keyframes on secondary physics bones from the active Action."""
    if not (arm_obj.animation_data and arm_obj.animation_data.action):
        return 0
    phys_names = {
        pb.name for pb in arm_obj.pose.bones
        if any(c.name.startswith("mmd_tools_rigid_track") for c in pb.constraints)
    }
    removed = 0
    for fc, container in list(_iter_action_fcurves(arm_obj.animation_data.action)):
        if any(f'pose.bones["{bn}"]' in fc.data_path for bn in phys_names):
            try:
                container.remove(fc)
                removed += 1
            except Exception:
                pass
    for bn in phys_names:
        pb = arm_obj.pose.bones.get(bn)
        if pb:
            pb.rotation_euler = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)
    arm_obj.update_tag()
    return removed
