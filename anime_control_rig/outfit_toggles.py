"""Auto-detected Boolean Outfit & Material Toggles (Hide_<Part> drivers on alpha & visibility)."""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

from .mapper import contains_japanese

# Core body parts that must NEVER be offered as outfit hide toggles
_EXCLUDE_KEYWORDS = (
    "skin", "body", "face", "head", "eye", "iris", "pupil", "brow", "lash",
    "mouth", "lip", "tooth", "teeth", "tongue", "hair", "bang", "blush", "tear",
    "shadow", "outline", "edge", "line", "肌", "顔", "目", "瞳", "眉", "まゆ",
    "口", "歯", "舌", "髪", "照れ", "涙", "影", "カミカゲ",
)

# Toggleable outfit / prop keywords -> clean English group label
_TOGGLE_KEYWORDS: List[tuple[str, tuple[str, ...]]] = [
    ("Coat", ("coat", "overcoat", "trench", "コート")),
    ("Jacket", ("jacket", "blazer", "cardigan", "vest", "ジャケット", "上着")),
    ("Cape", ("cape", "cloak", "mantle", "shawl", "マント", "ケープ")),
    ("Hat", ("hat", "cap", "beret", "crown", "tiara", "halo", "帽子", "ハット")),
    ("Glasses", ("glass", "eyeglass", "goggle", "spec", "眼鏡", "メガネ")),
    ("Scarf", ("scarf", "muffler", "stoal", "stole", "マフラー", "スカーフ")),
    ("Ribbon", ("ribbon", "bow", "tie", "necktie", "リボン", "ネクタイ")),
    ("Bag", ("bag", "pouch", "backpack", "purse", "鞄", "バッグ")),
    ("Book", ("book", "tome", "journal", "diary", "本", "手帳")),
    ("Pen", ("featherpen", "quill", "pen", "wand", "staff", "羽ペン", "ペン", "杖")),
    ("Wings", ("wing", "feather", "羽", "翼")),
    ("Weapon", ("sword", "gun", "blade", "weapon", "mic", "microphone", "剣", "銃", "マイク")),
    ("Apron", ("apron", "エプロン")),
    ("Gloves", ("glove", "mitt", "手袋")),
    ("Shoes", ("shoe", "boot", "sandal", "heel", "靴", "ブーツ")),
    ("Accessory", ("acc", "charm", "pendant", "necklace", "bell", "choker", "pin", "clip", "飾", "アクセ")),
]


def classify_outfit_toggle(name: str) -> Optional[str]:
    """Return a clean English toggle group name if *name* looks like a toggleable outfit/prop."""
    if not name:
        return None
    low = name.lower()
    if any(kw in low for kw in _EXCLUDE_KEYWORDS):
        # Allow explicit compound props like FeatherPen even if 羽 is in both
        if not any(p in low for p in ("pen", "book", "hat", "coat", "cape", "glass", "羽ペン")):
            return None
    for label, keywords in _TOGGLE_KEYWORDS:
        if any(kw in low for kw in keywords):
            return label
    return None


def _ensure_bool_prop(arm_obj, key: str, default: bool = False, desc: str = ""):
    if key not in arm_obj:
        arm_obj[key] = bool(default)
    try:
        ui = arm_obj.id_properties_ui(key)
        ui.update(description=desc)
    except Exception:
        pass


def _add_bool_driver(owner, data_path: str, arm_obj, prop_name: str, expr: str = "v"):
    try:
        owner.driver_remove(data_path)
    except (RuntimeError, TypeError):
        pass
    fc = owner.driver_add(data_path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    drv.expression = expr
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    tgt = var.targets[0]
    tgt.id_type = "OBJECT"
    tgt.id = arm_obj
    tgt.data_path = f'["{prop_name}"]'
    return fc


def _wire_material_hide_driver(mat, arm_obj, prop_name: str) -> bool:
    """Wrap a material's Surface output in a Mix Shader (Transparent BSDF) driven by Hide_*."""
    if mat is None or not mat.use_nodes or mat.node_tree is None:
        return False
    nt = mat.node_tree
    out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out_node is None:
        out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if out_node is None or not out_node.inputs["Surface"].is_linked:
        return False

    mix_name = "ACR_Outfit_Hide_Mix"
    trans_name = "ACR_Outfit_Hide_Trans"
    mix = nt.nodes.get(mix_name)
    trans = nt.nodes.get(trans_name)
    if mix is None:
        src_socket = out_node.inputs["Surface"].links[0].from_socket
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        trans.name = trans_name
        trans.location = (out_node.location.x - 220, out_node.location.y - 160)
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.name = mix_name
        mix.location = (out_node.location.x - 160, out_node.location.y)
        nt.links.new(src_socket, mix.inputs[1])
        nt.links.new(trans.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out_node.inputs["Surface"])

    _add_bool_driver(mix.inputs["Fac"], "default_value", arm_obj, prop_name, "v")
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    return True


def setup_outfit_toggles(arm_obj) -> Dict[str, int]:
    """Auto-detect toggleable outfit/prop materials & meshes and wire Boolean Hide_* toggles."""
    import bpy

    meshes = [
        o for o in bpy.data.objects
        if o.type == "MESH" and (o.parent == arm_obj or any(m.type == "ARMATURE" and m.object == arm_obj for m in o.modifiers))
    ]
    groups: Dict[str, dict] = {}
    mats_seen = set()

    for mobj in meshes:
        # Check separate prop mesh object name
        mcat = classify_outfit_toggle(mobj.name)
        if mcat and len(meshes) > 1:
            g = groups.setdefault(mcat, {"materials": [], "objects": []})
            g["objects"].append(mobj)

        for slot in mobj.material_slots:
            mat = slot.material
            if mat is None or mat.name in mats_seen:
                continue
            mats_seen.add(mat.name)
            cat = classify_outfit_toggle(mat.name)
            if cat:
                g = groups.setdefault(cat, {"materials": [], "objects": []})
                g["materials"].append(mat)

    wired_keys: List[str] = []
    mat_count = 0
    obj_count = 0
    for cat, targets in sorted(groups.items()):
        prop_name = f"Hide_{re.sub(r'[^A-Za-z0-9_]', '_', cat)}"
        _ensure_bool_prop(arm_obj, prop_name, False, f"Hide/show {cat}")
        for mat in targets["materials"]:
            if _wire_material_hide_driver(mat, arm_obj, prop_name):
                mat_count += 1
        for mobj in targets["objects"]:
            _add_bool_driver(mobj, "hide_viewport", arm_obj, prop_name, "v")
            _add_bool_driver(mobj, "hide_render", arm_obj, prop_name, "v")
            obj_count += 1
        wired_keys.append(prop_name)

    arm_obj.data.acr_settings.outfit_toggles_json = json.dumps(wired_keys)
    arm_obj.update_tag()
    return {"toggles": len(wired_keys), "materials": mat_count, "objects": obj_count}
