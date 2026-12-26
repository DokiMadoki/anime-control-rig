"""Non-destructive control rig orchestrator: teardown, build, collections, widget restore, UI embed."""

from __future__ import annotations

import json
from typing import Dict, List

from .builders.correctives import setup_correctives
from .builders.face import build_face_edit, setup_face_pose
from .builders.face_board import build_face_board_edit, setup_face_board_pose
from .builders.foot import build_reverse_foot_edit, setup_reverse_foot_pose
from .builders.hands import build_hands_edit, setup_hands_pose
from .builders.limbs import build_limb_edit, setup_limb_pose
from .builders.secondary import build_secondary_edit, setup_secondary_pose
from .builders.spine import build_spine_edit, setup_spine_pose
from .constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ALL_BONE_COLLECTIONS,
    COL_ACCESSORIES,
    COL_ARMS_FK,
    COL_ARMS_IK,
    COL_DEF,
    COL_EARS_TAIL,
    COL_FACE_BOARD,
    COL_FACE_EYES,
    COL_FINGERS,
    COL_FINGER_MACROS,
    COL_HAIR,
    COL_LEGS_FK,
    COL_LEGS_IK,
    COL_MCH,
    COL_ROOT_TORSO,
    COL_SKIRT_COAT,
    COL_SLEEVES,
)
from .guides import load_guides, save_guides
from .mapper import auto_map_armature
from .rig_ui_embed import generate_embedded_rig_ui
from .widgets import restore_widget_overrides, snapshot_widget_overrides


def get_active_mapping_dict(armature_obj) -> Dict[str, str]:
    settings = armature_obj.data.acr_settings
    return {
        item.canonical_id: item.source_bone
        for item in settings.bone_mappings
        if item.source_bone and item.source_bone in armature_obj.data.bones
    }


def teardown_control_rig(armature_obj, snapshot_widgets: bool = True) -> int:
    """Remove all ACR-generated bones and constraints while keeping original DEF bones untouched."""
    import bpy

    if snapshot_widgets and armature_obj.data.acr_settings.preserve_widget_edits:
        snapshot_widget_overrides(armature_obj)

    bpy.context.view_layer.objects.active = armature_obj
    bpy.ops.object.mode_set(mode="POSE")

    # Remove ACR constraints and their drivers
    for pb in armature_obj.pose.bones:
        for c in list(pb.constraints):
            if c.name.startswith(ACR_CONSTRAINT_PREFIX):
                try:
                    c.driver_remove("influence")
                except (RuntimeError, TypeError):
                    pass
                pb.constraints.remove(c)

    # Remove ACR shape-key drivers (Face Board / Fleshy Eyelids) on child meshes
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.shape_keys or not obj.data.shape_keys.animation_data:
            continue
        if not (obj.parent == armature_obj or any(m.type == "ARMATURE" and m.object == armature_obj for m in obj.modifiers)):
            continue
        sk_ad = obj.data.shape_keys.animation_data
        for fc in list(sk_ad.drivers):
            if any(
                getattr(t, "id", None) == armature_obj
                and getattr(t, "bone_target", "").startswith(("CTRL_Expr_", "CTRL_Eye_Target"))
                for v in fc.driver.variables
                for t in v.targets
            ):
                sk_ad.drivers.remove(fc)

    # Restore previously muted original constraints (e.g. MMD Leg IK)
    settings = armature_obj.data.acr_settings
    if settings.muted_constraints_json.strip():
        try:
            saved_muted = json.loads(settings.muted_constraints_json)
        except (ValueError, TypeError):
            saved_muted = []
        for entry in saved_muted:
            if isinstance(entry, list) and len(entry) == 2:
                pb = armature_obj.pose.bones.get(entry[0])
                con = pb.constraints.get(entry[1]) if pb else None
                if con is not None:
                    con.mute = False
        settings.muted_constraints_json = ""

    # Restore visibility on previously hidden non-ACR bone collections
    if settings.hidden_collections_json.strip():
        try:
            saved_hidden = json.loads(settings.hidden_collections_json)
        except (ValueError, TypeError):
            saved_hidden = []
        for cname in saved_hidden:
            col = armature_obj.data.collections.get(cname)
            if col is not None:
                col.is_visible = True
        settings.hidden_collections_json = ""

    # Remove ACR-generated bones in EDIT mode
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = armature_obj.data.edit_bones
    to_remove = [
        eb.name for eb in ebones
        if eb.get(ACR_GENERATED_TAG, False) or eb.name.startswith(("CTRL_", "MCH_"))
    ]
    for name in to_remove:
        eb = ebones.get(name)
        if eb is not None:
            ebones.remove(eb)

    bpy.ops.object.mode_set(mode="OBJECT")
    armature_obj.data.acr_settings.is_generated = False
    return len(to_remove)


