"""Hands & Fingers builder: FK finger controls, per-finger curl macros, and master Fist control."""

from __future__ import annotations

import math
from typing import Dict

from ..constants import (
    ACR_CONSTRAINT_PREFIX,
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_FINGERS,
    COL_FINGER_MACROS,
    FINGER_CURL_RATIOS,
    FINGER_NAMES,
    PALETTE_LEFT,
    PALETTE_RIGHT,
    THUMB_CURL_RATIOS,
    ctrl_name,
)
from ..widgets import assign_widget


def _tag(eb, role: str):
    eb[ACR_GENERATED_TAG] = True
    eb[ACR_ROLE_TAG] = role


def build_hands_edit(
    arm,
    mapping: Dict[str, str],
    limb_created: Dict[str, str],
    side: str,
    settings,
) -> Dict[str, str]:
    """Build finger FK controls + optional macro curl & master Fist controls."""
    from mathutils import Vector

    ebones = arm.edit_bones
    sfx = "L" if side == "l" else "R"
    created: Dict[str, str] = {}

    hand_src = ebones.get(mapping.get(f"hand_{side}", ""))
    if hand_src is None:
        return created

    # Master Fist control offset just above the wrist
    if settings.enable_finger_macros:
        b_fist = ebones.new(ctrl_name(f"Hand_Fist.{sfx}"))
        offset_dir = Vector((0.0, 0.0, 0.065))
        b_fist.head = hand_src.head + offset_dir
        b_fist.tail = b_fist.head + Vector((0.0, 0.0, 0.04))
        b_fist.roll = 0.0
        b_fist.parent = hand_src
        b_fist.use_deform = False
        _tag(b_fist, f"hand_fist_{side}")
        created["fist"] = b_fist.name

    for fname in FINGER_NAMES:
        seg_cids = [f"{fname}_0{i}_{side}" for i in (1, 2, 3)]
        existing = [cid for cid in seg_cids if mapping.get(cid) and mapping[cid] in ebones]
        if not existing:
            continue

        if settings.enable_finger_macros:
            first_src = ebones[mapping[existing[0]]]
            b_macro = ebones.new(ctrl_name(f"Finger_Curl_{fname.title()}.{sfx}"))
            b_macro.head = first_src.head + Vector((0.0, 0.0, 0.032))
            b_macro.tail = b_macro.head + Vector((0.0, 0.0, 0.025))
            b_macro.roll = 0.0
            b_macro.parent = hand_src
            b_macro.use_deform = False
            _tag(b_macro, f"finger_curl_{fname}_{side}")
            created[f"macro_{fname}"] = b_macro.name

    return created


def setup_hands_pose(
    arm_obj,
    mapping: Dict[str, str],
    created: Dict[str, str],
    collections: Dict[str, object],
    side: str,
    settings,
) -> None:
    """Assign finger FK bones to Fingers collection and wire additive macro curl constraints."""
    pbones = arm_obj.pose.bones
    palette = PALETTE_LEFT if side == "l" else PALETTE_RIGHT

    def _col(bname: str, cname: str):
        pb = pbones.get(bname)
        if pb:
            collections[cname].assign(pb.bone)
            if hasattr(pb.bone, "color"):
                pb.bone.color.palette = palette

    fist_name = created.get("fist")
    if fist_name and fist_name in pbones:
        fpb = pbones[fist_name]
        _col(fist_name, COL_FINGER_MACROS)
        assign_widget(fpb, "WGT_Finger_Curl", scale=(1.4, 1.4, 1.4), wire_width=2.0)
        fpb.rotation_mode = "XYZ"
        fpb.lock_location = (True, True, True)
        fpb.lock_scale = (True, True, True)

    for fname in FINGER_NAMES:
        macro_name = created.get(f"macro_{fname}")
        if macro_name and macro_name in pbones:
            mpb = pbones[macro_name]
            _col(macro_name, COL_FINGER_MACROS)
            assign_widget(mpb, "WGT_Finger_Curl", scale=(0.9, 0.9, 0.9), wire_width=1.7)
            mpb.rotation_mode = "XYZ"
            mpb.lock_location = (True, True, True)
            mpb.lock_scale = (True, True, True)

        ratios = THUMB_CURL_RATIOS if fname == "thumb" else FINGER_CURL_RATIOS
        for idx in (1, 2, 3):
            cid = f"{fname}_0{idx}_{side}"
            def_name = mapping.get(cid)
            if not def_name or def_name not in pbones:
                continue
            dpb = pbones[def_name]
            _col(def_name, COL_FINGERS)

            if settings.enable_finger_macros and macro_name and macro_name in pbones:
                c = dpb.constraints.new("COPY_ROTATION")
                c.name = f"{ACR_CONSTRAINT_PREFIX}Curl_{fname}_{idx}"
                c.target = arm_obj
                c.subtarget = macro_name
                c.use_x = True
                c.use_y = False
                c.use_z = (idx == 1)  # Spread on base knuckle
                c.mix_mode = "ADD"
                c.target_space = "LOCAL"
                c.owner_space = "LOCAL"
                c.influence = ratios[idx - 1]

            if settings.enable_finger_macros and fist_name and fist_name in pbones:
                cf = dpb.constraints.new("COPY_ROTATION")
                cf.name = f"{ACR_CONSTRAINT_PREFIX}Fist_{fname}_{idx}"
                cf.target = arm_obj
                cf.subtarget = fist_name
                cf.use_x = True
                cf.use_y = False
                cf.use_z = False
                cf.mix_mode = "ADD"
                cf.target_space = "LOCAL"
                cf.owner_space = "LOCAL"
                cf.influence = ratios[idx - 1]
