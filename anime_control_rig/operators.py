"""Blender Operators for mapping, guides, generation, snapping, baking, poses, shaders, and validation."""

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from .baking import bake_action_to_control_rig, bake_physics_to_keyframes, clear_physics_keyframes
from .constants import (
    PROP_PHYSICS_ACCESSORIES,
    PROP_PHYSICS_HAIR,
    PROP_PHYSICS_SKIRT_COAT,
)
from .guides import apply_guide_empties, create_guide_empties
from .hand_poses import apply_hand_pose, mirror_pose
from .mapper import auto_map_armature, translate_armature_jp_to_en
from .outfit_toggles import setup_outfit_toggles
from .rig_builder import build_control_rig, get_active_mapping_dict, teardown_control_rig
from .rig_ui_embed import generate_embedded_rig_ui
from .skit_tools import (
    apply_auto_blink_to_rig,
    apply_lipsync_to_rig,
    apply_micro_idle_to_rig,
    clear_auto_blink_keys,
    clear_lipsync_keys,
    clear_micro_idle_keys,
)
from .snapping import (
    get_space_prop_and_ctrl,
    snap_fk_to_ik,
    snap_fk_to_ik_range,
    snap_ik_to_fk,
    snap_ik_to_fk_range,
    snap_space_switch,
    snap_space_switch_range,
)
from .toon_shader import apply_anime_toon_shader
from .validator import validate_rig
from .widgets import rebuild_all_widgets


def _get_armature(context):
    obj = context.active_object
    if obj and obj.type == "ARMATURE":
        return obj
    return None


class ACR_OT_AutoMap(bpy.types.Operator):
    bl_idname = "acr.auto_map"
    bl_label = "Auto-Detect & Map"
    bl_description = "Detect MMD/VRM/Generic format and auto-map humanoid bones & secondary chains"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            self.report({"ERROR"}, "Select an Armature object first.")
            return {"CANCELLED"}
        detected, mapping, chains = auto_map_armature(arm)
        self.report({"INFO"}, f"Detected {detected}: mapped {len(mapping)} bones, {len(chains)} secondary chains.")
        return {"FINISHED"}


class ACR_OT_TranslateJP(bpy.types.Operator):
    bl_idname = "acr.translate_jp"
    bl_label = "Translate JP → EN"
    bl_description = "Safely translate Japanese bone names to English while preserving name_j & syncing weights"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            self.report({"ERROR"}, "Select an Armature object first.")
            return {"CANCELLED"}
        count = translate_armature_jp_to_en(arm)
        self.report({"INFO"}, f"Translated {count} Japanese bone name(s) to English.")
        return {"FINISHED"}


class ACR_OT_ShowGuides(bpy.types.Operator):
    bl_idname = "acr.show_guides"
    bl_label = "Show Pivot Guides"
    bl_description = "Spawn editable empties for heel, ball, toe-tip, bank, pole, and eye-aim pivots"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        mapping = get_active_mapping_dict(arm)
        if not mapping:
            auto_map_armature(arm)
            mapping = get_active_mapping_dict(arm)
        count = create_guide_empties(arm, mapping)
        self.report({"INFO"}, f"Created {count} guide empties in ACR_Guides. Move them, then click Apply Guides.")
        return {"FINISHED"}


class ACR_OT_ApplyGuides(bpy.types.Operator):
    bl_idname = "acr.apply_guides"
    bl_label = "Apply Guides"
    bl_description = "Save edited pivot guide positions back into the rig blueprint and clean up empties"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        count = apply_guide_empties(arm)
        self.report({"INFO"}, f"Saved {count} pivot guide(s). Regenerate Rig to apply changes.")
        return {"FINISHED"}


class ACR_OT_GenerateRig(bpy.types.Operator):
    bl_idname = "acr.generate_rig"
    bl_label = "Generate / Regenerate Control Rig"
    bl_description = "Build or non-destructively regenerate the control rig while preserving widget edits"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            self.report({"ERROR"}, "Select an Armature object first.")
            return {"CANCELLED"}
        try:
            info = build_control_rig(arm)
        except Exception as exc:
            self.report({"ERROR"}, f"Rig generation failed: {exc}")
            return {"CANCELLED"}
        ok, results = validate_rig(arm)
        status = "PASS" if ok else "ISSUES FOUND"
        self.report(
            {"INFO"} if ok else {"WARNING"},
            f"Control Rig ready ({info['mapped_bones']} bones, {info['face_board_wired']} face-board drivers) — Validator: {status}",
        )
        return {"FINISHED"}


class ACR_OT_RemoveRig(bpy.types.Operator):
    bl_idname = "acr.remove_rig"
    bl_label = "Remove Control Rig"
    bl_description = "Remove generated CTRL_/MCH_ bones and ACR constraints while keeping original deform bones"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        removed = teardown_control_rig(arm, snapshot_widgets=True)
        self.report({"INFO"}, f"Removed {removed} generated bone(s). Original rig preserved.")
        return {"FINISHED"}


