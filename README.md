# Anime Control Rig (MMD & VRM)

A **Blender 4.2+ Extension / Add-on** that automatically generates a studio-grade, non-destructive control rig for **Hololive MMD (`.pmx`/`.pmd`)** and **VRM (0.x / 1.0)** character models—while keeping the original deform skeleton, vertex weights, morphs, and physics intact.

## Features

- **Unified MMD & VRM Auto-Mapper**: Maps Japanese MMD names (`全ての親`, `センター`, `下半身`, `上半身`, `上半身2`, `左腕`, `左腕捩`, `左ひじ`, `左手捩`, `左手首`, all 30 fingers, etc.), Blenderized JP+`.L/.R` names (`肩.L`, `腕.L`, `足首.L`, `親指０.L`..`小指３.R`), Semi-Standard D-bone fallbacks, English MMD names, VRM 0.x (`J_Bip_*`), and VRM 1.0 humanoid names into a single canonical skeleton.
- **Secondary Chain Auto-Detection & Skirt Thigh Push**: Groups unmapped chains into **Hair**, **Skirt & Coat**, **Sleeves**, **Ears & Tail**, and **Accessories** with optional **FK + Curl** macro controls and **bone-axis-aware Skirt Thigh Push** constraints (always pushes outward/upward regardless of bone roll).
- **Non-Destructive Architecture**: Keeps original `DEF` bones intact (`CTRL` → `MCH` → `DEF`), auto-mutes conflicting legacy MMD Leg IK & hides raw bone collections (restored on Remove Control Rig). Regenerate anytime while preserving widget edits and pivot guides, or click **Reset Widgets** to restore defaults.
- **Dedicated 2-Bone IK/FK Limbs**: Clean `MCH` IK chains bypass MMD twist bones (`腕捩`/`手捩`) with 50% Y-twist distribution, `IK_Arm_L/R` & `IK_Leg_L/R` switches (default `1.0`), **1-click FK↔IK snapping**, and optional **Stretchy IK** + cycle-free **Auto Clavicle**.
- **2-Stage Reverse-Foot Roll**: Heel rock (`-60°..0°`), ball peel (`0°..+45°`), toe-tip roll (`+45°..+90°`), side-aware inner/outer bank, and flat-toe floor lock (`Z = floor_z`).
- **Space Switching (Zero-Pop)**: Switch Hand IK between World / Root / COG / Chest / Hips / Head (and Foot IK between World / Root; Eye Target between Head / World) via `CHILD_OF` + world-matrix snapping.
- **Axis-Aware Eye Aim & Bilingual Morph Labels**: Automatically detects eye forward axis for both MMD (`TRACK_Y`) and VRM (`TRACK_Z`) with `0.00°` pop. Non-destructively displays Japanese/symbol shape keys as **`English (日本語)`** (e.g. `Blink (まばたき)`, `Wink 2 R (ｳｨﾝｸ２右)`, `Triangle Mouth 2 (△２)`).
- **Auto-Built MMD Physics & Split Toggles**: Automatically runs `mmd_tools.build_rig()` when rigid bodies are unbuilt, hides raw rigid-body/joint meshes, splits constraints into `Physics_Hair`, `Physics_Skirt_Coat`, and `Physics_Accessories` (defaulting to `0.0` Pose Mode), and embeds a standalone `<Armature>_rig_ui.py` panel in the `.blend`.
- **Industry-Standard Wireframe Widgets**: Height-proportional Rigify/CloudRig/mGear-style shapes in a hidden `WGT_ACR_Shapes` collection (`custom_shape_wire_width` 1.5–2.4), plus one-click **Reset Widgets**.
- **Built-in Rig Validator**: Checks core bone mapping, rest-pose drift (`m`/`°`), rest-pose pop, evaluated shoe-mesh foot-roll floor penetration, physics defaults, root translation, and broken drivers.
- **Skit Performance Suite (`v0.3.0`)**: Dedicated **Skit Performance** N-panel with one-click generation & clearing (supports Blender 4.2+ and Blender 5.x slotted Actions):
  - **Audio Lipsync (`A / I / U / E / O`)**: Native `.wav` decoding plus zero-dependency `.webm`/`.opus`/`.mp3`/`.m4a`/`.ogg`/`.mp4` decoding via Blender's built-in `aud` decoder (`ffmpeg` fallback outside Blender). Includes rebalanced 4-band formant analysis, silence gating, smoothing, optional **On Twos** stepped anime hold, and automatic VSE audio strip insertion with `AUDIO_SYNC`, scrubbing, and unmuted playback.
  - **Auto-Blink**: Deterministic seeded asymmetric anime blinks with interval jitter and double-blink chance across MMD JP/EN, VRM, and bilingual morph names.
  - **Micro-Idle (Alive Layer)**: Subtle chest/shoulder breathing, non-repeating head/neck sway, and hold-then-snap eye saccades.

## Installation

1. Run `python3 package_addon.py` to build `dist/anime_control_rig.zip` (if not already built).
2. In Blender 4.2+: **Edit → Preferences → Extensions → Install from Disk...** → select `dist/anime_control_rig.zip`.
3. Enable **Anime Control Rig (MMD & VRM)**.

## Quick-Start Workflow

1. Import your `.pmx` (with `mmd_tools`) or `.vrm` (with VRM Add-on for Blender) model and select its **Armature**.
2. Open the **3D Viewport Sidebar (`N`) → Anime Rig → Setup & Fine-Tune**.
3. Click **Auto-Detect & Map**. Optionally click **Translate JP → EN** (preserves `name_j` and syncs vertex groups/rigid bodies).
4. *(Optional)* Inspect/lock any bone mapping, change secondary chain categories/modes, toggle features, or click **Show Pivot Guides** → adjust empties in viewport → **Apply Guides**.
5. Click **Generate / Regenerate Control Rig**. The validator runs automatically.
6. Switch to **Animator Controls** (or save and reopen standalone with the embedded `<Armature>_rig_ui.py`).

## Running Tests

Pure-Python unit tests:
```bash
python3 -m unittest discover -s tests -v
```

Headless Blender E2E test (when Blender 4.2+ is installed locally):
```bash
blender --background --python tests/test_blender_e2e.py
```
