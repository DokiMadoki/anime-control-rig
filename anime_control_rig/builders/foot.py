"""2-Stage Reverse-Foot Roll, Bank & Swivel builder (zero floor penetration)."""

from __future__ import annotations

import math
from typing import Dict, List

from ..constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_LEGS_IK,
    COL_MCH,
    PALETTE_LEFT,
    PALETTE_RIGHT,
    PROP_FOOT_SPACE_L,
    PROP_FOOT_SPACE_R,
    PROP_IK_LEG_L,
    PROP_IK_LEG_R,
    ctrl_name,
    mch_name,
)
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


def build_reverse_foot_edit(
    arm,
    mapping: Dict[str, str],
    guides: Dict[str, List[float]],
    floor_z: float,
    root_ctrl_name: str,
    side: str,
    settings,
) -> Dict[str, str]:
    """Build Foot_IK, optional space switch MCH, Heel/Bank/ToeTip/Ball pivots, Toe_IK, Foot_Roll."""
    from mathutils import Vector

    sfx = "L" if side == "l" else "R"
    ebones = arm.edit_bones
    created: Dict[str, str] = {}

    foot_src = ebones.get(mapping.get(f"foot_{side}", ""))
    if foot_src is None:
        return created
    toe_src = ebones.get(mapping.get(f"toe_{side}", ""))

    heel_p = Vector(guides.get(f"foot_heel_{sfx}", [foot_src.head.x, foot_src.head.y + 0.055, floor_z]))
    ball_p = Vector(guides.get(f"foot_ball_{sfx}", [toe_src.head.x if toe_src else foot_src.head.x, (toe_src.head.y if toe_src else foot_src.head.y - 0.09), floor_z + 0.01]))
    toe_tip_p = Vector(guides.get(f"foot_toe_tip_{sfx}", [ball_p.x, ball_p.y - 0.08, floor_z]))
    bank_in_p = Vector(guides.get(f"foot_bank_in_{sfx}", [foot_src.head.x + (-0.04 if side == "l" else 0.04), ball_p.y, floor_z]))
    bank_out_p = Vector(guides.get(f"foot_bank_out_{sfx}", [foot_src.head.x + (0.04 if side == "l" else -0.04), ball_p.y, floor_z]))

    # Space-switch parent for Foot_IK
    mch_space = ebones.new(mch_name(f"Foot_IK_Space.{sfx}"))
    mch_space.head = Vector((foot_src.head.x, foot_src.head.y, floor_z))
    mch_space.tail = mch_space.head + Vector((0.0, -0.14, 0.0))
    mch_space.roll = 0.0
    mch_space.parent = None
    mch_space.use_deform = False
    _tag(mch_space, f"mch_foot_space_{side}")
    created["mch_foot_space"] = mch_space.name

    # Main Foot IK Control flat on floor Z = floor_z
    b_foot_ik = ebones.new(ctrl_name(f"Foot_IK.{sfx}"))
    b_foot_ik.head = Vector((foot_src.head.x, foot_src.head.y, floor_z))
    b_foot_ik.tail = b_foot_ik.head + Vector((0.0, -0.16, 0.0))
    b_foot_ik.roll = 0.0
    b_foot_ik.parent = mch_space if settings.enable_space_switching else ebones.get(root_ctrl_name)
    b_foot_ik.use_deform = False
    _tag(b_foot_ik, f"foot_ik_{side}")
    created["foot_ik"] = b_foot_ik.name

    if not settings.enable_reverse_foot:
        # Simple ankle IK target directly under Foot_IK
        mch_ankle = ebones.new(mch_name(f"Ankle_IK_Target.{sfx}"))
        mch_ankle.head = foot_src.head.copy()
        mch_ankle.tail = foot_src.tail.copy()
        mch_ankle.roll = foot_src.roll
        mch_ankle.parent = b_foot_ik
        mch_ankle.use_deform = False
        _tag(mch_ankle, f"mch_ankle_ik_{side}")
        created["mch_ankle_target"] = mch_ankle.name
        return created

    # Foot Roll Control lever directly behind the heel on horizontal X rock axis (height-scaled)
    head_eb = ebones.get(mapping.get("head", ""))
    hscale = max(0.45, min(2.2, (head_eb.head.z - floor_z) / 1.45)) if head_eb else 1.0
    b_roll = ebones.new(ctrl_name(f"Foot_Roll.{sfx}"))
    b_roll.head = Vector((heel_p.x, heel_p.y + 0.045 * hscale, floor_z + 0.045 * hscale))
    b_roll.tail = b_roll.head + Vector((0.0, 0.065 * hscale, 0.0))
    b_roll.roll = 0.0
    b_roll.parent = b_foot_ik
    b_roll.use_deform = False
    _tag(b_roll, f"foot_roll_{side}")
    created["foot_roll"] = b_roll.name

    # Chain: Heel -> (Bank_In -> Bank_Out) -> ToeTip -> Ball -> Ankle_IK_Target
    def _pivot(name: str, pos: Vector, parent_eb, role: str, tail_offset=Vector((0.0, -0.05, 0.0))):
        eb = ebones.new(mch_name(name))
        eb.head = pos.copy()
        eb.tail = pos + tail_offset
        eb.roll = 0.0
        eb.parent = parent_eb
        eb.use_deform = False
        _tag(eb, role)
        return eb

    mch_heel = _pivot(f"Foot_Heel.{sfx}", heel_p, b_foot_ik, f"mch_foot_heel_{side}")
    created["mch_heel"] = mch_heel.name
    cur_parent = mch_heel

    if settings.enable_foot_bank:
        mch_bin = _pivot(f"Foot_Bank_In.{sfx}", bank_in_p, cur_parent, f"mch_foot_bank_in_{side}")
        mch_bout = _pivot(f"Foot_Bank_Out.{sfx}", bank_out_p, mch_bin, f"mch_foot_bank_out_{side}")
        created["mch_bank_in"] = mch_bin.name
        created["mch_bank_out"] = mch_bout.name
        cur_parent = mch_bout

    mch_toetip = _pivot(f"Foot_ToeTip.{sfx}", toe_tip_p, cur_parent, f"mch_foot_toetip_{side}")
    created["mch_toetip"] = mch_toetip.name

    mch_ball = _pivot(f"Foot_Ball.{sfx}", ball_p, mch_toetip, f"mch_foot_ball_{side}")
    created["mch_ball"] = mch_ball.name

    mch_ankle = ebones.new(mch_name(f"Ankle_IK_Target.{sfx}"))
    mch_ankle.head = foot_src.head.copy()
    mch_ankle.tail = foot_src.tail.copy()
    mch_ankle.roll = foot_src.roll
    mch_ankle.parent = mch_ball
    mch_ankle.use_deform = False
    _tag(mch_ankle, f"mch_ankle_ik_{side}")
    created["mch_ankle_target"] = mch_ankle.name

    # Independent Toe_IK flat on floor Z = floor_z under ToeTip + MCH_Toe_Flat matching DEF Toe orientation
    b_toe_ik = ebones.new(ctrl_name(f"Toe_IK.{sfx}"))
    b_toe_ik.head = Vector((ball_p.x, ball_p.y, floor_z))
    b_toe_ik.tail = Vector((ball_p.x, toe_tip_p.y, floor_z))
    b_toe_ik.roll = 0.0
    b_toe_ik.parent = mch_toetip
    b_toe_ik.use_deform = False
    _tag(b_toe_ik, f"toe_ik_{side}")
    created["toe_ik"] = b_toe_ik.name

    if toe_src is not None:
        mch_toe_flat = ebones.new(mch_name(f"Toe_Flat.{sfx}"))
        mch_toe_flat.head = toe_src.head.copy()
        mch_toe_flat.tail = toe_src.tail.copy()
        mch_toe_flat.roll = toe_src.roll
        mch_toe_flat.parent = b_toe_ik
        mch_toe_flat.use_deform = False
        _tag(mch_toe_flat, f"mch_toe_flat_{side}")
        created["mch_toe_flat"] = mch_toe_flat.name

    return created


