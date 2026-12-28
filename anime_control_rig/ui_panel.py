"""N-Panel UI ('Anime Rig' tab): Setup & Fine-Tune, Animator Controls, and Tools & Pipeline."""

import json
import bpy

from .constants import (
    ALL_BONE_COLLECTIONS,
    COL_DEF,
    COL_MCH,
    HAND_SPACE_ITEMS,
    PROP_EYE_AIM_TRACK,
    PROP_EYE_SPACE,
    PROP_FLESHY_EYELIDS,
    PROP_HAND_SPACE_L,
    PROP_HAND_SPACE_R,
    PROP_HEAD_FOLLOW,
    PROP_IK_ARM_L,
    PROP_IK_ARM_R,
    PROP_IK_LEG_L,
    PROP_IK_LEG_R,
    PROP_PHYSICS_ACCESSORIES,
    PROP_PHYSICS_HAIR,
    PROP_PHYSICS_SKIRT_COAT,
    PROP_SKIRT_PUSH,
    PROP_SOFT_IK_ARM_L,
    PROP_SOFT_IK_ARM_R,
    PROP_SOFT_IK_LEG_L,
    PROP_SOFT_IK_LEG_R,
    PROP_STRETCH_ARM_L,
    PROP_STRETCH_ARM_R,
    PROP_STRETCH_LEG_L,
    PROP_STRETCH_LEG_R,
    SHAPE_KEY_GROUPS,
)
from .hand_poses import HAND_POSE_ITEMS
from .mapper import format_morph_label


