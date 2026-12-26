"""Industry-standard procedural wireframe widgets (Rigify / CloudRig / mGear style)."""

from __future__ import annotations

import json
import math
from typing import Dict

from .constants import WIDGET_COLLECTION_NAME


def _circle_verts(radius: float, segments: int = 24, plane: str = "XZ", offset=(0.0, 0.0, 0.0)):
    verts = []
    edges = []
    ox, oy, oz = offset
    for i in range(segments):
        a = (2.0 * math.pi * i) / segments
        ca, sa = math.cos(a) * radius, math.sin(a) * radius
        if plane == "XY":
            verts.append((ox + ca, oy + sa, oz))
        elif plane == "YZ":
            verts.append((ox, oy + ca, oz + sa))
        else:  # XZ
            verts.append((ox + ca, oy, oz + sa))
        edges.append((i, (i + 1) % segments))
    return verts, edges


def _ellipse_verts(rx: float, rz: float, segments: int = 28, plane: str = "XZ", offset=(0.0, 0.0, 0.0)):
    verts = []
    edges = []
    ox, oy, oz = offset
    for i in range(segments):
        a = (2.0 * math.pi * i) / segments
        ca, sa = math.cos(a) * rx, math.sin(a) * rz
        if plane == "XY":
            verts.append((ox + ca, oy + sa, oz))
        elif plane == "YZ":
            verts.append((ox, oy + ca, oz + sa))
        else:  # XZ
            verts.append((ox + ca, oy, oz + sa))
        edges.append((i, (i + 1) % segments))
    return verts, edges


def _closed_loop(pts):
    return list(pts), [(i, (i + 1) % len(pts)) for i in range(len(pts))]


def _merge_mesh_parts(parts):
    all_verts = []
    all_edges = []
    for verts, edges in parts:
        base = len(all_verts)
        all_verts.extend(verts)
        all_edges.extend((a + base, b + base) for a, b in edges)
    return all_verts, all_edges


