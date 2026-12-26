"""Auto-wire sculpted corrective shape keys (pose-space deformers) when present on meshes."""

from __future__ import annotations

from typing import Dict

_CORRECTIVE_SPECS = [
    ("Corrective_Shoulder_L", "upper_arm_l", "ROT_Z", 1.2),
    ("Corrective_Shoulder_R", "upper_arm_r", "ROT_Z", -1.2),
    ("Corrective_Elbow_L", "forearm_l", "ROT_X", 1.5),
    ("Corrective_Elbow_R", "forearm_r", "ROT_X", 1.5),
    ("Corrective_Knee_L", "shin_l", "ROT_X", 1.6),
    ("Corrective_Knee_R", "shin_r", "ROT_X", 1.6),
]


def setup_correctives(arm_obj, mapping: Dict[str, str], settings) -> int:
    """Wire any sculpted Corrective_* shape keys to their driving DEF bone rotation."""
    import bpy

    if not getattr(settings, "enable_correctives", True):
        return 0

    wired = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        if not (obj.parent == arm_obj or any(m.type == "ARMATURE" and m.object == arm_obj for m in obj.modifiers)):
            continue
        kbs = obj.data.shape_keys.key_blocks
        for sk_name, cid, ttype, threshold in _CORRECTIVE_SPECS:
            kb = kbs.get(sk_name)
            bname = mapping.get(cid)
            if kb is None or not bname:
                continue
            try:
                kb.driver_remove("value")
            except (RuntimeError, TypeError):
                pass
            fc = kb.driver_add("value")
            drv = fc.driver
            drv.type = "SCRIPTED"
            sign = "-" if threshold < 0 else ""
            drv.expression = f"max(0.0, min(1.0, {sign}v / {abs(threshold):.2f}))"
            var = drv.variables.new()
            var.name = "v"
            var.type = "TRANSFORMS"
            tgt = var.targets[0]
            tgt.id = arm_obj
            tgt.bone_target = bname
            tgt.transform_type = ttype
            tgt.transform_space = "LOCAL_SPACE"
            wired += 1
    return wired
