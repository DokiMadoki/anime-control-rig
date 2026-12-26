"""Pure-Python MMD/VRM bone mapping, secondary chain classification, and Blender adapters."""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

from .constants import CANONICAL_BONES, FINGER_NAMES

# Japanese MMD standard & common Hololive / PMX variants -> canonical ID
MMD_JP_BONE_MAP: Dict[str, str] = {
    "全ての親": "root",
    "センター": "cog",
    "グルーブ": "cog",
    "腰": "pelvis",
    "下半身": "hips",
    "上半身": "spine",
    "上半身2": "chest",
    "上半身3": "upper_chest",
    "首": "neck",
    "頭": "head",
    "左目": "eye_l",
    "右目": "eye_r",
    "目.L": "eye_l",
    "目.R": "eye_r",
    "左目瞳": "eye_l",
    "右目瞳": "eye_r",
    "あご": "jaw",
    "顎": "jaw",
    "左肩": "shoulder_l",
    "右肩": "shoulder_r",
    "左腕": "upper_arm_l",
    "右腕": "upper_arm_r",
    "左腕捩": "upper_arm_twist_l",
    "右腕捩": "upper_arm_twist_r",
    "左腕捩れ": "upper_arm_twist_l",
    "右腕捩れ": "upper_arm_twist_r",
    "左ひじ": "forearm_l",
    "右ひじ": "forearm_r",
    "左肘": "forearm_l",
    "右肘": "forearm_r",
    "左手捩": "forearm_twist_l",
    "右手捩": "forearm_twist_r",
    "左手捩れ": "forearm_twist_l",
    "右手捩れ": "forearm_twist_r",
    "左手首": "hand_l",
    "右手首": "hand_r",
    "左足": "thigh_l",
    "右足": "thigh_r",
    "左足D": "thigh_l",
    "右足D": "thigh_r",
    "左ひざ": "shin_l",
    "右ひざ": "shin_r",
    "左膝": "shin_l",
    "右膝": "shin_r",
    "左ひざD": "shin_l",
    "右ひざD": "shin_r",
    "左足首": "foot_l",
    "右足首": "foot_r",
    "左足首D": "foot_l",
    "右足首D": "foot_r",
    "左つま先": "toe_l",
    "右つま先": "toe_r",
    "左つま先ＩＫ": "toe_l",
    "右つま先ＩＫ": "toe_r",
    "左足先EX": "toe_l",
    "右足先EX": "toe_r",
    # mmd_tools Blenderized JP + .L/.R bone names (handles rigs without name_j metadata)
    "肩.L": "shoulder_l",
    "肩.R": "shoulder_r",
    "腕.L": "upper_arm_l",
    "腕.R": "upper_arm_r",
    "腕捩.L": "upper_arm_twist_l",
    "腕捩.R": "upper_arm_twist_r",
    "腕捩れ.L": "upper_arm_twist_l",
    "腕捩れ.R": "upper_arm_twist_r",
    "ひじ.L": "forearm_l",
    "ひじ.R": "forearm_r",
    "肘.L": "forearm_l",
    "肘.R": "forearm_r",
    "手捩.L": "forearm_twist_l",
    "手捩.R": "forearm_twist_r",
    "手捩れ.L": "forearm_twist_l",
    "手捩れ.R": "forearm_twist_r",
    "手首.L": "hand_l",
    "手首.R": "hand_r",
    "足.L": "thigh_l",
    "足.R": "thigh_r",
    "足D.L": "thigh_l",
    "足D.R": "thigh_r",
    "ひざ.L": "shin_l",
    "ひざ.R": "shin_r",
    "膝.L": "shin_l",
    "膝.R": "shin_r",
    "ひざD.L": "shin_l",
    "ひざD.R": "shin_r",
    "足首.L": "foot_l",
    "足首.R": "foot_r",
    "足首D.L": "foot_l",
    "足首D.R": "foot_r",
    "つま先.L": "toe_l",
    "つま先.R": "toe_r",
    "つま先ＩＫ.L": "toe_l",
    "つま先ＩＫ.R": "toe_r",
    "足先EX.L": "toe_l",
    "足先EX.R": "toe_r",
    "親指０.L": "thumb_01_l",
    "親指１.L": "thumb_02_l",
    "親指２.L": "thumb_03_l",
    "親指０.R": "thumb_01_r",
    "親指１.R": "thumb_02_r",
    "親指２.R": "thumb_03_r",
    "親指0.L": "thumb_01_l",
    "親指1.L": "thumb_02_l",
    "親指2.L": "thumb_03_l",
    "親指0.R": "thumb_01_r",
    "親指1.R": "thumb_02_r",
    "親指2.R": "thumb_03_r",
    "人指１.L": "index_01_l",
    "人指２.L": "index_02_l",
    "人指３.L": "index_03_l",
    "人指１.R": "index_01_r",
    "人指２.R": "index_02_r",
    "人指３.R": "index_03_r",
    "人指1.L": "index_01_l",
    "人指2.L": "index_02_l",
    "人指3.L": "index_03_l",
    "人指1.R": "index_01_r",
    "人指2.R": "index_02_r",
    "人指3.R": "index_03_r",
    "中指１.L": "middle_01_l",
    "中指２.L": "middle_02_l",
    "中指３.L": "middle_03_l",
    "中指１.R": "middle_01_r",
    "中指２.R": "middle_02_r",
    "中指３.R": "middle_03_r",
    "中指1.L": "middle_01_l",
    "中指2.L": "middle_02_l",
    "中指3.L": "middle_03_l",
    "中指1.R": "middle_01_r",
    "中指2.R": "middle_02_r",
    "中指3.R": "middle_03_r",
    "薬指１.L": "ring_01_l",
    "薬指２.L": "ring_02_l",
    "薬指３.L": "ring_03_l",
    "薬指１.R": "ring_01_r",
    "薬指２.R": "ring_02_r",
    "薬指３.R": "ring_03_r",
    "薬指1.L": "ring_01_l",
    "薬指2.L": "ring_02_l",
    "薬指3.L": "ring_03_l",
    "薬指1.R": "ring_01_r",
    "薬指2.R": "ring_02_r",
    "薬指3.R": "ring_03_r",
    "小指１.L": "pinky_01_l",
    "小指２.L": "pinky_02_l",
    "小指３.L": "pinky_03_l",
    "小指１.R": "pinky_01_r",
    "小指２.R": "pinky_02_r",
    "小指３.R": "pinky_03_r",
    "小指1.L": "pinky_01_l",
    "小指2.L": "pinky_02_l",
    "小指3.L": "pinky_03_l",
    "小指1.R": "pinky_01_r",
    "小指2.R": "pinky_02_r",
    "小指3.R": "pinky_03_r",
    # Fingers (JP)
    "左親指０": "thumb_01_l",
    "左親指１": "thumb_02_l",
    "左親指２": "thumb_03_l",
    "右親指０": "thumb_01_r",
    "右親指１": "thumb_02_r",
    "右親指２": "thumb_03_r",
    "左親指0": "thumb_01_l",
    "左親指1": "thumb_02_l",
    "左親指2": "thumb_03_l",
    "右親指0": "thumb_01_r",
    "右親指1": "thumb_02_r",
    "右親指2": "thumb_03_r",
    "左人指１": "index_01_l",
    "左人指２": "index_02_l",
    "左人指３": "index_03_l",
    "右人指１": "index_01_r",
    "右人指２": "index_02_r",
    "右人指３": "index_03_r",
    "左人指1": "index_01_l",
    "左人指2": "index_02_l",
    "左人指3": "index_03_l",
    "右人指1": "index_01_r",
    "右人指2": "index_02_r",
    "右人指3": "index_03_r",
    "左中指１": "middle_01_l",
    "左中指２": "middle_02_l",
    "左中指３": "middle_03_l",
    "右中指１": "middle_01_r",
    "右中指２": "middle_02_r",
    "右中指３": "middle_03_r",
    "左中指1": "middle_01_l",
    "左中指2": "middle_02_l",
    "左中指3": "middle_03_l",
    "右中指1": "middle_01_r",
    "右中指2": "middle_02_r",
    "右中指3": "middle_03_r",
    "左薬指１": "ring_01_l",
    "左薬指２": "ring_02_l",
    "左薬指３": "ring_03_l",
    "右薬指１": "ring_01_r",
    "右薬指２": "ring_02_r",
    "右薬指３": "ring_03_r",
    "左薬指1": "ring_01_l",
    "左薬指2": "ring_02_l",
    "左薬指3": "ring_03_l",
    "右薬指1": "ring_01_r",
    "右薬指2": "ring_02_r",
    "右薬指3": "ring_03_r",
    "左小指１": "pinky_01_l",
    "左小指２": "pinky_02_l",
    "左小指３": "pinky_03_l",
    "右小指１": "pinky_01_r",
    "右小指２": "pinky_02_r",
    "右小指３": "pinky_03_r",
    "左小指1": "pinky_01_l",
    "左小指2": "pinky_02_l",
    "左小指3": "pinky_03_l",
    "右小指1": "pinky_01_r",
    "右小指2": "pinky_02_r",
    "右小指3": "pinky_03_r",
}

