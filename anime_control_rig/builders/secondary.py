"""Secondary chains builder: Hair, Skirt/Coat, Sleeves, Ears/Tail, Accessories, Physics split."""

from __future__ import annotations

import json
import math
from typing import Dict, List

from ..constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_ACCESSORIES,
    COL_EARS_TAIL,
    COL_HAIR,
    COL_SKIRT_COAT,
    COL_SLEEVES,
    PALETTE_SECONDARY,
    PROP_PHYSICS_ACCESSORIES,
    PROP_PHYSICS_HAIR,
    PROP_PHYSICS_SKIRT_COAT,
    PROP_SKIRT_PUSH,
    ctrl_name,
)
from ..mapper import classify_secondary_category
from ..widgets import assign_widget


def ensure_mmd_physics_built(arm_obj) -> bool:
    """Build mmd_tools rigid-body physics constraints automatically if unbuilt."""
    import bpy

    root = arm_obj.parent
    if root is None or getattr(root, "mmd_type", "") != "ROOT" or not hasattr(root, "mmd_root"):
        return False
    if getattr(root.mmd_root, "is_built", False):
        return False
    if not (hasattr(bpy.ops, "mmd_tools") and hasattr(bpy.ops.mmd_tools, "build_rig")):
        return False

    prev_mode = arm_obj.mode
    if prev_mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    bpy.context.view_layer.objects.active = root
    try:
        bpy.ops.mmd_tools.build_rig()
        root.mmd_root.show_rigid_bodies = False
        root.mmd_root.show_joints = False
        built = True
    except Exception:
        built = False
    finally:
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        if prev_mode != "OBJECT":
            bpy.ops.object.mode_set(mode=prev_mode)
    return built

_CAT_TO_COLLECTION = {
    "hair": COL_HAIR,
    "skirt_coat": COL_SKIRT_COAT,
    "sleeves": COL_SLEEVES,
    "ears_tail": COL_EARS_TAIL,
    "accessories": COL_ACCESSORIES,
}

_CAT_TO_PHYSICS_PROP = {
    "hair": PROP_PHYSICS_HAIR,
    "skirt_coat": PROP_PHYSICS_SKIRT_COAT,
    "sleeves": PROP_PHYSICS_SKIRT_COAT,
    "ears_tail": PROP_PHYSICS_ACCESSORIES,
    "accessories": PROP_PHYSICS_ACCESSORIES,
}


def _tag(eb, role: str):
    eb[ACR_GENERATED_TAG] = True
    eb[ACR_ROLE_TAG] = role


def _ensure_prop(arm_obj, key: str, default: float, min_v: float = 0.0, max_v: float = 1.0, desc: str = ""):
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


def build_secondary_edit(arm, settings) -> Dict[str, str]:
    """Create optional Chain Curl macro bones for secondary chains set to FK_CURL or SPLINE_IK."""
    from mathutils import Vector

    ebones = arm.edit_bones
    created: Dict[str, str] = {}

    for ch in settings.secondary_chains:
        if not ch.enabled or ch.control_mode not in ("FK_CURL", "SPLINE_IK"):
            continue
        root_eb = ebones.get(ch.root_bone)
        if root_eb is None:
            continue
        cname = ctrl_name(f"ChainCurl_{ch.name}")
        eb = ebones.new(cname)
        eb.head = root_eb.head + Vector((0.0, 0.0, 0.035))
        eb.tail = eb.head + Vector((0.0, 0.0, 0.06))
        eb.roll = 0.0
        eb.parent = root_eb.parent
        eb.use_deform = False
        _tag(eb, f"chain_curl_{ch.category}")
        created[ch.name] = eb.name

    return created


