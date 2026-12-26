"""Automated Rig Health Validator: rest-pose pop, floor penetration, physics default, drivers."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from .constants import (
    PROP_EYE_AIM_TRACK,
    PROP_IK_ARM_L,
    PROP_IK_ARM_R,
    PROP_IK_LEG_L,
    PROP_IK_LEG_R,
    PROP_PHYSICS_ACCESSORIES,
    PROP_PHYSICS_HAIR,
    PROP_PHYSICS_SKIRT_COAT,
    REQUIRED_CORE_BONES,
)
from .rig_builder import get_active_mapping_dict


def _rot_diff_deg(mat_a, mat_b) -> float:
    qa = mat_a.to_quaternion()
    qb = mat_b.to_quaternion()
    dot = min(1.0, max(-1.0, abs(qa.dot(qb))))
    return math.degrees(2.0 * math.acos(dot))


def validate_rig(armature_obj) -> Tuple[bool, List[Tuple[str, str, str]]]:
    """Run health diagnostics on the generated control rig.

    Returns (all_ok, [(status, check_name, detail), ...]) where status is PASS / WARN / FAIL.
    """
    import bpy
    from mathutils import Vector

    results: List[Tuple[str, str, str]] = []
    settings = armature_obj.data.acr_settings
    mapping = get_active_mapping_dict(armature_obj)
    pbones = armature_obj.pose.bones

    # 1. Mapping completeness
    missing = [cid for cid in REQUIRED_CORE_BONES if cid not in mapping]
    if not missing:
        results.append(("PASS", "Core Bone Mapping", f"{len(mapping)} bones mapped"))
    else:
        results.append(("WARN", "Core Bone Mapping", f"Missing: {', '.join(missing)}"))

    # 2. Rest-Pose Displacement check (compare rest matrix_local vs evaluated pose matrix)
    max_loc_drift = 0.0
    max_rot_drift = 0.0
    worst_loc_bone = ""
    worst_rot_bone = ""
    extra_drift_ids = ("shoulder_l", "shoulder_r", "neck", "upper_chest", "pelvis", "eye_l", "eye_r")
    drift_targets = [mapping[cid] for cid in (*REQUIRED_CORE_BONES, *extra_drift_ids) if cid in mapping]
    drift_targets.extend([
        "CTRL_Root", "CTRL_Head", "CTRL_Eye_Target",
        "CTRL_Hand_IK.L", "CTRL_Hand_IK.R",
        "CTRL_Foot_IK.L", "CTRL_Foot_IK.R",
    ])
    for bname in dict.fromkeys(drift_targets):
        pb = pbones.get(bname)
        if pb is None:
            continue
        loc_diff = (pb.head - pb.bone.head_local).length
        rot_diff = _rot_diff_deg(pb.bone.matrix_local, pb.matrix)
        if loc_diff > max_loc_drift:
            max_loc_drift = loc_diff
            worst_loc_bone = bname
        if rot_diff > max_rot_drift:
            max_rot_drift = rot_diff
            worst_rot_bone = bname

    if max_loc_drift <= 0.005 and max_rot_drift <= 1.0:
        results.append(("PASS", "Rest-Pose Drift", f"Max {max_loc_drift:.4f} m / {max_rot_drift:.2f}°"))
    else:
        results.append((
            "FAIL",
            "Rest-Pose Drift",
            f"Loc {max_loc_drift:.4f} m ({worst_loc_bone}) / Rot {max_rot_drift:.2f}° ({worst_rot_bone})",
        ))

    # 3. Rest-pose pop check (IK 0->1 and Eye Aim 0->1)
    saved_props = {}
    for prop in (PROP_IK_ARM_L, PROP_IK_ARM_R, PROP_IK_LEG_L, PROP_IK_LEG_R, PROP_EYE_AIM_TRACK):
        if prop in armature_obj:
            saved_props[prop] = armature_obj[prop]

    max_pop_deg = 0.0
    pop_bone = ""
    check_pairs = [
        (PROP_IK_ARM_L, ("upper_arm_l", "forearm_l", "hand_l")),
        (PROP_IK_ARM_R, ("upper_arm_r", "forearm_r", "hand_r")),
        (PROP_IK_LEG_L, ("thigh_l", "shin_l", "foot_l")),
        (PROP_IK_LEG_R, ("thigh_r", "shin_r", "foot_r")),
        (PROP_EYE_AIM_TRACK, ("eye_l", "eye_r")),
    ]
    for prop, cids in check_pairs:
        if prop not in armature_obj:
            continue
        armature_obj[prop] = 0.0
        bpy.context.view_layer.update()
        base_mats = {
            cid: pbones[mapping[cid]].matrix.copy()
            for cid in cids
            if cid in mapping and mapping[cid] in pbones
        }
        armature_obj[prop] = 1.0
        bpy.context.view_layer.update()
        for cid, mat0 in base_mats.items():
            diff = _rot_diff_deg(mat0, pbones[mapping[cid]].matrix)
            if diff > max_pop_deg:
                max_pop_deg = diff
                pop_bone = f"{prop}:{cid}"

    # Restore saved props
    for prop, val in saved_props.items():
        armature_obj[prop] = val
    bpy.context.view_layer.update()

    if max_pop_deg <= 0.5:
        results.append(("PASS", "Rest-Pose Pop", f"Max diff {max_pop_deg:.2f}° ({pop_bone or 'none'})"))
    elif max_pop_deg <= 2.5:
        results.append(("WARN", "Rest-Pose Pop", f"Max diff {max_pop_deg:.2f}° on {pop_bone}"))
    else:
        results.append(("FAIL", "Rest-Pose Pop", f"Max diff {max_pop_deg:.2f}° on {pop_bone}"))

    # 4. Foot roll floor penetration check (heel rock, ball peel, toe-tip, bank) on evaluated shoe mesh + toe bone
    floor_z = float(settings.floor_z)
    mesh_objs = [
        o for o in bpy.data.objects
        if o.type == "MESH" and (o.parent == armature_obj or any(m.type == "ARMATURE" and m.object == armature_obj for m in o.modifiers))
    ]
    min_foot_z = None
    ball_peel_lifts = True
    worst_roll_case = ""

    def _eval_shoe_min_z(vgroup_names):
        deps = bpy.context.evaluated_depsgraph_get()
        best = None
        for mobj in mesh_objs:
            vgs = {mobj.vertex_groups[n].index for n in vgroup_names if n in mobj.vertex_groups}
            if not vgs:
                continue
            em = mobj.evaluated_get(deps)
            me = em.to_mesh()
            mw = em.matrix_world
            for i, v in enumerate(me.vertices):
                orig_v = mobj.data.vertices[i]
                if any(g.group in vgs and g.weight > 0.2 for g in orig_v.groups):
                    z = (mw @ v.co).z
                    if best is None or z < best:
                        best = z
            em.to_mesh_clear()
        return best

    for side, sfx in (("l", "L"), ("r", "R")):
        roll_pb = pbones.get(f"CTRL_Foot_Roll.{sfx}")
        toe_name = mapping.get(f"toe_{side}")
        foot_name = mapping.get(f"foot_{side}")
        toe_pb = pbones.get(toe_name) if toe_name else None
        foot_pb = pbones.get(foot_name) if foot_name else None
        if not (roll_pb and toe_pb):
            continue
        vgroups = {n for n in (foot_name, toe_name) if n}
        orig_rot = roll_pb.rotation_euler.copy()
        roll_pb.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()
        rest_ankle_z = (armature_obj.matrix_world @ foot_pb.head).z if foot_pb else 0.0

        for label, rx, ry in (
            ("heel_-30", -30.0, 0.0),
            ("rest_0", 0.0, 0.0),
            ("ball_+30", 30.0, 0.0),
            ("ball_+45", 45.0, 0.0),
            ("toetip_+75", 75.0, 0.0),
            ("bank_-25", 0.0, -25.0),
            ("bank_+25", 0.0, 25.0),
        ):
            roll_pb.rotation_euler = (math.radians(rx), math.radians(ry), 0.0)
            bpy.context.view_layer.update()
            z_val = _eval_shoe_min_z(vgroups)
            if z_val is None:
                z_val = (armature_obj.matrix_world @ toe_pb.head).z
            if min_foot_z is None or z_val < min_foot_z:
                min_foot_z = z_val
                worst_roll_case = f"{sfx}:{label}"
            if label == "ball_+30" and foot_pb is not None:
                ankle_z_peel = (armature_obj.matrix_world @ foot_pb.head).z
                if ankle_z_peel <= rest_ankle_z + 0.005:
                    ball_peel_lifts = False

        roll_pb.rotation_euler = orig_rot
        bpy.context.view_layer.update()

    if min_foot_z is None:
        results.append(("WARN", "Foot Roll Floor", "No Toe/Foot_Roll bones to test"))
    elif min_foot_z >= floor_z - 0.008 and ball_peel_lifts:
        results.append(("PASS", "Foot Roll Floor", f"Min Z = {min_foot_z:.4f} ({worst_roll_case}, floor {floor_z:.4f})"))
    elif not ball_peel_lifts:
        results.append(("FAIL", "Foot Roll Floor", "Ball peel (+30°) did not lift ankle UP"))
    else:
        results.append(("FAIL", "Foot Roll Floor", f"Clipped to Z = {min_foot_z:.4f} at {worst_roll_case} (floor {floor_z:.4f})"))

    # 4. Physics defaults check (must be 0.0 Pose Mode)
    bad_phys = [
        p for p in (PROP_PHYSICS_HAIR, PROP_PHYSICS_SKIRT_COAT, PROP_PHYSICS_ACCESSORIES)
        if p in armature_obj and float(armature_obj[p]) != 0.0
    ]
    if not bad_phys:
        results.append(("PASS", "Physics Defaults", "All physics groups default to 0.0 (Pose Mode)"))
    else:
        results.append(("WARN", "Physics Defaults", f"Non-zero physics: {', '.join(bad_phys)}"))

    # 5. Root move sanity check
    root_pb = pbones.get("CTRL_Root")
    hips_name = mapping.get("hips")
    hips_pb = pbones.get(hips_name) if hips_name else None
    if root_pb and hips_pb:
        orig_loc = root_pb.location.copy()
        before = (armature_obj.matrix_world @ hips_pb.head).copy()
        root_pb.location = orig_loc + Vector((0.5, 0.0, 0.0))
        bpy.context.view_layer.update()
        after = (armature_obj.matrix_world @ hips_pb.head).copy()
        delta = (after - before).length
        root_pb.location = orig_loc
        bpy.context.view_layer.update()
        if delta > 0.45:
            results.append(("PASS", "Root Translation", f"Hips followed Root ({delta:.3f} m)"))
        else:
            results.append(("FAIL", "Root Translation", f"Hips moved only {delta:.3f} m (stuck bones?)"))

    # 6. Broken drivers check
    broken = []
    if armature_obj.animation_data:
        for fc in armature_obj.animation_data.drivers:
            if not fc.is_valid:
                broken.append(fc.data_path)
    if not broken:
        results.append(("PASS", "Drivers", "0 broken drivers"))
    else:
        results.append(("FAIL", "Drivers", f"{len(broken)} broken driver(s): {broken[0]}"))

    all_ok = all(status != "FAIL" for status, _, _ in results)
    settings.validation_ok = all_ok
    settings.validation_report = "\n".join(f"[{s}] {n}: {d}" for s, n, d in results)
    return all_ok, results
