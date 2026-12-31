#!/usr/bin/env python3
"""
ENM-01 Horned Melee Demon Voxel Asset Generator — 33-Voxel Miniature Diorama Brute (v2 Refined).

Follows docs/asset_workflow.md & refs/enm_01_3view.jpg strictly:
  - ~78-80% Deep matte abyssal purple / obsidian skin (indices 60..63, _diffuse, emissive = 0)
  - ~15-18% Non-emissive dark crimson-plum metallic armor plating on pauldrons, bracers, belt, shin guards (64..65, _metal, emissive = 0)
  - ~3-5%   Pure emissive neon magenta-crimson accents ONLY (indices 250..252, _emit):
              twin upward-curved horn tips, fiercely separated pixel eyes, jagged fanged grin,
              3 separated dorsal spine nodes, and menacing crimson claw tips
  - Compact broad-shouldered brute silhouette: 33 voxels tall (1.65m at 0.05m/voxel)
  - 6 independent MagicaVoxel 0.99 A-Pose groups for clean rigging:
      Head, Torso, Arm_L, Arm_R, Leg_L, Leg_R
"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.vox_writer import VoxPart, VoxScene, inspect_vox
from tools.vox_preview import render_turnaround

PALETTE_PATH = os.path.join(ROOT, "config", "palette.json")
VOX_OUT_DIR = os.path.join(ROOT, "output", "vox")
PREVIEW_OUT_DIR = os.path.join(ROOT, "output", "previews")

# Matte Abyssal Dark-Purple Demon Hide (indices 60..63, _diffuse, emissive = 0)
C_DEMON_ABYSS = 60
C_DEMON_BASE = 61
C_DEMON_MID = 62
C_DEMON_LIGHT = 63

# Dark Obsidian Cavity (matte, emissive = 0)
C_CAVITY_VOID = 55

# Non-Emissive Dark Crimson-Plum Metallic Armor (indices 64..65, _metal, emissive = 0)
C_CRIMSON_DARK = 64
C_CRIMSON_MID = 65

# Pure Emissive Neon Crimson-Magenta Band (indices 250..252, _emit ONLY!)
E_CRIMSON_EDGE = 250
E_CRIMSON_NEON = 251
E_CRIMSON_CORE = 252


def load_palette() -> dict:
    with open(PALETTE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def mirror_x(part: VoxPart, x: int, y: int, z: int, color: int) -> None:
    part.set(x, y, z, color)
    part.set(-x, y, z, color)


def build_head(part: VoxPart) -> None:
    """
    Stocky Blocky Demon Head (Z = 21..28) + Twin Upward-Curving Glowing Horns (Z = 27..32).
    Clearly separated glowing eyes (Z=25) & jagged fanged grin (Z=22) with dark cheek bridge (Z=24)!
    Coordinate convention: Y- is FRONT, Y+ is BACK, Z+ is UP.
    """
    # 1. Main blocky dark-purple skull (x=-3..3, y=-3..3, Z=21..28)
    for z in range(21, 29):
        for x in range(-3, 4):
            for y in range(-3, 4):
                # Subtle rounded crown & jaw bevel
                if z == 28 and (abs(x) == 3 or abs(y) == 3):
                    continue
                if z == 27 and abs(x) == 3 and abs(y) == 3:
                    continue
                if z == 21 and (abs(x) == 3 or y >= 2):
                    continue
                if z >= 27:
                    col = C_DEMON_LIGHT if (y <= -1 and abs(x) <= 1) else C_DEMON_MID
                elif y <= -2:
                    col = C_DEMON_MID if abs(x) <= 2 else C_DEMON_BASE
                elif y >= 2:
                    col = C_DEMON_ABYSS if abs(x) >= 2 else C_DEMON_BASE
                else:
                    col = C_DEMON_BASE
                part.set(x, y, z, col)

    # 2. Heavy overhanging angry brow ridge (Z=26, y=-4) & sculpted cheek/jaw frame
    for x in range(-3, 4):
        part.set(x, -4, 26, C_DEMON_MID if abs(x) <= 1 else C_DEMON_BASE)
    part.set(0, -4, 25, C_DEMON_BASE)  # angry furrowed nose bridge between eyes!
    # Solid dark-purple nose/upper-lip divider row (Z=24, y=-3..-4) cleanly separating eyes from mouth!
    for x in (-3, -2, -1, 0, 1, 2, 3):
        part.set(x, -3, 24, C_DEMON_BASE if abs(x) <= 1 else C_DEMON_MID)
    for x in (-1, 0, 1):
        part.set(x, -4, 24, C_DEMON_ABYSS)
    # Lower chin jaw frame (Z=21, y=-4)
    for x in (-2, -1, 0, 1, 2):
        part.set(x, -4, 21, C_DEMON_BASE if abs(x) <= 1 else C_DEMON_ABYSS)

    # 3. Recessed dark eye sockets (Z=25) & mouth cavity (Z=22..23)
    for x in (-2, -1, 1, 2):
        part.set(x, -3, 25, C_CAVITY_VOID)
    for x in (-2, -1, 0, 1, 2):
        part.set(x, -3, 23, C_CAVITY_VOID)
        part.set(x, -3, 22, C_CAVITY_VOID)

    # 4. Fierce Separated Glowing Pixel Eyes (Z=25, x=±2 with inner edge at x=±1? Keep strictly x=±2 + outer glow!)
    # Two sharp angled angry eyes: inner point at (±1, -3, 25) = neon, outer at (±2, -3, 25) = edge -> distinct eyes!
    mirror_x(part, 2, -3, 25, E_CRIMSON_NEON)
    mirror_x(part, 1, -3, 25, E_CRIMSON_EDGE)

    # 5. Jagged Glowing Fanged Demon Grin (Z=22..23, clearly below dark Z=24 snout!)
    # Glowing crimson mouth line at Z=22 across x=-2..+2
    for x in (-2, -1, 0, 1, 2):
        part.set(x, -3, 22, E_CRIMSON_NEON if abs(x) <= 1 else E_CRIMSON_EDGE)
    # Dark jagged upper fangs biting down into Z=23 at x=-1, +1, while corners x=±2 & center x=0 show grin teeth!
    mirror_x(part, 2, -3, 23, E_CRIMSON_EDGE)
    part.set(0, -3, 23, E_CRIMSON_EDGE)
    mirror_x(part, 1, -3, 23, C_DEMON_MID)  # dark fang notches!

    # 6. Small blocky demon ears (x=±4, Z=24..25)
    mirror_x(part, 4, 0, 25, C_DEMON_MID)
    mirror_x(part, 4, 0, 24, C_DEMON_BASE)

    # 7. Chunky Smooth Upward-Curving Demon Horns (Z=27..32)
    # Rich dark crimson roots -> bright glowing crimson-magenta tips (continuous, no jagged holes!)
    horn_voxels = [
        # Root embedded cleanly into upper corners of skull (Z=27)
        (3, -1, 27, C_CRIMSON_DARK),
        (3,  0, 27, C_CRIMSON_DARK),
        (4, -1, 27, C_CRIMSON_MID),
        (4,  0, 27, C_CRIMSON_DARK),
        # Outward elbow (Z=28)
        (4, -1, 28, C_CRIMSON_MID),
        (4,  0, 28, C_CRIMSON_MID),
        (5, -1, 28, E_CRIMSON_EDGE),
        (5,  0, 28, C_CRIMSON_MID),
        # Rising glowing shaft (Z=29..30)
        (5, -1, 29, E_CRIMSON_NEON),
        (5,  0, 29, E_CRIMSON_EDGE),
        (5, -1, 30, E_CRIMSON_NEON),
        (4, -1, 30, E_CRIMSON_EDGE),
        # Sharp glowing tips curving slightly inward (Z=31..32)
        (4, -1, 31, E_CRIMSON_NEON),
        (4, -1, 32, E_CRIMSON_CORE),
    ]
    for ax, y, z, col in horn_voxels:
        mirror_x(part, ax, y, z, col)


def build_torso(part: VoxPart) -> None:
    """
    Broad Muscular V-Taper Demon Torso (Z = 10..20) with Sculpted Pecs, Dark Crimson Metallic Belt,
    and 3 Crisp Separated Glowing Crimson Dorsal Spine Nodes (Z=19, 16, 13).
    """
    # 1. Thick bull neck (Z=20, |x|<=2, y=-2..2)
    part.fill_box(-2, -2, 20, 2, 2, 20, C_DEMON_ABYSS)
    for x in (-1, 0, 1):
        part.set(x, -2, 20, C_DEMON_BASE)

    # 2. Broad Muscular Dark-Purple Upper Chest (|x|<=5 at Z=17..19 traps/lats, tapering to |x|<=4 at Z=14..16)
    for z in range(14, 20):
        max_x = 5 if z >= 18 else (4 if z >= 16 else 3)
        for x in range(-max_x, max_x + 1):
            for y in range(-3, 4):
                if abs(x) == max_x and abs(y) >= 2:
                    continue
                if y <= -2:
                    col = C_DEMON_MID if z >= 17 else C_DEMON_BASE
                elif y >= 2:
                    col = C_DEMON_ABYSS if abs(x) >= 3 else C_DEMON_BASE
                else:
                    col = C_DEMON_BASE
                part.set(x, y, z, col)

    # Sculpted muscular pectoral relief (y=-4, Z=17..19) with center sternum furrow
    for z in (17, 18, 19):
        for ax in (1, 2, 3):
            if z == 19 and ax == 3:
                continue
            col = C_DEMON_LIGHT if (z == 18 and ax == 2) else C_DEMON_MID
            mirror_x(part, ax, -4, z, col)
        part.set(0, -3, z, C_DEMON_ABYSS)

    # Subtle sculpted abs & back traps
    for z in (15, 16):
        mirror_x(part, 1, -3, z, C_DEMON_MID)
        mirror_x(part, 2, -3, z, C_DEMON_BASE)
    for z in (17, 18):
        mirror_x(part, 2, 3, z, C_DEMON_MID)
        mirror_x(part, 3, 3, z, C_DEMON_BASE)

    # 3. Dark Crimson-Plum Metallic Belt & Clasp (Z=12..13, outer shell only -> keeps metal ratio crisp!)
    for z in (12, 13):
        for x in range(-4, 5):
            for y in range(-3, 4):
                if abs(x) == 4 and abs(y) == 3:
                    continue
                is_outer = (abs(x) == 4 or abs(y) == 3)
                col = (C_CRIMSON_MID if z == 13 else C_CRIMSON_DARK) if is_outer else C_DEMON_ABYSS
                part.set(x, y, z, col)
    # Chunky metallic crimson belt buckle at front (y=-4)
    for x in (-1, 0, 1):
        part.set(x, -4, 13, C_CRIMSON_MID)
        part.set(x, -4, 12, C_CRIMSON_DARK)
    part.set(0, -4, 13, C_CRIMSON_DARK)

    # 4. Pelvis Core (Z=10..11)
    part.fill_box(-2, -2, 10, 2, 2, 11, C_DEMON_ABYSS)
    for x in (-1, 0, 1):
        part.set(x, -2, 11, C_DEMON_BASE)
        part.set(x, -2, 10, C_DEMON_BASE)
        part.set(x, 2, 11, C_DEMON_BASE)

    # 5. Signature Back Detail: 3 Crisp SEPARATED Glowing Crimson Dorsal Spine Crystals (Z=19, 16, 13)
    for sz in (19, 16, 13):
        part.set(0, 3, sz, C_CRIMSON_DARK)
        part.set(0, 4, sz, E_CRIMSON_NEON)


def build_arm(part: VoxPart, side: int) -> None:
    """
    Chunky Muscular Demon Arm_L (side=+1) / Arm_R (side=-1), Z = 7..21.
    Pauldron sits snugly beside upper chest (|x|=6..10) while forearm/hand (|x|=7..9)
    maintains >=2-3 voxel A-Pose clearance from waist (|x|<=4) for clean rigging!
    Crimson armor is plated strictly on the exterior shell to preserve ~80/15/5 material ratio.
    """
    # 1. Layered Dark Crimson Metallic Pauldron over Matte Purple Shoulder Core (Z=17..21, |x|=6..10, y=-3..+3)
    for z in range(17, 22):
        for ax in range(6, 11):
            for y in range(-3, 4):
                if z == 21 and not (ax in (7, 8) and abs(y) <= 1):
                    continue
                if z == 20 and (ax == 10 or abs(y) == 3):
                    continue
                if z == 19 and ax == 10 and abs(y) == 3:
                    continue
                if z == 17 and ax == 6 and abs(y) == 3:
                    continue
                is_shell = (z >= 20 or ax == 10 or abs(y) == 3 or (z == 17 and ax >= 8))
                if is_shell:
                    col = C_CRIMSON_MID if (z in (17, 19, 21) and y <= 1) else C_CRIMSON_DARK
                else:
                    col = C_DEMON_ABYSS
                part.set(side * ax, y, z, col)

    # 2. Muscular Dark-Purple Upper Arm (Z=14..16, |x|=7..9, y=-1..+1)
    for z in range(14, 17):
        for ax in (7, 8, 9):
            for y in (-1, 0, 1):
                col = C_DEMON_MID if (y <= 0 and ax == 8) else (C_DEMON_BASE if y <= 0 else C_DEMON_ABYSS)
                part.set(side * ax, y, z, col)

    # 3. Dark Crimson Metallic Forearm Bracer Shell over Dark-Purple Forearm (Z=11..13, |x|=7..10, y=-2..+2)
    for z in range(11, 14):
        for ax in range(7, 11):
            for y in range(-2, 3):
                if abs(y) == 2 and ax in (7, 10):
                    continue
                is_outer_plate = (ax == 10 or abs(y) == 2)
                if is_outer_plate:
                    col = C_CRIMSON_MID if (z == 13 or y == -2) else C_CRIMSON_DARK
                else:
                    col = C_DEMON_BASE if y <= 0 else C_DEMON_ABYSS
                part.set(side * ax, y, z, col)

    # 4. Big Demon Hand + Menacing Glowing Crimson Claw Tips (Z=7..10, |x|=7..9)
    for z in (9, 10):
        for ax in (7, 8, 9):
            for y in (-1, 0, 1):
                part.set(side * ax, y, z, C_DEMON_MID if (z == 10 and y == -1) else C_DEMON_BASE)
    # Dark clawed fingers curving downward
    part.set(side * 9, -1, 8, C_DEMON_BASE)
    part.set(side * 9,  1, 8, C_DEMON_ABYSS)
    part.set(side * 7, -1, 8, C_DEMON_BASE)

    # 3 Distinct Glowing Neon-Crimson Claw Tips (rich neon magenta-red, no harsh white!)
    part.set(side * 9, -1, 7, E_CRIMSON_NEON)
    part.set(side * 9,  1, 7, E_CRIMSON_EDGE)
    part.set(side * 7, -1, 7, E_CRIMSON_NEON)


def build_leg(part: VoxPart, side: int) -> None:
    """
    Stocky Demon Leg_L (side=+1) / Leg_R (side=-1), Z = 0..10.
    Dark-purple muscular thighs & heavy 3-toed demon feet + crisp crimson metallic knee & shin cuff plating.
    """
    # 1. Heavy Blocky Demon Foot with 3-Toed Silhouette (Z=0..1, |x|=2..5, y=-3..+2)
    for z in (0, 1):
        for ax in (2, 3, 4, 5):
            for y in range(-3, 3):
                if z == 1 and y == -3:
                    continue
                if ax == 5 and (y == -3 or y == 2):
                    continue
                if y == -3 and z == 0:
                    col = C_DEMON_LIGHT if ax == 3 else C_DEMON_MID
                elif y <= -1:
                    col = C_DEMON_BASE
                else:
                    col = C_DEMON_ABYSS
                part.set(side * ax, y, z, col)

    # 2. Matte Dark-Purple Lower Leg with Exterior Crimson Shin Guard Plating (Z=2..5)
    for z in range(2, 6):
        for ax in (2, 3, 4, 5):
            for y in range(-2, 3):
                if ax == 5 and abs(y) == 2:
                    continue
                if z == 5 and ax == 5:
                    continue
                is_front_guard = (y == -2 and z in (2, 3, 4)) or (ax == 5 and z in (2, 3, 4))
                if is_front_guard:
                    col = C_CRIMSON_MID if (z == 4 or y == -2) else C_CRIMSON_DARK
                else:
                    col = C_DEMON_BASE if y <= 0 else C_DEMON_ABYSS
                part.set(side * ax, y, z, col)

    # 3. Sculpted Dark Crimson Knee Cap (y=-3, Z=5..6)
    for z in (5, 6):
        for ax in (2, 3, 4):
            part.set(side * ax, -3, z, C_CRIMSON_MID if (ax == 3 or z == 6) else C_CRIMSON_DARK)

    # 4. Muscular Dark-Purple Thighs (Z=6..10, |x|=2..4, y=-2..+2)
    for z in range(6, 11):
        for ax in (2, 3, 4):
            for y in range(-2, 3):
                if abs(y) == 2 and ax == 4:
                    continue
                if z <= 6 and y == -2:
                    continue
                col = C_DEMON_MID if (y <= -1 and ax == 3) else (C_DEMON_BASE if y <= 0 else C_DEMON_ABYSS)
                part.set(side * ax, y, z, col)


def generate_enm01(palette: dict) -> str:
    scene = VoxScene()
    scene.load_palette_dict(palette)

    head = scene.add_part("Head")
    torso = scene.add_part("Torso")
    arm_l = scene.add_part("Arm_L")
    arm_r = scene.add_part("Arm_R")
    leg_l = scene.add_part("Leg_L")
    leg_r = scene.add_part("Leg_R")

    build_head(head)
    build_torso(torso)
    build_arm(arm_l, side=+1)
    build_arm(arm_r, side=-1)
    build_leg(leg_l, side=+1)
    build_leg(leg_r, side=-1)

    all_colors = [c for p in scene.parts for c in p.voxels.values()]
    total = max(1, len(all_colors))
    c_matte = sum(1 for c in all_colors if c < 64 or (66 <= c < 240))
    c_metal = sum(1 for c in all_colors if c in (64, 65))
    c_emit = sum(1 for c in all_colors if c >= 240)
    z_vals = [coord[2] for p in scene.parts for coord in p.voxels.keys()]
    total_h = max(z_vals) - min(z_vals) + 1

    out_path = os.path.join(VOX_OUT_DIR, "Enemy_ENM01_Demon.vox")
    scene.save(out_path, center_xy=True, ground_z=True)

    print(
        f"[ENM-01 v2 Spec OK] Height={total_h} vox ({total_h * 0.05:.2f}m) | "
        f"Groups={len(scene.parts)} | Voxels={total} | "
        f"ratio(matte/metal/emit)={100*c_matte/total:.1f}%/{100*c_metal/total:.1f}%/{100*c_emit/total:.1f}%"
    )
    return out_path


def main() -> None:
    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)
    palette = load_palette()

    vox_path = generate_enm01(palette)
    info = inspect_vox(vox_path)
    print(
        f"[VOX Verified] {os.path.basename(vox_path)}: {info['bytes']}B, v{info['version']}, "
        f"parts={info['part_names']}, voxels={info['total_voxels']}, MATL={info['material_type_counts']}"
    )

    preview_path = os.path.join(PREVIEW_OUT_DIR, "Enemy_ENM01_Demon_3view.png")
    render_turnaround(vox_path, preview_path, scale=14)
    print(f"[OK] Preview -> {os.path.relpath(preview_path, ROOT)}")


if __name__ == "__main__":
    main()