def _build_shape_geometry(shape_name: str):
    """Return (verts, edges) in bone-local space where +Y is always bone head -> tail."""
    # Aliases for backward compatibility
    if shape_name == "WGT_Chest_Box":
        shape_name = "WGT_Chest_Ribcage"
    elif shape_name == "WGT_Pole_Gimbal":
        shape_name = "WGT_Pole_Diamond"
    elif shape_name == "WGT_COG_Ring":
        shape_name = "WGT_COG_Torso"
    elif shape_name == "WGT_Spine_Circle":
        shape_name = "WGT_Spine_Ring"
    elif shape_name == "WGT_Head_Halo":
        shape_name = "WGT_Head_Crown"

    if shape_name == "WGT_Root_Arrows":
        # Flat XY master ring; front arrow along +Y (longer) matches CTRL_Root pointing -Y (front)
        c_verts, c_edges = _circle_verts(0.42, 32, plane="XY")
        parts = [(c_verts, c_edges)]
        for dx, dy, length in (
            (0.0, 1.0, 0.72),   # Front (+Y bone-local -> -Y world)
            (0.0, -1.0, 0.56),  # Back
            (1.0, 0.0, 0.56),   # Side
            (-1.0, 0.0, 0.56),  # Side
        ):
            px, py = -dy * 0.068, dx * 0.068
            tip = (dx * length, dy * length, 0.0)
            b1 = (dx * (length - 0.13) + px, dy * (length - 0.13) + py, 0.0)
            b2 = (dx * (length - 0.13) - px, dy * (length - 0.13) - py, 0.0)
            parts.append(([b1, tip, b2], [(0, 1), (1, 2)]))
            stem_a = (dx * 0.42, dy * 0.42, 0.0)
            stem_b = (dx * (length - 0.13), dy * (length - 0.13), 0.0)
            parts.append(([stem_a, stem_b], [(0, 1)]))
        return _merge_mesh_parts(parts)

    if shape_name == "WGT_COG_Torso":
        # Rigify-style chamfered square with 4 directional tabs in XZ (vertical bone +Y up, +Z front)
        r = 0.25
        c = 0.18
        pts = [
            (-c, 0.0, r), (c, 0.0, r),
            (r, 0.0, c), (r, 0.0, -c),
            (c, 0.0, -r), (-c, 0.0, -r),
            (-r, 0.0, -c), (-r, 0.0, c),
        ]
        parts = [_closed_loop(pts)]
        for dx, dz, tip_len in ((0.0, 1.0, 0.36), (0.0, -1.0, 0.31), (1.0, 0.0, 0.31), (-1.0, 0.0, 0.31)):
            px, pz = -dz * 0.045, dx * 0.045
            parts.append((
                [(dx * r + px, 0.0, dz * r + pz), (dx * tip_len, 0.0, dz * tip_len), (dx * r - px, 0.0, dz * r - pz)],
                [(0, 1), (1, 2)],
            ))
        return _merge_mesh_parts(parts)

    if shape_name == "WGT_Pelvis_Saddle":
        # Curved saddle belt dipping gently in front/back and arching over hip sides
        verts = []
        edges = []
        segs = 32
        for i in range(segs):
            a = (2.0 * math.pi * i) / segs
            x = math.cos(a) * 0.21
            z = math.sin(a) * 0.165
            y = -0.025 * math.cos(2.0 * a)
            verts.append((x, y, z))
            edges.append((i, (i + 1) % segs))
        return verts, edges

    if shape_name == "WGT_Spine_Ring":
        # Clean contoured waist oval in XZ
        return _ellipse_verts(0.17, 0.135, 28, plane="XZ")

    if shape_name == "WGT_Chest_Ribcage":
        # Contoured double-rail ribcage arc (replaces boxy cube)
        parts = []
        for y_off, rx, rz in ((-0.035, 0.195, 0.145), (0.035, 0.215, 0.155)):
            verts = []
            edges = []
            segs = 28
            for i in range(segs):
                a = (2.0 * math.pi * i) / segs
                x = math.cos(a) * rx
                z = math.sin(a) * rz
                y = y_off + 0.022 * max(0.0, math.sin(a))
                verts.append((x, y, z))
                edges.append((i, (i + 1) % segs))
            parts.append((verts, edges))
        for a in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
            x0, z0 = math.cos(a) * 0.195, math.sin(a) * 0.145
            x1, z1 = math.cos(a) * 0.215, math.sin(a) * 0.155
            y0 = -0.035 + 0.022 * max(0.0, math.sin(a))
            y1 = 0.035 + 0.022 * max(0.0, math.sin(a))
            parts.append(([(x0, y0, z0), (x1, y1, z1)], [(0, 1)]))
        return _merge_mesh_parts(parts)

    if shape_name == "WGT_Neck_Collar":
        return _ellipse_verts(0.095, 0.09, 24, plane="XZ")

    if shape_name == "WGT_Head_Crown":
        # Head crown band with subtle front visor notch indicating face direction (+Z local -> -Y world)
        verts = []
        edges = []
        segs = 32
        for i in range(segs):
            a = (2.0 * math.pi * i) / segs
            x = math.cos(a) * 0.15
            z = math.sin(a) * 0.165
            y = -0.018 * max(0.0, math.sin(a)) ** 2
            verts.append((x, y, z))
            edges.append((i, (i + 1) % segs))
        front_pts = [(-0.022, -0.018, 0.165), (0.0, -0.018, 0.205), (0.022, -0.018, 0.165)]
        return _merge_mesh_parts([(verts, edges), (front_pts, [(0, 1), (1, 2)])])

    if shape_name == "WGT_Clavicle_Arc":
        # Smooth epaulette / shoulder pad double-arc curving along +Y and lifted in +Z
        parts = []
        y0, y1 = 0.01, 0.12
        z_lo, z_hi, arch = 0.024, 0.042, 0.022
        for z_off in (z_lo, z_hi):
            verts = []
            edges = []
            for i in range(11):
                t = i / 10.0
                y = y0 + t * (y1 - y0)
                z = z_off + math.sin(t * math.pi) * arch
                verts.append((0.0, y, z))
                if i > 0:
                    edges.append((i - 1, i))
            parts.append((verts, edges))
        parts.append(([(0.0, y0, z_lo), (0.0, y0, z_hi)], [(0, 1)]))
        parts.append(([(0.0, y1, z_lo), (0.0, y1, z_hi)], [(0, 1)]))
        y_mid = 0.5 * (y0 + y1)
        for x_off in (-0.016, 0.016):
            parts.append(([(x_off, y_mid, z_lo + arch), (x_off, y_mid, z_hi + arch)], [(0, 1)]))
        return _merge_mesh_parts(parts)

    if shape_name == "WGT_Hand_IK_Grip":
        # Rigify/CloudRig chamfered 3D wrist cuff / palm paddle
        w, d = 0.052, 0.032
        y0, y1 = -0.015, 0.075
        ring0 = [(-w, y0, -d), (w, y0, -d), (w, y0, d), (-w, y0, d)]
        ring1 = [(-w * 0.9, y1, -d * 0.72), (w * 0.9, y1, -d * 0.72), (w * 0.9, y1, d * 0.72), (-w * 0.9, y1, d * 0.72)]
        verts = ring0 + ring1
        edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]
        base = len(verts)
        verts.extend([(-w * 0.5, 0.5 * (y0 + y1), d), (w * 0.5, 0.5 * (y0 + y1), d)])
        edges.append((base, base + 1))
        return verts, edges

    if shape_name == "WGT_Limb_FK_Ring":
        return _merge_mesh_parts([
            _circle_verts(0.058, 22, plane="XZ", offset=(0.0, -0.008, 0.0)),
            _circle_verts(0.058, 22, plane="XZ", offset=(0.0, 0.008, 0.0)),
        ])

    if shape_name == "WGT_Pole_Diamond":
        # Crisp Rigify/Maya 3D Octahedron Diamond aim target
        r = 0.042
        verts = [
            (0.0, r, 0.0), (0.0, -r, 0.0),
            (r, 0.0, 0.0), (-r, 0.0, 0.0),
            (0.0, 0.0, r), (0.0, 0.0, -r),
        ]
        edges = [
            (0, 2), (0, 3), (0, 4), (0, 5),
            (1, 2), (1, 3), (1, 4), (1, 5),
            (2, 4), (4, 3), (3, 5), (5, 2),
        ]
        return verts, edges

    if shape_name == "WGT_Foot_Sole":
        # Ergonomic shoe-sole silhouette flat in XY; heel at -Y (-0.075), rounded toe at +Y (+0.185)
        pts = [
            (-0.042, -0.06, 0.0),
            (-0.022, -0.075, 0.0),
            (0.022, -0.075, 0.0),
            (0.042, -0.06, 0.0),
            (0.048, 0.01, 0.0),
            (0.058, 0.09, 0.0),
            (0.052, 0.155, 0.0),
            (0.026, 0.185, 0.0),
            (-0.026, 0.185, 0.0),
            (-0.052, 0.155, 0.0),
            (-0.058, 0.09, 0.0),
            (-0.048, 0.01, 0.0),
        ]
        return _closed_loop(pts)

    if shape_name == "WGT_Toe_Bar":
        # Curved front toe-cap arc flat in XY from Y=0.0 to Y=+0.080
        pts = [
            (-0.052, 0.0, 0.0),
            (-0.052, 0.045, 0.0),
            (-0.032, 0.072, 0.0),
            (0.0, 0.080, 0.0),
            (0.032, 0.072, 0.0),
            (0.052, 0.045, 0.0),
            (0.052, 0.0, 0.0),
        ]
        return _closed_loop(pts)

    if shape_name == "WGT_Foot_Roll_Lever":
        # Vertical curved rocker-wheel in YZ with top & bottom directional arrowheads
        verts = []
        edges = []
        r = 0.065
        for i in range(13):
            a = math.radians(-58.0 + (116.0 * i) / 12.0)
            verts.append((0.0, math.cos(a) * r, math.sin(a) * r))
            if i > 0:
                edges.append((i - 1, i))
        parts = [(verts, edges)]
        top_p = verts[-1]
        bot_p = verts[0]
        parts.append((
            [(top_p[0] - 0.014, top_p[1] - 0.014, top_p[2]), top_p, (top_p[0] + 0.014, top_p[1] - 0.014, top_p[2])],
            [(0, 1), (1, 2)],
        ))
        parts.append((
            [(bot_p[0] - 0.014, bot_p[1] - 0.014, bot_p[2]), bot_p, (bot_p[0] + 0.014, bot_p[1] - 0.014, bot_p[2])],
            [(0, 1), (1, 2)],
        ))
        parts.append(([(-0.022, 0.0, 0.0), (0.022, 0.0, 0.0)], [(0, 1)]))
        return _merge_mesh_parts(parts)

    if shape_name == "WGT_Eye_Goggles":
        # Sleek rounded pill / stadium frame in XZ (default total width ~0.20m)
        w = 0.070
        r = 0.032
        verts = []
        for i in range(9):
            a = -math.pi * 0.5 + (math.pi * i) / 8.0
            verts.append((w + math.cos(a) * r, 0.0, math.sin(a) * r))
        for i in range(9):
            a = math.pi * 0.5 + (math.pi * i) / 8.0
            verts.append((-w + math.cos(a) * r, 0.0, math.sin(a) * r))
        edges = [(i, (i + 1) % len(verts)) for i in range(len(verts))]
        return verts, edges

    if shape_name == "WGT_Eye_Dot":
        c_v, c_e = _circle_verts(0.018, 16, plane="XZ")
        return _merge_mesh_parts([
            (c_v, c_e),
            ([(-0.024, 0.0, 0.0), (0.024, 0.0, 0.0)], [(0, 1)]),
            ([(0.0, 0.0, -0.024), (0.0, 0.0, 0.024)], [(0, 1)]),
        ])

    if shape_name == "WGT_Finger_Curl":
        # Slim Rigify-style lollipop control aligned cleanly along +Y
        stem = ([(0.0, 0.0, 0.0), (0.0, 0.035, 0.0)], [(0, 1)])
        ring = _circle_verts(0.010, 12, plane="XY", offset=(0.0, 0.045, 0.0))
        return _merge_mesh_parts([stem, ring])

    if shape_name == "WGT_Chain_Pin":
        verts = [(0.0, 0.0, 0.0), (0.0, 0.075, 0.0)]
        edges = [(0, 1)]
        c_verts, c_edges = _circle_verts(0.020, 12, plane="XZ", offset=(0.0, 0.095, 0.0))
        return _merge_mesh_parts([(verts, edges), (c_verts, c_edges)])

    if shape_name == "WGT_Slider_Frame":
        # Upright 2D joystick frame in XY (matches vertical bone: X=left/right, Y=up/down, faces camera)
        r = 0.048
        pts = [(-r, -r, 0.0), (r, -r, 0.0), (r, r, 0.0), (-r, r, 0.0)]
        cross_h = ([(-r, 0.0, 0.0), (r, 0.0, 0.0)], [(0, 1)])
        cross_v = ([(0.0, -r, 0.0), (0.0, r, 0.0)], [(0, 1)])
        return _merge_mesh_parts([_closed_loop(pts), cross_h, cross_v])

    if shape_name == "WGT_Slider_Knob":
        # Upright circular joystick knob in XY
        return _circle_verts(0.016, 16, plane="XY")

    verts = [(0.0, 0.0, 0.05), (0.05, 0.0, 0.0), (0.0, 0.0, -0.05), (-0.05, 0.0, 0.0)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0)]
    return verts, edges


