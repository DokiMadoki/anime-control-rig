"""Anime Control Rig (MMD & VRM) Blender Extension."""

bl_info = {
    "name": "Anime Control Rig (MMD & VRM)",
    "author": "Anime Control Rig Contributors",
    "version": (0, 3, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Anime Rig",
    "description": "Auto-generate and non-destructively fine-tune studio control rigs for MMD and VRM character models.",
    "category": "Rigging",
}

try:
    import bpy as _bpy  # noqa: F401
except ImportError:
    _bpy = None

if _bpy is not None:
    from . import operators, properties, ui_panel, wiggle_bridge


def register():
    properties.register()
    operators.register()
    ui_panel.register()
    wiggle_bridge.register_handler()


def unregister():
    wiggle_bridge.unregister_handler()
    ui_panel.unregister()
    operators.unregister()
    properties.unregister()
