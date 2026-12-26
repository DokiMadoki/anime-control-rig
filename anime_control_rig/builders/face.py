"""Eye Aim Target (0.00 deg rest-pose pop), Eye Space switch, and Fleshy Eyelids builder."""

from __future__ import annotations

from typing import Dict, List

from ..constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_FACE_EYES,
    COL_MCH,
    PALETTE_FACE,
    PALETTE_LEFT,
    PALETTE_RIGHT,
    PROP_EYE_AIM_TRACK,
    PROP_EYE_SPACE,
    PROP_FLESHY_EYELIDS,
    ctrl_name,
    mch_name,
)
from ..guides import detect_eye_forward_axis
from ..widgets import assign_widget


def _tag(eb, role: str):
    eb[ACR_GENERATED_TAG] = True
    eb[ACR_ROLE_TAG] = role


def _ensure_prop(arm_obj, key: str, default, min_v=0, max_v=1, desc: str = ""):
    if key not in arm_obj:
        arm_obj[key] = default
    ui = arm_obj.id_properties_ui(key)
    ui.update(default=default, min=min_v, max=max_v, soft_min=min_v, soft_max=max_v, description=desc)


def _add_driver(owner, data_path: str, arm_obj, prop_name: str, expr: str = "v"):
    fc = owner.driver_add(data_path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    drv.expression = expr
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    tgt = var.targets[0]
    tgt.id_type = "OBJECT"
    tgt.id = arm_obj
    tgt.data_path = f'["{prop_name}"]'
    return fc


def build_face_edit(
    arm,
    mapping: Dict[str, str],
    guides: Dict[str, List[float]],
    spine_created: Dict[str, str],
    settings,
) -> Dict[str, str]:
    """Build Eye_Target + Eye_Target.L/.R along each eye's exact rest-pose ray."""
    from mathutils import Vector

    created: Dict[str, str] = {}
    if not settings.enable_eye_aim:
        return created

    ebones = arm.edit_bones
    eye_l = ebones.get(mapping.get("eye_l", ""))
    eye_r = ebones.get(mapping.get("eye_r", ""))
    if not (eye_l or eye_r):
        return created

    def _ray_target(eye_eb, key: str) -> Vector:
        if key in guides:
            return Vector(guides[key])
        d = eye_eb.tail - eye_eb.head
        if d.length < 1e-5:
            d = Vector((0.0, -1.0, 0.0))
        else:
            d.normalize()
        return eye_eb.head + d * 0.45

    t_l = _ray_target(eye_l, "eye_target_L") if eye_l else None
    t_r = _ray_target(eye_r, "eye_target_R") if eye_r else None
    if t_l and t_r:
        mid = 0.5 * (t_l + t_r)
    else:
        mid = (t_l or t_r).copy()

    # Space-switch MCH (0=Head, 1=World)
    mch_eye_sp = ebones.new(mch_name("Eye_Target_Space"))
    mch_eye_sp.head = mid.copy()
    mch_eye_sp.tail = mid + Vector((0.0, -0.05, 0.0))
    mch_eye_sp.roll = 0.0
    mch_eye_sp.parent = None
    mch_eye_sp.use_deform = False
    _tag(mch_eye_sp, "mch_eye_space")
    created["mch_eye_space"] = mch_eye_sp.name

    b_master = ebones.new(ctrl_name("Eye_Target"))
    b_master.head = mid.copy()
    b_master.tail = mid + Vector((0.0, -0.06, 0.0))
    b_master.roll = 0.0
    b_master.parent = mch_eye_sp
    b_master.use_deform = False
    _tag(b_master, "eye_target")
    created["eye_target"] = b_master.name

    if t_l is not None:
        bl = ebones.new(ctrl_name("Eye_Target.L"))
        bl.head = t_l.copy()
        bl.tail = t_l + Vector((0.0, -0.03, 0.0))
        bl.roll = 0.0
        bl.parent = b_master
        bl.use_deform = False
        _tag(bl, "eye_target_l")
        created["eye_target_l"] = bl.name

    if t_r is not None:
        br = ebones.new(ctrl_name("Eye_Target.R"))
        br.head = t_r.copy()
        br.tail = t_r + Vector((0.0, -0.03, 0.0))
        br.roll = 0.0
        br.parent = b_master
        br.use_deform = False
        _tag(br, "eye_target_r")
        created["eye_target_r"] = br.name

    return created


def setup_face_pose(
    arm_obj,
    mapping: Dict[str, str],
    created: Dict[str, str],
    spine_created: Dict[str, str],
    collections: Dict[str, object],
    settings,
) -> None:
    """Wire DAMPED_TRACK on eye bones (0.00 deg rest-pose pop), Eye Space switch, and widgets."""
    if not created:
        return
    pbones = arm_obj.pose.bones

    _ensure_prop(arm_obj, PROP_EYE_AIM_TRACK, 1.0, 0.0, 1.0, "Eye Aim Track influence")
    _ensure_prop(arm_obj, PROP_EYE_SPACE, 0, 0, 1, "Eye Target Space: 0=Head, 1=World")
    if settings.enable_fleshy_eyelids:
        _ensure_prop(arm_obj, PROP_FLESHY_EYELIDS, 0.35, 0.0, 1.0, "Subtle eyelid follow on vertical gaze")

    if "mch_eye_space" in created:
        mch_sp = pbones[created["mch_eye_space"]]
        collections[COL_MCH].assign(mch_sp.bone)
        head_name = spine_created.get("head") or mapping.get("head")
        if head_name and head_name in pbones:
            c = mch_sp.constraints.new("CHILD_OF")
            c.name = f"{ACR_CONSTRAINT_PREFIX}EyeSpace_HEAD"
            c.target = arm_obj
            c.subtarget = head_name
            c.inverse_matrix = arm_obj.data.bones[head_name].matrix_local.inverted()
            _add_driver(c, "influence", arm_obj, PROP_EYE_SPACE, "1.0 if v == 0 else 0.0")

    if "eye_target" in created:
        pb = pbones[created["eye_target"]]
        collections[COL_FACE_EYES].assign(pb.bone)
        if hasattr(pb.bone, "color"):
            pb.bone.color.palette = PALETTE_FACE
        tl = pbones.get(created.get("eye_target_l", ""))
        tr = pbones.get(created.get("eye_target_r", ""))
        if tl and tr:
            eye_span = abs(tl.bone.head_local.x - tr.bone.head_local.x)
            sc_x = max(0.85, (eye_span + 0.08) / 0.204)
        else:
            sc_x = 1.0
        assign_widget(pb, "WGT_Eye_Goggles", scale=(sc_x, 1.0, 1.0), wire_width=2.1)

    for side, key, pal in (("l", "eye_target_l", PALETTE_LEFT), ("r", "eye_target_r", PALETTE_RIGHT)):
        if key not in created:
            continue
        tpb = pbones[created[key]]
        collections[COL_FACE_EYES].assign(tpb.bone)
        if hasattr(tpb.bone, "color"):
            tpb.bone.color.palette = pal
        assign_widget(tpb, "WGT_Eye_Dot", scale=(1.0, 1.0, 1.0), wire_width=1.8)

        eye_def = mapping.get(f"eye_{side}")
        if eye_def and eye_def in pbones:
            track_axis, _fwd = detect_eye_forward_axis(pbones[eye_def].bone)
            c_dt = pbones[eye_def].constraints.new("DAMPED_TRACK")
            c_dt.name = f"{ACR_CONSTRAINT_PREFIX}EyeAim_{side.upper()}"
            c_dt.target = arm_obj
            c_dt.subtarget = tpb.name
            c_dt.track_axis = track_axis
            _add_driver(c_dt, "influence", arm_obj, PROP_EYE_AIM_TRACK, "v")

    # Wire Fleshy Eyelids driver on Half-Lid / Blink shape key when enabled (only if not already driven)
    if settings.enable_fleshy_eyelids and "eye_target" in created:
        import bpy

        eyelid_candidates = ("じと目", "Half-Lid", "まばたき", "Blink", "Fcl_EYE_Close")
        for obj in bpy.data.objects:
            if obj.type != "MESH" or not obj.data.shape_keys:
                continue
            if not (obj.parent == arm_obj or any(m.type == "ARMATURE" and m.object == arm_obj for m in obj.modifiers)):
                continue
            sk = obj.data.shape_keys
            if sk.animation_data and any("じと目" in fc.data_path or "Half-Lid" in fc.data_path for fc in sk.animation_data.drivers):
                continue
            kb = next((sk.key_blocks.get(n) for n in eyelid_candidates if sk.key_blocks.get(n) is not None), None)
            if kb is None:
                continue
            # Check if Face Board already drove this exact key block
            if sk.animation_data and any(f'key_blocks["{kb.name}"].value' in fc.data_path for fc in sk.animation_data.drivers):
                continue
            fc = kb.driver_add("value")
            drv = fc.driver
            drv.type = "SCRIPTED"
            drv.expression = "max(0.0, min(0.45, -z * 1.8 * f))"
            vz = drv.variables.new()
            vz.name = "z"
            vz.type = "TRANSFORMS"
            tz = vz.targets[0]
            tz.id = arm_obj
            tz.bone_target = created["eye_target"]
            tz.transform_type = "LOC_Z"
            tz.transform_space = "LOCAL_SPACE"
            vf = drv.variables.new()
            vf.name = "f"
            vf.type = "SINGLE_PROP"
            tf = vf.targets[0]
            tf.id_type = "OBJECT"
            tf.id = arm_obj
            tf.data_path = f'["{PROP_FLESHY_EYELIDS}"]'
            break
