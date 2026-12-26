"""Spine, Root, COG, Pelvis, Neck, Head (with Head_Follow isolation), and Shoulders builder."""

from __future__ import annotations

from typing import Dict

from ..constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_MCH,
    COL_ROOT_TORSO,
    PALETTE_CENTER,
    PALETTE_LEFT,
    PALETTE_RIGHT,
    PALETTE_ROOT,
    PROP_AUTO_CLAVICLE_L,
    PROP_AUTO_CLAVICLE_R,
    PROP_HEAD_FOLLOW,
    ctrl_name,
    mch_name,
)
from ..widgets import assign_widget


def _tag_bone(eb, role: str):
    eb[ACR_GENERATED_TAG] = True
    eb[ACR_ROLE_TAG] = role


def _ensure_prop(arm_obj, key: str, default: float, min_v: float = 0.0, max_v: float = 1.0, desc: str = ""):
    if key not in arm_obj:
        arm_obj[key] = default
    ui = arm_obj.id_properties_ui(key)
    ui.update(default=default, min=min_v, max=max_v, soft_min=min_v, soft_max=max_v, description=desc)


def _add_driver_expr(target_owner, data_path: str, arm_obj, prop_name: str, expr: str = "v"):
    fcurve = target_owner.driver_add(data_path)
    drv = fcurve.driver
    drv.type = "SCRIPTED"
    drv.expression = expr
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    tgt = var.targets[0]
    tgt.id_type = "OBJECT"
    tgt.id = arm_obj
    tgt.data_path = f'["{prop_name}"]'
    return fcurve


def _copy_transforms_constraint(pb, arm_obj, target_name: str, name: str = None, space: str = "WORLD", influence: float = 1.0):
    c = pb.constraints.new("COPY_TRANSFORMS")
    c.name = name or f"{ACR_CONSTRAINT_PREFIX}CopyT_{target_name}"
    c.target = arm_obj
    c.subtarget = target_name
    c.target_space = space
    c.owner_space = space
    c.influence = influence
    return c


def build_spine_edit(arm, mapping: Dict[str, str], floor_z: float) -> Dict[str, str]:
    """Create EditBones for Root, COG, Pelvis, Spine, Chest, UpperChest, Neck, Head, Shoulders."""
    from mathutils import Vector

    ebones = arm.edit_bones
    created: Dict[str, str] = {}

    # 1. Root bone flat on floor (Z = floor_z), pointing -Y (character forward) so local +Y is forward
    b_root = ebones.new(ctrl_name("Root"))
    b_root.head = Vector((0.0, 0.0, floor_z))
    b_root.tail = Vector((0.0, -0.35, floor_z))
    b_root.roll = 0.0
    b_root.use_deform = False
    _tag_bone(b_root, "root")
    created["root"] = b_root.name

    # 2. COG (Center of Gravity) placed at pelvis/hip height pointing straight up +Z
    hips_src = ebones.get(mapping.get("hips", ""))
    thigh_src = ebones.get(mapping.get("thigh_l", "")) or ebones.get(mapping.get("thigh_r", ""))
    cog_src = ebones.get(mapping.get("cog", ""))
    if hips_src and thigh_src:
        cog_z = 0.5 * (hips_src.head.z + thigh_src.head.z)
        cog_pos = Vector((hips_src.head.x, hips_src.head.y, cog_z))
    elif hips_src:
        cog_pos = Vector((hips_src.head.x, hips_src.head.y, hips_src.head.z - 0.06))
    elif cog_src:
        cog_pos = cog_src.head.copy()
    else:
        cog_pos = Vector((0.0, 0.0, 0.90))
    b_cog = ebones.new(ctrl_name("COG"))
    b_cog.head = cog_pos
    b_cog.tail = cog_pos + Vector((0.0, 0.0, 0.16))
    b_cog.roll = 0.0
    b_cog.parent = b_root
    b_cog.use_deform = False
    _tag_bone(b_cog, "cog")
    created["cog"] = b_cog.name

    def _clone_ctrl(cid: str, cname: str, parent_eb, role: str, use_roll: bool = True):
        src_name = mapping.get(cid)
        if not src_name or src_name not in ebones:
            return None
        src = ebones[src_name]
        eb = ebones.new(ctrl_name(cname))
        eb.head = src.head.copy()
        vec = src.tail - src.head
        if vec.length < 1e-5:
            eb.tail = eb.head + Vector((0.0, 0.0, 0.10))
        elif vec.length < 0.04:
            eb.tail = eb.head + vec.normalized() * 0.06
        else:
            eb.tail = src.tail.copy()
        if use_roll:
            eb.roll = src.roll
        eb.parent = parent_eb
        eb.use_deform = False
        _tag_bone(eb, role)
        created[cid] = eb.name
        return eb

    # 3. Hips & optional Pelvis (reverse hip)
    b_hips = _clone_ctrl("hips", "Hips", b_cog, "hips")
    parent_after_cog = b_cog
    if mapping.get("pelvis") and mapping["pelvis"] in ebones:
        _clone_ctrl("pelvis", "Pelvis", b_cog, "pelvis")

    # 4. Spine -> Chest -> UpperChest -> Neck
    b_spine = _clone_ctrl("spine", "Spine", parent_after_cog, "spine")
    b_chest = _clone_ctrl("chest", "Chest", b_spine or parent_after_cog, "chest")
    b_uchest = _clone_ctrl("upper_chest", "UpperChest", b_chest or b_spine or parent_after_cog, "upper_chest")
    top_torso = b_uchest or b_chest or b_spine or parent_after_cog
    b_neck = _clone_ctrl("neck", "Neck", top_torso, "neck")

    # 5. Head + MCH_Head_Space for Head_Follow isolation
    head_src_name = mapping.get("head")
    if head_src_name and head_src_name in ebones:
        hsrc = ebones[head_src_name]
        mch_head = ebones.new(mch_name("Head_Space"))
        mch_head.head = hsrc.head.copy()
        mch_head.tail = hsrc.tail.copy()
        mch_head.roll = hsrc.roll
        mch_head.parent = b_root
        mch_head.use_deform = False
        _tag_bone(mch_head, "mch_head_space")
        created["mch_head_space"] = mch_head.name

        b_head = _clone_ctrl("head", "Head", mch_head, "head")
        created["head"] = b_head.name

    # 6. Shoulders / Clavicles
    for side, sfx in (("l", "L"), ("r", "R")):
        sid = f"shoulder_{side}"
        if sid in mapping and mapping[sid] in ebones:
            ssrc = ebones[mapping[sid]]
            # MCH clavicle wrapper for Auto Clavicle
            mch_sh = ebones.new(mch_name(f"Shoulder.{sfx}"))
            mch_sh.head = ssrc.head.copy()
            mch_sh.tail = ssrc.tail.copy()
            mch_sh.roll = ssrc.roll
            mch_sh.parent = top_torso
            mch_sh.use_deform = False
            _tag_bone(mch_sh, f"mch_shoulder_{side}")
            created[f"mch_shoulder_{side}"] = mch_sh.name

            b_sh = _clone_ctrl(sid, f"Shoulder.{sfx}", mch_sh, f"shoulder_{side}")
            created[sid] = b_sh.name

    # If the original rig has a mapped root bone, we drive it from CTRL_Root
    if b_hips is None and hips_src is not None:
        created["hips_fallback"] = b_cog.name

    return created


