#!/usr/bin/env python3
"""
Procedural Hero Voxel Asset Generator (Iteration 2 — refined against ./refs/hero_3view.jpg).

Scale specification:
  - 1 Voxel = 0.05m
  - Hero total height = 36 Voxels (1.80m, Z = 0..35)
  - Coordinate system (MagicaVoxel Z-up):
      X = Left/Right (-X hero right / screen-left, +X hero left / screen-right)
      Y = Depth (-Y front face, +Y back / cape)
      Z = Height (0 = bottom of boots, 35 = tip of golden helmet crest)

Outputs:
  - ./output/vox/Hero_Body.vox      (A-Pose, 7 independent groups: Head, Torso, Arm_L, Arm_R, Leg_L, Leg_R, Cape)
  - ./output/vox/Weapon_Sword.vox   (Glowing emerald neon rune sword)
  - ./output/vox/Weapon_Shield.vox  (Royal blue-steel & gold kite shield with ice-blue star rune)
  - ./output/previews/*.png         (Orthographic Front / Side / Back & full sheet previews)
"""

from __future__ import annotations

import json
import os
import sys
from typing import Dict, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.vox_writer import VoxPart, VoxScene, inspect_vox
from tools.vox_preview import render_hero_full_sheet, render_turnaround

PALETTE_PATH = os.path.join(ROOT, "config", "palette.json")
REF_IMAGE_PATH = os.path.join(ROOT, "refs", "hero_3view.jpg")
VOX_OUT_DIR = os.path.join(ROOT, "output", "vox")
PREVIEW_OUT_DIR = os.path.join(ROOT, "output", "previews")


# Palette index shortcuts (matching config/palette.json)
C_BLUE_ABYSS = 10
C_BLUE_SHAD = 11
C_BLUE_BASE = 12
C_BLUE_MID = 13
C_BLUE_HI = 14
C_BLUE_SPEC = 15

C_GOLD_DEEP = 20
C_GOLD_SHAD = 21
C_GOLD_BASE = 22
C_GOLD_BRIGHT = 23
C_GOLD_HI = 24

C_IRON_DARKEST = 30
C_IRON_DARK = 31
C_IRON_MID = 32
C_IRON_LIGHT = 33

C_CAPE_DARKEST = 40
C_CAPE_DEEP = 41
C_CAPE_BASE = 42
C_CAPE_FOLD = 43

C_LEATHER_DARK = 50
C_LEATHER_BASE = 51
C_LEATHER_LIGHT = 52
C_VISOR_BLACK = 55

# Emissive band (240..255 -> MATL _emit)
E_EMERALD_BLADE = 240
E_EMERALD_EDGE = 241
E_EMERALD_CORE = 242
E_VISOR_EYE = 243
E_CYAN_DEEP = 244
E_CYAN_MID = 245
E_CYAN_CORE = 246
E_GOLD_MID = 248
E_GOLD_CORE = 249