def setup_reverse_foot_pose(
    arm_obj,
    mapping: Dict[str, str],
    created: Dict[str, str],
    collections: Dict[str, object],
    root_ctrl_name: str,
    side: str,
    settings,
) -> None:
    """Wire reverse-foot TRANSFORM constraints, Toe flat lock, space switch, and widgets."""
    pbones = arm_obj.pose.bones
    sfx = "L" if side == "l" else "R"
    palette = PALETTE_LEFT if side == "l" else PALETTE_RIGHT
    ik_prop = PROP_IK_LEG_L if side == "l" else PROP_IK_LEG_R
    space_prop = PROP_FOOT_SPACE_L if side == "l" else PROP_FOOT_SPACE_R

    def _col(bname: str, cname: str):
        pb = pbones.get(bname)
        if pb:
            collections[cname].assign(pb.bone)
            if hasattr(pb.bone, "color"):
                pb.bone.color.palette = palette

    for k, bname in created.items():
        if k.startswith("mch_"):
            _col(bname, COL_MCH)

    if settings.enable_space_switching and "mch_foot_space" in created:
        _ensure_prop(arm_obj, space_prop, 1, 0, 1, "Foot IK Space: 0=World, 1=Root")
        mch_sp = pbones[created["mch_foot_space"]]
        c_root = mch_sp.constraints.new("CHILD_OF")
        c_root.name = f"{ACR_CONSTRAINT_PREFIX}Space_ROOT"
        c_root.target = arm_obj
        c_root.subtarget = root_ctrl_name
        c_root.inverse_matrix = arm_obj.data.bones[root_ctrl_name].matrix_local.inverted()
        _add_driver(c_root, "influence", arm_obj, space_prop, "1.0 if v == 1 else 0.0")

    if "foot_ik" in created:
        pb = pbones[created["foot_ik"]]
        _col(pb.name, COL_LEGS_IK)
        # Scale foot sole widget dynamically from actual heel->toeTip & bank width
        heel_pb = pbones.get(created.get("mch_heel", ""))
        toe_tip_pb = pbones.get(created.get("mch_toetip", ""))
        bin_pb = pbones.get(created.get("mch_bank_in", ""))
        bout_pb = pbones.get(created.get("mch_bank_out", ""))
        if heel_pb and toe_tip_pb:
            foot_len = abs(heel_pb.bone.head_local.y - toe_tip_pb.bone.head_local.y)
            sc_y = max(0.6, min(1.8, foot_len / 0.24))
        else:
            sc_y = 1.0
        if bin_pb and bout_pb:
            foot_w = abs(bout_pb.bone.head_local.x - bin_pb.bone.head_local.x)
            sc_x = max(0.6, min(1.8, foot_w / 0.10))
        else:
            sc_x = 1.0
        assign_widget(pb, "WGT_Foot_Sole", scale=(sc_x, sc_y, 1.0), wire_width=2.3)

    if "toe_ik" in created:
        pb = pbones[created["toe_ik"]]
        _col(pb.name, COL_LEGS_IK)
        pb.rotation_mode = "XYZ"
        sc_toe = max(0.6, min(1.8, pb.bone.length / 0.08))
        assign_widget(pb, "WGT_Toe_Bar", scale=(1.0, sc_toe, 1.0), wire_width=2.0)

    if "foot_roll" in created:
        roll_pb = pbones[created["foot_roll"]]
        _col(roll_pb.name, COL_LEGS_IK)
        assign_widget(roll_pb, "WGT_Foot_Roll_Lever", scale=(1.0, 1.0, 1.0), wire_width=2.1)
        # Lock location & scale; allow X rotation (and Y/Z if banking/swivel enabled)
        roll_pb.lock_location = (True, True, True)
        roll_pb.lock_scale = (True, True, True)
        roll_pb.rotation_mode = "XYZ"
        if not settings.enable_foot_bank:
            roll_pb.lock_rotation = (False, True, True)

        # MCH_Foot_* pivots have local X = (-1,0,0), Y = (0,-1,0) vs CTRL_Foot_Roll X = (+1,0,0),
        # so X rotations are inverted relative to CTRL_Foot_Roll to lift cleanly above floor Z.

        # Stage 0: Heel rock (-60 deg -> 0 deg) on MCH_Foot_Heel (lifts toes UP)
        if "mch_heel" in created:
            c = pbones[created["mch_heel"]].constraints.new("TRANSFORM")
            c.name = f"{ACR_CONSTRAINT_PREFIX}Heel_Rock"
            c.target = arm_obj
            c.subtarget = roll_pb.name
            c.target_space = "LOCAL"
            c.owner_space = "LOCAL"
            c.map_from = "ROTATION"
            c.map_to = "ROTATION"
            c.from_min_x_rot = math.radians(-60.0)
            c.from_max_x_rot = 0.0
            c.to_min_x_rot = math.radians(60.0)
            c.to_max_x_rot = 0.0
            c.use_motion_extrapolate = False

        # Stage 1: Ball peel (0 deg -> +45 deg) on MCH_Foot_Ball (lifts heel/ankle UP, toe stays flat)
        if "mch_ball" in created:
            c = pbones[created["mch_ball"]].constraints.new("TRANSFORM")
            c.name = f"{ACR_CONSTRAINT_PREFIX}Ball_Peel"
            c.target = arm_obj
            c.subtarget = roll_pb.name
            c.target_space = "LOCAL"
            c.owner_space = "LOCAL"
            c.map_from = "ROTATION"
            c.map_to = "ROTATION"
            c.from_min_x_rot = 0.0
            c.from_max_x_rot = math.radians(45.0)
            c.to_min_x_rot = 0.0
            c.to_max_x_rot = math.radians(-45.0)
            c.use_motion_extrapolate = False

        # Stage 2: Toe-tip roll (+45 deg -> +90 deg) on MCH_Foot_ToeTip (lifts onto toe tip)
        if "mch_toetip" in created:
            c = pbones[created["mch_toetip"]].constraints.new("TRANSFORM")
            c.name = f"{ACR_CONSTRAINT_PREFIX}ToeTip_Roll"
            c.target = arm_obj
            c.subtarget = roll_pb.name
            c.target_space = "LOCAL"
            c.owner_space = "LOCAL"
            c.map_from = "ROTATION"
            c.map_to = "ROTATION"
            c.from_min_x_rot = math.radians(45.0)
            c.from_max_x_rot = math.radians(90.0)
            c.to_min_x_rot = 0.0
            c.to_max_x_rot = math.radians(-45.0)
            c.use_motion_extrapolate = False

        # Foot Banking (Y-rot on Foot_Roll) — side-aware signs so sole never clips below floor Z
        if settings.enable_foot_bank and "mch_bank_in" in created and "mch_bank_out" in created:
            if side == "l":
                in_from = (math.radians(-45.0), 0.0)
                in_to = (math.radians(45.0), 0.0)
                out_from = (0.0, math.radians(45.0))
                out_to = (0.0, math.radians(-45.0))
            else:
                in_from = (0.0, math.radians(45.0))
                in_to = (0.0, math.radians(-45.0))
                out_from = (math.radians(-45.0), 0.0)
                out_to = (math.radians(45.0), 0.0)

            c_in = pbones[created["mch_bank_in"]].constraints.new("TRANSFORM")
            c_in.name = f"{ACR_CONSTRAINT_PREFIX}Bank_In"
            c_in.target = arm_obj
            c_in.subtarget = roll_pb.name
            c_in.target_space = "LOCAL"
            c_in.owner_space = "LOCAL"
            c_in.map_from = "ROTATION"
            c_in.map_to = "ROTATION"
            c_in.from_min_y_rot, c_in.from_max_y_rot = in_from
            c_in.to_min_y_rot, c_in.to_max_y_rot = in_to
            c_in.use_motion_extrapolate = False

            c_out = pbones[created["mch_bank_out"]].constraints.new("TRANSFORM")
            c_out.name = f"{ACR_CONSTRAINT_PREFIX}Bank_Out"
            c_out.target = arm_obj
            c_out.subtarget = roll_pb.name
            c_out.target_space = "LOCAL"
            c_out.owner_space = "LOCAL"
            c_out.map_from = "ROTATION"
            c_out.map_to = "ROTATION"
            c_out.from_min_y_rot, c_out.from_max_y_rot = out_from
            c_out.to_min_y_rot, c_out.to_max_y_rot = out_to
            c_out.use_motion_extrapolate = False

    # Keep DEF Toe flat on Z=0 during stage-1 heel peel
    toe_def_name = mapping.get(f"toe_{side}")
    if toe_def_name and toe_def_name in pbones and "mch_toe_flat" in created:
        c_toe = pbones[toe_def_name].constraints.new("COPY_ROTATION")
        c_toe.name = f"{ACR_CONSTRAINT_PREFIX}Toe_Flat"
        c_toe.target = arm_obj
        c_toe.subtarget = created["mch_toe_flat"]
        c_toe.target_space = "WORLD"
        c_toe.owner_space = "WORLD"
        _add_driver(c_toe, "influence", arm_obj, ik_prop, "v")