# English MMD / Blenderized MMD / Generic aliases (case-insensitive normalized keys)
ENGLISH_BONE_ALIASES: Dict[str, List[str]] = {
    "root": ["root", "motherbone", "master", "all_parent", "parent_all", "全ての親"],
    "cog": ["center", "groove", "cog", "centre", "センター", "グルーブ"],
    "pelvis": ["waist", "pelvis", "腰"],
    "hips": ["hips", "lowerbody", "lower_body", "hip", "下半身"],
    "spine": ["spine", "upperbody", "upper_body", "torso", "上半身"],
    "chest": ["chest", "upperbody2", "upper_body2", "upperbody_2", "spine1", "spine_01", "上半身2"],
    "upper_chest": ["upperchest", "upper_chest", "upperbody3", "spine2", "spine_02", "上半身3"],
    "neck": ["neck", "首"],
    "head": ["head", "頭"],
    "jaw": ["jaw", "chin", "あご"],
    "eye_l": ["eye.l", "eye_l", "lefteye", "left_eye", "l_eye", "eyeball.l", "左目"],
    "eye_r": ["eye.r", "eye_r", "righteye", "right_eye", "r_eye", "eyeball.r", "右目"],
    "shoulder_l": ["shoulder.l", "shoulder_l", "leftshoulder", "left_shoulder", "clavicle.l", "clavicle_l", "左肩"],
    "shoulder_r": ["shoulder.r", "shoulder_r", "rightshoulder", "right_shoulder", "clavicle.r", "clavicle_r", "右肩"],
    "upper_arm_l": ["arm.l", "upper_arm.l", "upperarm.l", "upper_arm_l", "leftupperarm", "left_upper_arm", "arm_l", "左腕"],
    "upper_arm_r": ["arm.r", "upper_arm.r", "upperarm.r", "upper_arm_r", "rightupperarm", "right_upper_arm", "arm_r", "右腕"],
    "upper_arm_twist_l": ["armtwist.l", "upperarm_twist.l", "upper_arm_twist.l", "arm_twist.l", "左腕捩"],
    "upper_arm_twist_r": ["armtwist.r", "upperarm_twist.r", "upper_arm_twist.r", "arm_twist.r", "右腕捩"],
    "forearm_l": ["elbow.l", "forearm.l", "lowerarm.l", "lower_arm.l", "leftlowerarm", "left_lower_arm", "forearm_l", "左ひじ"],
    "forearm_r": ["elbow.r", "forearm.r", "lowerarm.r", "lower_arm.r", "rightlowerarm", "right_lower_arm", "forearm_r", "右ひじ"],
    "forearm_twist_l": ["wristtwist.l", "handtwist.l", "forearm_twist.l", "hand_twist.l", "左手捩"],
    "forearm_twist_r": ["wristtwist.r", "handtwist.r", "forearm_twist.r", "hand_twist.r", "右手捩"],
    "hand_l": ["wrist.l", "hand.l", "hand_l", "lefthand", "left_hand", "wrist_l", "左手首"],
    "hand_r": ["wrist.r", "hand.r", "hand_r", "righthand", "right_hand", "wrist_r", "右手首"],
    "thigh_l": ["leg.l", "thigh.l", "upperleg.l", "upper_leg.l", "leftupperleg", "left_upper_leg", "leg_l", "thigh_l", "左足"],
    "thigh_r": ["leg.r", "thigh.r", "upperleg.r", "upper_leg.r", "rightupperleg", "right_upper_leg", "leg_r", "thigh_r", "右足"],
    "shin_l": ["knee.l", "shin.l", "calf.l", "lowerleg.l", "lower_leg.l", "leftlowerleg", "left_lower_leg", "shin_l", "左ひざ"],
    "shin_r": ["knee.r", "shin.r", "calf.r", "lowerleg.r", "lower_leg.r", "rightlowerleg", "right_lower_leg", "shin_r", "右ひざ"],
    "foot_l": ["ankle.l", "foot.l", "foot_l", "leftfoot", "left_foot", "ankle_l", "左足首"],
    "foot_r": ["ankle.r", "foot.r", "foot_r", "rightfoot", "right_foot", "ankle_r", "右足首"],
    "toe_l": ["toe.l", "toes.l", "toe_l", "lefttoes", "left_toes", "lefttoebase", "ball.l", "左つま先"],
    "toe_r": ["toe.r", "toes.r", "toe_r", "righttoes", "right_toes", "righttoebase", "ball.r", "右つま先"],
}

