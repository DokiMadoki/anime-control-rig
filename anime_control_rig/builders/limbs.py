"""Arms & Legs builder: dedicated MCH IK/FK chains, twist distribution, stretch/volume, space switching."""

from __future__ import annotations

import math
from typing import Dict, List

from ..constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_ARMS_FK,
    COL_ARMS_IK,
    COL_LEGS_FK,
    COL_LEGS_IK,
    COL_MCH,
    PALETTE_LEFT,
    PALETTE_RIGHT,
    PROP_AUTO_CLAVICLE_L,
    PROP_AUTO_CLAVICLE_R,
    PROP_HAND_SPACE_L,
    PROP_HAND_SPACE_R,
    PROP_IK_ARM_L,
    PROP_IK_ARM_R,
    PROP_IK_LEG_L,
    PROP_IK_LEG_R,
    PROP_POLE_ARM_L,
    PROP_POLE_ARM_R,
    PROP_POLE_LEG_L,
    PROP_POLE_LEG_R,
    PROP_SOFT_IK_ARM_L,
    PROP_SOFT_IK_ARM_R,
    PROP_SOFT_IK_LEG_L,
    PROP_SOFT_IK_LEG_R,
    PROP_STRETCH_ARM_L,
    PROP_STRETCH_ARM_R,
    PROP_STRETCH_LEG_L,
    PROP_STRETCH_LEG_R,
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


def _clone_bone(ebones, src_eb, new_name: str, parent_eb, role: str):
    eb = ebones.new(new_name)
    eb.head = src_eb.head.copy()
    eb.tail = src_eb.tail.copy()
    eb.roll = src_eb.roll
    eb.parent = parent_eb
    eb.use_deform = False
    _tag(eb, role)
    return eb


def _compute_pole_angle(root_head, mid_head, end_head, pole_pos, bone_x_axis) -> float:
    """Compute exact IK pole_angle so enabling pole target produces 0.00 deg rest-pose pop."""
    from mathutils import Vector

    r = Vector(root_head)
    m = Vector(mid_head)
    e = Vector(end_head)
    p = Vector(pole_pos)

    line = (e - r)
    if line.length < 1e-6:
        return 0.0
    line_n = line.normalized()
    pole_vec = (p - r)
    pole_proj = pole_vec - line_n * pole_vec.dot(line_n)
    if pole_proj.length < 1e-6:
        return 0.0
    pole_proj.normalize()

    bx = Vector(bone_x_axis)
    bx_proj = bx - line_n * bx.dot(line_n)
    if bx_proj.length < 1e-6:
        return 0.0
    bx_proj.normalize()

    angle = bx_proj.angle(pole_proj, 0.0)
    sign = 1.0 if bx_proj.cross(pole_proj).dot(line_n) >= 0.0 else -1.0
    # Blender IK pole_angle rotates around bone's local Y axis (from bone X toward pole)
    return -sign * angle