def get_or_create_widget_collection():
    import bpy

    col = bpy.data.collections.get(WIDGET_COLLECTION_NAME)
    if col is None:
        col = bpy.data.collections.new(WIDGET_COLLECTION_NAME)
        bpy.context.scene.collection.children.link(col)
    col.hide_viewport = True
    col.hide_render = True
    return col


def get_or_create_widget(shape_name: str, force_rebuild: bool = False):
    """Get or create (optionally rebuilding geometry in-place) a wireframe widget mesh."""
    import bpy

    col = get_or_create_widget_collection()
    obj = bpy.data.objects.get(shape_name)
    verts, edges = _build_shape_geometry(shape_name)

    if obj is not None and obj.type == "MESH":
        if obj.name not in col.objects:
            col.objects.link(obj)
        if force_rebuild:
            mesh = obj.data
            mesh.clear_geometry()
            mesh.from_pydata(verts, edges, [])
            mesh.update()
        return obj

    mesh = bpy.data.meshes.new(shape_name)
    mesh.from_pydata(verts, edges, [])
    mesh.update()
    obj = bpy.data.objects.new(shape_name, mesh)
    obj.display_type = "WIRE"
    obj.hide_render = True
    col.objects.link(obj)
    return obj


def rebuild_all_widgets() -> int:
    """Rebuild geometry for all existing WGT_* objects in WGT_ACR_Shapes."""
    import bpy

    col = bpy.data.collections.get(WIDGET_COLLECTION_NAME)
    if col is None:
        return 0
    count = 0
    for obj in list(col.objects):
        if obj.type == "MESH" and obj.name.startswith("WGT_"):
            get_or_create_widget(obj.name, force_rebuild=True)
            count += 1
    return count