# Add finger aliases programmatically
_FINGER_JP = {
    "thumb": "親指",
    "index": "人指",
    "middle": "中指",
    "ring": "薬指",
    "pinky": "小指",
}
_VRM_FINGER = {
    "thumb": "Thumb",
    "index": "Index",
    "middle": "Middle",
    "ring": "Ring",
    "pinky": "Little",
}
for _fname in FINGER_NAMES:
    for _side, _vside, _jside in (("l", "Left", "左"), ("r", "Right", "右")):
        for _idx in (1, 2, 3):
            cid = f"{_fname}_0{_idx}_{_side}"
            if _fname == "thumb":
                vrm_seg = ("Metacarpal", "Proximal", "Distal")[_idx - 1]
                mmd_idx = _idx - 1
            else:
                vrm_seg = ("Proximal", "Intermediate", "Distal")[_idx - 1]
                mmd_idx = _idx
            aliases = [
                f"{_fname}{mmd_idx}.{_side}",
                f"{_fname}_{mmd_idx}.{_side}",
                f"{_fname}0{_idx}.{_side}",
                f"{_fname}_0{_idx}.{_side}",
                f"{_fname}_{_idx}.{_side}",
                f"{_vside.lower()}{_VRM_FINGER[_fname].lower()}{vrm_seg.lower()}",
                f"{_vside.lower()}_{_VRM_FINGER[_fname].lower()}_{vrm_seg.lower()}",
                f"j_bip_{_side}_{_VRM_FINGER[_fname].lower()}{_idx}",
            ]
            if _fname == "pinky":
                aliases.extend([
                    f"little{mmd_idx}.{_side}",
                    f"little_{mmd_idx}.{_side}",
                    f"little0{_idx}.{_side}",
                    f"little_0{_idx}.{_side}",
                ])
            if _fname == "index":
                aliases.extend([
                    f"fore{mmd_idx}.{_side}",
                    f"fore_{mmd_idx}.{_side}",
                ])
            ENGLISH_BONE_ALIASES[cid] = aliases

# VRM 0.x (VRoid J_Bip_*) and VRM 1.0 humanoid bone name map
VRM_BONE_MAP: Dict[str, str] = {
    "J_Bip_C_Hips": "hips",
    "J_Bip_C_Spine": "spine",
    "J_Bip_C_Chest": "chest",
    "J_Bip_C_UpperChest": "upper_chest",
    "J_Bip_C_Neck": "neck",
    "J_Bip_C_Head": "head",
    "J_Adj_L_FaceEye": "eye_l",
    "J_Adj_R_FaceEye": "eye_r",
    "J_Bip_L_Shoulder": "shoulder_l",
    "J_Bip_R_Shoulder": "shoulder_r",
    "J_Bip_L_UpperArm": "upper_arm_l",
    "J_Bip_R_UpperArm": "upper_arm_r",
    "J_Bip_L_LowerArm": "forearm_l",
    "J_Bip_R_LowerArm": "forearm_r",
    "J_Bip_L_Hand": "hand_l",
    "J_Bip_R_Hand": "hand_r",
    "J_Bip_L_UpperLeg": "thigh_l",
    "J_Bip_R_UpperLeg": "thigh_r",
    "J_Bip_L_LowerLeg": "shin_l",
    "J_Bip_R_LowerLeg": "shin_r",
    "J_Bip_L_Foot": "foot_l",
    "J_Bip_R_Foot": "foot_r",
    "J_Bip_L_ToeBase": "toe_l",
    "J_Bip_R_ToeBase": "toe_r",
    # VRM 1.0 / Unity Humanoid camelCase
    "hips": "hips",
    "spine": "spine",
    "chest": "chest",
    "upperChest": "upper_chest",
    "neck": "neck",
    "head": "head",
    "jaw": "jaw",
    "leftEye": "eye_l",
    "rightEye": "eye_r",
    "leftShoulder": "shoulder_l",
    "rightShoulder": "shoulder_r",
    "leftUpperArm": "upper_arm_l",
    "rightUpperArm": "upper_arm_r",
    "leftLowerArm": "forearm_l",
    "rightLowerArm": "forearm_r",
    "leftHand": "hand_l",
    "rightHand": "hand_r",
    "leftUpperLeg": "thigh_l",
    "rightUpperLeg": "thigh_r",
    "leftLowerLeg": "shin_l",
    "rightLowerLeg": "shin_r",
    "leftFoot": "foot_l",
    "rightFoot": "foot_r",
    "leftToes": "toe_l",
    "rightToes": "toe_r",
}
for _fname in FINGER_NAMES:
    for _side, _vside in (("l", "L"), ("r", "R")):
        _side_word = "left" if _side == "l" else "right"
        _vf = _VRM_FINGER[_fname]
        for _idx in (1, 2, 3):
            cid = f"{_fname}_0{_idx}_{_side}"
            VRM_BONE_MAP[f"J_Bip_{_vside}_{_vf}{_idx}"] = cid
            if _fname == "thumb":
                seg = ("Metacarpal", "Proximal", "Distal")[_idx - 1]
            else:
                seg = ("Proximal", "Intermediate", "Distal")[_idx - 1]
            VRM_BONE_MAP[f"{_side_word}{_vf}{seg}"] = cid

