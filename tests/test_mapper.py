"""Unit tests for pure-Python MMD/VRM mapping, secondary chains, and JP->EN translation."""

import unittest

from anime_control_rig.mapper import (
    classify_secondary_category,
    contains_japanese,
    detect_source_format,
    detect_secondary_chains,
    format_morph_label,
    map_humanoid_bones,
    translate_jp_string,
)


class TestMapper(unittest.TestCase):
    def test_detect_mmd_jp(self):
        bones = ["全ての親", "センター", "下半身", "上半身", "上半身2", "首", "頭", "左腕", "右腕"]
        self.assertEqual(detect_source_format(bones), "MMD")

    def test_detect_vrm_vroid(self):
        bones = [
            "J_Bip_C_Hips",
            "J_Bip_C_Spine",
            "J_Bip_C_Chest",
            "J_Bip_C_Neck",
            "J_Bip_C_Head",
            "J_Bip_L_UpperArm",
            "J_Bip_R_UpperArm",
        ]
        self.assertEqual(detect_source_format(bones), "VRM")

    def test_map_mmd_japanese_full_body_and_twists(self):
        bones = [
            "全ての親", "センター", "下半身", "上半身", "上半身2", "首", "頭",
            "左目", "右目",
            "左肩", "左腕", "左腕捩", "左ひじ", "左手捩", "左手首",
            "右肩", "右腕", "右腕捩", "右ひじ", "右手捩", "右手首",
            "左足", "左ひざ", "左足首", "左つま先",
            "右足", "右ひざ", "右足首", "右つま先",
            "左親指０", "左親指１", "左親指２",
            "左人指１", "左人指２", "左人指３",
            "右小指１", "右小指２", "右小指３",
        ]
        m = map_humanoid_bones(bones, source_type="AUTO")
        self.assertEqual(m["root"][0], "全ての親")
        self.assertEqual(m["cog"][0], "センター")
        self.assertEqual(m["hips"][0], "下半身")
        self.assertEqual(m["spine"][0], "上半身")
        self.assertEqual(m["chest"][0], "上半身2")
        self.assertEqual(m["upper_arm_twist_l"][0], "左腕捩")
        self.assertEqual(m["forearm_twist_r"][0], "右手捩")
        self.assertEqual(m["thumb_01_l"][0], "左親指０")
        self.assertEqual(m["index_03_l"][0], "左人指３")
        self.assertEqual(m["pinky_03_r"][0], "右小指３")
        self.assertEqual(m["eye_l"][0], "左目")
        self.assertEqual(m["toe_r"][0], "右つま先")

    def test_map_mmd_english_names(self):
        bones = [
            "MotherBone", "Center", "LowerBody", "UpperBody", "UpperBody2", "Neck", "Head",
            "Shoulder.L", "Arm.L", "Elbow.L", "Wrist.L",
            "Shoulder.R", "Arm.R", "Elbow.R", "Wrist.R",
            "Leg.L", "Knee.L", "Ankle.L", "Toe.L",
            "Leg.R", "Knee.R", "Ankle.R", "Toe.R",
        ]
        self.assertEqual(detect_source_format(bones), "MMD")
        m = map_humanoid_bones(bones, source_type="AUTO")
        self.assertEqual(m["root"][0], "MotherBone")
        self.assertEqual(m["upper_arm_l"][0], "Arm.L")
        self.assertEqual(m["forearm_l"][0], "Elbow.L")
        self.assertEqual(m["hand_r"][0], "Wrist.R")
        self.assertEqual(m["shin_l"][0], "Knee.L")

    def test_map_vrm1_and_vrm0(self):
        vrm1 = [
            "hips", "spine", "chest", "upperChest", "neck", "head",
            "leftEye", "rightEye",
            "leftUpperArm", "leftLowerArm", "leftHand",
            "rightUpperArm", "rightLowerArm", "rightHand",
            "leftUpperLeg", "leftLowerLeg", "leftFoot", "leftToes",
            "rightUpperLeg", "rightLowerLeg", "rightFoot", "rightToes",
            "leftIndexProximal", "leftIndexIntermediate", "leftIndexDistal",
            "rightLittleProximal", "rightLittleIntermediate", "rightLittleDistal",
        ]
        self.assertEqual(detect_source_format(vrm1), "VRM")
        m = map_humanoid_bones(vrm1, source_type="AUTO")
        self.assertEqual(m["hips"][0], "hips")
        self.assertEqual(m["upper_chest"][0], "upperChest")
        self.assertEqual(m["index_01_l"][0], "leftIndexProximal")
        self.assertEqual(m["pinky_03_r"][0], "rightLittleDistal")

        vrm0 = ["J_Bip_C_Hips", "J_Bip_C_Spine", "J_Bip_L_UpperArm", "J_Bip_R_Thumb1"]
        m0 = map_humanoid_bones(vrm0, source_type="VRM")
        self.assertEqual(m0["hips"][0], "J_Bip_C_Hips")
        self.assertEqual(m0["thumb_01_r"][0], "J_Bip_R_Thumb1")

    def test_secondary_chain_classification_and_grouping(self):
        self.assertEqual(classify_secondary_category("Hair_TwinTail_01.L"), "hair")
        self.assertEqual(classify_secondary_category("スカート前_01"), "skirt_coat")
        self.assertEqual(classify_secondary_category("左袖_01"), "sleeves")
        self.assertEqual(classify_secondary_category("Tail_01"), "ears_tail")
        self.assertEqual(classify_secondary_category("Ribbon_Neck_01"), "accessories")

        parent_map = {
            "Head": None,
            "Hips": None,
            "TwinTail_01.L": "Head",
            "TwinTail_02.L": "TwinTail_01.L",
            "TwinTail_03.L": "TwinTail_02.L",
            "Skirt_Front_01.L": "Hips",
            "Skirt_Front_02.L": "Skirt_Front_01.L",
            "Skirt_IK": "Hips",
            "Hair_Tip_End": "TwinTail_03.L",
        }
        chains = detect_secondary_chains(parent_map, mapped_bone_names={"Head", "Hips"})
        by_name = {c["name"]: c for c in chains}
        self.assertIn("TwinTail_01.L", by_name)
        self.assertEqual(by_name["TwinTail_01.L"]["category"], "hair")
        self.assertEqual(by_name["TwinTail_01.L"]["control_mode"], "FK_CURL")
        self.assertEqual(len(by_name["TwinTail_01.L"]["bones"]), 3)
        self.assertIn("Skirt_Front_01.L", by_name)
        self.assertEqual(by_name["Skirt_Front_01.L"]["category"], "skirt_coat")
        self.assertNotIn("Skirt_IK", by_name)

    def test_translate_jp(self):
        self.assertEqual(translate_jp_string("全ての親"), "Root")
        self.assertEqual(translate_jp_string("左腕捩"), "UpperArm_Twist.L")
        self.assertEqual(translate_jp_string("左前髪１"), "Bang1.L")
        self.assertTrue(contains_japanese("左髪"))
        self.assertFalse(contains_japanese("Hair.L"))

    def test_blenderized_jp_lr_without_name_j_and_dbone_priority(self):
        bones = [
            "全ての親", "センター", "下半身", "上半身", "首", "頭",
            "肩.L", "腕.L", "腕捩.L", "ひじ.L", "手捩.L", "手首.L",
            "足.L", "足D.L", "ひざ.L", "ひざD.L", "足首.L", "足首D.L", "つま先.L",
            "親指０.L", "人指１.L", "小指３.R",
        ]
        m = map_humanoid_bones(bones, source_type="AUTO")
        self.assertEqual(m["shoulder_l"][0], "肩.L")
        self.assertEqual(m["upper_arm_l"][0], "腕.L")
        self.assertEqual(m["upper_arm_twist_l"][0], "腕捩.L")
        self.assertEqual(m["forearm_twist_l"][0], "手捩.L")
        self.assertEqual(m["thigh_l"][0], "足.L")      # Primary beats D-bone!
        self.assertEqual(m["shin_l"][0], "ひざ.L")
        self.assertEqual(m["foot_l"][0], "足首.L")
        self.assertEqual(m["thumb_01_l"][0], "親指０.L")
        self.assertEqual(m["index_01_l"][0], "人指１.L")
        self.assertEqual(m["pinky_03_r"][0], "小指３.R")

        # D-bone fallback when primary leg bones are absent
        m_fb = map_humanoid_bones(["足D.L", "ひざD.L", "足首D.L"], source_type="MMD")
        self.assertEqual(m_fb["thigh_l"][0], "足D.L")
        self.assertEqual(m_fb["shin_l"][0], "ひざD.L")
        self.assertEqual(m_fb["foot_l"][0], "足首D.L")

    def test_format_morph_label(self):
        self.assertEqual(format_morph_label("あ"), "A (あ)")
        self.assertEqual(format_morph_label("まばたき"), "Blink (まばたき)")
        self.assertEqual(format_morph_label("怒り_左"), "Angry L (怒り_左)")
        self.assertEqual(format_morph_label("怒り２_左"), "Angry 2 L (怒り２_左)")
        self.assertEqual(format_morph_label("ｳｨﾝｸ２右"), "Wink 2 R (ｳｨﾝｸ２右)")
        self.assertEqual(format_morph_label("左口角上げ"), "Mouth Corners Up L (左口角上げ)")
        self.assertEqual(format_morph_label("△２"), "Triangle Mouth 2 (△２)")
        self.assertEqual(format_morph_label("∧"), "Frown Mouth (∧)")
        self.assertEqual(format_morph_label("ω"), "Cat Mouth (ω)")
        self.assertEqual(format_morph_label("大笑い"), "Big Laugh (大笑い)")
        self.assertEqual(format_morph_label("カミカゲ消し"), "Hide Hair Shadow (カミカゲ消し)")
        self.assertEqual(format_morph_label("化物口閉じ"), "Creature Mouth Close (化物口閉じ)")
        self.assertEqual(format_morph_label("照れ"), "Blush (照れ)")
        self.assertEqual(format_morph_label("Smile"), "Smile")


if __name__ == "__main__":
    unittest.main()
