"""Unit tests for pure-Python math helpers, widgets geometry, constants, and manifest structure."""

from pathlib import Path
import tomllib
import unittest

from anime_control_rig.constants import (
    ALL_BONE_COLLECTIONS,
    CANONICAL_BONES,
    COL_MCH,
    REQUIRED_CORE_BONES,
)
from anime_control_rig.snapping import compute_pole_vector_point
from anime_control_rig.widgets import _build_shape_geometry

ROOT = Path(__file__).resolve().parent.parent


class TestMathAndSpecs(unittest.TestCase):
    def test_manifest_valid_toml(self):
        manifest_path = ROOT / "blender_manifest.toml"
        self.assertTrue(manifest_path.exists())
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(data["id"], "anime_control_rig")
        self.assertEqual(data["type"], "add-on")
        self.assertEqual(data["blender_version_min"], "4.2.0")

    def test_required_bones_subset_of_canonical(self):
        canon = set(CANONICAL_BONES)
        for cid in REQUIRED_CORE_BONES:
            self.assertIn(cid, canon)
        self.assertIn(COL_MCH, ALL_BONE_COLLECTIONS)

    def test_pole_vector_point_on_bend_plane(self):
        # Slightly bent elbow backward (+Y)
        root = (0.2, 0.0, 1.3)
        mid = (0.45, 0.05, 1.3)
        end = (0.7, 0.0, 1.3)
        px, py, pz = compute_pole_vector_point(root, mid, end, distance=0.4)
        self.assertAlmostEqual(px, 0.45, places=4)
        self.assertAlmostEqual(py, 0.45, places=4)
        self.assertAlmostEqual(pz, 1.3, places=4)

    def test_all_widget_shapes_produce_valid_edges(self):
        shapes = [
            "WGT_Root_Arrows",
            "WGT_COG_Torso",
            "WGT_Pelvis_Saddle",
            "WGT_Spine_Ring",
            "WGT_Chest_Ribcage",
            "WGT_Neck_Collar",
            "WGT_Head_Crown",
            "WGT_Clavicle_Arc",
            "WGT_Hand_IK_Grip",
            "WGT_Limb_FK_Ring",
            "WGT_Pole_Diamond",
            "WGT_Foot_Sole",
            "WGT_Toe_Bar",
            "WGT_Foot_Roll_Lever",
            "WGT_Eye_Goggles",
            "WGT_Eye_Dot",
            "WGT_Finger_Curl",
            "WGT_Chain_Pin",
        ]
        for s in shapes:
            verts, edges = _build_shape_geometry(s)
            self.assertGreater(len(verts), 0, s)
            self.assertGreater(len(edges), 0, s)
            for a, b in edges:
                self.assertTrue(0 <= a < len(verts), f"{s}: edge {a}")
                self.assertTrue(0 <= b < len(verts), f"{s}: edge {b}")


if __name__ == "__main__":
    unittest.main()
