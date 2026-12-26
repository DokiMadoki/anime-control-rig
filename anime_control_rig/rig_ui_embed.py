"""Generates a standalone full-parity N-panel rig UI text datablock inside the .blend."""

from __future__ import annotations

import json

_TEMPLATE = '''"""Standalone Anime Control Rig v0.2 UI for {arm_name}."""

import json
import bpy

RIG_NAME = {arm_name_repr}
MORPH_LABELS = {morph_labels_repr}
OUTFIT_TOGGLES = {outfit_toggles_repr}


def _get_rig(context):
    obj = context.active_object
    if obj and obj.type == "ARMATURE" and obj.name == RIG_NAME:
        return obj
    return bpy.data.objects.get(RIG_NAME)


def _morph_label(name):
    return MORPH_LABELS.get(name, name)


def _set_world_mat(rig, pb, world_mat):
    pb.matrix = rig.matrix_world.inverted() @ world_mat


class ACR_UI_OT_ResetPose(bpy.types.Operator):
    bl_idname = "acr_ui.reset_pose"
    bl_label = "Reset Pose"
    bl_options = {{"REGISTER", "UNDO"}}

    def execute(self, context):
        rig = _get_rig(context)
        if not rig:
            return {{"CANCELLED"}}
        for pb in rig.pose.bones:
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        rig.update_tag()
        context.view_layer.update()
        return {{"FINISHED"}}


class ACR_UI_OT_ResetExpressions(bpy.types.Operator):
    bl_idname = "acr_ui.reset_expressions"
    bl_label = "Reset Expressions"
    bl_options = {{"REGISTER", "UNDO"}}

    def execute(self, context):
        rig = _get_rig(context)
        if not rig:
            return {{"CANCELLED"}}
        for obj in bpy.data.objects:
            if obj.type == "MESH" and obj.data.shape_keys and (obj.parent == rig or any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers)):
                for kb in obj.data.shape_keys.key_blocks:
                    if kb.name != "Basis":
                        kb.value = 0.0
        for pb in rig.pose.bones:
            if pb.name.startswith("CTRL_Expr_"):
                pb.location = (0.0, 0.0, 0.0)
        return {{"FINISHED"}}


class ACR_UI_OT_SetPhysics(bpy.types.Operator):
    bl_idname = "acr_ui.set_physics"
    bl_label = "Set Physics Mode"
    mode: bpy.props.FloatProperty(default=0.0)

    def execute(self, context):
        rig = _get_rig(context)
        if not rig:
            return {{"CANCELLED"}}
        for key in ("Physics_Hair", "Physics_Skirt_Coat", "Physics_Accessories"):
            if key in rig:
                rig[key] = self.mode
        rig.update_tag()
        context.view_layer.update()
        return {{"FINISHED"}}


class ACR_UI_OT_SnapSpace(bpy.types.Operator):
    bl_idname = "acr_ui.snap_space"
    bl_label = "Switch Space"
    bl_options = {{"REGISTER", "UNDO"}}
    ctrl_name: bpy.props.StringProperty()
    prop_name: bpy.props.StringProperty()
    space_val: bpy.props.IntProperty()

    def execute(self, context):
        rig = _get_rig(context)
        if not rig:
            return {{"CANCELLED"}}
        pb = rig.pose.bones.get(self.ctrl_name)
        if not pb or self.prop_name not in rig:
            return {{"CANCELLED"}}
        context.view_layer.update()
        mw = rig.matrix_world
        saved = (mw @ pb.matrix).copy()
        rig[self.prop_name] = int(self.space_val)
        context.view_layer.update()
        _set_world_mat(rig, pb, saved)
        context.view_layer.update()
        return {{"FINISHED"}}


class ACR_UI_PT_Panel(bpy.types.Panel):
    bl_label = "Rig Controls ({arm_name})"
    bl_idname = "VIEW3D_PT_acr_standalone_ui"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Item"

    @classmethod
    def poll(cls, context):
        return _get_rig(context) is not None

    def draw(self, context):
        layout = self.layout
        rig = _get_rig(context)
        row = layout.row(align=True)
        row.operator("acr_ui.reset_pose", icon="LOOP_BACK")
        row.operator("acr_ui.reset_expressions", icon="MONKEY")

        box = layout.box()
        box.label(text="IK / FK & Eye Aim", icon="CON_KINEMATIC")
        for label, key in (
            ("Arm IK L", "IK_Arm_L"),
            ("Arm IK R", "IK_Arm_R"),
            ("Leg IK L", "IK_Leg_L"),
            ("Leg IK R", "IK_Leg_R"),
            ("Eye Aim", "Eye_Aim_Track"),
            ("Head Follow", "Head_Follow"),
        ):
            if key in rig:
                box.prop(rig, f'["{{key}}"]', text=label, slider=True)

        if "Hand_Space_L" in rig or "Hand_Space_R" in rig:
            sbox = layout.box()
            sbox.label(text="Space Switching (Zero-Pop)", icon="ORIENTATION_GIMBAL")
            for label, cname, prop in (("Hand L", "CTRL_Hand_IK.L", "Hand_Space_L"), ("Hand R", "CTRL_Hand_IK.R", "Hand_Space_R")):
                if prop not in rig:
                    continue
                sbox.label(text=label)
                grid = sbox.grid_flow(columns=3, align=True)
                for sname, idx in (("World", 0), ("Root", 1), ("COG", 2), ("Chest", 3), ("Hips", 4), ("Head", 5)):
                    op = grid.operator("acr_ui.snap_space", text=sname, depress=(int(rig[prop]) == idx))
                    op.ctrl_name = cname
                    op.prop_name = prop
                    op.space_val = idx

        pbox = layout.box()
        pbox.label(text="Physics (Pose=0.0 / Sim=1.0)", icon="PHYSICS")
        prow = pbox.row(align=True)
        op_off = prow.operator("acr_ui.set_physics", text="Pose Mode (Off)")
        op_off.mode = 0.0
        op_on = prow.operator("acr_ui.set_physics", text="Sim Mode (On)")
        op_on.mode = 1.0
        for label, key in (
            ("Hair", "Physics_Hair"),
            ("Skirt & Coat", "Physics_Skirt_Coat"),
            ("Accessories", "Physics_Accessories"),
        ):
            if key in rig:
                pbox.prop(rig, f'["{{key}}"]', text=label, slider=True)

        toggles = [k for k in OUTFIT_TOGGLES if k in rig]
        if toggles:
            obox = layout.box()
            obox.label(text="Outfit Toggles", icon="HIDE_OFF")
            ogrid = obox.grid_flow(columns=2, align=True)
            for tk in toggles:
                ogrid.prop(rig, f'["{{tk}}"]', text=tk.replace("Hide_", "Hide "), toggle=True)

        cbox = layout.box()
        cbox.label(text="Bone Collections", icon="OUTLINER_OB_ARMATURE")
        grid = cbox.grid_flow(columns=2, align=True)
        for cname in (
            "Root & Torso", "Arms IK", "Arms FK", "Legs IK", "Legs FK",
            "Fingers", "Finger Macros", "Face & Eyes", "Face Board", "Hair",
            "Skirt & Coat", "Sleeves", "Ears & Tail", "Accessories",
        ):
            col = rig.data.collections.get(cname)
            if col is not None:
                grid.prop(col, "is_visible", text=col.name, toggle=True)

        fbox = layout.box()
        fbox.label(text="Facial & Visemes", icon="MONKEY")
        for obj in bpy.data.objects:
            if obj.type != "MESH" or not obj.data.shape_keys:
                continue
            if not (obj.parent == rig or any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers)):
                continue
            for kb in obj.data.shape_keys.key_blocks:
                if kb.name == "Basis":
                    continue
                fbox.prop(kb, "value", text=_morph_label(kb.name), slider=True)


_CLASSES = (ACR_UI_OT_ResetPose, ACR_UI_OT_ResetExpressions, ACR_UI_OT_SetPhysics, ACR_UI_OT_SnapSpace, ACR_UI_PT_Panel)


def register():
    for cls in _CLASSES:
        try:
            bpy.utils.register_class(cls)
        except ValueError:
            pass


def unregister():
    for cls in reversed(_CLASSES):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass


if __name__ == "__main__":
    register()
'''