def _setup_bone_collections(arm_data, settings) -> Dict[str, object]:
    collections: Dict[str, object] = {}
    acr_col_set = set(ALL_BONE_COLLECTIONS)

    # Hide pre-existing non-ACR bone collections so raw bones don't clutter the viewport
    hidden_prev: List[str] = []
    if settings.hidden_collections_json.strip():
        try:
            hidden_prev = json.loads(settings.hidden_collections_json)
        except (ValueError, TypeError):
            hidden_prev = []
    for col in arm_data.collections:
        if col.name not in acr_col_set and col.is_visible:
            hidden_prev.append(col.name)
            col.is_visible = False
    settings.hidden_collections_json = json.dumps(sorted(set(hidden_prev)))

    for cname in ALL_BONE_COLLECTIONS:
        col = arm_data.collections.get(cname)
        if col is None:
            col = arm_data.collections.new(cname)
        collections[cname] = col

    # Clear previous assignments on ACR collections
    for cname, col in collections.items():
        for b in list(col.bones):
            col.unassign(b)

    # Default visibility
    collections[COL_ROOT_TORSO].is_visible = True
    collections[COL_ARMS_IK].is_visible = bool(settings.enable_arm_ik and settings.default_ik_arms)
    collections[COL_ARMS_FK].is_visible = not (settings.enable_arm_ik and settings.default_ik_arms)
    collections[COL_LEGS_IK].is_visible = bool(settings.enable_leg_ik and settings.default_ik_legs)
    collections[COL_LEGS_FK].is_visible = not (settings.enable_leg_ik and settings.default_ik_legs)
    collections[COL_FINGER_MACROS].is_visible = False
    collections[COL_FINGERS].is_visible = False
    collections[COL_FACE_EYES].is_visible = bool(settings.enable_eye_aim)
    collections[COL_FACE_BOARD].is_visible = False
    collections[COL_HAIR].is_visible = False
    collections[COL_SKIRT_COAT].is_visible = False
    collections[COL_SLEEVES].is_visible = False
    collections[COL_EARS_TAIL].is_visible = False
    collections[COL_ACCESSORIES].is_visible = False
    collections[COL_MCH].is_visible = False
    collections[COL_DEF].is_visible = False
    return collections