def setup_secondary_pose(
    arm_obj,
    mapping: Dict[str, str],
    created: Dict[str, str],
    collections: Dict[str, object],
    settings,
) -> Dict[str, int]:
    """Assign secondary chain bones, wire curls, thigh push, and split physics toggles (default 0.0!)."""
    pbones = arm_obj.pose.bones
    stats = {"chains": 0, "physics_driven": 0, "skirt_push": 0}

    # Always default physics influence to 0.0 (Pose Mode)
    _ensure_prop(arm_obj, PROP_PHYSICS_HAIR, 0.0, 0.0, 1.0, "Hair rigid-body physics influence (0=Pose, 1=Sim)")
    _ensure_prop(arm_obj, PROP_PHYSICS_SKIRT_COAT, 0.0, 0.0, 1.0, "Skirt & Coat physics influence (0=Pose, 1=Sim)")
    _ensure_prop(arm_obj, PROP_PHYSICS_ACCESSORIES, 0.0, 0.0, 1.0, "Accessories/Ears/Tail physics influence (0=Pose, 1=Sim)")
    # Force default to 0.0 on fresh generation so frame-1 posing never freezes in mid-air
    arm_obj[PROP_PHYSICS_HAIR] = 0.0
    arm_obj[PROP_PHYSICS_SKIRT_COAT] = 0.0
    arm_obj[PROP_PHYSICS_ACCESSORIES] = 0.0

    if settings.enable_skirt_thigh_push:
        _ensure_prop(arm_obj, PROP_SKIRT_PUSH, 0.6, 0.0, 1.0, "Auto thigh push influence for front skirt chains")

    bone_to_category: Dict[str, str] = {}

    for ch in settings.secondary_chains:
        if not ch.enabled:
            continue
        try:
            chain_bones: List[str] = json.loads(ch.chain_bones_json)
        except (ValueError, TypeError):
            chain_bones = [ch.root_bone]

        col_name = _CAT_TO_COLLECTION.get(ch.category, COL_ACCESSORIES)
        col = collections[col_name]
        curl_name = created.get(ch.name)
        if curl_name and curl_name in pbones:
            cpb = pbones[curl_name]
            col.assign(cpb.bone)
            if hasattr(cpb.bone, "color"):
                cpb.bone.color.palette = PALETTE_SECONDARY
            assign_widget(cpb, "WGT_Chain_Pin", scale=(1.1, 1.1, 1.1), wire_width=1.9)

        for idx, bname in enumerate(chain_bones):
            pb = pbones.get(bname)
            if pb is None:
                continue
            bone_to_category[bname] = ch.category
            col.assign(pb.bone)
            if hasattr(pb.bone, "color"):
                pb.bone.color.palette = PALETTE_SECONDARY
            assign_widget(pb, "WGT_Chain_Pin", scale=(0.8, 0.8, 0.8), wire_width=1.5)

            if curl_name and curl_name in pbones:
                c = pb.constraints.new("COPY_ROTATION")
                c.name = f"{ACR_CONSTRAINT_PREFIX}ChainCurl_{idx}"
                c.target = arm_obj
                c.subtarget = curl_name
                c.mix_mode = "ADD"
                c.target_space = "LOCAL"
                c.owner_space = "LOCAL"
                c.influence = 0.75

            # Optional Skirt Thigh Push on front skirt chain roots (axis-aware cross-product sign)
            from mathutils import Vector

            hips_pb = pbones.get(mapping.get("hips", ""))
            hips_head = hips_pb.bone.head_local if hips_pb else Vector((0.0, 0.0, 0.0))
            hips_y = hips_head.y
            is_front_skirt = (
                ch.category == "skirt_coat"
                and idx == 0
                and pb.bone.head_local.y < hips_y - 0.02
            )
            if settings.enable_skirt_thigh_push and is_front_skirt:
                side_char = "l" if pb.bone.head_local.x >= 0.0 else "r"
                thigh_name = mapping.get(f"thigh_{side_char}")
                if thigh_name and thigh_name in pbones:
                    th_b = pbones[thigh_name].bone
                    sk_b = pb.bone

                    # Determine whether raising the thigh forward produces -X or +X local rotation
                    th_dir = (th_b.tail_local - th_b.head_local)
                    th_dir = th_dir.normalized() if th_dir.length > 1e-6 else Vector((0.0, 0.0, -1.0))
                    th_push_axis = th_dir.cross(Vector((0.0, -1.0, 0.0)))
                    th_raises_neg = th_push_axis.dot(th_b.matrix_local.to_3x3().col[0]) < 0.0

                    # Determine whether rotating the skirt outward (away from hips) is +X or -X local
                    outward = Vector((sk_b.head_local.x - hips_head.x, sk_b.head_local.y - hips_head.y, 0.0))
                    if outward.length < 1e-4:
                        outward = Vector((0.0, -1.0, 0.0))
                    else:
                        outward.normalize()
                    sk_dir = (sk_b.tail_local - sk_b.head_local)
                    sk_dir = sk_dir.normalized() if sk_dir.length > 1e-6 else Vector((0.0, 0.0, -1.0))
                    sk_push_axis = sk_dir.cross(outward)
                    sk_sign = 1.0 if sk_push_axis.dot(sk_b.matrix_local.to_3x3().col[0]) >= 0.0 else -1.0

                    cp = pb.constraints.new("TRANSFORM")
                    cp.name = f"{ACR_CONSTRAINT_PREFIX}ThighPush"
                    cp.target = arm_obj
                    cp.subtarget = thigh_name
                    cp.target_space = "LOCAL"
                    cp.owner_space = "LOCAL"
                    cp.map_from = "ROTATION"
                    cp.map_to = "ROTATION"
                    cp.mix_mode_rot = "ADD"
                    if th_raises_neg:
                        cp.from_min_x_rot = math.radians(-85.0)
                        cp.from_max_x_rot = 0.0
                        cp.to_min_x_rot = math.radians(sk_sign * 65.0)
                        cp.to_max_x_rot = 0.0
                    else:
                        cp.from_min_x_rot = 0.0
                        cp.from_max_x_rot = math.radians(85.0)
                        cp.to_min_x_rot = 0.0
                        cp.to_max_x_rot = math.radians(sk_sign * 65.0)
                    cp.use_motion_extrapolate = False
                    _add_driver(cp, "influence", arm_obj, PROP_SKIRT_PUSH, "v")
                    stats["skirt_push"] += 1

        stats["chains"] += 1

    # Auto-build mmd_tools physics if unbuilt, then split mmd_tools_rigid_track into groups
    if settings.enable_physics_split:
        ensure_mmd_physics_built(arm_obj)
        for pb in pbones:
            for c in pb.constraints:
                if not c.name.startswith("mmd_tools_rigid_track"):
                    continue
                if pb.name in bone_to_category:
                    cat = bone_to_category[pb.name]
                else:
                    jp = getattr(getattr(pb, "mmd_bone", None), "name_j", "")
                    cat = classify_secondary_category(pb.name, jp)
                prop = _CAT_TO_PHYSICS_PROP.get(cat, PROP_PHYSICS_ACCESSORIES)
                # Replace any existing ACR driver cleanly
                try:
                    c.driver_remove("influence")
                except (RuntimeError, TypeError):
                    pass
                c.influence = 0.0
                _add_driver(c, "influence", arm_obj, prop, "v")
                stats["physics_driven"] += 1

    settings.physics_bones_count = stats["physics_driven"]
    return stats