def build_limb_edit(
    arm,
    limb_type: str,  # "arm" or "leg"
    side: str,       # "l" or "r"
    mapping: Dict[str, str],
    guides: Dict[str, List[float]],
    spine_created: Dict[str, str],
    foot_created: Dict[str, str],
    settings,
) -> Dict[str, str]:
    """Build dedicated MCH IK, CTRL FK, Hand_IK / Pole, and MCH Blend chains for one limb."""
    from mathutils import Vector

    ebones = arm.edit_bones
    sfx = "L" if side == "l" else "R"
    created: Dict[str, str] = {}

    if limb_type == "arm":
        cids = (f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}")
        labels = ("UpperArm", "Forearm", "Hand")
        parent_name = spine_created.get(f"shoulder_{side}") or spine_created.get("upper_chest") or spine_created.get("chest") or spine_created.get("spine")
        pole_key = f"elbow_pole_{sfx}"
        pole_ctrl_label = f"Elbow_Pole.{sfx}"
    else:
        cids = (f"thigh_{side}", f"shin_{side}", f"foot_{side}")
        labels = ("Thigh", "Shin", "Foot")
        parent_name = spine_created.get("hips") or spine_created.get("pelvis") or spine_created.get("cog")
        pole_key = f"knee_pole_{sfx}"
        pole_ctrl_label = f"Knee_Pole.{sfx}"

    src0 = ebones.get(mapping.get(cids[0], ""))
    src1 = ebones.get(mapping.get(cids[1], ""))
    src2 = ebones.get(mapping.get(cids[2], ""))
    if not (src0 and src1 and src2):
        return created

    parent_eb = ebones.get(parent_name) if parent_name else None
    root_eb = ebones.get(spine_created.get("root", ""))

    # Limb attach MCH (follows shoulder/hips cleanly)
    attach = _clone_bone(ebones, src0, mch_name(f"{labels[0]}_Attach.{sfx}"), parent_eb, f"mch_{limb_type}_attach_{side}")
    created["mch_attach"] = attach.name

    # Dedicated 2-bone IK MCH chain (cleanly excludes MMD twist bones!)
    ik0 = _clone_bone(ebones, src0, mch_name(f"{labels[0]}_IK.{sfx}"), attach, f"mch_{limb_type}_ik0_{side}")
    ik1 = _clone_bone(ebones, src1, mch_name(f"{labels[1]}_IK.{sfx}"), ik0, f"mch_{limb_type}_ik1_{side}")
    ik1.head = src1.head.copy()
    ik0.tail = src1.head.copy()
    ik1.tail = src2.head.copy()
    ik1.use_connect = True
    created["mch_ik0"] = ik0.name
    created["mch_ik1"] = ik1.name

    # FK Control chain
    fk0 = _clone_bone(ebones, src0, ctrl_name(f"{labels[0]}_FK.{sfx}"), attach, f"ctrl_{limb_type}_fk0_{side}")
    fk0.tail = src1.head.copy()
    fk1 = _clone_bone(ebones, src1, ctrl_name(f"{labels[1]}_FK.{sfx}"), fk0, f"ctrl_{limb_type}_fk1_{side}")
    fk1.tail = src2.head.copy()
    fk2 = _clone_bone(ebones, src2, ctrl_name(f"{labels[2]}_FK.{sfx}"), fk1, f"ctrl_{limb_type}_fk2_{side}")
    created["fk0"] = fk0.name
    created["fk1"] = fk1.name
    created["fk2"] = fk2.name

    # Blend MCH chain (DEF bones copy from these so IK/FK stays decoupled & cycle-free)
    bl0 = _clone_bone(ebones, src0, mch_name(f"{labels[0]}_Blend.{sfx}"), attach, f"mch_{limb_type}_blend0_{side}")
    bl1 = _clone_bone(ebones, src1, mch_name(f"{labels[1]}_Blend.{sfx}"), bl0, f"mch_{limb_type}_blend1_{side}")
    bl2 = _clone_bone(ebones, src2, mch_name(f"{labels[2]}_Blend.{sfx}"), bl1, f"mch_{limb_type}_blend2_{side}")
    created["mch_blend0"] = bl0.name
    created["mch_blend1"] = bl1.name
    created["mch_blend2"] = bl2.name

    # Pole vector control
    pole_fallback = (0.0, 1.0, 0.0) if limb_type == "arm" else (0.0, -1.0, 0.0)
    pole_pos = Vector(guides.get(pole_key, list(src1.head + Vector(pole_fallback) * 0.35)))
    b_pole = ebones.new(ctrl_name(pole_ctrl_label))
    b_pole.head = pole_pos
    b_pole.tail = pole_pos + Vector((0.0, 0.0, 0.08))
    b_pole.roll = 0.0
    b_pole.parent = root_eb
    b_pole.use_deform = False
    _tag(b_pole, f"pole_{limb_type}_{side}")
    created["pole"] = b_pole.name

    # Hand IK control + Space Switch MCH (legs use Foot_IK from foot builder)
    if limb_type == "arm":
        mch_hand_sp = _clone_bone(ebones, src2, mch_name(f"Hand_IK_Space.{sfx}"), None, f"mch_hand_space_{side}")
        created["mch_hand_space"] = mch_hand_sp.name

        b_hand_ik = _clone_bone(
            ebones,
            src2,
            ctrl_name(f"Hand_IK.{sfx}"),
            mch_hand_sp if settings.enable_space_switching else root_eb,
            f"hand_ik_{side}",
        )
        created["hand_ik"] = b_hand_ik.name
        created["ik_target"] = b_hand_ik.name
    else:
        created["ik_target"] = foot_created.get("mch_ankle_target", "")

    # Optional Soft-IK clamped target (prevents hard knee/elbow snapping at full extension)
    if settings.enable_soft_ik and created.get("ik_target"):
        soft_b = _clone_bone(
            ebones,
            src2,
            mch_name(f"{labels[2]}_SoftTarget.{sfx}"),
            attach,
            f"mch_{limb_type}_soft_{side}",
        )
        created["mch_soft_target"] = soft_b.name

    # Pre-record rest-pose pole angle for 0.00 deg pop
    created["_pole_angle"] = str(_compute_pole_angle(ik0.head, ik1.head, src2.head, pole_pos, ik1.x_axis))
    created["_rest_len"] = str(float((ik1.head - ik0.head).length + (src2.head - ik1.head).length))

    return created