# Priority order to avoid e.g. groove overriding center, or D-bones overriding primary leg bones
_MMD_EXACT_PRIORITY = {
    "センター": 1.0,
    "グルーブ": 0.90,
    "左足": 0.97,
    "右足": 0.97,
    "左ひざ": 0.97,
    "右ひざ": 0.97,
    "左足首": 0.97,
    "右足首": 0.97,
    "足.L": 0.97,
    "足.R": 0.97,
    "ひざ.L": 0.97,
    "ひざ.R": 0.97,
    "足首.L": 0.97,
    "足首.R": 0.97,
    "左足D": 0.85,
    "右足D": 0.85,
    "左ひざD": 0.85,
    "右ひざD": 0.85,
    "左足首D": 0.85,
    "右足首D": 0.85,
    "足D.L": 0.85,
    "足D.R": 0.85,
    "ひざD.L": 0.85,
    "ひざD.R": 0.85,
    "足首D.L": 0.85,
    "足首D.R": 0.85,
}

# Friendly JP -> EN facial morph display labels (non-destructive: keeps shape key names intact)
MORPH_JP_LABELS: Dict[str, str] = {
    # Visemes
    "あ": "A",
    "い": "I",
    "う": "U",
    "え": "E",
    "お": "O",
    "あご下げ": "Jaw Drop",
    # Symbols
    "△": "Triangle Mouth",
    "∧": "Frown Mouth",
    "ω": "Cat Mouth",
    "□": "Square Mouth",
    "○": "Round Mouth",
    # Brows
    "怒り": "Angry",
    "困る": "Worried",
    "真面目": "Serious",
    "真剣": "Serious",
    "悲しい": "Sad",
    "ハ": "Droop Brow",
    "にこり": "Cheerful",
    "まゆにこり": "Brow Happy",
    "まゆ上": "Brow Up",
    "まゆ下": "Brow Down",
    "まゆ寄せ": "Brow Furrow",
    "まゆ寄り": "Brow Furrow",
    "まゆ前": "Brow Forward",
    "上": "Up",
    "下": "Down",
    # Eyes & Pupils
    "まばたき": "Blink",
    "笑い": "Happy Eyes",
    "ウィンク": "Wink L",
    "ウインク": "Wink L",
    "キリッ": "Sharp Eyes",
    "びっくり": "Surprised",
    "なごみ": "Calm Eyes",
    "はう": "Squeezed Eyes",
    "はぅ": "Squeezed Eyes",
    "じと目": "Half-Lid",
    "ハイライト拡大": "Highlight Enlarge",
    "ハイライト消し": "Hide Highlights",
    "ハイライト消": "Hide Highlights",
    "瞳上": "Pupil Up",
    "瞳下": "Pupil Down",
    "瞳左": "Pupil Left",
    "瞳右": "Pupil Right",
    "瞳縦潰し": "Pupil Squash V",
    "瞳横潰し": "Pupil Squash H",
    "瞳縮小": "Small Pupils",
    "瞳小": "Small Pupils",
    "瞳大": "Big Pupils",
    "目尻上げ": "Outer Eye Up",
    "目尻下げ": "Outer Eye Down",
    "目頭上げ": "Inner Eye Up",
    "目頭下げ": "Inner Eye Down",
    "下まつげ上げ": "Lower Lash Up",
    "下まつげ下げ": "Lower Lash Down",
    "ぐるぐる目": "Swirl Eyes",
    "絶望": "Despair Eyes",
    "ハート": "Heart Eyes",
    "キラキラ目": "Sparkle Eyes",
    "星目": "Star Eyes",
    "丸目": "Round Eyes",
    "白目": "Blank Eyes",
    "カメラ目線": "Look at Camera",
    # Mouth
    "ワ": "Open Smile (Wa)",
    "ガタガタ": "Shivering Mouth",
    "むふふ": "Smug Smile",
    "てへぺろ上": "Tehepero Up",
    "てへぺろ": "Tehepero",
    "ぺろっ": "Tongue Out",
    "ぺろ": "Tongue Out",
    "口角上げ": "Mouth Corners Up",
    "口角下げ": "Mouth Corners Down",
    "横伸ばし": "Mouth Widen",
    "口幅小": "Mouth Narrow",
    "にひひ": "Mischievous Grin",
    "ムッ": "Pout",
    "叫ぶ": "Shout",
    "にこり口": "Cheerful Mouth",
    "笑い口": "Smile Mouth",
    "大笑い": "Big Laugh",
    "くいしばる": "Clench Teeth",
    "結ぶ": "Pressed Lips",
    "デフォルト口": "Default Mouth",
    "下歯消し": "Hide Lower Teeth",
    "歯消し": "Hide Teeth",
    # FX / Face / Shadow
    "青ざめ": "Pale",
    "涙": "Tears",
    "照れ": "Blush",
    "赤面": "Deep Blush",
    "ムカ": "Anger Vein",
    "汗": "Sweat Drop",
    "ほほ": "Cheek Puff",
    "カミカゲ消し": "Hide Hair Shadow",
    "髪影消し": "Hide Hair Shadow",
}

