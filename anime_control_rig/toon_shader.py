"""One-click Anime / Toon Eevee shader setup for MMD & VRM models."""

from __future__ import annotations

from typing import Dict

_UNLIT_KEYWORDS = ("eye", "iris", "pupil", "highlight", "blush", "fx", "tear", "目", "瞳", "照れ", "涙", "ハイライト")
_SEMI_TRANS_KEYWORDS = ("shadow", "alpha", "glass", "ghost", "fx", "影", "カミカゲ", "透明")


def _get_or_create_toon_group(group_name: str):
    import bpy

    ng = bpy.data.node_groups.get(group_name)
    if ng is not None:
        return ng

    ng = bpy.data.node_groups.new(group_name, "ShaderNodeTree")
    ng.interface.new_socket("Base Color", in_out="INPUT", socket_type="NodeSocketColor")
    s_alpha = ng.interface.new_socket("Alpha", in_out="INPUT", socket_type="NodeSocketFloat")
    s_alpha.default_value = 1.0
    s_unlit = ng.interface.new_socket("Unlit Factor", in_out="INPUT", socket_type="NodeSocketFloat")
    s_unlit.default_value = 0.0
    s_unlit.min_value = 0.0
    s_unlit.max_value = 1.0
    s_rim = ng.interface.new_socket("Rim Strength", in_out="INPUT", socket_type="NodeSocketFloat")
    s_rim.default_value = 0.18
    ng.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")

    nodes = ng.nodes
    links = ng.links
    n_in = nodes.new("NodeGroupInput")
    n_in.location = (-700, 0)
    n_out = nodes.new("NodeGroupOutput")
    n_out.location = (650, 0)

    diff = nodes.new("ShaderNodeBsdfDiffuse")
    diff.location = (-450, 120)
    s2r = nodes.new("ShaderNodeShaderToRGB")
    s2r.location = (-260, 120)
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-60, 120)
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.62, 0.58, 0.68, 1.0)
    cr.elements[1].position = 0.28
    cr.elements[1].color = (1.0, 1.0, 1.0, 1.0)

    mul_col = nodes.new("ShaderNodeMix")
    mul_col.data_type = "RGBA"
    mul_col.blend_type = "MULTIPLY"
    mul_col.inputs["Factor"].default_value = 1.0
    mul_col.location = (180, 120)

    # Rim highlight
    lw = nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    lw.location = (-260, -140)
    add_rim = nodes.new("ShaderNodeMix")
    add_rim.data_type = "RGBA"
    add_rim.blend_type = "ADD"
    add_rim.location = (340, 60)

    # Unlit bypass for eyes/blush/FX
    mix_unlit = nodes.new("ShaderNodeMix")
    mix_unlit.data_type = "RGBA"
    mix_unlit.location = (490, 80)

    em = nodes.new("ShaderNodeEmission")
    em.location = (490, -80)
    trans = nodes.new("ShaderNodeBsdfTransparent")
    trans.location = (490, -210)
    mix_alpha = nodes.new("ShaderNodeMixShader")
    mix_alpha.location = (600, -40)

    links.new(diff.outputs["BSDF"], s2r.inputs["Shader"])
    links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
    links.new(n_in.outputs["Base Color"], mul_col.inputs[6])
    links.new(ramp.outputs["Color"], mul_col.inputs[7])
    links.new(n_in.outputs["Rim Strength"], add_rim.inputs["Factor"])
    links.new(mul_col.outputs[2], add_rim.inputs[6])
    links.new(lw.outputs["Facing"], add_rim.inputs[7])
    links.new(n_in.outputs["Unlit Factor"], mix_unlit.inputs["Factor"])
    links.new(add_rim.outputs[2], mix_unlit.inputs[6])
    links.new(n_in.outputs["Base Color"], mix_unlit.inputs[7])
    links.new(mix_unlit.outputs[2], em.inputs["Color"])
    links.new(n_in.outputs["Alpha"], mix_alpha.inputs["Fac"])
    links.new(trans.outputs["BSDF"], mix_alpha.inputs[1])
    links.new(em.outputs["Emission"], mix_alpha.inputs[2])
    links.new(mix_alpha.outputs["Shader"], n_out.inputs["Shader"])
    return ng


def _extract_base_color_image(mat):
    """Best-effort extraction of base color image texture from mmd_shader / MToon / Principled."""
    if not mat.use_nodes or mat.node_tree is None:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image is not None:
            low = (n.name + " " + n.label).lower()
            if "sphere" in low or "toon" in low or "normal" in low or "matcap" in low:
                continue
            return n.image
    return None


def apply_anime_toon_shader(arm_obj) -> Dict[str, object]:
    """Convert character materials to a shared Anime/Toon Eevee node group & configure Eevee."""
    import bpy

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    ng = _get_or_create_toon_group(f"{arm_obj.name}_Anime_Toon")
    meshes = [
        o for o in bpy.data.objects
        if o.type == "MESH" and (o.parent == arm_obj or any(m.type == "ARMATURE" and m.object == arm_obj for m in o.modifiers))
    ]
    mats_done = set()
    for mobj in meshes:
        for slot in mobj.material_slots:
            mat = slot.material
            if mat is None or mat.name in mats_done:
                continue
            mats_done.add(mat.name)
            mat.use_nodes = True
            nt = mat.node_tree
            img = _extract_base_color_image(mat)
            low = mat.name.lower()
            is_unlit = any(k in low for k in _UNLIT_KEYWORDS)
            is_semi = any(k in low for k in _SEMI_TRANS_KEYWORDS)

            # Skip if already converted to our group
            if nt.nodes.get("ACR_Toon_Group"):
                continue

            out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
            if out_node is None:
                out_node = nt.nodes.new("ShaderNodeOutputMaterial")

            grp = nt.nodes.new("ShaderNodeGroup")
            grp.name = "ACR_Toon_Group"
            grp.node_tree = ng
            grp.location = (out_node.location.x - 240, out_node.location.y)
            grp.inputs["Unlit Factor"].default_value = 1.0 if is_unlit else 0.0

            if img is not None:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.image = img
                tex.location = (out_node.location.x - 520, out_node.location.y)
                nt.links.new(tex.outputs["Color"], grp.inputs["Base Color"])
                nt.links.new(tex.outputs["Alpha"], grp.inputs["Alpha"])
            else:
                grp.inputs["Base Color"].default_value = (0.9, 0.9, 0.9, 1.0)
                grp.inputs["Alpha"].default_value = 1.0

            # Preserve existing ACR_Outfit_Hide_Mix if present
            hide_mix = nt.nodes.get("ACR_Outfit_Hide_Mix")
            if hide_mix is not None:
                nt.links.new(grp.outputs["Shader"], hide_mix.inputs[1])
            else:
                nt.links.new(grp.outputs["Shader"], out_node.inputs["Surface"])

            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED" if is_semi else "DITHERED"

    # Ensure a flattering 3/4 Sun light exists
    has_sun = any(o.type == "LIGHT" and o.data.type == "SUN" for o in bpy.data.objects)
    if not has_sun:
        ldata = bpy.data.lights.new("ACR_Key_Sun", type="SUN")
        ldata.energy = 2.6
        lobj = bpy.data.objects.new("ACR_Key_Sun", ldata)
        lobj.rotation_euler = (0.95, 0.15, -0.55)
        scene.collection.objects.link(lobj)

    return {"node_group": ng.name, "materials_converted": len(mats_done), "added_sun": not has_sun}
