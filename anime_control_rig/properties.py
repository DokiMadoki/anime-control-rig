"""Blender PropertyGroups attached to bpy.types.Armature for non-destructive rig settings."""

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)

from .constants import SECONDARY_CATEGORIES


class ACR_BoneMappingItem(bpy.types.PropertyGroup):
    canonical_id: StringProperty(name="Canonical ID", default="")
    source_bone: StringProperty(name="Source Bone", default="")
    confidence: FloatProperty(name="Confidence", default=0.0, min=0.0, max=1.0)
    locked: BoolProperty(
        name="Lock",
        description="Lock this mapping so Auto-Map will not overwrite it",
        default=False,
    )


class ACR_SecondaryChainItem(bpy.types.PropertyGroup):
    name: StringProperty(name="Chain Name", default="")
    category: EnumProperty(
        name="Category",
        items=SECONDARY_CATEGORIES,
        default="accessories",
    )
    root_bone: StringProperty(name="Root Bone", default="")
    chain_bones_json: StringProperty(name="Chain Bones JSON", default="[]")
    control_mode: EnumProperty(
        name="Control Mode",
        items=[
            ("FK", "FK", "Individual FK controls along the chain"),
            ("FK_CURL", "FK + Curl", "FK controls plus a macro Chain Curl bone"),
            ("SPLINE_IK", "Spline IK", "Stretchable/smooth curve-guided chain"),
        ],
        default="FK",
    )
    has_physics: BoolProperty(name="Has Physics", default=False)
    enabled: BoolProperty(name="Enabled", default=True)