# Compound-word tokens for greedy left-to-right fallback translation (e.g. 化物口閉じ)
_MORPH_COMPOUND_TOKENS: List[Tuple[str, str]] = sorted(
    [
        ("化物", "Creature"),
        ("口閉じ", "Mouth Close"),
        ("口開け", "Mouth Open"),
        ("右目閉", "Eye Close R"),
        ("左目閉", "Eye Close L"),
        ("目閉", "Eye Close"),
        ("まばたき", "Blink"),
        ("ウィンク", "Wink"),
        ("ウインク", "Wink"),
        ("消し", "Hide"),
        ("消", "Hide"),
        ("上げ", "Up"),
        ("下げ", "Down"),
        ("閉じ", "Close"),
        ("開け", "Open"),
        ("左", "L"),
        ("右", "R"),
        ("上", "Up"),
        ("下", "Down"),
        ("口", "Mouth"),
        ("目", "Eye"),
        ("歯", "Teeth"),
        ("ほほ", "Cheek"),
    ]
    + list(MORPH_JP_LABELS.items()),
    key=lambda kv: -len(kv[0]),
)


def _needs_morph_translation(norm_name: str) -> bool:
    if contains_japanese(norm_name):
        return True
    return any(sym in norm_name for sym in ("△", "∧", "ω", "□", "○"))


def _tokenize_morph(text: str) -> Optional[str]:
    """Greedily translate compound Japanese morph names left-to-right."""
    out: List[str] = []
    i = 0
    n = len(text)
    matched_any = False
    while i < n:
        ch = text[i]
        if ch in "_ ":
            i += 1
            continue
        if ch.isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            out.append(text[i:j])
            i = j
            continue
        hit = None
        for jp, en in _MORPH_COMPOUND_TOKENS:
            if text.startswith(jp, i):
                hit = (jp, en)
                break
        if hit:
            jp, en = hit
            out.append(en)
            i += len(jp)
            matched_any = True
        else:
            # Unrecognized character — abort partial garbage if mostly untranslated
            return None
    if not matched_any:
        return None
    return " ".join(out)


def format_morph_label(name: str) -> str:
    """Return a readable English display label for Japanese/symbol MMD morphs without renaming.

    Uses NFKC normalization (handles half-width katakana like ｳｨﾝｸ and full-width digits like ２)
    while preserving the exact original name inside parentheses: e.g. 'Blink (まばたき)'.
    """
    if not name:
        return name
    norm = unicodedata.normalize("NFKC", name).strip()
    if not _needs_morph_translation(norm):
        return name

    # Direct exact match (handles ウィンク, △, ∧, ω, etc.)
    if norm in MORPH_JP_LABELS:
        return f"{MORPH_JP_LABELS[norm]} ({name})"

    # Handle explicit Wink right/left variants cleanly before generic side stripping
    if norm == "ウィンク右" or norm == "ウインク右":
        return f"Wink R ({name})"

    # Extract side tags (_左/_右, .L/.R, leading/trailing 左/右) and trailing digits
    side_tag = ""
    base = norm
    if base.endswith(("_左", ".L")):
        base = base[:-2]
        side_tag = " L"
    elif base.endswith(("_右", ".R")):
        base = base[:-2]
        side_tag = " R"
    elif base.startswith("左") and len(base) > 1 and not base.startswith("左目閉"):
        base = base[1:]
        side_tag = " L"
    elif base.startswith("右") and len(base) > 1 and not base.startswith("右目閉"):
        base = base[1:]
        side_tag = " R"
    elif base.endswith("左") and base not in ("瞳左",) and not base.startswith("化物"):
        base = base[:-1]
        side_tag = " L"
    elif base.endswith("右") and base not in ("瞳右",) and not base.startswith("化物"):
        base = base[:-1]
        side_tag = " R"

    num_tag = ""
    m_num = re.search(r"(\d+)$", base)
    if m_num:
        num_tag = f" {m_num.group(1)}"
        base = base[: m_num.start()].strip()

    if base in MORPH_JP_LABELS:
        en = MORPH_JP_LABELS[base]
        # Avoid double side marker like "Wink L R"
        if side_tag and en.endswith((" L", " R")):
            en = en[:-2]
        return f"{en}{num_tag}{side_tag} ({name})"

    tok = _tokenize_morph(base)
    if tok:
        return f"{tok}{num_tag}{side_tag} ({name})"

    return name

# JP -> EN bone translation table (for optional safe English renaming)
JP_TO_EN_EXACT: Dict[str, str] = {
    "全ての親": "Root",
    "センター": "Center",
    "グルーブ": "Groove",
    "腰": "Pelvis",
    "下半身": "Hips",
    "上半身": "Spine",
    "上半身2": "Chest",
    "上半身3": "UpperChest",
    "首": "Neck",
    "頭": "Head",
    "両目": "Eyes",
    "左目": "Eye.L",
    "右目": "Eye.R",
    "左肩": "Shoulder.L",
    "右肩": "Shoulder.R",
    "左腕": "UpperArm.L",
    "右腕": "UpperArm.R",
    "左腕捩": "UpperArm_Twist.L",
    "右腕捩": "UpperArm_Twist.R",
    "左ひじ": "Forearm.L",
    "右ひじ": "Forearm.R",
    "左手捩": "Forearm_Twist.L",
    "右手捩": "Forearm_Twist.R",
    "左手首": "Hand.L",
    "右手首": "Hand.R",
    "左足": "Thigh.L",
    "右足": "Thigh.R",
    "左ひざ": "Shin.L",
    "右ひざ": "Shin.R",
    "左足首": "Foot.L",
    "右足首": "Foot.R",
    "左つま先": "Toe.L",
    "右つま先": "Toe.R",
    "左足ＩＫ": "Foot_IK_MMD.L",
    "右足ＩＫ": "Foot_IK_MMD.R",
    "左つま先ＩＫ": "Toe_IK_MMD.L",
    "右つま先ＩＫ": "Toe_IK_MMD.R",
}

