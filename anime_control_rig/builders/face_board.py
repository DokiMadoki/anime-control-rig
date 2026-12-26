"""Optional 2D Side-Board Expression Picker driving shape keys from one unified Armature Action."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from ..constants import (
    ACR_GENERATED_TAG,
    ACR_ROLE_TAG,
    COL_FACE_BOARD,
    PALETTE_FACE,
    ctrl_name,
)
from ..widgets import assign_widget

# Joystick layout: (ctrl_suffix, grid_col, grid_row, [(axis, sign, candidate_morph_names), ...])
FACE_BOARD_SLOTS: List[Tuple[str, int, int, List[Tuple[str, float, Tuple[str, ...]]]]] = [
    (
        "Blink", 0, 1,
        [
            ("LOC_Y", -1.0, ("まばたき", "Blink", "blink", "eye_blink", "Fcl_EYE_Close")),
            ("LOC_Y", 1.0, ("びっくり", "びっくり２", "Surprised", "surprised", "Fcl_EYE_Surprised")),
            ("LOC_X", 1.0, ("笑い", "Happy Eyes", "Fcl_EYE_Joy")),
            ("LOC_X", -1.0, ("じと目", "Half-Lid", "Fcl_EYE_Close")),
        ],
    ),
    (
        "Wink", 1, 1,
        [
            ("LOC_X", 1.0, ("ウィンク", "ウインク", "Wink L", "Fcl_EYE_Close_L")),
            ("LOC_X", -1.0, ("ウィンク右", "ウインク右", "ｳｨﾝｸ２右", "Wink R", "Fcl_EYE_Close_R")),
            ("LOC_Y", 1.0, ("キリッ", "Sharp Eyes")),
            ("LOC_Y", -1.0, ("なごみ", "Calm Eyes")),
        ],
    ),
    (
        "Vowels", 0, 0,
        [
            ("LOC_Y", -1.0, ("あ", "A", "viseme_a", "vrc.v_aa", "Fcl_MTH_A")),
            ("LOC_Y", 1.0, ("い", "I", "viseme_i", "vrc.v_ih", "Fcl_MTH_I")),
            ("LOC_X", 1.0, ("う", "U", "viseme_u", "vrc.v_ou", "Fcl_MTH_U")),
            ("LOC_X", -1.0, ("お", "O", "viseme_o", "vrc.v_oh", "Fcl_MTH_O")),
        ],
    ),
    (
        "Mood", 1, 0,
        [
            ("LOC_Y", 1.0, ("笑い口", "にこり口", "Smile", "smile", "Fcl_MTH_Joy", "Fcl_MTH_Fun")),
            ("LOC_Y", -1.0, ("△", "∧", "Frown", "Fcl_MTH_Sorrow")),
            ("LOC_X", 1.0, ("え", "E", "viseme_e", "vrc.v_ee", "Fcl_MTH_E")),
            ("LOC_X", -1.0, ("ω", "ワ", "Cat Mouth")),
        ],
    ),
    (
        "Brows", 0, 2,
        [
            ("LOC_Y", 1.0, ("まゆ上", "Brow Up", "Fcl_BRW_Surprised")),
            ("LOC_Y", -1.0, ("まゆ下", "Brow Down")),
            ("LOC_X", 1.0, ("怒り", "Angry", "Fcl_BRW_Angry")),
            ("LOC_X", -1.0, ("困る", "Worried", "Fcl_BRW_Sorrow")),
        ],
    ),
    (
        "FX", 1, 2,
        [
            ("LOC_X", 1.0, ("照れ", "Blush", "blush", "Fcl_ALL_Joy")),
            ("LOC_X", -1.0, ("青ざめ", "Pale")),
            ("LOC_Y", 1.0, ("涙", "Tears")),
            ("LOC_Y", -1.0, ("ハート", "キラキラ目")),
        ],
    ),
]


def match_face_morph(available_names: List[str], candidates: Tuple[str, ...]) -> Optional[str]:
    """Pure-Python matching of the first available shape key name from candidates."""
    avail_set = set(available_names)
    for c in candidates:
        if c in avail_set:
            return c
    low_map = {n.lower(): n for n in available_names}
    for c in candidates:
        if c.lower() in low_map:
            return low_map[c.lower()]
    return None


def _tag(eb, role: str):
    eb[ACR_GENERATED_TAG] = True
    eb[ACR_ROLE_TAG] = role


def build_face_board_edit(arm, spine_created: Dict[str, str], settings) -> Dict[str, str]:
    """Create a compact floating 2D expression joystick board beside the head."""
    from mathutils import Vector

    created: Dict[str, str] = {}
    if not getattr(settings, "enable_face_board", True):
        return created

    ebones = arm.edit_bones
    head_eb = ebones.get(spine_created.get("head", ""))
    if head_eb is None:
        return created

    origin = head_eb.head + Vector((0.34, -0.05, -0.02))
    board = ebones.new(ctrl_name("Face_Board"))
    board.head = origin
    board.tail = origin + Vector((0.0, 0.0, 0.08))
    board.roll = 0.0
    board.parent = head_eb
    board.use_deform = False
    _tag(board, "face_board")
    created["board"] = board.name

    spacing = 0.13
    for suffix, col_idx, row_idx, _slots in FACE_BOARD_SLOTS:
        pos = origin + Vector((col_idx * spacing, 0.0, row_idx * spacing))
        frame = ebones.new(f"MCH_Expr_Frame_{suffix}")
        frame.head = pos
        frame.tail = pos + Vector((0.0, 0.0, 0.04))
        frame.roll = 0.0
        frame.parent = board
        frame.use_deform = False
        _tag(frame, f"expr_frame_{suffix.lower()}")
        created[f"frame_{suffix}"] = frame.name

        knob = ebones.new(ctrl_name(f"Expr_{suffix}"))
        knob.head = pos
        knob.tail = pos + Vector((0.0, 0.0, 0.03))
        knob.roll = 0.0
        knob.parent = frame
        knob.use_deform = False
        _tag(knob, f"expr_{suffix.lower()}")
        created[f"knob_{suffix}"] = knob.name

    return created


def setup_face_board_pose(arm_obj, created: Dict[str, str], collections: Dict[str, object]) -> int:
    """Style joysticks, add location limits (-0.045..+0.045), and drive matched shape keys."""
    import bpy

    if not created:
        return 0
    pbones = arm_obj.pose.bones
    col = collections[COL_FACE_BOARD]
    lim = 0.045

    if "board" in created and created["board"] in pbones:
        bpb = pbones[created["board"]]
        col.assign(bpb.bone)
        if hasattr(bpb.bone, "color"):
            bpb.bone.color.palette = PALETTE_FACE
        assign_widget(bpb, "WGT_Eye_Dot", scale=(1.0, 1.0, 1.0), wire_width=1.8)

    # Collect shape key blocks from child meshes
    mesh_kbs: List[tuple] = []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        if obj.parent == arm_obj or any(m.type == "ARMATURE" and m.object == arm_obj for m in obj.modifiers):
            names = [kb.name for kb in obj.data.shape_keys.key_blocks if kb.name != "Basis"]
            if names:
                mesh_kbs.append((obj.data.shape_keys, names))

    wired_count = 0
    used_kbs = set()

    for suffix, _c, _r, bindings in FACE_BOARD_SLOTS:
        fname = created.get(f"frame_{suffix}")
        if fname and fname in pbones:
            fpb = pbones[fname]
            col.assign(fpb.bone)
            fpb.bone.hide_select = True
            assign_widget(fpb, "WGT_Slider_Frame", scale=(1.0, 1.0, 1.0), wire_width=1.4)

        kname = created.get(f"knob_{suffix}")
        if not kname or kname not in pbones:
            continue
        kpb = pbones[kname]
        col.assign(kpb.bone)
        if hasattr(kpb.bone, "color"):
            kpb.bone.color.palette = PALETTE_FACE
        assign_widget(kpb, "WGT_Slider_Knob", scale=(1.0, 1.0, 1.0), wire_width=2.0)
        kpb.lock_location = (False, True, False)  # X & Z in bone-local (bone points +Z -> Y=up, Z=front)
        kpb.lock_rotation = (True, True, True)
        kpb.lock_scale = (True, True, True)
        clim = kpb.constraints.new("LIMIT_LOCATION")
        clim.name = "ACR_FaceBoard_Limit"
        clim.owner_space = "LOCAL"
        clim.use_min_x = clim.use_max_x = True
        clim.min_x, clim.max_x = -lim, lim
        clim.use_min_z = clim.use_max_z = True
        clim.min_z, clim.max_z = -lim, lim
        clim.use_min_y = clim.use_max_y = True
        clim.min_y = clim.max_y = 0.0

        # Wire matched shape keys (note: board bone points +Z, so vertical axis is local Y -> Z!
        # Wait: let's lock Y instead of Z only? Check: bone tail = pos + (0,0,0.03) so local +Y is world +Z!)
        kpb.lock_location = (False, False, True)
        clim.use_min_y = clim.use_max_y = True
        clim.min_y, clim.max_y = -lim, lim
        clim.use_min_z = clim.use_max_z = True
        clim.min_z = clim.max_z = 0.0

        for sk, names in mesh_kbs:
            for axis_type, sign, cands in bindings:
                match = match_face_morph(names, cands)
                if not match:
                    continue
                kb_id = (sk.name, match)
                if kb_id in used_kbs:
                    continue
                kb = sk.key_blocks.get(match)
                if kb is None:
                    continue
                try:
                    kb.driver_remove("value")
                except (RuntimeError, TypeError):
                    pass
                fc = kb.driver_add("value")
                drv = fc.driver
                drv.type = "SCRIPTED"
                drv.expression = f"max(0.0, min(1.0, ({'-' if sign < 0 else ''}v) / {lim}))"
                var = drv.variables.new()
                var.name = "v"
                var.type = "TRANSFORMS"
                tgt = var.targets[0]
                tgt.id = arm_obj
                tgt.bone_target = kname
                tgt.transform_type = axis_type
                tgt.transform_space = "LOCAL_SPACE"
                used_kbs.add(kb_id)
                wired_count += 1

    return wired_count