def setup_limb_pose(
    arm_obj,
    limb_type: str,
    side: str,
    mapping: Dict[str, str],
    created: Dict[str, str],
    spine_created: Dict[str, str],
    collections: Dict[str, object],
    settings,
) -> None:
    """Wire IK constraint, FK/IK blending, Space Switching, Twist distribution, Stretch, and widgets."""
    pbones = arm_obj.pose.bones
    sfx = "L" if side == "l" else "R"
    palette = PALETTE_LEFT if side == "l" else PALETTE_RIGHT

    if limb_type == "arm":
        ik_prop = PROP_IK_ARM_L if side == "l" else PROP_IK_ARM_R
        stretch_prop = PROP_STRETCH_ARM_L if side == "l" else PROP_STRETCH_ARM_R
        soft_prop = PROP_SOFT_IK_ARM_L if side == "l" else PROP_SOFT_IK_ARM_R
        pole_prop = PROP_POLE_ARM_L if side == "l" else PROP_POLE_ARM_R
        space_prop = PROP_HAND_SPACE_L if side == "l" else PROP_HAND_SPACE_R
        default_ik = 1.0 if settings.default_ik_arms else 0.0
        col_ik, col_fk = COL_ARMS_IK, COL_ARMS_FK
        cids = (f"upper_arm_{side}", f"forearm_{side}", f"hand_{side}")
        enabled = settings.enable_arm_ik
    else:
        ik_prop = PROP_IK_LEG_L if side == "l" else PROP_IK_LEG_R
        stretch_prop = PROP_STRETCH_LEG_L if side == "l" else PROP_STRETCH_LEG_R
        soft_prop = PROP_SOFT_IK_LEG_L if side == "l" else PROP_SOFT_IK_LEG_R
        pole_prop = PROP_POLE_LEG_L if side == "l" else PROP_POLE_LEG_R
        space_prop = ""
        default_ik = 1.0 if settings.default_ik_legs else 0.0
        col_ik, col_fk = COL_LEGS_IK, COL_LEGS_FK
        cids = (f"thigh_{side}", f"shin_{side}", f"foot_{side}")
        enabled = settings.enable_leg_ik

    _ensure_prop(arm_obj, ik_prop, default_ik if enabled else 0.0, 0.0, 1.0, "0 = FK, 1 = IK")
    _ensure_prop(arm_obj, pole_prop, 1, 0, 1, "1 = Use Pole Vector Target")
    if settings.enable_stretchy_ik:
        _ensure_prop(arm_obj, stretch_prop, 0.0, 0.0, 1.0, "IK Stretch allowance (0 = locked length, 1 = stretchy)")
    if settings.enable_soft_ik:
        _ensure_prop(arm_obj, soft_prop, 0.0, 0.0, 1.0, "Soft-IK anti-pop clamp (prevents hard knee/elbow snap)")

    def _assign_col(bname: str, cname: str):
        pb = pbones.get(bname)
        if pb:
            collections[cname].assign(pb.bone)
            if hasattr(pb.bone, "color"):
                pb.bone.color.palette = palette

    for k in ("mch_attach", "mch_ik0", "mch_ik1", "mch_blend0", "mch_blend1", "mch_blend2", "mch_hand_space", "mch_soft_target"):
        if k in created:
            _assign_col(created[k], COL_MCH)

    # FK controls & widgets (centered along each bone segment)
    for k in ("fk0", "fk1", "fk2"):
        if k in created:
            pb = pbones[created[k]]
            _assign_col(pb.name, col_fk)
            assign_widget(
                pb,
                "WGT_Limb_FK_Ring",
                scale=(1.0, 1.0, 1.0),
                translation=(0.0, pb.bone.length * 0.5, 0.0),
                wire_width=1.9,
            )

    # Pole control & crisp 3D octahedron diamond widget
    if "pole" in created:
        pb = pbones[created["pole"]]
        _assign_col(pb.name, col_ik)
        assign_widget(pb, "WGT_Pole_Diamond", scale=(1.0, 1.0, 1.0), wire_width=2.0)

    # Hand IK space switch (World / Root / COG / Chest / Hips / Head)
    if limb_type == "arm" and "hand_ik" in created:
        hand_pb = pbones[created["hand_ik"]]
        _assign_col(hand_pb.name, col_ik)
        assign_widget(hand_pb, "WGT_Hand_IK_Grip", scale=(1.0, 1.0, 1.0), wire_width=2.2)

        if settings.enable_space_switching and "mch_hand_space" in created:
            _ensure_prop(arm_obj, space_prop, 1, 0, 5, "0=World 1=Root 2=COG 3=Chest 4=Hips 5=Head")
            sp_pb = pbones[created["mch_hand_space"]]
            space_targets = [
                (1, "ROOT", spine_created.get("root")),
                (2, "COG", spine_created.get("cog")),
                (3, "CHEST", spine_created.get("upper_chest") or spine_created.get("chest") or spine_created.get("spine")),
                (4, "HIPS", spine_created.get("hips")),
                (5, "HEAD", spine_created.get("head")),
            ]
            for idx, label, tgt_name in space_targets:
                if not tgt_name or tgt_name not in pbones:
                    continue
                c = sp_pb.constraints.new("CHILD_OF")
                c.name = f"{ACR_CONSTRAINT_PREFIX}Space_{label}"
                c.target = arm_obj
                c.subtarget = tgt_name
                c.inverse_matrix = arm_obj.data.bones[tgt_name].matrix_local.inverted()
                _add_driver(c, "influence", arm_obj, space_prop, f"1.0 if v == {idx} else 0.0")

    # 2-Bone IK constraint on MCH_ik1
    ik1_pb = pbones.get(created.get("mch_ik1", ""))
    ik0_pb = pbones.get(created.get("mch_ik0", ""))
    ik_target_name = created.get("ik_target", "")
    pole_name = created.get("pole", "")
    pole_angle = float(created.get("_pole_angle", "0.0"))

    if ik1_pb and ik0_pb and ik_target_name and ik_target_name in pbones:
        actual_ik_subtarget = ik_target_name
        # Wire Soft-IK distance clamp on MCH_*_SoftTarget when enabled
        soft_name = created.get("mch_soft_target", "")
        if settings.enable_soft_ik and soft_name and soft_name in pbones:
            soft_pb = pbones[soft_name]
            c_copy = soft_pb.constraints.new("COPY_LOCATION")
            c_copy.name = f"{ACR_CONSTRAINT_PREFIX}Soft_Follow"
            c_copy.target = arm_obj
            c_copy.subtarget = ik_target_name
            c_dist = soft_pb.constraints.new("LIMIT_DISTANCE")
            c_dist.name = f"{ACR_CONSTRAINT_PREFIX}Soft_Clamp"
            c_dist.target = arm_obj
            c_dist.subtarget = created["mch_attach"]
            c_dist.limit_mode = "LIMITDIST_INSIDE"
            rest_len = float(created.get("_rest_len", "0.5"))
            c_dist.distance = max(0.05, rest_len * 0.992)
            _add_driver(c_dist, "influence", arm_obj, soft_prop, "v")
            actual_ik_subtarget = soft_name

        ik_con = ik1_pb.constraints.new("IK")
        ik_con.name = f"{ACR_CONSTRAINT_PREFIX}IK"
        ik_con.target = arm_obj
        ik_con.subtarget = actual_ik_subtarget
        if pole_name and pole_name in pbones:
            ik_con.pole_target = arm_obj
            ik_con.pole_subtarget = pole_name
            ik_con.pole_angle = pole_angle
        ik_con.chain_count = 2
        ik_con.use_stretch = bool(settings.enable_stretchy_ik)

        # Stretchy IK limit + volume preservation on DEF bones driven by Stretch_*
        if settings.enable_stretchy_ik:
            _add_driver(ik0_pb, "ik_stretch", arm_obj, stretch_prop, "0.25 * v")
            _add_driver(ik1_pb, "ik_stretch", arm_obj, stretch_prop, "0.25 * v")
            for def_cid in cids[:2]:
                def_bn = mapping.get(def_cid)
                if def_bn and def_bn in pbones:
                    c_vol = pbones[def_bn].constraints.new("MAINTAIN_VOLUME")
                    c_vol.name = f"{ACR_CONSTRAINT_PREFIX}Volume"
                    c_vol.free_axis = "SAMEVOL_Y"
                    _add_driver(c_vol, "influence", arm_obj, stretch_prop, "v")

        # Blend MCH_ik2 / Hand / Foot orientation
        bl2_pb = pbones.get(created.get("mch_blend2", ""))
        if bl2_pb and limb_type == "arm" and "hand_ik" in created:
            c_ik = bl2_pb.constraints.new("COPY_ROTATION")
            c_ik.name = f"{ACR_CONSTRAINT_PREFIX}IK_Rot"
            c_ik.target = arm_obj
            c_ik.subtarget = created["hand_ik"]
            c_ik.target_space = "WORLD"
            c_ik.owner_space = "WORLD"
            _add_driver(c_ik, "influence", arm_obj, ik_prop, "v")
        elif bl2_pb and limb_type == "leg" and ik_target_name in pbones:
            c_ik = bl2_pb.constraints.new("COPY_ROTATION")
            c_ik.name = f"{ACR_CONSTRAINT_PREFIX}IK_Rot"
            c_ik.target = arm_obj
            c_ik.subtarget = ik_target_name
            c_ik.target_space = "WORLD"
            c_ik.owner_space = "WORLD"
            _add_driver(c_ik, "influence", arm_obj, ik_prop, "v")

    # Blend MCH_Blend0/1/2 between FK (0.0) and IK (1.0)
    for i, (bl_key, fk_key, ik_key) in enumerate((
        ("mch_blend0", "fk0", "mch_ik0"),
        ("mch_blend1", "fk1", "mch_ik1"),
        ("mch_blend2", "fk2", None),
    )):
        bl_pb = pbones.get(created.get(bl_key, ""))
        if not bl_pb:
            continue
        fk_name = created.get(fk_key, "")
        if fk_name and fk_name in pbones:
            c_fk = bl_pb.constraints.new("COPY_TRANSFORMS")
            c_fk.name = f"{ACR_CONSTRAINT_PREFIX}FK"
            c_fk.target = arm_obj
            c_fk.subtarget = fk_name
            c_fk.target_space = "WORLD"
            c_fk.owner_space = "WORLD"
            _add_driver(c_fk, "influence", arm_obj, ik_prop, "1.0 - v")
        if ik_key and ik_key in created:
            c_ik = bl_pb.constraints.new("COPY_TRANSFORMS")
            c_ik.name = f"{ACR_CONSTRAINT_PREFIX}IK"
            c_ik.target = arm_obj
            c_ik.subtarget = created[ik_key]
            c_ik.target_space = "WORLD"
            c_ik.owner_space = "WORLD"
            _add_driver(c_ik, "influence", arm_obj, ik_prop, "v")

        # DEF bone follows MCH_Blend cleanly
        def_name = mapping.get(cids[i], "")
        if def_name and def_name in pbones:
            c_def = pbones[def_name].constraints.new("COPY_TRANSFORMS")
            c_def.name = f"{ACR_CONSTRAINT_PREFIX}Def"
            c_def.target = arm_obj
            c_def.subtarget = bl_pb.name
            c_def.target_space = "WORLD"
            c_def.owner_space = "WORLD"

    # Twist bone distribution (50% Y-twist, targeting MCH_Blend to avoid dependency cycles)
    if limb_type == "arm":
        ua_twist_name = mapping.get(f"upper_arm_twist_{side}")
        if ua_twist_name and ua_twist_name in pbones and "mch_blend0" in created:
            # Lock twist bone if it sits inside any legacy IK chain
            pb_t = pbones[ua_twist_name]
            pb_t.lock_ik_x = True
            pb_t.lock_ik_y = True
            pb_t.lock_ik_z = True
            c_tw = pb_t.constraints.new("COPY_ROTATION")
            c_tw.name = f"{ACR_CONSTRAINT_PREFIX}UpperTwist"
            c_tw.target = arm_obj
            c_tw.subtarget = created["mch_blend0"]
            c_tw.use_x = False
            c_tw.use_y = True
            c_tw.use_z = False
            c_tw.target_space = "LOCAL"
            c_tw.owner_space = "LOCAL"
            c_tw.influence = 0.5

        fa_twist_name = mapping.get(f"forearm_twist_{side}")
        if fa_twist_name and fa_twist_name in pbones and "mch_blend2" in created:
            pb_t = pbones[fa_twist_name]
            c_tw = pb_t.constraints.new("COPY_ROTATION")
            c_tw.name = f"{ACR_CONSTRAINT_PREFIX}ForearmTwist"
            c_tw.target = arm_obj
            c_tw.subtarget = created["mch_blend2"]
            c_tw.use_x = False
            c_tw.use_y = True
            c_tw.use_z = False
            c_tw.target_space = "LOCAL"
            c_tw.owner_space = "LOCAL"
            c_tw.influence = 0.5

        # Auto Clavicle subtle shoulder lift driven by CTRL_Hand_IK (cycle-free, 0.00 deg rest pop)
        if settings.enable_auto_clavicle:
            mch_sh_name = spine_created.get(f"mch_shoulder_{side}")
            ac_prop = PROP_AUTO_CLAVICLE_L if side == "l" else PROP_AUTO_CLAVICLE_R
            hand_ik_name = created.get("hand_ik")
            if mch_sh_name and mch_sh_name in pbones and hand_ik_name and hand_ik_name in pbones:
                c_ac = pbones[mch_sh_name].constraints.new("TRANSFORM")
                c_ac.name = f"{ACR_CONSTRAINT_PREFIX}AutoClavicle"
                c_ac.target = arm_obj
                c_ac.subtarget = hand_ik_name
                c_ac.target_space = "LOCAL"
                c_ac.owner_space = "LOCAL"
                c_ac.map_from = "LOCATION"
                c_ac.map_to = "ROTATION"
                c_ac.from_min_z = 0.05
                c_ac.from_max_z = 0.45
                c_ac.to_min_z_rot = 0.0
                c_ac.to_max_z_rot = 0.25 if side == "l" else -0.25
                c_ac.use_motion_extrapolate = False
                _add_driver(c_ac, "influence", arm_obj, ac_prop, "v")