_JP_WORD_MAP = [
    ("前髪", "Bang"),
    ("横髪", "SideHair"),
    ("後髪", "BackHair"),
    ("髪", "Hair"),
    ("ツインテ", "Twintail"),
    ("ポニテ", "Ponytail"),
    ("アホ毛", "Ahoge"),
    ("スカート", "Skirt"),
    ("コート", "Coat"),
    ("マント", "Cape"),
    ("袖", "Sleeve"),
    ("リボン", "Ribbon"),
    ("ネクタイ", "Tie"),
    ("しっぽ", "Tail"),
    ("尻尾", "Tail"),
    ("尾", "Tail"),
    ("耳", "Ear"),
    ("羽", "Wing"),
    ("紐", "Strap"),
    ("ベルト", "Belt"),
    ("胸", "Chest_Sec"),
    ("左", "L_"),
    ("右", "R_"),
    ("前", "Front_"),
    ("後", "Back_"),
    ("横", "Side_"),
]

_SECONDARY_KEYWORDS: List[Tuple[str, Tuple[str, ...]]] = [
    ("hair", ("hair", "bang", "ponytail", "twintail", "twin", "ahoge", "braid", "strand", "髪", "前髪", "横髪", "後髪", "ツインテ", "ポニテ", "アホ毛", "j_sec_hair")),
    ("skirt_coat", ("skirt", "dress", "coat", "cape", "cloak", "mantle", "sash", "apron", "hem", "frill", "スカート", "コート", "マント", "ドレス", "裾", "フリル", "j_sec_c_skirt", "j_sec_skirt")),
    ("sleeves", ("sleeve", "cuff", "袖", "j_sec_l_sleeve", "j_sec_r_sleeve")),
    ("ears_tail", ("ear", "tail", "wing", "horn", "kemono", "耳", "しっぽ", "尻尾", "尾", "羽", "角", "j_sec_tail", "j_sec_ear")),
    ("accessories", ("ribbon", "bow", "tie", "necktie", "strap", "bell", "charm", "pendant", "necklace", "scarf", "choker", "hat", "ahoge", "リボン", "ネクタイ", "紐", "ベルト", "スカーフ", "飾", "accessory", "j_sec_")),
]

# Helper/mechanism bones that should be skipped from secondary chain detection
_SKIP_CHAIN_PATTERNS = re.compile(
    r"(ik|ＩＫ|親|dummy|ダミー|先|end|_tip|tip$|offset|補助|操作|ctrl_|mch_|wgt_|j_sec_.*end$)",
    re.IGNORECASE,
)

_JP_REGEX = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uff00-\uffef]")


def contains_japanese(text: str) -> bool:
    return bool(_JP_REGEX.search(text))


def _norm(name: str) -> str:
    return re.sub(r"[\s\-]+", "_", name.strip()).lower()


def _norm_compact(name: str) -> str:
    return re.sub(r"[\s\-_\.]+", "", name.strip()).lower()


def detect_source_format(
    bone_names: Sequence[str],
    has_mmd_root: bool = False,
    has_vrm_ext: bool = False,
) -> str:
    """Detect whether an armature is MMD, VRM, or GENERIC (bone evidence beats empty addon stubs)."""
    mmd_hits = sum(1 for n in bone_names if n in MMD_JP_BONE_MAP)
    vrm_hits = sum(1 for n in bone_names if n in VRM_BONE_MAP)
    vroid_hits = sum(1 for n in bone_names if n.startswith("J_Bip_"))

    if has_vrm_ext or vroid_hits >= 4 or (vrm_hits >= 6 and vrm_hits > mmd_hits):
        return "VRM"
    if has_mmd_root or mmd_hits >= 4:
        return "MMD"

    # Check English MMD conventions
    lower_set = {n.lower() for n in bone_names}
    if {"motherbone", "lowerbody", "upperbody"}.issubset(lower_set):
        return "MMD"

    return "GENERIC"


def map_humanoid_bones(
    bone_names: Sequence[str],
    source_type: str = "AUTO",
    mmd_jp_names: Optional[Dict[str, str]] = None,
    vrm_humanoid_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Tuple[str, float]]:
    """Return {canonical_id: (source_bone_name, confidence)} from pure bone names + metadata."""
    result: Dict[str, Tuple[str, float]] = {}
    used_bones: set[str] = set()

    def _assign(cid: str, bname: str, conf: float) -> None:
        if cid not in CANONICAL_BONES:
            return
        if bname not in bone_names:
            return
        prev = result.get(cid)
        if prev is not None and prev[1] >= conf:
            return
        if bname in used_bones and (prev is None or prev[0] != bname):
            # Allow groove/center only if not already claimed at higher confidence
            return
        if prev is not None:
            used_bones.discard(prev[0])
        result[cid] = (bname, conf)
        used_bones.add(bname)

    # 1. Explicit VRM humanoid extension mapping (highest confidence)
    if vrm_humanoid_map:
        for vrm_key, bname in vrm_humanoid_map.items():
            cid = VRM_BONE_MAP.get(vrm_key)
            if cid and bname:
                _assign(cid, bname, 1.0)

    # 2. MMD Japanese name_j metadata (handles already-renamed bones!)
    if mmd_jp_names:
        for bname, jp_name in mmd_jp_names.items():
            cid = MMD_JP_BONE_MAP.get(jp_name)
            if cid:
                conf = _MMD_EXACT_PRIORITY.get(jp_name, 0.98)
                _assign(cid, bname, conf)

    # 3. Direct Japanese MMD bone name match
    if source_type in ("AUTO", "MMD"):
        for bname in bone_names:
            if bname in MMD_JP_BONE_MAP:
                cid = MMD_JP_BONE_MAP[bname]
                conf = _MMD_EXACT_PRIORITY.get(bname, 0.96)
                _assign(cid, bname, conf)

    # 4. Direct VRM 0.x / 1.0 bone name match
    if source_type in ("AUTO", "VRM"):
        for bname in bone_names:
            if bname in VRM_BONE_MAP:
                _assign(VRM_BONE_MAP[bname], bname, 0.96)

    # 5. Normalized English alias match
    norm_lookup: Dict[str, str] = {}
    compact_lookup: Dict[str, str] = {}
    for bname in bone_names:
        n = _norm(bname)
        c = _norm_compact(bname)
        norm_lookup.setdefault(n, bname)
        compact_lookup.setdefault(c, bname)

    for cid, aliases in ENGLISH_BONE_ALIASES.items():
        if cid in result:
            continue
        for alias in aliases:
            an = _norm(alias)
            if an in norm_lookup and norm_lookup[an] not in used_bones:
                _assign(cid, norm_lookup[an], 0.88)
                break
            ac = _norm_compact(alias)
            if ac in compact_lookup and compact_lookup[ac] not in used_bones:
                _assign(cid, compact_lookup[ac], 0.80)
                break

    return result