def load_palette() -> dict:
    with open(PALETTE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def mirror_x(part: VoxPart, x: int, y: int, z: int, color: int) -> None:
    part.set(x, y, z, color)
    part.set(-x, y, z, color)


def build_head(part: VoxPart) -> None:
    """
    Head & Helmet (Z = 24..35, total height 12 voxels including sweeping golden crest).
    Refined to match hero_3view.jpg:
      - Sculpted royal blue steel helmet dome (x=-3..3, y=-3..3, Z=24..32)
      - Crisp Corinthian-style narrow T-visor with solid royal-blue cheek guards
      - Golden brow arch + vertical nasal bar + glowing cyan-green eye slits
      - Distinct golden ear-boss discs on sides (x=±4)
      - Continuous arched sweeping golden plume crest reaching Z=35 and curving down back to Z=26
    """
    # 1. Helmet dome & shell (Z=24..32)
    for z in range(24, 33):
        for x in range(-3, 4):
            for y in range(-3, 4):
                if z == 32 and (abs(x) >= 3 or abs(y) >= 3):
                    continue
                if z == 31 and abs(x) == 3 and abs(y) == 3:
                    continue
                if z <= 25 and abs(x) == 3 and abs(y) == 3:
                    continue

                if z >= 31:
                    col = C_BLUE_HI if abs(x) <= 1 else C_BLUE_MID
                elif y <= -2:
                    col = C_BLUE_MID if abs(x) <= 2 else C_BLUE_BASE
                elif y >= 2:
                    col = C_BLUE_SHAD if abs(x) >= 2 else C_BLUE_BASE
                else:
                    col = C_BLUE_BASE
                part.set(x, y, z, col)

    # Bottom gold nape rim on back & sides (Z=24)
    for x in range(-3, 4):
        part.set(x, 3, 24, C_GOLD_BASE)
    for y in range(-2, 4):
        mirror_x(part, 3, y, 24, C_GOLD_SHAD)

    # 2. Corinthian T-Visor cavity (y=-3): eye slit at Z=27..28, narrow center breath slit at x=-1..1, Z=24..26
    for x in range(-2, 3):
        part.set(x, -3, 27, C_VISOR_BLACK)
        part.set(x, -3, 28, C_VISOR_BLACK)
    for z in range(24, 27):
        for x in (-1, 0, 1):
            part.set(x, -3, z, C_VISOR_BLACK)

    # 3. Glowing cyan-green visor eyes (Z=27, clean 2-voxel wide eyes flanking nasal bar)
    for x in (-2, -1, 1, 2):
        part.set(x, -3, 27, E_VISOR_EYE)

    # 4. Sculpted Royal-Blue Cheek Guards & Golden T-Faceplate (front y=-4)
    # Cheek plates (|x|=2..3, Z=24..26) framing the narrow central slit just like hero_3view.jpg
    for z in range(24, 27):
        mirror_x(part, 2, -3, z, C_BLUE_MID)
        mirror_x(part, 2, -4, z, C_BLUE_BASE if z < 26 else C_GOLD_BASE)
        mirror_x(part, 3, -3, z, C_BLUE_BASE)
    # Gold brow bar (Z=29) + slight brow dip over eyes + vertical nasal bar (x=0, Z=25..31)
    for x in range(-3, 4):
        part.set(x, -4, 29, C_GOLD_BRIGHT if abs(x) <= 2 else C_GOLD_BASE)
    mirror_x(part, 3, -4, 28, C_GOLD_BASE)
    mirror_x(part, 3, -4, 27, C_GOLD_SHAD)
    for z in range(25, 32):
        part.set(0, -4, z, C_GOLD_HI if z >= 29 else C_GOLD_BRIGHT)
    # Crown center peak above brow (x=-1..1, z=30)
    mirror_x(part, 1, -4, 30, C_GOLD_BASE)

    # 5. Golden Side Ear-Bosses (x=±4, y=-1..1, z=26..28)
    for y in (-1, 0, 1):
        for z in (26, 27, 28):
            if abs(y) == 1 and z == 26:
                continue
            col = C_GOLD_HI if (y == 0 and z == 27) else C_GOLD_BASE
            mirror_x(part, 4, y, z, col)

    # 6. Smooth Continuous Sweeping Golden Crest / Plume (x=0, arching to Z=35 and down back to Z=26)
    crest_profile = [
        (-3, 31, 32),
        (-2, 32, 34),
        (-1, 33, 35),
        (0,  33, 35),
        (1,  33, 35),
        (2,  32, 35),
        (3,  31, 34),
        (4,  28, 33),
        (5,  26, 31),
    ]
    for y, z0, z1 in crest_profile:
        for z in range(z0, z1 + 1):
            if z == z1:
                col = C_GOLD_HI
            elif z == z1 - 1:
                col = C_GOLD_BRIGHT
            else:
                col = C_GOLD_BASE if (z + y) % 2 == 0 else C_GOLD_SHAD
            part.set(0, y, z, col)
    # Plume tip tail notch (y=6, z=26..27) cleanly connected to y=5
    part.set(0, 6, 26, C_GOLD_BASE)
    part.set(0, 6, 27, C_GOLD_BRIGHT)
    # Subtle crest mount seat on top of dome
    for y in (-1, 0, 1, 2):
        mirror_x(part, 1, y, 33, C_GOLD_SHAD)


def build_torso(part: VoxPart) -> None:
    """
    Torso (Z=10..23): Broad Royal Blue Steel breastplate with clean gold V-trim,
    flush glowing cyan-emerald chest diamond rune, brown leather belt with gold buckle,
    and richly blue gold-bordered tassets.
    Strictly stays within |x| <= 4 (at Z >= 14) and y <= +3 so:
      - Arm_L/Arm_R (starting at |x| >= 7) keep >= 2 empty voxel columns of air gap!
      - Cape (starting at y >= +5) keeps >= 1 empty voxel layer of air gap!
    """
    # 1. Neck gorget / collar (Z=23)
    part.fill_box(-2, -2, 23, 2, 2, 23, C_IRON_DARKEST)
    for x in range(-3, 4):
        part.set(x, -3, 23, C_GOLD_BRIGHT if abs(x) <= 1 else C_GOLD_BASE)
        part.set(x, 3, 23, C_GOLD_BASE)
    for y in range(-2, 3):
        mirror_x(part, 3, y, 23, C_GOLD_BASE)

    # 2. Upper & Mid Chest Cuirass (Z=16..22, x=-4..4, y=-3..3)
    for z in range(16, 23):
        max_x = 4 if z >= 18 else 3
        for x in range(-max_x, max_x + 1):
            for y in range(-3, 4):
                if abs(x) == max_x and abs(y) == 3:
                    continue
                if y <= -2:
                    col = C_BLUE_MID if z >= 19 else C_BLUE_BASE
                elif y >= 2:
                    col = C_BLUE_SHAD
                else:
                    col = C_BLUE_BASE
                part.set(x, y, z, col)

    # Broad sculpted royal-blue breastplate front (y=-4, Z=18..22, x=-3..3)
    for z in range(18, 23):
        w = 3 if z >= 19 else 2
        for x in range(-w, w + 1):
            col = C_BLUE_HI if (z >= 20 and abs(x) <= 2) else C_BLUE_MID
            part.set(x, -4, z, col)

    # Clean, restrained gold trim on breastplate (matching hero_3view.jpg)
    # Shoulder strap gold trim (Z=22)
    mirror_x(part, 3, -3, 22, C_GOLD_BRIGHT)
    mirror_x(part, 4, -2, 22, C_GOLD_BRIGHT)
    mirror_x(part, 4, -1, 22, C_GOLD_BASE)
    mirror_x(part, 4, 0, 22, C_GOLD_BASE)
    # Lower chest chevron trim (Z=18..17, crisp 1-voxel line)
    for x in (-3, -2, 2, 3):
        part.set(x, -4, 18, C_GOLD_BASE)
    mirror_x(part, 1, -4, 17, C_GOLD_BRIGHT)
    part.set(0, -4, 17, C_GOLD_HI)
    # Subtle rib gold accent on sides
    mirror_x(part, 3, -3, 16, C_GOLD_SHAD)

    # Flush Glowing Chest Diamond Rune (embedded cleanly at y=-4, Z=19..21 — no awkward 1-vox spike in Side view!)
    part.set(0, -4, 20, E_CYAN_CORE)
    part.set(0, -4, 21, E_CYAN_MID)
    part.set(0, -4, 19, E_CYAN_MID)
    mirror_x(part, 1, -4, 20, E_CYAN_MID)
    mirror_x(part, 1, -4, 21, C_GOLD_BRIGHT)
    mirror_x(part, 1, -4, 19, C_GOLD_BASE)

    # 3. Brown Leather Belt & Square Gold Buckle (Z=14..15)
    for z in (14, 15):
        for x in range(-4, 5):
            for y in range(-3, 4):
                if abs(x) == 4 and abs(y) == 3:
                    continue
                is_outer = (abs(x) == 4 or abs(y) == 3)
                col = (C_LEATHER_BASE if z == 15 else C_LEATHER_DARK) if is_outer else C_IRON_DARKEST
                part.set(x, y, z, col)
    # Protruding square gold belt buckle (x=-1..1, y=-4, Z=14..15)
    for x in (-1, 0, 1):
        part.set(x, -4, 15, C_GOLD_HI)
        part.set(x, -4, 14, C_GOLD_BRIGHT)
    part.set(0, -4, 14, C_LEATHER_DARK)

    # 4. Pelvis core (Z=12..13, center x=-1..1, y=-1..1 — zero overlap with Leg_L/Leg_R at |x|=2..4!)
    part.fill_box(-1, -1, 12, 1, 1, 13, C_IRON_DARK)

    # 5. Armored Battle Skirt / Tassets (Z=9..13) — distinct center V-plate + flanking hip plates matching hero_3view.jpg!
    # Center front V-tapered groin plate (y=-3, Z=9..13) with crisp gold V-border
    for z, half_w in ((13, 1), (12, 1), (11, 1), (10, 1), (9, 0)):
        for x in range(-half_w, half_w + 1):
            if z == 9 or (abs(x) == 1 and z <= 12):
                col = C_GOLD_BRIGHT if z <= 10 else C_GOLD_BASE
            else:
                col = C_BLUE_HI if z >= 12 else C_BLUE_MID
            part.set(x, -3, z, col)
        if z >= 11:
            part.set(0, -2, z, C_BLUE_BASE)

    # Left & Right front hip tassets (y=-3, |x|=2..4, Z=10..13) with dark seam at |x|=2 & gold outer border
    for side in (-1, 1):
        for z in range(10, 14):
            for ax in (2, 3, 4):
                x = side * ax
                if ax == 2 and z == 10:
                    continue
                if ax == 4 or z == 10:
                    col = C_GOLD_BRIGHT if (ax == 4 and z >= 11) else C_GOLD_BASE
                elif ax == 2 and z <= 12:
                    col = C_BLUE_SHAD
                else:
                    col = C_BLUE_MID
                part.set(x, -3, z, col)
        # Back tasset skirt (y=+3, |x|=1..3, Z=11..13)
        for z in range(11, 14):
            for ax in (1, 2, 3):
                part.set(side * ax, 3, z, C_GOLD_SHAD if z == 11 else C_BLUE_SHAD)
    for z in range(11, 14):
        part.set(0, 3, z, C_GOLD_SHAD if z == 11 else C_BLUE_SHAD)


def build_arm(part: VoxPart, side: int) -> None:
    """
    Build Arm_L (side=+1) or Arm_R (side=-1) in crisp unarmed A-Pose.
    Torso occupies |x| <= 4; every voxel here has |x| >= 7 -> strictly >= 2 empty voxel gap!
    Refined layered Royal Blue Steel dome pauldron with crisp thin gold trim (clean in both Front & Side views).
    """
    # 1. Layered Royal Blue & Gold Pauldron (Z=20..24, |x|=7..10, y=-2..2)
    for z in range(20, 25):
        for ax in range(7, 11):
            for y in range(-2, 3):
                if z == 24 and not ((ax == 7 and abs(y) <= 1) or (ax in (8, 9) and abs(y) <= 1)):
                    continue
                if z == 23 and ax == 10 and abs(y) == 2:
                    continue
                if z == 20 and ax == 7 and abs(y) == 2:
                    continue

                if ax == 7 and z == 24:
                    col = C_GOLD_HI  # iconic inner upward gold shoulder wing
                elif z == 20:
                    col = C_GOLD_BRIGHT if (ax == 10 or y == -2) else C_GOLD_BASE
                elif z == 22 and (ax == 10 and abs(y) <= 1 or y == -2):
                    col = C_GOLD_BRIGHT if y <= 0 else C_GOLD_BASE
                elif z >= 23:
                    col = C_BLUE_HI if abs(y) <= 1 else C_BLUE_MID
                else:
                    col = C_BLUE_MID if y <= 0 else C_BLUE_BASE
                part.set(side * ax, y, z, col)

    # Outer royal-blue dome bevel (ax=11, z=21) with gold tip accent only on lower rim
    part.set(side * 11, 0, 21, C_BLUE_MID)
    part.set(side * 11, -1, 21, C_BLUE_HI)
    part.set(side * 11, 1, 21, C_BLUE_BASE)
    part.set(side * 11, 0, 20, C_GOLD_BRIGHT)

    # 2. Upper Arm & Iron Elbow Joint (Z=18..19)
    for z in (18, 19):
        x_lo = 8 if z == 19 else 9
        x_hi = 10 if z == 19 else 11
        for ax in range(x_lo, x_hi + 1):
            for y in (-1, 0, 1):
                col = C_BLUE_BASE if (z == 19 and ax == x_hi) else C_IRON_DARK
                part.set(side * ax, y, z, col)

    # 3. Forearm Blue Steel Vambrace with Gold Cuff Rings (Z=15..17)
    forearm_rows = [
        (17, 9, 11, True),
        (16, 10, 12, False),
        (15, 10, 12, True),
    ]
    for z, x_lo, x_hi, is_gold_band in forearm_rows:
        for ax in range(x_lo, x_hi + 1):
            for y in (-1, 0, 1):
                if is_gold_band and (ax in (x_lo, x_hi) or abs(y) == 1):
                    col = C_GOLD_BRIGHT if y == -1 else C_GOLD_BASE
                else:
                    col = C_BLUE_MID if y <= 0 else C_BLUE_BASE
                part.set(side * ax, y, z, col)

    # 4. Armored Iron Gauntlet Hand in A-Pose (Z=12..14)
    for z in (13, 14):
        for ax in (11, 12):
            for y in (-1, 0, 1):
                col = C_IRON_MID if (z == 14 and y == -1) else C_IRON_DARK
                part.set(side * ax, y, z, col)
    part.set(side * 10, -1, 13, C_IRON_MID)     # thumb
    part.set(side * 12, -1, 12, C_IRON_DARK)    # fingers
    part.set(side * 12, 0, 12, C_IRON_DARKEST)
    part.set(side * 13, 0, 13, C_IRON_DARK)


def build_leg(part: VoxPart, side: int) -> None:
    """
    Build sturdy 3-voxel-wide Leg_L (side=+1) or Leg_R (side=-1), Z = 0..13.
    Refined to match hero_3view.jpg's chunky armored boots, blue steel greaves,
    and 3-voxel rounded gold-trimmed knee guards!
    """
    # 1. Sturdy Armored Iron Boot (Z=0..1, |x|=2..4, y=-3..+1)
    for z in (0, 1):
        for ax in (2, 3, 4):
            for y in range(-3, 2):
                if z == 1 and y == -3:
                    continue
                if ax == 4 and y == -3:
                    continue
                col = C_IRON_MID if (y <= -2 and z == 0) else (C_IRON_DARK if z == 1 else C_IRON_DARKEST)
                part.set(side * ax, y, z, col)
    part.set(side * 2, -3, 0, C_IRON_LIGHT)
    part.set(side * 3, -3, 0, C_IRON_MID)

    # 2. Gold Ankle Collar (Z=2, |x|=2..4)
    for ax in (2, 3, 4):
        for y in range(-2, 2):
            is_front_side = (y == -2 or ax == 4)
            part.set(side * ax, y, 2, C_GOLD_BRIGHT if is_front_side else C_GOLD_SHAD)

    # 3. Royal Blue Steel Greaves / Shins (Z=3..6, |x|=2..4, y=-2..+1)
    for z in range(3, 7):
        for ax in (2, 3, 4):
            for y in range(-2, 2):
                if ax == 4 and y == 1:
                    continue
                if y == -2:
                    col = C_BLUE_HI if ax == 3 else C_BLUE_MID
                elif y == 1:
                    col = C_IRON_DARK
                else:
                    col = C_BLUE_BASE
                part.set(side * ax, y, z, col)

    # 4. Chunky Gold-Trimmed Blue Steel Knee Guard (Z=7..9, |x|=2..4, protruding to y=-3)
    for z in range(7, 10):
        for ax in (2, 3, 4):
            for y in range(-2, 2):
                part.set(side * ax, y, z, C_BLUE_BASE if y < 1 else C_IRON_DARK)
    # Front protruding rounded knee pad (y=-3, |x|=2..4)
    for ax in (2, 3, 4):
        part.set(side * ax, -3, 8, C_BLUE_HI if ax == 3 else C_BLUE_MID)
        part.set(side * ax, -3, 9, C_GOLD_BRIGHT if ax == 3 else C_GOLD_BASE)
        part.set(side * ax, -3, 7, C_GOLD_BASE)
    part.set(side * 4, -2, 8, C_GOLD_BASE)

    # 5. Upper Thighs (Z=10..13, |x|=2..4, y=-1..+1 — zero overlap with Torso tassets at y=-3/+3!)
    for z in range(10, 14):
        for ax in (2, 3, 4):
            for y in (-1, 0, 1):
                col = C_IRON_MID if y == -1 else C_IRON_DARK
                part.set(side * ax, y, z, col)


def build_cape(part: VoxPart) -> None:
    """
    Deep navy-blue knight cape with continuous 4-connected golden border hem (Z=5..22).
    Torso back ends at y=+3; Cape starts at y=+5 -> strictly >= 1 empty voxel layer (y=+4) gap!
    """
    prev_y_center = None
    for z in range(22, 4, -1):
        t = (22 - z) / 17.0
        half_w = int(round(4.5 + t * 3.5))  # 5 at shoulders -> 8 at hem
        y_center = 5 + int(round(t * 2.0))  # y=5 -> y=7

        # Keep gold border & cloth 100% vertically connected in Side view when y_center steps
        ys_border = [y_center]
        if prev_y_center is not None and y_center > prev_y_center:
            ys_border.append(prev_y_center)

        for x in range(-half_w, half_w + 1):
            # Subtle cloth pleat only inside middle rows (never poking behind hem in Side view)
            fold = 1 if (abs(x) in (2, 5) and 7 <= z <= 19 and y_center <= 6) else 0
            is_border = (abs(x) == half_w or z == 5)

            if is_border:
                col = C_GOLD_BRIGHT if (z == 5 or (abs(x) == half_w and z % 2 == 0)) else C_GOLD_BASE
                for yb in ys_border:
                    part.set(x, yb, z, col)
            else:
                y = y_center + fold
                if z == 22:
                    col = C_CAPE_FOLD
                elif abs(x) in (2, 5):
                    col = C_CAPE_BASE
                elif abs(x) in (0, 1, 4):
                    col = C_CAPE_DEEP
                else:
                    col = C_CAPE_DARKEST
                part.set(x, y, z, col)
                part.set(x, y_center, z, col if fold == 0 else C_CAPE_DARKEST)
                if prev_y_center is not None and y_center > prev_y_center:
                    part.set(x, prev_y_center, z, C_CAPE_DARKEST)

        prev_y_center = y_center


def build_hero_body(palette_data: dict) -> VoxScene:
    scene = VoxScene()
    scene.load_palette_dict(palette_data)

    head = scene.add_part("Head")
    torso = scene.add_part("Torso")
    arm_l = scene.add_part("Arm_L")
    arm_r = scene.add_part("Arm_R")
    leg_l = scene.add_part("Leg_L")
    leg_r = scene.add_part("Leg_R")
    cape = scene.add_part("Cape")

    build_head(head)
    build_torso(torso)
    build_arm(arm_l, side=+1)
    build_arm(arm_r, side=-1)
    build_leg(leg_l, side=+1)
    build_leg(leg_r, side=-1)
    build_cape(cape)

    # ==================== Strict Geometric Spec Assertions ====================
    all_zs = [p[2] for part in scene.parts for p in part.voxels]
    total_h = max(all_zs) - min(all_zs) + 1
    assert total_h == 36, f"Expected hero height 36 voxels, got {total_h}"

    seen: Dict[Tuple[int, int, int], str] = {}
    for part in scene.parts:
        for coord in part.voxels:
            if coord in seen:
                raise AssertionError(
                    f"Voxel collision at {coord} between {seen[coord]} and {part.name}"
                )
            seen[coord] = part.name

    torso_max_x = max(abs(x) for (x, _, _) in torso.voxels)
    arm_l_min_x = min(x for (x, _, _) in arm_l.voxels)
    arm_r_max_x = max(x for (x, _, _) in arm_r.voxels)
    gap_l = arm_l_min_x - torso_max_x - 1
    gap_r = (-torso_max_x) - arm_r_max_x - 1
    assert gap_l >= 2 and gap_r >= 2, f"Arm-Torso gap < 2 voxels: L={gap_l}, R={gap_r}"

    torso_max_y = max(y for (_, y, _) in torso.voxels)
    cape_min_y = min(y for (_, y, _) in cape.voxels)
    cape_gap = cape_min_y - torso_max_y - 1
    assert cape_gap >= 1, f"Cape-Torso back gap < 1 voxel: {cape_gap}"

    print(
        f"[Hero_Body Spec OK] Height={total_h} vox ({total_h * 0.05:.2f}m), "
        f"Groups={len(scene.parts)}, ArmGap=({gap_l},{gap_r}) vox, CapeGap={cape_gap} vox"
    )
    return scene


def build_weapon_sword(palette_data: dict) -> VoxScene:
    """
    Independent Glowing Emerald Neon Rune Sword (./output/vox/Weapon_Sword.vox).
    Symmetric front/back luminous core, gold winged crossguard, leather grip & gold pommel.
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    sword = scene.add_part("Weapon_Sword")

    # Pommel (Z=0..1, symmetric y=-1..1)
    sword.fill_box(-1, -1, 0, 1, 1, 1, C_GOLD_BASE)
    sword.set(0, -1, 0, C_GOLD_BRIGHT)
    sword.set(0, 1, 0, C_GOLD_BRIGHT)
    sword.set(0, 0, 0, C_GOLD_HI)

    # Leather Grip (Z=2..5, centered at y=0, 1x1 core with front/back wrap)
    for z in range(2, 6):
        c = C_LEATHER_BASE if z % 2 == 0 else C_LEATHER_DARK
        sword.set(0, 0, z, c)
        sword.set(0, -1, z, C_LEATHER_LIGHT if z % 2 == 0 else C_LEATHER_BASE)
        sword.set(0, 1, z, c)

    # Winged Gold Crossguard (Z=6..7, x=-4..4, symmetric y=-1..1)
    for x in range(-3, 4):
        for y in (-1, 0, 1):
            sword.set(x, y, 6, C_GOLD_BRIGHT if y == -1 else C_GOLD_BASE)
        if abs(x) <= 2:
            for y in (-1, 0, 1):
                sword.set(x, y, 7, C_GOLD_HI if y == -1 else C_GOLD_BRIGHT)
    mirror_x(sword, 4, 0, 7, C_GOLD_HI)
    mirror_x(sword, 4, -1, 7, C_GOLD_BRIGHT)
    mirror_x(sword, 4, 1, 7, C_GOLD_BASE)
    # Glowing emerald center hilt rune (front & back symmetric)
    sword.set(0, -1, 6, E_EMERALD_CORE)
    sword.set(0, 1, 6, E_EMERALD_CORE)
    sword.set(0, -1, 7, E_EMERALD_BLADE)
    sword.set(0, 1, 7, E_EMERALD_BLADE)

    # Symmetric Broad Neon Emerald Blade (Z=8..24, classic diamond point tip)
    mirror_x(sword, 2, 0, 8, E_EMERALD_EDGE)
    mirror_x(sword, 2, 0, 9, E_EMERALD_BLADE)
    for z in range(8, 23):
        for x in (-1, 0, 1):
            if x == 0:
                sword.set(0, 0, z, E_EMERALD_CORE)
                if z <= 21:
                    sword.set(0, -1, z, E_EMERALD_CORE if z <= 20 else E_EMERALD_BLADE)
                    sword.set(0, 1, z, E_EMERALD_CORE if z <= 20 else E_EMERALD_BLADE)
            else:
                if z == 22:
                    sword.set(x, 0, z, E_EMERALD_EDGE)  # chamfered blade tip shoulder
                else:
                    sword.set(x, 0, z, E_EMERALD_BLADE if z >= 10 else E_EMERALD_EDGE)
    # Sharp diamond point (Z=23..24)
    sword.set(0, 0, 23, E_EMERALD_CORE)
    sword.set(0, -1, 23, E_EMERALD_BLADE)
    sword.set(0, 1, 23, E_EMERALD_BLADE)
    sword.set(0, 0, 24, E_EMERALD_CORE)

    return scene


def build_weapon_shield(palette_data: dict) -> VoxScene:
    """
    Independent Royal Blue Steel & Gold Kite Shield with Glowing Ice-Blue Star Rune Core
    (./output/vox/Weapon_Shield.vox). Matches hero_3view.jpg.
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    shield = scene.add_part("Weapon_Shield")

    row_half_widths = {
        17: 2, 16: 4, 15: 5, 14: 6, 13: 6, 12: 6, 11: 6, 10: 6, 9: 6,
        8: 5, 7: 5, 6: 4, 5: 4, 4: 3, 3: 3, 2: 2, 1: 1, 0: 0,
    }

    for z, hw in row_half_widths.items():
        for x in range(-hw, hw + 1):
            is_rim = (
                abs(x) == hw
                or z in (0, 17)
                or (z == 16 and abs(x) >= 3)
                or (z == 15 and abs(x) >= 5)
                or (z == 1 and abs(x) == 1)
            )
            if is_rim:
                shield.set(x, -1, z, C_GOLD_HI if z >= 13 else C_GOLD_BRIGHT)
                shield.set(x, 0, z, C_GOLD_BASE)
                shield.set(x, 1, z, C_GOLD_SHAD)
            else:
                dist2 = (x * x) + ((z - 9.5) ** 2)
                col_f = C_BLUE_MID if dist2 < 12 else (C_BLUE_BASE if dist2 < 26 else C_BLUE_SHAD)
                shield.set(x, 0, z, col_f)
                shield.set(x, 1, z, C_BLUE_ABYSS)

    # Radiant Glowing Ice-Blue 8-Ray / 4-Point Star Rune Core (center x=0, z=10)
    cx, cz = 0, 10
    shield.set(cx, -1, cz, E_CYAN_CORE)
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        shield.set(cx + dx, -1, cz + dz, E_CYAN_CORE)
        shield.set(cx + dx, 0, cz + dz, E_CYAN_MID)
    for d in (2, 3, 4):
        col = E_CYAN_MID if d <= 3 else E_CYAN_DEEP
        shield.set(cx + d, -1, cz, col)
        shield.set(cx - d, -1, cz, col)
        shield.set(cx, -1, cz + d, col)
        shield.set(cx, -1, cz - d, col)
    shield.set(cx, -1, cz - 5, E_CYAN_DEEP)
    shield.set(cx, -1, cz + 5, E_CYAN_DEEP)
    for d in (1, 2, 3):
        col = E_CYAN_MID if d <= 2 else E_CYAN_DEEP
        for sx in (-1, 1):
            for sz in (-1, 1):
                if d == 3 and sz == -1:
                    continue
                shield.set(cx + sx * d, -1, cz + sz * d, col)

    # Back Iron Arm Handle & Leather Strap (y=+2)
    for z in range(7, 13):
        shield.set(-1, 2, z, C_IRON_MID if z in (7, 12) else C_IRON_DARK)
        shield.set(1, 2, z, C_IRON_MID if z in (7, 12) else C_IRON_DARK)
    shield.set(0, 2, 9, C_LEATHER_BASE)
    shield.set(0, 2, 10, C_LEATHER_BASE)

    return scene


def main() -> None:
    if not os.path.isfile(REF_IMAGE_PATH):
        print(f"[WARN] Reference image missing: {REF_IMAGE_PATH}")
    palette_data = load_palette()

    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)

    hero_path = os.path.join(VOX_OUT_DIR, "Hero_Body.vox")
    sword_path = os.path.join(VOX_OUT_DIR, "Weapon_Sword.vox")
    shield_path = os.path.join(VOX_OUT_DIR, "Weapon_Shield.vox")

    hero_scene = build_hero_body(palette_data)
    sword_scene = build_weapon_sword(palette_data)
    shield_scene = build_weapon_shield(palette_data)

    hero_scene.save(hero_path, center_xy=True, ground_z=True)
    sword_scene.save(sword_path, center_xy=True, ground_z=True)
    shield_scene.save(shield_path, center_xy=True, ground_z=True)

    for p in (hero_path, sword_path, shield_path):
        info = inspect_vox(p)
        print(
            f"[VOX Verified] {os.path.basename(p)}: {info['bytes']}B, v{info['version']}, "
            f"parts={info['part_names']}, voxels={info['total_voxels']}, "
            f"MATL={info['material_type_counts']}"
        )

    body_prev = render_turnaround(hero_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Body_3view.png"), scale=14)
    sword_prev = render_turnaround(sword_path, os.path.join(PREVIEW_OUT_DIR, "Weapon_Sword_3view.png"), scale=14)
    shield_prev = render_turnaround(shield_path, os.path.join(PREVIEW_OUT_DIR, "Weapon_Shield_3view.png"), scale=14)
    sheet_prev = render_hero_full_sheet(
        hero_path, sword_path, shield_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Full_Comparison.png"), scale=14
    )
    print("Rendered previews:")
    for img_p in (body_prev, sword_prev, shield_prev, sheet_prev):
        print(f"  - {img_p}")


if __name__ == "__main__":
    main()