class ACR_Settings(bpy.types.PropertyGroup):
    source_type: EnumProperty(
        name="Source Format",
        items=[
            ("AUTO", "Auto Detect", "Automatically detect MMD, VRM, or Generic rig"),
            ("MMD", "MMD (.pmx/.pmd)", "Use MMD Japanese/English bone rules"),
            ("VRM", "VRM (0.x / 1.0)", "Use VRM humanoid bone rules"),
            ("GENERIC", "Generic", "Use general English humanoid naming rules"),
        ],
        default="AUTO",
    )
    detected_source: StringProperty(name="Detected Source", default="")
    is_generated: BoolProperty(name="Rig Generated", default=False)

    bone_mappings: CollectionProperty(type=ACR_BoneMappingItem)
    active_mapping_index: IntProperty(name="Active Mapping", default=0)

    secondary_chains: CollectionProperty(type=ACR_SecondaryChainItem)
    active_chain_index: IntProperty(name="Active Chain", default=0)

    # Feature Toggles
    enable_arm_ik: BoolProperty(name="Arm IK/FK", default=True)
    enable_leg_ik: BoolProperty(name="Leg IK/FK", default=True)
    enable_stretchy_ik: BoolProperty(name="Stretchy IK & Volume", default=True)
    enable_soft_ik: BoolProperty(name="Soft-IK Anti-Pop", default=True)
    enable_reverse_foot: BoolProperty(name="2-Stage Reverse Foot", default=True)
    enable_foot_bank: BoolProperty(name="Foot Bank & Swivel", default=True)
    enable_finger_macros: BoolProperty(name="Finger Curl Macros", default=True)
    enable_auto_clavicle: BoolProperty(name="Auto Clavicle", default=True)
    enable_eye_aim: BoolProperty(name="Eye Aim Target", default=True)
    enable_fleshy_eyelids: BoolProperty(name="Fleshy Eyelids", default=False)
    enable_space_switching: BoolProperty(name="Space Switching", default=True)
    enable_skirt_thigh_push: BoolProperty(name="Skirt Thigh Push", default=True)
    enable_physics_split: BoolProperty(name="Split Physics Groups", default=True)
    enable_face_board: BoolProperty(name="2D Face Expression Board", default=False)
    enable_correctives: BoolProperty(name="Corrective Drivers", default=True)

    # Hand Pose & Baking options
    hand_pose_side: EnumProperty(
        name="Hand Side",
        items=[("BOTH", "Both", "Apply to both hands"), ("L", "Left", "Left hand"), ("R", "Right", "Right hand")],
        default="BOTH",
    )
    hand_pose_intensity: FloatProperty(name="Intensity", default=1.0, min=0.0, max=1.5, subtype="FACTOR")
    bake_clear_def_keys: BoolProperty(
        name="Clear DEF Keys After Bake",
        description="Remove raw DEF bone keyframes after baking VMD/Action onto Control Rig",
        default=True,
    )

    default_ik_arms: BoolProperty(name="Default Arms to IK", default=True)
    default_ik_legs: BoolProperty(name="Default Legs to IK", default=True)
    preserve_widget_edits: BoolProperty(
        name="Preserve Widget Edits",
        description="Keep custom shape scale, translation, and rotation tweaks when regenerating",
        default=True,
    )
    embed_rig_ui: BoolProperty(
        name="Embed Standalone Rig UI",
        description="Create an auto-registering <Armature>_rig_ui.py script inside the .blend file",
        default=True,
    )

    # Fine-tuning UI toggles
    show_bone_mappings: BoolProperty(name="Show Bone Mapping", default=False)
    show_secondary_chains: BoolProperty(name="Show Secondary Chains", default=False)
    show_feature_toggles: BoolProperty(name="Show Feature Toggles", default=True)
    show_facial_sliders: BoolProperty(name="Show Facial & Visemes", default=True)
    show_hand_poses: BoolProperty(name="Show Hand Poses", default=True)
    show_outfit_toggles: BoolProperty(name="Show Outfit Toggles", default=True)

    # Serialized non-destructive metadata
    guides_json: StringProperty(name="Pivot Guides JSON", default="")
    widget_overrides_json: StringProperty(name="Widget Overrides JSON", default="")
    muted_constraints_json: StringProperty(name="Muted Original Constraints JSON", default="")
    hidden_collections_json: StringProperty(name="Hidden Original Collections JSON", default="")
    outfit_toggles_json: StringProperty(name="Outfit Toggles JSON", default="")
    validation_report: StringProperty(name="Validation Report", default="")
    validation_ok: BoolProperty(name="Validation Passed", default=False)
    floor_z: FloatProperty(name="Floor Z", default=0.0)
    physics_bones_count: IntProperty(name="Physics Bones Wired", default=0)
    use_wiggle_physics: BoolProperty(name="Use Real-Time Wiggle Physics", default=False)

    # Skit Performance Suite: Audio Lipsync
    lipsync_audio_path: StringProperty(
        name="Audio Clip",
        description="Dialogue audio file (.wav native; .mp3/.ogg/.m4a/.flac/.mp4 via ffmpeg)",
        default="",
        subtype="FILE_PATH",
    )
    lipsync_start_frame: IntProperty(name="Start Frame", default=1, min=1)
    lipsync_gain: FloatProperty(name="Gain", default=1.0, min=0.1, max=2.5)
    lipsync_threshold: FloatProperty(name="Silence Threshold", default=0.06, min=0.01, max=0.4)
    lipsync_smoothing: FloatProperty(name="Smoothing", default=0.35, min=0.0, max=0.85)
    lipsync_on_twos: BoolProperty(name="Anime On-Twos (Stepped)", default=False)
    lipsync_add_audio_strip: BoolProperty(name="Add Audio to Sequencer", default=True)

    # Skit Performance Suite: Auto-Blink
    blink_interval: FloatProperty(name="Interval (s)", default=3.2, min=0.8, max=10.0)
    blink_duration: IntProperty(name="Blink Frames", default=5, min=2, max=15)
    blink_double_chance: FloatProperty(name="Double-Blink Chance", default=0.18, min=0.0, max=0.8)
    blink_seed: IntProperty(name="Seed", default=42, min=0)

    # Skit Performance Suite: Micro-Idle
    idle_intensity: FloatProperty(name="Intensity", default=1.0, min=0.1, max=2.5)
    idle_breathing: BoolProperty(name="Breathing", default=True)
    idle_head_sway: BoolProperty(name="Head Sway", default=True)
    idle_eye_saccades: BoolProperty(name="Eye Saccades", default=True)
    idle_seed: IntProperty(name="Seed", default=42, min=0)


classes = (
    ACR_BoneMappingItem,
    ACR_SecondaryChainItem,
    ACR_Settings,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Armature.acr_settings = PointerProperty(type=ACR_Settings)


def unregister():
    if hasattr(bpy.types.Armature, "acr_settings"):
        del bpy.types.Armature.acr_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