def classify_secondary_category(bone_name: str, jp_name: str = "") -> str:
    """Classify a non-humanoid bone chain into one of the secondary categories."""
    combined = f"{bone_name} {jp_name}".lower()
    for cat, keywords in _SECONDARY_KEYWORDS:
        if any(kw in combined for kw in keywords):
            return cat
    return "accessories"


def detect_secondary_chains(
    bones_parent_map: Dict[str, Optional[str]],
    mapped_bone_names: set[str],
    mmd_jp_names: Optional[Dict[str, str]] = None,
) -> List[Dict[str, object]]:
    """Group unmapped descendant bone chains into secondary control chains.

    Returns list of dicts:
      {name, category, root_bone, bones, control_mode}
    """
    mmd_jp_names = mmd_jp_names or {}
    children_map: Dict[str, List[str]] = {b: [] for b in bones_parent_map}
    for b, p in bones_parent_map.items():
        if p and p in children_map:
            children_map[p].append(b)

    # Identify candidate roots: unmapped bones whose parent is mapped (or None)
    # and which are not helper/IK/ACR bones.
    chains: List[Dict[str, object]] = []
    visited: set[str] = set()

    def _is_skippable(name: str) -> bool:
        if name.startswith(("CTRL_", "MCH_", "WGT_")):
            return True
        return bool(_SKIP_CHAIN_PATTERNS.search(name))

    def _walk_chain(start: str) -> List[str]:
        chain = [start]
        visited.add(start)
        cur = start
        while True:
            kids = [
                k for k in children_map.get(cur, [])
                if k not in mapped_bone_names and k not in visited and not _is_skippable(k)
            ]
            if len(kids) == 1:
                cur = kids[0]
                chain.append(cur)
                visited.add(cur)
            else:
                break
        return chain

    for bname, parent in bones_parent_map.items():
        if bname in mapped_bone_names or bname in visited or _is_skippable(bname):
            continue
        parent_is_mapped_or_root = (parent is None) or (parent in mapped_bone_names)
        if not parent_is_mapped_or_root:
            continue
        # Only pick bones that are chains of >=2 bones or explicitly match a secondary keyword
        chain = _walk_chain(bname)
        jp = mmd_jp_names.get(bname, "")
        cat = classify_secondary_category(bname, jp)
        is_known = cat != "accessories" or any(
            kw in f"{bname} {jp}".lower()
            for kw in ("ribbon", "bow", "tie", "strap", "bell", "charm", "scarf", "リボン", "ネクタイ", "j_sec_")
        )
        if len(chain) >= 2 or is_known:
            mode = "FK_CURL" if len(chain) >= 3 and cat in ("hair", "ears_tail", "skirt_coat") else "FK"
            chains.append({
                "name": bname,
                "category": cat,
                "root_bone": bname,
                "bones": chain,
                "control_mode": mode,
            })

    return chains


def translate_jp_string(text: str) -> str:
    """Translate a Japanese MMD name to clean English while preserving .L/.R suffix."""
    if not text:
        return text
    if text in JP_TO_EN_EXACT:
        return JP_TO_EN_EXACT[text]
    if text in MMD_JP_BONE_MAP:
        return MMD_JP_BONE_MAP[text]

    out = text
    for jp, en in _JP_WORD_MAP:
        out = out.replace(jp, en)
    # Normalize full-width digits
    fw = str.maketrans("０１２３４５６７８９", "0123456789")
    out = out.translate(fw)
    # Move leading L_/R_ to .L/.R suffix when clear
    if out.startswith("L_") and not out.endswith(".L"):
        out = out[2:] + ".L"
    elif out.startswith("R_") and not out.endswith(".R"):
        out = out[2:] + ".R"
    out = re.sub(r"_+", "_", out).strip("_")
    return out


# ---------------------------------------------------------------------------
# Blender Adapters
# ---------------------------------------------------------------------------