class ACR_OT_ValidateRig(bpy.types.Operator):
    bl_idname = "acr.validate_rig"
    bl_label = "Run Rig Validator"
    bl_description = "Check rest-pose drift, pop, floor penetration, physics defaults, root move, and drivers"
    bl_options = {"REGISTER"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        ok, results = validate_rig(arm)
        self.report({"INFO"} if ok else {"WARNING"}, f"Validation {'PASSED' if ok else 'HAS FAILURES'} ({len(results)} checks).")
        return {"FINISHED"}


class ACR_OT_ResetWidgets(bpy.types.Operator):
    bl_idname = "acr.reset_widgets"
    bl_label = "Reset Widgets"
    bl_description = "Clear saved widget transform tweaks and rebuild all controller shapes to defaults"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        arm.data.acr_settings.widget_overrides_json = ""
        teardown_control_rig(arm, snapshot_widgets=False)
        rebuild_all_widgets()
        info = build_control_rig(arm)
        validate_rig(arm)
        self.report({"INFO"}, f"Reset widgets and rebuilt rig ({info['mapped_bones']} bones).")
        return {"FINISHED"}


class ACR_OT_SnapIKFK(bpy.types.Operator):
    bl_idname = "acr.snap_ik_fk"
    bl_label = "Snap IK / FK"
    bl_options = {"REGISTER", "UNDO"}

    limb_type: EnumProperty(items=[("arm", "Arm", ""), ("leg", "Leg", "")], default="arm")
    side: EnumProperty(items=[("l", "Left", ""), ("r", "Right", "")], default="l")
    direction: EnumProperty(items=[("FK_TO_IK", "FK → IK", ""), ("IK_TO_FK", "IK → FK", "")], default="IK_TO_FK")
    bake_range: BoolProperty(default=False)

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        if self.bake_range:
            s, e = context.scene.frame_start, context.scene.frame_end
            count = snap_fk_to_ik_range(arm, self.limb_type, self.side, s, e) if self.direction == "FK_TO_IK" else snap_ik_to_fk_range(arm, self.limb_type, self.side, s, e)
            self.report({"INFO"}, f"Baked {self.direction} across {count} frames.")
            return {"FINISHED"}
        ok = snap_fk_to_ik(arm, self.limb_type, self.side) if self.direction == "FK_TO_IK" else snap_ik_to_fk(arm, self.limb_type, self.side)
        if not ok:
            self.report({"WARNING"}, f"Could not snap {self.limb_type}.{self.side.upper()} (missing bones).")
            return {"CANCELLED"}
        return {"FINISHED"}


class ACR_OT_SnapSpace(bpy.types.Operator):
    bl_idname = "acr.snap_space"
    bl_label = "Switch Space (Zero-Pop)"
    bl_options = {"REGISTER", "UNDO"}

    target_key: StringProperty(default="HAND_L")
    space_value: IntProperty(default=1)
    bake_range: BoolProperty(default=False)

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        ctrl_name, prop_name = get_space_prop_and_ctrl(self.target_key)
        if not ctrl_name:
            return {"CANCELLED"}
        if self.bake_range:
            s, e = context.scene.frame_start, context.scene.frame_end
            count = snap_space_switch_range(arm, ctrl_name, prop_name, self.space_value, s, e)
            self.report({"INFO"}, f"Baked space switch across {count} frames.")
            return {"FINISHED"}
        if not snap_space_switch(arm, ctrl_name, prop_name, self.space_value):
            self.report({"WARNING"}, "Space switch failed (control or property missing).")
            return {"CANCELLED"}
        return {"FINISHED"}


class ACR_OT_SetPhysicsMode(bpy.types.Operator):
    bl_idname = "acr.set_physics_mode"
    bl_label = "Set Physics Mode"
    bl_options = {"REGISTER", "UNDO"}

    mode: FloatProperty(default=0.0, min=0.0, max=1.0)

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        for key in (PROP_PHYSICS_HAIR, PROP_PHYSICS_SKIRT_COAT, PROP_PHYSICS_ACCESSORIES):
            if key in arm:
                arm[key] = self.mode
        arm.update_tag()
        context.view_layer.update()
        return {"FINISHED"}


class ACR_OT_ApplyHandPose(bpy.types.Operator):
    bl_idname = "acr.apply_hand_pose"
    bl_label = "Apply Hand Pose"
    bl_options = {"REGISTER", "UNDO"}

    preset_id: StringProperty(default="RELAX")

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        s = arm.data.acr_settings
        n = apply_hand_pose(arm, s.hand_pose_side, self.preset_id, s.hand_pose_intensity)
        self.report({"INFO"}, f"Applied {self.preset_id} hand pose ({n} finger controls).")
        return {"FINISHED"}


class ACR_OT_MirrorPose(bpy.types.Operator):
    bl_idname = "acr.mirror_pose"
    bl_label = "Mirror Pose"
    bl_options = {"REGISTER", "UNDO"}

    mode: EnumProperty(
        items=[("FLIP", "Flip L↔R", ""), ("L_TO_R", "Copy L→R", ""), ("R_TO_L", "Copy R→L", "")],
        default="FLIP",
    )

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        n = mirror_pose(arm, self.mode)
        self.report({"INFO"}, f"Mirrored pose ({self.mode}) across {n} controls.")
        return {"FINISHED"}


class ACR_OT_BakeActionToRig(bpy.types.Operator):
    bl_idname = "acr.bake_action_to_rig"
    bl_label = "Bake VMD / Action → Control Rig"
    bl_description = "Transfer imported VMD/mocap DEF bone keyframes onto editable CTRL_* controls"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        s = context.scene.frame_start
        e = context.scene.frame_end
        info = bake_action_to_control_rig(arm, s, e, clear_def_keys=arm.data.acr_settings.bake_clear_def_keys)
        self.report({"INFO"}, f"Baked {info['frames']} frames onto {info['controls_keyed']} controls (cleared {info['removed_fcurves']} DEF curves).")
        return {"FINISHED"}


class ACR_OT_BakePhysics(bpy.types.Operator):
    bl_idname = "acr.bake_physics"
    bl_label = "Bake Physics to Keyframes"
    bl_description = "Simulate hair/skirt/accessory physics across timeline range and bake onto bones"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        info = bake_physics_to_keyframes(arm, context.scene.frame_start, context.scene.frame_end)
        self.report({"INFO"}, f"Baked {info['bones']} physics bones over {info['frames']} frames (switched to Pose Mode).")
        return {"FINISHED"}


class ACR_OT_ClearPhysicsKeys(bpy.types.Operator):
    bl_idname = "acr.clear_physics_keys"
    bl_label = "Clear Physics Keys"
    bl_description = "Remove baked keyframes from secondary physics bones"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        removed = clear_physics_keyframes(arm)
        self.report({"INFO"}, f"Cleared {removed} physics fcurve(s).")
        return {"FINISHED"}


class ACR_OT_SetupOutfitToggles(bpy.types.Operator):
    bl_idname = "acr.setup_outfit_toggles"
    bl_label = "Auto-Detect Outfit Toggles"
    bl_description = "Scan materials & prop meshes to create Boolean Hide_* toggles (Coat, Hat, Glasses, etc.)"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        info = setup_outfit_toggles(arm)
        if arm.data.acr_settings.embed_rig_ui:
            generate_embedded_rig_ui(arm)
        self.report({"INFO"}, f"Created {info['toggles']} outfit toggle(s) ({info['materials']} mats, {info['objects']} meshes).")
        return {"FINISHED"}


class ACR_OT_ApplyToonShader(bpy.types.Operator):
    bl_idname = "acr.apply_toon_shader"
    bl_label = "Apply Anime Toon Eevee Shader"
    bl_description = "Convert character materials to a crisp shared Anime/Toon Eevee cel shader"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        info = apply_anime_toon_shader(arm)
        self.report({"INFO"}, f"Applied {info['node_group']} to {info['materials_converted']} material(s).")
        return {"FINISHED"}


class ACR_OT_ResetPose(bpy.types.Operator):
    bl_idname = "acr.reset_pose"
    bl_label = "Reset Pose"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        for pb in arm.pose.bones:
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        arm.update_tag()
        context.view_layer.update()
        return {"FINISHED"}


class ACR_OT_ResetExpressions(bpy.types.Operator):
    bl_idname = "acr.reset_expressions"
    bl_label = "Reset Expressions"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        for obj in bpy.data.objects:
            if obj.type != "MESH" or not obj.data.shape_keys:
                continue
            if obj.parent == arm or any(m.type == "ARMATURE" and m.object == arm for m in obj.modifiers):
                for kb in obj.data.shape_keys.key_blocks:
                    if kb.name != "Basis":
                        kb.value = 0.0
        for pb in arm.pose.bones:
            if pb.name.startswith("CTRL_Expr_"):
                pb.location = (0.0, 0.0, 0.0)
        return {"FINISHED"}


class ACR_OT_GenerateLipsync(bpy.types.Operator):
    bl_idname = "acr.generate_lipsync"
    bl_label = "Generate Lipsync"
    bl_description = "Analyze dialogue audio and keyframe A/I/U/E/O shape keys on the character"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        s = arm.data.acr_settings
        try:
            info = apply_lipsync_to_rig(
                arm,
                context.scene,
                filepath=s.lipsync_audio_path,
                start_frame=s.lipsync_start_frame,
                gain=s.lipsync_gain,
                threshold=s.lipsync_threshold,
                smoothing=s.lipsync_smoothing,
                on_twos=s.lipsync_on_twos,
                add_audio_strip=s.lipsync_add_audio_strip,
            )
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        v_list = ", ".join(info["visemes"].keys())
        self.report(
            {"INFO"},
            f"Lipsync: {info['frames']} frames ({v_list}) across {info['meshes']} mesh(es), {info['keyframes']} keys.",
        )
        return {"FINISHED"}


class ACR_OT_ClearLipsync(bpy.types.Operator):
    bl_idname = "acr.clear_lipsync"
    bl_label = "Clear Lipsync"
    bl_description = "Remove keyframes from matched A/I/U/E/O viseme shape keys"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        removed = clear_lipsync_keys(arm)
        self.report({"INFO"}, f"Cleared {removed} lipsync fcurve(s).")
        return {"FINISHED"}


class ACR_OT_GenerateAutoBlink(bpy.types.Operator):
    bl_idname = "acr.generate_auto_blink"
    bl_label = "Generate Auto-Blink"
    bl_description = "Generate natural asymmetric anime blinks across the timeline range"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        s = arm.data.acr_settings
        fps = float(context.scene.render.fps) / max(1e-6, float(context.scene.render.fps_base))
        try:
            info = apply_auto_blink_to_rig(
                arm,
                frame_start=context.scene.frame_start,
                frame_end=context.scene.frame_end,
                fps=fps,
                interval_sec=s.blink_interval,
                duration_frames=s.blink_duration,
                double_blink_chance=s.blink_double_chance,
                seed=s.blink_seed,
            )
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Auto-Blink: {info['blinks']} blink(s) on '{info['morph']}' ({info['meshes']} mesh(es)).")
        return {"FINISHED"}


class ACR_OT_ClearAutoBlink(bpy.types.Operator):
    bl_idname = "acr.clear_auto_blink"
    bl_label = "Clear Blink"
    bl_description = "Remove keyframes from the matched blink shape key"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        removed = clear_auto_blink_keys(arm)
        self.report({"INFO"}, f"Cleared {removed} blink fcurve(s).")
        return {"FINISHED"}


class ACR_OT_GenerateMicroIdle(bpy.types.Operator):
    bl_idname = "acr.generate_micro_idle"
    bl_label = "Generate Micro-Idle"
    bl_description = "Add subtle breathing, head sway, and eye saccade keyframes across the timeline"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        s = arm.data.acr_settings
        fps = float(context.scene.render.fps) / max(1e-6, float(context.scene.render.fps_base))
        try:
            info = apply_micro_idle_to_rig(
                arm,
                frame_start=context.scene.frame_start,
                frame_end=context.scene.frame_end,
                fps=fps,
                intensity=s.idle_intensity,
                breathing=s.idle_breathing,
                head_sway=s.idle_head_sway,
                eye_saccades=s.idle_eye_saccades,
                seed=s.idle_seed,
            )
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Micro-Idle: keyed {info['bones']} controls ({info['keyframes']} keys).")
        return {"FINISHED"}


class ACR_OT_ClearMicroIdle(bpy.types.Operator):
    bl_idname = "acr.clear_micro_idle"
    bl_label = "Clear Idle"
    bl_description = "Remove micro-idle keyframes from chest, neck, head, shoulders, and eye target"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        arm = _get_armature(context)
        if not arm:
            return {"CANCELLED"}
        removed = clear_micro_idle_keys(arm)
        self.report({"INFO"}, f"Cleared {removed} micro-idle fcurve(s).")
        return {"FINISHED"}


classes = (
    ACR_OT_AutoMap,
    ACR_OT_TranslateJP,
    ACR_OT_ShowGuides,
    ACR_OT_ApplyGuides,
    ACR_OT_GenerateRig,
    ACR_OT_RemoveRig,
    ACR_OT_ValidateRig,
    ACR_OT_ResetWidgets,
    ACR_OT_SnapIKFK,
    ACR_OT_SnapSpace,
    ACR_OT_SetPhysicsMode,
    ACR_OT_ApplyHandPose,
    ACR_OT_MirrorPose,
    ACR_OT_BakeActionToRig,
    ACR_OT_BakePhysics,
    ACR_OT_ClearPhysicsKeys,
    ACR_OT_SetupOutfitToggles,
    ACR_OT_ApplyToonShader,
    ACR_OT_ResetPose,
    ACR_OT_ResetExpressions,
    ACR_OT_GenerateLipsync,
    ACR_OT_ClearLipsync,
    ACR_OT_GenerateAutoBlink,
    ACR_OT_ClearAutoBlink,
    ACR_OT_GenerateMicroIdle,
    ACR_OT_ClearMicroIdle,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