def setup_spine_pose(arm_obj, mapping: Dict[str, str], created: Dict[str, str], collections: Dict[str, object], settings) -> None:
    """Wire constraints, drivers, properties, colors, and widgets for spine controls."""
    pbones = arm_obj.pose.bones

    _ensure_prop(arm_obj, PROP_HEAD_FOLLOW, 1.0, 0.0, 1.0, "0 = Head stays level in Root space, 1 = Head follows Neck/Chest")
    if settings.enable_auto_clavicle:
        _ensure_prop(arm_obj, PROP_AUTO_CLAVICLE_L, 0.35, 0.0, 1.0, "Auto clavicle lift factor (Left)")
        _ensure_prop(arm_obj, PROP_AUTO_CLAVICLE_R, 0.35, 0.0, 1.0, "Auto clavicle lift factor (Right)")

    def _assign_col(bname: str, col_name: str, palette: str):
        pb = pbones.get(bname)
        if pb is None:
            return
        collections[col_name].assign(pb.bone)
        if hasattr(pb.bone, "color"):
            pb.bone.color.palette = palette

    # Character height scale so widgets fit tall/short characters automatically
    head_pb = pbones.get(created.get("head", ""))
    height_scale = (head_pb.bone.head_local.z / 1.45) if head_pb else 1.0
    height_scale = max(0.45, min(2.2, height_scale))

    # Root widget & color
    if "root" in created:
        pb = pbones[created["root"]]
        _assign_col(pb.name, COL_ROOT_TORSO, PALETTE_ROOT)
        assign_widget(pb, "WGT_Root_Arrows", scale=(height_scale, height_scale, height_scale), wire_width=2.4)
        orig_root = mapping.get("root")
        if orig_root and orig_root in pbones and orig_root != pb.name:
            c_root = pbones[orig_root].constraints.new("CHILD_OF")
            c_root.name = f"{ACR_CONSTRAINT_PREFIX}Root"
            c_root.target = arm_obj
            c_root.subtarget = pb.name
            c_root.inverse_matrix = pb.bone.matrix_local.inverted()

    if "cog" in created:
        pb = pbones[created["cog"]]
        _assign_col(pb.name, COL_ROOT_TORSO, PALETTE_CENTER)
        assign_widget(pb, "WGT_COG_Torso", scale=(height_scale, height_scale, height_scale), wire_width=2.3)
        orig_cog = mapping.get("cog")
        if orig_cog and orig_cog in pbones and orig_cog != pb.name:
            c_cog = pbones[orig_cog].constraints.new("CHILD_OF")
            c_cog.name = f"{ACR_CONSTRAINT_PREFIX}COG"
            c_cog.target = arm_obj
            c_cog.subtarget = pb.name
            c_cog.inverse_matrix = pb.bone.matrix_local.inverted()

    for cid, wgt, sc, mid_frac in (
        ("pelvis", "WGT_Pelvis_Saddle", (1.0, 1.0, 1.0), 0.35),
        ("hips", "WGT_Pelvis_Saddle", (0.95, 1.0, 0.95), 0.35),
        ("spine", "WGT_Spine_Ring", (0.95, 1.0, 0.95), 0.55),
        ("chest", "WGT_Chest_Ribcage", (0.95, 1.0, 0.95), 0.55),
        ("upper_chest", "WGT_Chest_Ribcage", (0.88, 0.88, 0.88), 0.50),
        ("neck", "WGT_Neck_Collar", (1.0, 1.0, 1.0), 0.50),
        ("head", "WGT_Head_Crown", (1.0, 1.0, 1.0), 0.65),
    ):
        if cid not in created:
            continue
        pb = pbones[created[cid]]
        _assign_col(pb.name, COL_ROOT_TORSO, PALETTE_CENTER)
        s = (sc[0] * height_scale, sc[1] * height_scale, sc[2] * height_scale)
        trans = (0.0, pb.bone.length * mid_frac, 0.0)
        assign_widget(pb, wgt, scale=s, translation=trans, wire_width=2.0)
        src = mapping.get(cid)
        if src and src in pbones and src != pb.name:
            _copy_transforms_constraint(pbones[src], arm_obj, pb.name, f"{ACR_CONSTRAINT_PREFIX}Def_{cid}")

    # Head_Follow isolation via MCH_Head_Space
    if "mch_head_space" in created:
        mch_pb = pbones[created["mch_head_space"]]
        _assign_col(mch_pb.name, COL_MCH, PALETTE_CENTER)
        parent_target = created.get("neck") or created.get("upper_chest") or created.get("chest") or created.get("spine") or created.get("cog")
        if parent_target and parent_target in pbones:
            c_loc = mch_pb.constraints.new("COPY_LOCATION")
            c_loc.name = f"{ACR_CONSTRAINT_PREFIX}Head_Follow_Loc"
            c_loc.target = arm_obj
            c_loc.subtarget = parent_target
            c_loc.head_tail = 1.0 if parent_target == created.get("neck") else 1.0

            c_rot = mch_pb.constraints.new("CHILD_OF")
            c_rot.name = f"{ACR_CONSTRAINT_PREFIX}Head_Follow_Rot"
            c_rot.target = arm_obj
            c_rot.subtarget = parent_target
            c_rot.use_location_x = False
            c_rot.use_location_y = False
            c_rot.use_location_z = False
            c_rot.use_scale_x = False
            c_rot.use_scale_y = False
            c_rot.use_scale_z = False
            c_rot.inverse_matrix = arm_obj.data.bones[parent_target].matrix_local.inverted()
            _add_driver_expr(c_rot, "influence", arm_obj, PROP_HEAD_FOLLOW, "v")

    # Shoulders — compute exact bone-local rotation so epaulette arc lifts cleanly toward world +Z
    from mathutils import Vector

    for side, sfx in (("l", "L"), ("r", "R")):
        sid = f"shoulder_{side}"
        if sid in created:
            pb = pbones[created[sid]]
            _assign_col(pb.name, COL_ROOT_TORSO, PALETTE_LEFT if side == "l" else PALETTE_RIGHT)
            # Determine if bone-local +Z already points up (+Z world); if inverted/sideways, rotate around +Y
            inv_m = pb.bone.matrix_local.to_3x3().inverted()
            up_local = inv_m @ Vector((0.0, 0.0, 1.0))
            import math
            roll_fix = math.atan2(up_local.x, up_local.z)
            # Custom shape rotation around Y rotates bone-local +Z to align with world +Z
            assign_widget(
                pb,
                "WGT_Clavicle_Arc",
                scale=(height_scale, height_scale, height_scale),
                rotation_euler=(0.0, roll_fix, 0.0),
                wire_width=2.1,
            )
            src = mapping.get(sid)
            if src and src in pbones:
                _copy_transforms_constraint(pbones[src], arm_obj, pb.name, f"{ACR_CONSTRAINT_PREFIX}Def_{sid}")
        mkey = f"mch_shoulder_{side}"
        if mkey in created:
            _assign_col(created[mkey], COL_MCH, PALETTE_LEFT if side == "l" else PALETTE_RIGHT)
