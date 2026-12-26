"""Constants, canonical bone IDs, collections, palettes, and property keys."""

ADDON_ID = "anime_control_rig"
ACR_GENERATED_TAG = "acr_generated"
ACR_ROLE_TAG = "acr_role"
ACR_SOURCE_TAG = "acr_source_bone"
ACR_CONSTRAINT_PREFIX = "ACR_"

WIDGET_COLLECTION_NAME = "WGT_ACR_Shapes"
GUIDE_COLLECTION_NAME = "ACR_Guides"

# Canonical humanoid bone IDs used across MMD, VRM 0.x/1.0, and Generic rigs.
CANONICAL_BONES = [
    # Core / Torso
    "root",
    "cog",
    "hips",
    "pelvis",
    "spine",
    "chest",
    "upper_chest",
    "neck",
    "head",
    # Eyes
    "eye_l",
    "eye_r",
    "jaw",
    # Arms L
    "shoulder_l",
    "upper_arm_l",
    "upper_arm_twist_l",
    "forearm_l",
    "forearm_twist_l",
    "hand_l",
    # Arms R
    "shoulder_r",
    "upper_arm_r",
    "upper_arm_twist_r",
    "forearm_r",
    "forearm_twist_r",
    "hand_r",
    # Legs L
    "thigh_l",
    "shin_l",
    "foot_l",
    "toe_l",
    # Legs R
    "thigh_r",
    "shin_r",
    "foot_r",
    "toe_r",
    # Fingers L
    "thumb_01_l",
    "thumb_02_l",
    "thumb_03_l",
    "index_01_l",
    "index_02_l",
    "index_03_l",
    "middle_01_l",
    "middle_02_l",
    "middle_03_l",
    "ring_01_l",
    "ring_02_l",
    "ring_03_l",
    "pinky_01_l",
    "pinky_02_l",
    "pinky_03_l",
    # Fingers R
    "thumb_01_r",
    "thumb_02_r",
    "thumb_03_r",
    "index_01_r",
    "index_02_r",
    "index_03_r",
    "middle_01_r",
    "middle_02_r",
    "middle_03_r",
    "ring_01_r",
    "ring_02_r",
    "ring_03_r",
    "pinky_01_r",
    "pinky_02_r",
    "pinky_03_r",
]

REQUIRED_CORE_BONES = [
    "hips",
    "spine",
    "head",
    "upper_arm_l",
    "forearm_l",
    "hand_l",
    "upper_arm_r",
    "forearm_r",
    "hand_r",
    "thigh_l",
    "shin_l",
    "foot_l",
    "thigh_r",
    "shin_r",
    "foot_r",
]

FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")

# Secondary chain categories
SECONDARY_CATEGORIES = [
    ("hair", "Hair", "Hair strands, bangs, ponytails, twin-tails"),
    ("skirt_coat", "Skirt & Coat", "Skirts, dresses, coats, capes, sashes"),
    ("sleeves", "Sleeves", "Loose sleeves, cuffs, shoulder drapes"),
    ("ears_tail", "Ears & Tail", "Animal ears, tails, wings"),
    ("accessories", "Accessories", "Ribbons, bows, straps, ahoge, props"),
]

# Bone Collection names (Blender 4.0+ Bone Collections)
COL_ROOT_TORSO = "Root & Torso"
COL_ARMS_IK = "Arms IK"
COL_ARMS_FK = "Arms FK"
COL_LEGS_IK = "Legs IK"
COL_LEGS_FK = "Legs FK"
COL_FINGERS = "Fingers"
COL_FINGER_MACROS = "Finger Macros"
COL_FACE_EYES = "Face & Eyes"
COL_FACE_BOARD = "Face Board"
COL_HAIR = "Hair"
COL_SKIRT_COAT = "Skirt & Coat"
COL_SLEEVES = "Sleeves"
COL_EARS_TAIL = "Ears & Tail"
COL_ACCESSORIES = "Accessories"
COL_MCH = "MCH (Internal)"
COL_DEF = "DEF (Deform)"

ALL_BONE_COLLECTIONS = [
    COL_ROOT_TORSO,
    COL_ARMS_IK,
    COL_ARMS_FK,
    COL_LEGS_IK,
    COL_LEGS_FK,
    COL_FINGERS,
    COL_FINGER_MACROS,
    COL_FACE_EYES,
    COL_FACE_BOARD,
    COL_HAIR,
    COL_SKIRT_COAT,
    COL_SLEEVES,
    COL_EARS_TAIL,
    COL_ACCESSORIES,
    COL_MCH,
    COL_DEF,
]

# Blender 4.0+ Bone Color Palettes (THEME01..THEME10)
PALETTE_CENTER = "THEME09"     # Yellow / Gold
PALETTE_ROOT = "THEME07"       # Green / Teal
PALETTE_LEFT = "THEME04"       # Blue
PALETTE_RIGHT = "THEME01"      # Red
PALETTE_SECONDARY = "THEME06"  # Purple / Pink
PALETTE_FACE = "THEME05"       # Cyan / Aqua
PALETTE_MCH = "THEME10"        # Neutral / Gray

