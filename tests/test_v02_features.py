"""Unit tests for Anime Control Rig v0.2.0 features."""

from pathlib import Path
import tomllib
import unittest

from anime_control_rig.builders.face_board import FACE_BOARD_SLOTS, match_face_morph
from anime_control_rig.constants import ALL_BONE_COLLECTIONS, COL_FACE_BOARD, FINGER_NAMES
from anime_control_rig.hand_poses import HAND_POSE_ITEMS, HAND_POSE_PRESETS
from anime_control_rig.outfit_toggles import classify_outfit_toggle
from anime_control_rig.widgets import _build_shape_geometry

ROOT = Path(__file__).resolve().parent.parent


class TestV02Features(unittest.TestCase):
    def test_version_bumped_to_020(self):
        data = tomllib.loads((ROOT / "blender_manifest.toml").read_text(encoding="utf-8"))
        parts = tuple(int(x) for x in data["version"].split("."))
        self.assertGreaterEqual(parts, (0, 3, 0))

    def test_face_board_collection_present(self):
        self.assertIn(COL_FACE_BOARD, ALL_BONE_COLLECTIONS)
        self.assertEqual(len(FACE_BOARD_SLOTS), 6)

    def test_hand_pose_presets_complete(self):
        for pid, _lbl in HAND_POSE_ITEMS:
            self.assertIn(pid, HAND_POSE_PRESETS)
            for fname in FINGER_NAMES:
                self.assertIn(fname, HAND_POSE_PRESETS[pid])
                curl, spread = HAND_POSE_PRESETS[pid][fname]
                self.assertIsInstance(curl, (int, float))
                self.assertIsInstance(spread, (int, float))

    def test_outfit_toggle_classifier(self):
        self.assertEqual(classify_outfit_toggle("Coat_Main"), "Coat")
        self.assertEqual(classify_outfit_toggle("マント"), "Cape")
        self.assertEqual(classify_outfit_toggle("FeatherPen"), "Pen")
        self.assertEqual(classify_outfit_toggle("Hat_Beret"), "Hat")
        self.assertEqual(classify_outfit_toggle("Glasses_Frame"), "Glasses")
        self.assertIsNone(classify_outfit_toggle("Skin_Face"))
        self.assertIsNone(classify_outfit_toggle("Eye_Iris"))
        self.assertIsNone(classify_outfit_toggle("Hair_Front"))
        self.assertIsNone(classify_outfit_toggle("顔"))

    def test_face_board_morph_matcher(self):
        avail = ["まばたき", "あ", "Fcl_MTH_Joy", "照れ"]
        self.assertEqual(match_face_morph(avail, ("Blink", "まばたき")), "まばたき")
        self.assertEqual(match_face_morph(avail, ("Smile", "fcl_mth_joy")), "Fcl_MTH_Joy")
        self.assertIsNone(match_face_morph(avail, ("Nonexistent",)))

    def test_v02_widget_shapes_valid(self):
        for s in ("WGT_Slider_Frame", "WGT_Slider_Knob"):
            verts, edges = _build_shape_geometry(s)
            self.assertGreater(len(verts), 0)
            self.assertGreater(len(edges), 0)
            for a, b in edges:
                self.assertTrue(0 <= a < len(verts))
                self.assertTrue(0 <= b < len(verts))


if __name__ == "__main__":
    unittest.main()