def assign_widget(
    pose_bone,
    shape_name: str,
    scale=(1.0, 1.0, 1.0),
    translation=(0.0, 0.0, 0.0),
    rotation_euler=(0.0, 0.0, 0.0),
    wire_width: float = 2.0,
    use_bone_size: bool = False,
) -> None:
    """Assign a procedural custom shape to a pose bone."""
    wgt = get_or_create_widget(shape_name)
    pose_bone.custom_shape = wgt
    pose_bone.use_custom_shape_bone_size = use_bone_size
    pose_bone.custom_shape_scale_xyz = scale
    pose_bone.custom_shape_translation = translation
    pose_bone.custom_shape_rotation_euler = rotation_euler
    if hasattr(pose_bone, "custom_shape_wire_width"):
        pose_bone.custom_shape_wire_width = wire_width


def snapshot_widget_overrides(armature_obj) -> Dict[str, dict]:
    """Capture user-tweaked custom shape transforms for all CTRL_ bones before regeneration."""
    overrides: Dict[str, dict] = {}
    for pb in armature_obj.pose.bones:
        if not pb.name.startswith("CTRL_") or pb.custom_shape is None:
            continue
        overrides[pb.name] = {
            "scale": [float(v) for v in pb.custom_shape_scale_xyz],
            "translation": [float(v) for v in pb.custom_shape_translation],
            "rotation": [float(v) for v in pb.custom_shape_rotation_euler],
            "wire_width": float(getattr(pb, "custom_shape_wire_width", 2.0)),
        }
    armature_obj.data.acr_settings.widget_overrides_json = json.dumps(overrides)
    return overrides


def restore_widget_overrides(armature_obj) -> int:
    """Re-apply preserved widget transform tweaks after regenerating the rig."""
    raw = armature_obj.data.acr_settings.widget_overrides_json.strip()
    if not raw:
        return 0
    try:
        overrides = json.loads(raw)
    except (ValueError, TypeError):
        return 0
    if not isinstance(overrides, dict):
        return 0

    restored = 0
    for bname, data in overrides.items():
        pb = armature_obj.pose.bones.get(bname)
        if pb is None or pb.custom_shape is None:
            continue
        if "scale" in data and len(data["scale"]) == 3:
            pb.custom_shape_scale_xyz = tuple(data["scale"])
        if "translation" in data and len(data["translation"]) == 3:
            pb.custom_shape_translation = tuple(data["translation"])
        if "rotation" in data and len(data["rotation"]) == 3:
            pb.custom_shape_rotation_euler = tuple(data["rotation"])
        if "wire_width" in data and hasattr(pb, "custom_shape_wire_width"):
            pb.custom_shape_wire_width = float(data["wire_width"])
        restored += 1
    return restored