def build_control_rig(armature_obj) -> Dict[str, object]:
    """Generate or non-destructively regenerate the full Anime Control Rig."""
    import bpy

    if armature_obj is None or armature_obj.type != "ARMATURE":
        raise ValueError("Active object must be an Armature.")

    settings = armature_obj.data.acr_settings
    if not settings.bone_mappings:
        auto_map_armature(armature_obj)

    mapping = get_active_mapping_dict(armature_obj)
    if not mapping:
        raise ValueError("No bones are mapped. Run Auto-Detect & Map first.")

    # Tear down previous control rig cleanly (preserving widget tweaks if enabled)
    teardown_control_rig(armature_obj, snapshot_widgets=bool(settings.preserve_widget_edits))

    # Load or compute pivot guides
    guides, floor_z = load_guides(armature_obj, mapping)
    save_guides(armature_obj, guides, floor_z)

    # Clear leftover drivers on dead paths
    if armature_obj.animation_data:
        for fc in list(armature_obj.animation_data.drivers):
            if not fc.is_valid:
                armature_obj.animation_data.drivers.remove(fc)

    bpy.context.view_layer.objects.active = armature_obj
    bpy.ops.object.mode_set(mode="EDIT")
    arm = armature_obj.data

    # 1. Spine / Root / COG / Head / Shoulders
    spine_created = build_spine_edit(arm, mapping, floor_z)

    # 2. Reverse Feet L/R
    foot_created = {}
    for side in ("l", "r"):
        foot_created[side] = build_reverse_foot_edit(
            arm, mapping, guides, floor_z, spine_created.get("root", "CTRL_Root"), side, settings
        )

    # 3. Limbs (Arms & Legs) L/R
    limb_created = {}
    for ltype in ("arm", "leg"):
        for side in ("l", "r"):
            limb_created[f"{ltype}_{side}"] = build_limb_edit(
                arm, ltype, side, mapping, guides, spine_created, foot_created.get(side, {}), settings
            )

    # 4. Hands & Fingers L/R
    hand_created = {}
    for side in ("l", "r"):
        hand_created[side] = build_hands_edit(
            arm, mapping, limb_created.get(f"arm_{side}", {}), side, settings
        )

    # 5. Face & Eye Aim + optional 2D Face Expression Board
    face_created = build_face_edit(arm, mapping, guides, spine_created, settings)
    face_board_created = build_face_board_edit(arm, spine_created, settings)

    # 6. Secondary Chain Macros
    sec_created = build_secondary_edit(arm, settings)

    bpy.ops.object.mode_set(mode="POSE")
    collections = _setup_bone_collections(arm, settings)

    # Assign original deform bones to DEF collection & mute pre-existing MMD IK constraints
    mapped_bone_set = set(mapping.values())
    muted_entries: List[List[str]] = []
    for pb in armature_obj.pose.bones:
        if pb.name in mapped_bone_set and not pb.name.startswith(("CTRL_", "MCH_")):
            collections[COL_DEF].assign(pb.bone)
            for c in pb.constraints:
                if c.name.startswith(ACR_CONSTRAINT_PREFIX) or c.mute:
                    continue
                if c.type == "IK" or c.name.startswith("mmd_ik_limit_override"):
                    c.mute = True
                    muted_entries.append([pb.name, c.name])
    settings.muted_constraints_json = json.dumps(muted_entries)

    # Wire pose constraints, drivers, properties, and widgets
    setup_spine_pose(armature_obj, mapping, spine_created, collections, settings)
    for side in ("l", "r"):
        setup_reverse_foot_pose(
            armature_obj, mapping, foot_created[side], collections,
            spine_created.get("root", "CTRL_Root"), side, settings
        )
    for ltype in ("arm", "leg"):
        for side in ("l", "r"):
            setup_limb_pose(
                armature_obj, ltype, side, mapping, limb_created[f"{ltype}_{side}"],
                spine_created, collections, settings
            )
    for side in ("l", "r"):
        setup_hands_pose(armature_obj, mapping, hand_created[side], collections, side, settings)
    # Wire Face Board FIRST so Fleshy Eyelids can skip already-driven Blink/Half-Lid blocks cleanly
    fb_wired = setup_face_board_pose(armature_obj, face_board_created, collections)
    setup_face_pose(armature_obj, mapping, face_created, spine_created, collections, settings)
    corr_wired = setup_correctives(armature_obj, mapping, settings)
    sec_stats = setup_secondary_pose(armature_obj, mapping, sec_created, collections, settings)
    # Enable lightweight real-time Wiggle physics automatically for VRM / rigs with no MMD rigid bodies
    settings.use_wiggle_physics = bool(
        settings.enable_physics_split
        and sec_stats.get("physics_driven", 0) == 0
        and len(settings.secondary_chains) > 0
    )

    # Restore saved widget transform overrides non-destructively
    restored_widgets = 0
    if settings.preserve_widget_edits:
        restored_widgets = restore_widget_overrides(armature_obj)

    # Embed standalone auto-registering N-panel UI script
    ui_script_name = ""
    if settings.embed_rig_ui:
        ui_script_name = generate_embedded_rig_ui(armature_obj)

    settings.is_generated = True
    bpy.context.view_layer.update()

    return {
        "mapped_bones": len(mapping),
        "secondary_stats": sec_stats,
        "face_board_wired": fb_wired,
        "correctives_wired": corr_wired,
        "restored_widgets": restored_widgets,
        "ui_script": ui_script_name,
        "floor_z": floor_z,
    }