def generate_embedded_rig_ui(armature_obj) -> str:
    """Create or update full-parity <Armature>_rig_ui.py text datablock with use_module=True."""
    import bpy

    from .mapper import format_morph_label

    morph_labels = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        if not (obj.parent == armature_obj or any(m.type == "ARMATURE" and m.object == armature_obj for m in obj.modifiers)):
            continue
        for kb in obj.data.shape_keys.key_blocks:
            if kb.name != "Basis":
                lbl = format_morph_label(kb.name)
                if lbl != kb.name:
                    morph_labels[kb.name] = lbl

    raw_toggles = getattr(armature_obj.data.acr_settings, "outfit_toggles_json", "") or "[]"
    try:
        outfit_toggles = json.loads(raw_toggles)
    except (ValueError, TypeError):
        outfit_toggles = []

    script_name = f"{armature_obj.name}_rig_ui.py"
    text = bpy.data.texts.get(script_name)
    if text is None:
        text = bpy.data.texts.new(script_name)
    text.clear()
    text.write(_TEMPLATE.format(
        arm_name=armature_obj.name,
        arm_name_repr=repr(armature_obj.name),
        morph_labels_repr=repr(morph_labels),
        outfit_toggles_repr=repr(outfit_toggles),
    ))
    text.use_module = True
    return script_name