class ACR_UL_BoneMappings(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.label(text=item.canonical_id, icon="BONE_DATA")
        row.prop_search(item, "source_bone", data, "bones", text="")
        row.prop(item, "locked", text="", icon="LOCKED" if item.locked else "UNLOCKED")


class ACR_UL_SecondaryChains(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        row = layout.row(align=True)
        row.prop(item, "enabled", text="")
        row.label(text=item.name, icon="FORCE_CURVE" if item.has_physics else "BONE_DATA")
        row.prop(item, "category", text="")
        row.prop(item, "control_mode", text="")


class ACR_PT_SetupPanel(bpy.types.Panel):
    bl_label = "Setup & Fine-Tune"
    bl_idname = "VIEW3D_PT_acr_setup"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Anime Rig"

    @classmethod
    def poll(cls, context):
        return context.active_object is not None and context.active_object.type == "ARMATURE"

    def draw(self, context):
        layout = self.layout
        arm = context.active_object
        settings = arm.data.acr_settings

        box = layout.box()
        box.prop(settings, "source_type", text="Source")
        if settings.detected_source:
            box.label(text=f"Detected: {settings.detected_source}", icon="CHECKMARK")
        row = box.row(align=True)
        row.operator("acr.auto_map", icon="VIEWZOOM")
        row.operator("acr.translate_jp", icon="FILE_TEXT")

        gbox = layout.box()
        gbox.label(text="Pivot Guides (Heel / Ball / Pole / Eye)", icon="EMPTY_AXIS")
        grow = gbox.row(align=True)
        grow.operator("acr.show_guides", icon="ADD")
        grow.operator("acr.apply_guides", icon="CHECKMARK")

        mbox = layout.box()
        mbox.prop(
            settings, "show_bone_mappings",
            text=f"Bone Mapping ({len(settings.bone_mappings)})",
            icon="TRIA_DOWN" if settings.show_bone_mappings else "TRIA_RIGHT",
            emboss=False,
        )
        if settings.show_bone_mappings:
            mbox.template_list("ACR_UL_BoneMappings", "", settings, "bone_mappings", settings, "active_mapping_index", rows=6)

        sbox = layout.box()
        sbox.prop(
            settings, "show_secondary_chains",
            text=f"Secondary Chains ({len(settings.secondary_chains)})",
            icon="TRIA_DOWN" if settings.show_secondary_chains else "TRIA_RIGHT",
            emboss=False,
        )
        if settings.show_secondary_chains:
            sbox.template_list("ACR_UL_SecondaryChains", "", settings, "secondary_chains", settings, "active_chain_index", rows=4)

        fbox = layout.box()
        fbox.prop(
            settings, "show_feature_toggles",
            text="Rig Features",
            icon="TRIA_DOWN" if settings.show_feature_toggles else "TRIA_RIGHT",
            emboss=False,
        )
        if settings.show_feature_toggles:
            col = fbox.column(align=True)
            col.prop(settings, "enable_arm_ik")
            col.prop(settings, "enable_leg_ik")
            col.prop(settings, "enable_stretchy_ik")
            col.prop(settings, "enable_soft_ik")
            col.prop(settings, "enable_reverse_foot")
            col.prop(settings, "enable_foot_bank")
            col.prop(settings, "enable_finger_macros")
            col.prop(settings, "enable_auto_clavicle")
            col.prop(settings, "enable_eye_aim")
            col.prop(settings, "enable_face_board")
            col.prop(settings, "enable_fleshy_eyelids")
            col.prop(settings, "enable_correctives")
            col.prop(settings, "enable_space_switching")
            col.prop(settings, "enable_skirt_thigh_push")
            col.prop(settings, "enable_physics_split")
            col.separator()
            col.prop(settings, "default_ik_arms")
            col.prop(settings, "default_ik_legs")
            col.prop(settings, "preserve_widget_edits")
            col.prop(settings, "embed_rig_ui")

        col = layout.column(align=True)
        col.scale_y = 1.3
        col.operator("acr.generate_rig", icon="ARMATURE_DATA")
        rrow = layout.row(align=True)
        rrow.operator("acr.validate_rig", icon="CHECKBOX_HLT")
        rrow.operator("acr.reset_widgets", icon="MESH_CIRCLE")
        rrow.operator("acr.remove_rig", icon="TRASH")

        if settings.validation_report:
            vbox = layout.box()
            vbox.label(
                text="Validator: PASS" if settings.validation_ok else "Validator: CHECK ISSUES",
                icon="CHECKMARK" if settings.validation_ok else "ERROR",
            )
            for line in settings.validation_report.splitlines():
                vbox.label(text=line)


class ACR_PT_AnimatorPanel(bpy.types.Panel):
    bl_label = "Animator Controls"
    bl_idname = "VIEW3D_PT_acr_animator"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Anime Rig"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "ARMATURE" and obj.data.acr_settings.is_generated

    def draw(self, context):
        layout = self.layout
        arm = context.active_object
        settings = arm.data.acr_settings

        # Quick Resets & Mirror Pose
        row = layout.row(align=True)
        row.operator("acr.reset_pose", icon="LOOP_BACK")
        row.operator("acr.reset_expressions", icon="MONKEY")
        mrow = layout.row(align=True)
        for mode, lbl in (("FLIP", "Flip L↔R"), ("L_TO_R", "L → R"), ("R_TO_L", "R → L")):
            op = mrow.operator("acr.mirror_pose", text=lbl, icon="MOD_MIRROR" if mode == "FLIP" else "NONE")
            op.mode = mode

        # IK / FK + Single-Frame & Range Snap
        box = layout.box()
        box.label(text="IK / FK Switches & Snap", icon="CON_KINEMATIC")
        for label, ltype, side, prop in (
            ("Arm L", "arm", "l", PROP_IK_ARM_L),
            ("Arm R", "arm", "r", PROP_IK_ARM_R),
            ("Leg L", "leg", "l", PROP_IK_LEG_L),
            ("Leg R", "leg", "r", PROP_IK_LEG_R),
        ):
            if prop not in arm:
                continue
            r = box.row(align=True)
            r.prop(arm, f'["{prop}"]', text=label, slider=True)
            op1 = r.operator("acr.snap_ik_fk", text="FK→IK")
            op1.limb_type, op1.side, op1.direction, op1.bake_range = ltype, side, "FK_TO_IK", False
            op2 = r.operator("acr.snap_ik_fk", text="IK→FK")
            op2.limb_type, op2.side, op2.direction, op2.bake_range = ltype, side, "IK_TO_FK", False

        # Hand Pose Presets
        hbox = layout.box()
        hbox.prop(
            settings, "show_hand_poses",
            text="Hand Pose Presets",
            icon="TRIA_DOWN" if settings.show_hand_poses else "TRIA_RIGHT",
            emboss=False,
        )
        if settings.show_hand_poses:
            hrow = hbox.row(align=True)
            hrow.prop(settings, "hand_pose_side", text="")
            hrow.prop(settings, "hand_pose_intensity", slider=True)
            hgrid = hbox.grid_flow(columns=3, align=True)
            for pid, plbl in HAND_POSE_ITEMS:
                op = hgrid.operator("acr.apply_hand_pose", text=plbl)
                op.preset_id = pid

        # Space Switching (Zero-Pop)
        if PROP_HAND_SPACE_L in arm or PROP_HAND_SPACE_R in arm:
            sbox = layout.box()
            sbox.label(text="Space Switching (Zero-Pop)", icon="ORIENTATION_GIMBAL")
            for label, tkey, prop in (("Hand L", "HAND_L", PROP_HAND_SPACE_L), ("Hand R", "HAND_R", PROP_HAND_SPACE_R)):
                if prop not in arm:
                    continue
                sbox.label(text=label)
                grid = sbox.grid_flow(columns=3, align=True)
                for _id, sname, idx in HAND_SPACE_ITEMS:
                    op = grid.operator("acr.snap_space", text=sname, depress=(int(arm[prop]) == idx))
                    op.target_key = tkey
                    op.space_value = idx
                    op.bake_range = False

        # Head, Eyes, Soft-IK & Stretch
        ebox = layout.box()
        ebox.label(text="Head, Eyes, Soft-IK & Stretch", icon="VIEW_CAMERA")
        for label, prop in (
            ("Head Follow", PROP_HEAD_FOLLOW),
            ("Eye Aim Track", PROP_EYE_AIM_TRACK),
            ("Eye Space (0=Head, 1=World)", PROP_EYE_SPACE),
            ("Fleshy Eyelids", PROP_FLESHY_EYELIDS),
            ("Skirt Thigh Push", PROP_SKIRT_PUSH),
            ("Soft IK Arm L", PROP_SOFT_IK_ARM_L),
            ("Soft IK Arm R", PROP_SOFT_IK_ARM_R),
            ("Soft IK Leg L", PROP_SOFT_IK_LEG_L),
            ("Soft IK Leg R", PROP_SOFT_IK_LEG_R),
            ("Stretch Arm L", PROP_STRETCH_ARM_L),
            ("Stretch Arm R", PROP_STRETCH_ARM_R),
            ("Stretch Leg L", PROP_STRETCH_LEG_L),
            ("Stretch Leg R", PROP_STRETCH_LEG_R),
        ):
            if prop in arm:
                ebox.prop(arm, f'["{prop}"]', text=label, slider=True)

        # Physics Split & Bake
        pbox = layout.box()
        pcount = settings.physics_bones_count
        p_label = f"Hair & Clothes Physics ({pcount} bones)" if pcount else (
            "Wiggle Physics (VRM/Real-Time)" if settings.use_wiggle_physics else "Hair & Clothes Physics (0 wired)"
        )
        pbox.label(text=p_label, icon="PHYSICS")
        prow = pbox.row(align=True)
        op_off = prow.operator("acr.set_physics_mode", text="Pose Mode (Off)")
        op_off.mode = 0.0
        op_on = prow.operator("acr.set_physics_mode", text="Sim Mode (On)")
        op_on.mode = 1.0
        for label, prop in (
            ("Hair", PROP_PHYSICS_HAIR),
            ("Skirt & Coat", PROP_PHYSICS_SKIRT_COAT),
            ("Accessories", PROP_PHYSICS_ACCESSORIES),
        ):
            if prop in arm:
                pbox.prop(arm, f'["{prop}"]', text=label, slider=True)
        brow = pbox.row(align=True)
        brow.operator("acr.bake_physics", text="Bake Keys", icon="KEYTYPE_KEYFRAME_VEC")
        brow.operator("acr.clear_physics_keys", text="Clear Keys", icon="TRASH")

        # Outfit Boolean Toggles
        try:
            outfit_keys = json.loads(settings.outfit_toggles_json) if settings.outfit_toggles_json else []
        except (ValueError, TypeError):
            outfit_keys = []
        active_toggles = [k for k in outfit_keys if k in arm]
        if active_toggles:
            obox = layout.box()
            obox.prop(
                settings, "show_outfit_toggles",
                text=f"Outfit Toggles ({len(active_toggles)})",
                icon="TRIA_DOWN" if settings.show_outfit_toggles else "TRIA_RIGHT",
                emboss=False,
            )
            if settings.show_outfit_toggles:
                ogrid = obox.grid_flow(columns=2, align=True)
                for tk in active_toggles:
                    ogrid.prop(arm, f'["{tk}"]', text=tk.replace("Hide_", "Hide "), toggle=True)

        # Bone Collections Grid (show only ACR collections)
        cbox = layout.box()
        cbox.label(text="Bone Collections", icon="OUTLINER_OB_ARMATURE")
        grid = cbox.grid_flow(columns=2, align=True)
        for cname in ALL_BONE_COLLECTIONS:
            if cname in (COL_MCH, COL_DEF):
                continue
            col = arm.data.collections.get(cname)
            if col is not None:
                grid.prop(col, "is_visible", text=col.name, toggle=True)

        # Collapsible Facial & Viseme Sliders (bilingual English (日本語))
        fbox = layout.box()
        fbox.prop(
            settings, "show_facial_sliders",
            text="Facial & Visemes",
            icon="TRIA_DOWN" if settings.show_facial_sliders else "TRIA_RIGHT",
            emboss=False,
        )
        if settings.show_facial_sliders:
            for obj in bpy.data.objects:
                if obj.type != "MESH" or not obj.data.shape_keys:
                    continue
                if not (obj.parent == arm or any(m.type == "ARMATURE" and m.object == arm for m in obj.modifiers)):
                    continue
                kbs = [kb for kb in obj.data.shape_keys.key_blocks if kb.name != "Basis"]
                if not kbs:
                    continue
                buckets = {gname: [] for gname, _ in SHAPE_KEY_GROUPS}
                buckets["Other"] = []
                for kb in kbs:
                    low = kb.name.lower()
                    placed = False
                    for gname, prefixes in SHAPE_KEY_GROUPS:
                        if any(low.startswith(p) for p in prefixes):
                            buckets[gname].append(kb)
                            placed = True
                            break
                    if not placed:
                        buckets["Other"].append(kb)
                for gname, items in buckets.items():
                    if not items:
                        continue
                    fbox.label(text=f"{gname} ({len(items)})")
                    for kb in items[:24]:
                        fbox.prop(kb, "value", text=format_morph_label(kb.name), slider=True)


class ACR_PT_ToolsPanel(bpy.types.Panel):
    bl_label = "Tools & Pipeline"
    bl_idname = "VIEW3D_PT_acr_tools"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Anime Rig"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "ARMATURE" and obj.data.acr_settings.is_generated

    def draw(self, context):
        layout = self.layout
        arm = context.active_object
        settings = arm.data.acr_settings

        # VMD / Mocap Baking
        bbox = layout.box()
        bbox.label(text="VMD / Action → Control Rig", icon="ACTION")
        bbox.prop(settings, "bake_clear_def_keys")
        bbox.operator("acr.bake_action_to_rig", icon="REC")

        # Range IK/FK Bake
        rbox = layout.box()
        rbox.label(text="Bake IK/FK (Scene Range)", icon="KEYTYPE_KEYFRAME_VEC")
        for lbl, ltype, side in (("Arm L", "arm", "l"), ("Arm R", "arm", "r"), ("Leg L", "leg", "l"), ("Leg R", "leg", "r")):
            row = rbox.row(align=True)
            row.label(text=lbl)
            op1 = row.operator("acr.snap_ik_fk", text="FK→IK")
            op1.limb_type, op1.side, op1.direction, op1.bake_range = ltype, side, "FK_TO_IK", True
            op2 = row.operator("acr.snap_ik_fk", text="IK→FK")
            op2.limb_type, op2.side, op2.direction, op2.bake_range = ltype, side, "IK_TO_FK", True

        # Outfit Toggles & Toon Shader
        pbox = layout.box()
        pbox.label(text="Lookdev & Outfit", icon="SHADING_RENDERED")
        pbox.operator("acr.setup_outfit_toggles", icon="HIDE_OFF")
        pbox.operator("acr.apply_toon_shader", icon="MATERIAL")


class ACR_PT_SkitPanel(bpy.types.Panel):
    bl_label = "Skit Performance"
    bl_idname = "VIEW3D_PT_acr_skit"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Anime Rig"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "ARMATURE" and obj.data.acr_settings.is_generated

    def draw(self, context):
        layout = self.layout
        arm = context.active_object
        settings = arm.data.acr_settings

        # 1. Audio Lipsync
        lbox = layout.box()
        lbox.label(text="Audio Lipsync (A/I/U/E/O)", icon="SPEAKER")
        lbox.prop(settings, "lipsync_audio_path", text="")
        col = lbox.column(align=True)
        col.prop(settings, "lipsync_start_frame")
        col.prop(settings, "lipsync_gain", slider=True)
        col.prop(settings, "lipsync_threshold", slider=True)
        col.prop(settings, "lipsync_smoothing", slider=True)
        lrow = lbox.row(align=True)
        lrow.prop(settings, "lipsync_on_twos", text="On Twos")
        lrow.prop(settings, "lipsync_add_audio_strip", text="Add to VSE")
        lbtns = lbox.row(align=True)
        lbtns.operator("acr.generate_lipsync", icon="PLAY_SOUND")
        lbtns.operator("acr.clear_lipsync", text="Clear", icon="TRASH")

        # 2. Auto-Blink
        bbox = layout.box()
        bbox.label(text="Auto-Blink", icon="HIDE_OFF")
        bcol = bbox.column(align=True)
        bcol.prop(settings, "blink_interval")
        bcol.prop(settings, "blink_duration")
        bcol.prop(settings, "blink_double_chance", slider=True)
        bcol.prop(settings, "blink_seed")
        bbtns = bbox.row(align=True)
        bbtns.operator("acr.generate_auto_blink", icon="KEYTYPE_KEYFRAME_VEC")
        bbtns.operator("acr.clear_auto_blink", text="Clear", icon="TRASH")

        # 3. Micro-Idle (Breathing, Head Sway & Eye Saccades)
        ibox = layout.box()
        ibox.label(text="Micro-Idle (Alive Layer)", icon="ANIM")
        ibox.prop(settings, "idle_intensity", slider=True)
        irow = ibox.row(align=True)
        irow.prop(settings, "idle_breathing", text="Breath")
        irow.prop(settings, "idle_head_sway", text="Head")
        irow.prop(settings, "idle_eye_saccades", text="Eyes")
        ibox.prop(settings, "idle_seed")
        ibtns = ibox.row(align=True)
        ibtns.operator("acr.generate_micro_idle", icon="FORCE_WIND")
        ibtns.operator("acr.clear_micro_idle", text="Clear", icon="TRASH")


classes = (
    ACR_UL_BoneMappings,
    ACR_UL_SecondaryChains,
    ACR_PT_SetupPanel,
    ACR_PT_AnimatorPanel,
    ACR_PT_SkitPanel,
    ACR_PT_ToolsPanel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
