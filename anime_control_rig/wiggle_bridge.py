"""Lightweight real-time Wiggle / SpringBone physics bridge for VRM and non-MMD models."""

from __future__ import annotations

import json
from typing import Dict

from .constants import (
    PROP_PHYSICS_ACCESSORIES,
    PROP_PHYSICS_HAIR,
    PROP_PHYSICS_SKIRT_COAT,
)

# Transient runtime state: {arm_name: {bone_name: [vel_xyz, prev_tail_xyz]}}
_RUNTIME_STATE: Dict[str, Dict[str, list]] = {}

_CAT_TO_PROP = {
    "hair": PROP_PHYSICS_HAIR,
    "skirt_coat": PROP_PHYSICS_SKIRT_COAT,
    "sleeves": PROP_PHYSICS_SKIRT_COAT,
    "ears_tail": PROP_PHYSICS_ACCESSORIES,
    "accessories": PROP_PHYSICS_ACCESSORIES,
}


def reset_wiggle_state(arm_name: str = "") -> None:
    if arm_name:
        _RUNTIME_STATE.pop(arm_name, None)
    else:
        _RUNTIME_STATE.clear()


def _wiggle_frame_handler(scene, depsgraph=None):
    import bpy
    from mathutils import Vector

    for obj in bpy.data.objects:
        if obj.type != "ARMATURE":
            continue
        settings = getattr(obj.data, "acr_settings", None)
        if settings is None or not settings.is_generated or not settings.use_wiggle_physics:
            continue

        # Fast-path: zero cost when all physics sliders are 0.0 (Pose Mode)
        ph = float(obj.get(PROP_PHYSICS_HAIR, 0.0))
        ps = float(obj.get(PROP_PHYSICS_SKIRT_COAT, 0.0))
        pa = float(obj.get(PROP_PHYSICS_ACCESSORIES, 0.0))
        if ph <= 0.001 and ps <= 0.001 and pa <= 0.001:
            continue

        if scene.frame_current <= scene.frame_start:
            reset_wiggle_state(obj.name)
            continue

        state = _RUNTIME_STATE.setdefault(obj.name, {})
        mw = obj.matrix_world
        pbones = obj.pose.bones

        for ch in settings.secondary_chains:
            if not ch.enabled:
                continue
            prop = _CAT_TO_PROP.get(ch.category, PROP_PHYSICS_ACCESSORIES)
            inf = float(obj.get(prop, 0.0))
            if inf <= 0.001:
                continue
            try:
                bones = json.loads(ch.chain_bones_json)
            except (ValueError, TypeError):
                continue

            for bn in bones:
                pb = pbones.get(bn)
                if pb is None:
                    continue
                target_w = mw @ pb.tail
                prev_entry = state.get(bn)
                if prev_entry is None:
                    state[bn] = [Vector((0.0, 0.0, 0.0)), target_w.copy()]
                    continue
                vel, prev_pos = prev_entry
                # Damped spring integration
                stiffness = 0.35
                damping = 0.72
                force = (target_w - prev_pos) * stiffness
                vel = (vel + force) * damping
                cur_pos = prev_pos + vel
                state[bn] = [vel, cur_pos]

                # Apply subtle sway offset in local X/Z rotation
                delta = cur_pos - target_w
                pb.rotation_mode = "XYZ"
                sway = max(-0.45, min(0.45, delta.length * 4.0)) * inf
                pb.rotation_euler.x = max(-0.5, min(0.5, delta.y * 3.5 * inf))
                pb.rotation_euler.z = max(-0.5, min(0.5, delta.x * 3.5 * inf))
                _ = sway


def register_handler():
    import bpy

    if _wiggle_frame_handler not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_wiggle_frame_handler)


def unregister_handler():
    import bpy

    if _wiggle_frame_handler in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_wiggle_frame_handler)
    reset_wiggle_state()