def extract_blender_metadata(armature_obj):
    """Extract bone list, parent map, MMD jp names, and VRM humanoid map from a Blender Armature."""
    arm = armature_obj.data
    bone_names = [b.name for b in arm.bones if not b.name.startswith(("CTRL_", "MCH_", "WGT_"))]
    parent_map = {
        b.name: (b.parent.name if b.parent and not b.parent.name.startswith(("CTRL_", "MCH_", "WGT_")) else None)
        for b in arm.bones
        if not b.name.startswith(("CTRL_", "MCH_", "WGT_"))
    }

    # mmd_tools registers mmd_root on every Object, so verify actual MMD root data
    has_mmd_root = False
    if armature_obj.parent is not None and getattr(armature_obj.parent, "mmd_type", "") == "ROOT":
        has_mmd_root = True
    elif getattr(armature_obj, "mmd_type", "") == "ROOT":
        has_mmd_root = True

    mmd_jp_names: Dict[str, str] = {}
    for pb in armature_obj.pose.bones:
        if hasattr(pb, "mmd_bone") and getattr(pb.mmd_bone, "name_j", ""):
            mmd_jp_names[pb.name] = pb.mmd_bone.name_j

    has_vrm_ext = False
    vrm_humanoid_map: Dict[str, str] = {}
    if hasattr(arm, "vrm_addon_extension"):
        ext = arm.vrm_addon_extension
        vrm0 = getattr(ext, "vrm0", None)
        vrm1 = getattr(ext, "vrm1", None)
        if vrm1 and hasattr(vrm1, "humanoid") and hasattr(vrm1.humanoid, "human_bones"):
            hb = vrm1.humanoid.human_bones
            for attr in dir(hb):
                if attr.startswith("_"):
                    continue
                val = getattr(hb, attr, None)
                node = getattr(val, "node", None)
                bname = getattr(node, "bone_name", "") if node else ""
                if bname:
                    has_vrm_ext = True
                    vrm_humanoid_map[attr] = bname
        if not vrm_humanoid_map and vrm0 and hasattr(vrm0, "humanoid") and hasattr(vrm0.humanoid, "human_bones"):
            for hb_item in vrm0.humanoid.human_bones:
                bname = getattr(getattr(hb_item, "node", None), "bone_name", "")
                key = getattr(hb_item, "bone", "")
                if key and bname:
                    has_vrm_ext = True
                    vrm_humanoid_map[key] = bname

    return bone_names, parent_map, has_mmd_root, has_vrm_ext, mmd_jp_names, vrm_humanoid_map


def auto_map_armature(armature_obj) -> Tuple[str, Dict[str, Tuple[str, float]], List[Dict[str, object]]]:
    """Run full auto-detection and populate armature.acr_settings bone_mappings & secondary_chains."""
    import json

    settings = armature_obj.data.acr_settings
    bone_names, parent_map, has_mmd_root, has_vrm_ext, mmd_jp_names, vrm_humanoid_map = (
        extract_blender_metadata(armature_obj)
    )

    detected = detect_source_format(bone_names, has_mmd_root=has_mmd_root, has_vrm_ext=has_vrm_ext)
    src = settings.source_type if settings.source_type != "AUTO" else detected

    # Preserve locked manual mappings
    locked: Dict[str, str] = {}
    for item in settings.bone_mappings:
        if item.locked and item.source_bone in bone_names:
            locked[item.canonical_id] = item.source_bone

    mapping = map_humanoid_bones(
        bone_names,
        source_type=src,
        mmd_jp_names=mmd_jp_names,
        vrm_humanoid_map=vrm_humanoid_map,
    )
    for cid, bname in locked.items():
        mapping[cid] = (bname, 1.0)

    settings.detected_source = detected
    settings.bone_mappings.clear()
    for cid in CANONICAL_BONES:
        item = settings.bone_mappings.add()
        item.canonical_id = cid
        if cid in mapping:
            item.source_bone = mapping[cid][0]
            item.confidence = mapping[cid][1]
            item.locked = cid in locked
        else:
            item.source_bone = ""
            item.confidence = 0.0
            item.locked = False

    mapped_set = {v[0] for v in mapping.values()}
    chains = detect_secondary_chains(parent_map, mapped_set, mmd_jp_names=mmd_jp_names)

    # Check which chains have physics constraints
    rigid_bone_set: set[str] = set()
    for pb in armature_obj.pose.bones:
        if any(c.name.startswith("mmd_tools_rigid_track") for c in pb.constraints):
            rigid_bone_set.add(pb.name)

    settings.secondary_chains.clear()
    for ch in chains:
        item = settings.secondary_chains.add()
        item.name = str(ch["name"])
        item.category = str(ch["category"])
        item.root_bone = str(ch["root_bone"])
        item.chain_bones_json = json.dumps(ch["bones"])
        item.control_mode = str(ch["control_mode"])
        item.has_physics = any(b in rigid_bone_set for b in ch["bones"])

    return detected, mapping, chains


def translate_armature_jp_to_en(armature_obj) -> int:
    """Safely translate Japanese bone names to English while preserving name_j & syncing refs."""
    import bpy

    if armature_obj.type != "ARMATURE":
        return 0
    arm = armature_obj.data
    renames: Dict[str, str] = {}
    used = {b.name for b in arm.bones}

    for b in arm.bones:
        if not contains_japanese(b.name):
            continue
        pb = armature_obj.pose.bones.get(b.name)
        if pb and hasattr(pb, "mmd_bone") and not getattr(pb.mmd_bone, "name_j", ""):
            pb.mmd_bone.name_j = b.name
        new_name = translate_jp_string(b.name)
        if not new_name or new_name == b.name or contains_japanese(new_name):
            continue
        candidate = new_name
        idx = 1
        while candidate in used:
            candidate = f"{new_name}_{idx}"
            idx += 1
        renames[b.name] = candidate
        used.add(candidate)

    if not renames:
        return 0

    for old, new in renames.items():
        bone = arm.bones.get(old)
        if bone:
            bone.name = new
            pb = armature_obj.pose.bones.get(new)
            if pb and hasattr(pb, "mmd_bone"):
                pb.mmd_bone.name_e = new

    # Sync vertex groups on child meshes
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            for old, new in renames.items():
                vg = obj.vertex_groups.get(old)
                if vg:
                    vg.name = new

        # Sync mmd_rigid.bone references
        if hasattr(obj, "mmd_rigid") and getattr(obj.mmd_rigid, "bone", "") in renames:
            obj.mmd_rigid.bone = renames[obj.mmd_rigid.bone]

    # Sync existing bone mappings
    settings = arm.acr_settings
    for item in settings.bone_mappings:
        if item.source_bone in renames:
            item.source_bone = renames[item.source_bone]
    for ch in settings.secondary_chains:
        if ch.root_bone in renames:
            ch.root_bone = renames[ch.root_bone]
        if ch.name in renames:
            ch.name = renames[ch.name]

    return len(renames)