# Custom property keys stored on the Armature Object (pose/animatable)
PROP_IK_ARM_L = "IK_Arm_L"
PROP_IK_ARM_R = "IK_Arm_R"
PROP_IK_LEG_L = "IK_Leg_L"
PROP_IK_LEG_R = "IK_Leg_R"

PROP_STRETCH_ARM_L = "Stretch_Arm_L"
PROP_STRETCH_ARM_R = "Stretch_Arm_R"
PROP_STRETCH_LEG_L = "Stretch_Leg_L"
PROP_STRETCH_LEG_R = "Stretch_Leg_R"

PROP_SOFT_IK_ARM_L = "Soft_IK_Arm_L"
PROP_SOFT_IK_ARM_R = "Soft_IK_Arm_R"
PROP_SOFT_IK_LEG_L = "Soft_IK_Leg_L"
PROP_SOFT_IK_LEG_R = "Soft_IK_Leg_R"

PROP_HAND_SPACE_L = "Hand_Space_L"
PROP_HAND_SPACE_R = "Hand_Space_R"
PROP_FOOT_SPACE_L = "Foot_Space_L"
PROP_FOOT_SPACE_R = "Foot_Space_R"

PROP_HEAD_FOLLOW = "Head_Follow"
PROP_EYE_AIM_TRACK = "Eye_Aim_Track"
PROP_EYE_SPACE = "Eye_Space"
PROP_AUTO_CLAVICLE_L = "Auto_Clavicle_L"
PROP_AUTO_CLAVICLE_R = "Auto_Clavicle_R"
PROP_FLESHY_EYELIDS = "Fleshy_Eyelids"
PROP_SKIRT_PUSH = "Skirt_Thigh_Push"

PROP_POLE_ARM_L = "Use_Elbow_Pole_L"
PROP_POLE_ARM_R = "Use_Elbow_Pole_R"
PROP_POLE_LEG_L = "Use_Knee_Pole_L"
PROP_POLE_LEG_R = "Use_Knee_Pole_R"

PROP_PHYSICS_HAIR = "Physics_Hair"
PROP_PHYSICS_SKIRT_COAT = "Physics_Skirt_Coat"
PROP_PHYSICS_ACCESSORIES = "Physics_Accessories"

HAND_SPACE_ITEMS = [
    ("WORLD", "World", 0),
    ("ROOT", "Root", 1),
    ("COG", "COG", 2),
    ("CHEST", "Chest", 3),
    ("HIPS", "Hips", 4),
    ("HEAD", "Head", 5),
]

FOOT_SPACE_ITEMS = [
    ("WORLD", "World", 0),
    ("ROOT", "Root", 1),
]

EYE_SPACE_ITEMS = [
    ("HEAD", "Head", 0),
    ("WORLD", "World", 1),
]

# Shape key prefix grouping for UI
SHAPE_KEY_GROUPS = [
    ("Visemes", ("viseme_", "vrc.v_", "a", "i", "u", "e", "o", "あ", "い", "う", "え", "お")),
    ("Eyes", (
        "eye_", "blink", "wink", "iris", "pupil", "まばたき", "ウィンク", "ウインク", "ｳｨﾝｸ",
        "笑い", "じと目", "キリッ", "はう", "はぅ", "びっくり", "なごみ", "ハイライト", "瞳",
        "目尻", "目頭", "下まつげ", "ぐるぐる", "絶望", "ハート", "キラキラ", "星目", "丸目",
        "白目", "カメラ", "化物まばたき", "化物右目", "化物左目",
    )),
    ("Brows", ("brow_", "eyebrow", "まゆ", "困る", "怒り", "にこり", "真面目", "ハ", "上", "下")),
    ("Mouth", (
        "mouth_", "lip", "smile", "grin", "frown", "ワ", "口", "左口角", "右口角", "ぺろ",
        "てへぺろ", "ω", "△", "∧", "ガタガタ", "むふふ", "横伸ばし", "にひひ", "ムッ",
        "叫ぶ", "大笑い", "くいしばる", "結ぶ", "デフォルト口", "歯", "下歯", "化物口",
    )),
    ("FX", ("fx_", "blush", "tear", "sweat", "star", "heart", "照れ", "赤面", "涙", "青ざめ", "ムカ", "汗", "左ほほ", "右ほほ", "ほほ", "カミカゲ", "髪影")),
]

# Control naming helpers
def ctrl_name(base: str) -> str:
    return f"CTRL_{base}"


def mch_name(base: str) -> str:
    return f"MCH_{base}"


def side_suffix(side: str) -> str:
    return ".L" if side.lower() == "l" else ".R"


def side_upper(side: str) -> str:
    return "L" if side.lower() == "l" else "R"


# Natural curl ratios (proximal, intermediate, distal)
FINGER_CURL_RATIOS = (0.85, 1.0, 0.9)
THUMB_CURL_RATIOS = (0.55, 0.85, 0.95)
