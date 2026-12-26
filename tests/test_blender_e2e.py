"""End-to-end Blender 4.2+ test (run with: blender --background --python tests/test_blender_e2e.py)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import bpy
    from mathutils import Vector
except ImportError:
    if __name__ != "__main__":
        raise unittest.SkipTest("Requires Blender bpy")
    raise

import anime_control_rig
from anime_control_rig.mapper import auto_map_armature
from anime_control_rig.rig_builder import build_control_rig
from anime_control_rig.snapping import snap_fk_to_ik, snap_ik_to_fk, snap_space_switch
from anime_control_rig.validator import validate_rig


def _create_synthetic_armature(name: str, bones_spec):
    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = arm_data.edit_bones
    for bname, head, tail, parent in bones_spec:
        eb = ebones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        if parent and parent in ebones:
            eb.parent = ebones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def run_e2e():
    anime_control_rig.register()
    try:
        mmd_spec = [
            ("全ての親", (0, 0, 0), (0, 0, 0.2), None),
            ("センター", (0, 0, 0.85), (0, 0, 0.95), "全ての親"),
            ("下半身", (0, 0, 0.85), (0, 0, 0.72), "センター"),
            ("上半身", (0, 0, 0.85), (0, 0, 1.05), "センター"),
            ("上半身2", (0, 0, 1.05), (0, 0, 1.25), "上半身"),
            ("首", (0, 0, 1.25), (0, 0, 1.35), "上半身2"),
            ("頭", (0, 0, 1.35), (0, 0, 1.55), "首"),
            ("左目", (0.03, -0.05, 1.44), (0.03, -0.10, 1.44), "頭"),
            ("右目", (-0.03, -0.05, 1.44), (-0.03, -0.10, 1.44), "頭"),
            ("左肩", (0.04, 0, 1.22), (0.14, 0, 1.22), "上半身2"),
            ("左腕", (0.14, 0, 1.22), (0.36, 0.02, 1.22), "左肩"),
            ("左腕捩", (0.25, 0.01, 1.22), (0.36, 0.02, 1.22), "左腕"),
            ("左ひじ", (0.36, 0.02, 1.22), (0.58, 0.0, 1.22), "左腕"),
            ("左手捩", (0.47, 0.01, 1.22), (0.58, 0.0, 1.22), "左ひじ"),
            ("左手首", (0.58, 0.0, 1.22), (0.66, 0.0, 1.22), "左ひじ"),
            ("右肩", (-0.04, 0, 1.22), (-0.14, 0, 1.22), "上半身2"),
            ("右腕", (-0.14, 0, 1.22), (-0.36, 0.02, 1.22), "右肩"),
            ("右ひじ", (-0.36, 0.02, 1.22), (-0.58, 0.0, 1.22), "右腕"),
            ("右手首", (-0.58, 0.0, 1.22), (-0.66, 0.0, 1.22), "右ひじ"),
            ("左足", (0.09, 0, 0.80), (0.09, -0.02, 0.42), "下半身"),
            ("左ひざ", (0.09, -0.02, 0.42), (0.09, 0.0, 0.07), "左足"),
            ("左足首", (0.09, 0.0, 0.07), (0.09, -0.10, 0.02), "左ひざ"),
            ("左つま先", (0.09, -0.10, 0.02), (0.09, -0.16, 0.0), "左足首"),
            ("右足", (-0.09, 0, 0.80), (-0.09, -0.02, 0.42), "下半身"),
            ("右ひざ", (-0.09, -0.02, 0.42), (-0.09, 0.0, 0.07), "右足"),
            ("右足首", (-0.09, 0.0, 0.07), (-0.09, -0.10, 0.02), "右ひざ"),
            ("右つま先", (-0.09, -0.10, 0.02), (-0.09, -0.16, 0.0), "右足首"),
            ("TwinTail_01.L", (0.12, 0.06, 1.48), (0.18, 0.12, 1.25), "頭"),
            ("TwinTail_02.L", (0.18, 0.12, 1.25), (0.22, 0.14, 1.00), "TwinTail_01.L"),
            ("TwinTail_03.L", (0.22, 0.14, 1.00), (0.24, 0.16, 0.78), "TwinTail_02.L"),
        ]
        arm = _create_synthetic_armature("Test_MMD_Hololive", mmd_spec)
        detected, mapping, chains = auto_map_armature(arm)
        assert detected == "MMD", f"Expected MMD, got {detected}"
        assert len(chains) >= 1, "Expected TwinTail secondary chain"

        info = build_control_rig(arm)
        ok, results = validate_rig(arm)
        print("Validation results:", results)
        assert ok, f"Validator failed: {results}"

        # Tweak a widget and regenerate non-destructively
        pb_root = arm.pose.bones["CTRL_Root"]
        pb_root.custom_shape_scale_xyz = (1.5, 1.5, 1.5)
        info2 = build_control_rig(arm)
        assert info2["restored_widgets"] > 0
        assert abs(arm.pose.bones["CTRL_Root"].custom_shape_scale_xyz[0] - 1.5) < 1e-4

        # Snapping smoke test
        assert snap_fk_to_ik(arm, "arm", "l")
        assert snap_ik_to_fk(arm, "arm", "l")
        assert snap_space_switch(arm, "CTRL_Hand_IK.L", "Hand_Space_L", 3)

        print("E2E TEST PASSED!")
    finally:
        anime_control_rig.unregister()


if __name__ == "__main__":
    run_e2e()
