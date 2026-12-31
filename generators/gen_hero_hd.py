#!/usr/bin/env python3
"""
High-Precision Hero Voxel Generator (64 voxels tall, 1 voxel = 0.028m -> 1.79m)
Faithfully sculpted from the user's official model sheet ./refs/hero_3view.jpg:
  - Slate-steel blue armored knight (#23324A / #344A6B / #4B678F / #6E8DB8) with antique gold trim
  - Golden Corinthian T-visor helmet with glowing cyan-ice eyes, square ear-bosses, and curved golden crest
  - Layered slate-blue breastplate with prominent antique-gold winged cross chest emblem
  - Warm brown leather upper-arm sleeves & waist belt with rectangular gold buckle
  - Short scalloped gold-hemmed shoulder half-cape (revealing the gold-rimmed rear tasset skirt!)
  - 7 independent MagicaVoxel 0.99 groups (Head, Torso, Arm_L, Arm_R, Leg_L, Leg_R, Cape)
    with strict rigging air gaps (ArmGap >= 2 vox, CapeGap >= 1 vox)
  - Matching HD equipment:
      * ./output/vox/Weapon_Sword_HD.vox       (slate-blue pommel, leather grip, gold guard w/ cyan gem, emerald blade)
      * ./output/vox/Weapon_RuneShield_HD.vox  (round gold+steel shield: cyan 4-point star front + wood plank & handle back!)
"""

from __future__ import annotations

import json
import math
import os
import sys
from typing import Dict, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.vox_writer import VoxPart, VoxScene, inspect_vox
from tools.vox_preview import render_hero_full_sheet, render_turnaround

PALETTE_PATH = os.path.join(ROOT, "config", "palette.json")
VOX_OUT_DIR = os.path.join(ROOT, "output", "vox")
PREVIEW_OUT_DIR = os.path.join(ROOT, "output", "previews")

# Slate-Steel Blue Armor (official turnaround palette!)
C_STEEL_SHAD = 16
C_STEEL_BASE = 17
C_STEEL_MID = 18
C_STEEL_HI = 19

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
C_WOOD_DARK = 53
C_WOOD_LIGHT = 54
C_VISOR_BLACK = 55

# Emissive 240..255 (_emit)
E_EMERALD_BLADE = 240
E_EMERALD_EDGE = 241
E_EMERALD_CORE = 242
E_VISOR_EYE = 243
E_CYAN_DEEP = 244
E_CYAN_MID = 245
E_CYAN_CORE = 246


def load_palette() -> dict:
    with open(PALETTE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def mirror_x(part: VoxPart, x: int, y: int, z: int, color: int) -> None:
    part.set(x, y, z, color)
    part.set(-x, y, z, color)


def fill_ellipsoid(
    part: VoxPart,
    cx: float,
    cy: float,
    cz: float,
    rx: float,
    ry: float,
    rz: float,
    color_fn,
) -> None:
    for x in range(int(math.floor(cx - rx - 1)), int(math.ceil(cx + rx + 1)) + 1):
        for y in range(int(math.floor(cy - ry - 1)), int(math.ceil(cy + ry + 1)) + 1):
            for z in range(int(math.floor(cz - rz - 1)), int(math.ceil(cz + rz + 1)) + 1):
                dx = (x - cx) / rx
                dy = (y - cy) / ry
                dz = (z - cz) / rz
                d2 = dx * dx + dy * dy + dz * dz
                if d2 <= 1.0:
                    c = color_fn(x, y, z, d2) if callable(color_fn) else color_fn
                    if c is not None:
                        part.set(x, y, z, c)


def fill_segment_cylinder(
    part: VoxPart,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    r0: float,
    r1: float,
    color_fn,
) -> None:
    x0, y0, z0 = p0
    x1, y1, z1 = p1
    vx, vy, vz = x1 - x0, y1 - y0, z1 - z0
    seg_len2 = max(1e-6, vx * vx + vy * vy + vz * vz)
    r_max = max(r0, r1) + 1.5
    for x in range(int(math.floor(min(x0, x1) - r_max)), int(math.ceil(max(x0, x1) + r_max)) + 1):
        for y in range(int(math.floor(min(y0, y1) - r_max)), int(math.ceil(max(y0, y1) + r_max)) + 1):
            for z in range(int(math.floor(min(z0, z1) - r_max)), int(math.ceil(max(z0, z1) + r_max)) + 1):
                t = ((x - x0) * vx + (y - y0) * vy + (z - z0) * vz) / seg_len2
                if t < -0.02 or t > 1.02:
                    continue
                tc = max(0.0, min(1.0, t))
                px = x0 + vx * tc
                py = y0 + vy * tc
                pz = z0 + vz * tc
                rad = r0 + (r1 - r0) * tc
                dist = math.sqrt((x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2)
                if dist <= rad:
                    c = color_fn(x, y, z, tc, dist / max(rad, 1e-4)) if callable(color_fn) else color_fn
                    if c is not None:
                        part.set(x, y, z, c)


def build_head_hd(part: VoxPart) -> None:
    """
    Heroic Slate-Steel Helmet (Z = 46..63) matching ./refs/hero_3view.jpg:
      - Chunky rounded slate-steel dome with stepped vertical ridges
      - Thick antique-gold Corinthian T-visor brow + vertical nasal bar + cheek trim
      - Bright glowing ice-cyan eye slits (E_CYAN_MID / E_CYAN_CORE)
      - Square golden side ear-bosses
      - Compact arched golden helmet crest hugging the crown & back (no extra side wings)
    """
    # 1. Slate-steel dome shell (Z=46..59)
    def helm_col(x, y, z, d2):
        if z < 46:
            return None
        if z >= 57:
            return C_STEEL_HI if abs(x) <= 2 else C_STEEL_MID
        if y <= -4:
            return C_STEEL_MID if z >= 52 else C_STEEL_BASE
        if y >= 3:
            return C_STEEL_SHAD if abs(x) >= 4 else C_STEEL_BASE
        return C_STEEL_MID if (abs(x) <= 4 and z >= 53) else C_STEEL_BASE

    fill_ellipsoid(part, 0.0, 0.2, 52.5, 6.2, 6.4, 6.8, helm_col)

    # Bottom golden nape rim on back & sides (Z=46..47)
    for x in range(-6, 7):
        for y in range(-4, 7):
            if (x, y, 46) in part.voxels:
                if y >= 4 or abs(x) >= 5:
                    part.set(x, y, 46, C_GOLD_BRIGHT if y == 6 else C_GOLD_BASE)
                else:
                    part.set(x, y, 46, C_IRON_DARKEST)

    # 2. Recessed pitch-black T-visor cavity (y=-5..-6, Z=46..53)
    for z in range(47, 54):
        hw = 4 if z >= 51 else 2
        for x in range(-hw, hw + 1):
            for y in (-6, -5):
                part.set(x, y, z, C_VISOR_BLACK)
    for x in (-1, 0, 1):
        part.set(x, -6, 46, C_VISOR_BLACK)
        part.set(x, -5, 46, C_VISOR_BLACK)

    # 3. Slate-steel Cheek Guards flanking the central T-slit (|x|=2..4, Z=46..50)
    for z in range(46, 51):
        for ax in (2, 3, 4):
            mirror_x(part, ax, -5, z, C_STEEL_MID if ax <= 3 else C_STEEL_BASE)
            if ax == 2:
                mirror_x(part, ax, -6, z, C_GOLD_BRIGHT if z == 50 else C_GOLD_BASE)
            elif ax == 3 and z == 46:
                mirror_x(part, ax, -6, z, C_GOLD_BASE)
            elif ax <= 4 and z >= 47:
                mirror_x(part, ax, -6, z, C_STEEL_HI if (ax == 3 and z >= 48) else C_STEEL_MID)

    # 4. Glowing Ice-Cyan Eye Slits (Z=51..52, angled narrow visor glow matching model sheet!)
    for x in (-4, -3, -2, 2, 3, 4):
        part.set(x, -6, 51, E_CYAN_MID if abs(x) == 4 else E_CYAN_CORE)
    for x in (-4, -3, -2, 2, 3, 4):
        if abs(x) <= 3:
            part.set(x, -6, 52, E_CYAN_MID)

    # 5. Thick Antique-Gold Brow Bar, Nasal Bridge & Side Visor Trim (y=-6..-7)
    for x in range(-5, 6):
        y_b = -7 if abs(x) <= 3 else -6
        part.set(x, y_b, 53, C_GOLD_HI if abs(x) <= 1 else C_GOLD_BRIGHT)
        if abs(x) <= 4:
            part.set(x, y_b, 54, C_GOLD_BRIGHT if abs(x) <= 2 else C_GOLD_BASE)
    # Center vertical nasal bar & crown diamond peak (x=-1..1 -> x=0)
    for z in range(47, 57):
        part.set(0, -7, z, C_GOLD_HI if z >= 53 else C_GOLD_BRIGHT)
    mirror_x(part, 1, -7, 54, C_GOLD_HI)
    mirror_x(part, 1, -7, 55, C_GOLD_BRIGHT)
    # Side visor gold frames wrapping cheeks (|x|=5, Z=47..53)
    for z in range(47, 54):
        mirror_x(part, 5, -5, z, C_GOLD_BRIGHT if z >= 51 else C_GOLD_BASE)
        mirror_x(part, 5, -4, z, C_GOLD_BASE if z >= 51 else C_GOLD_SHAD)

    # 6. Square Golden Side Ear-Bosses (|x|=6..7, y=-1..2, Z=49..53 — matches SIDE VIEW!)
    for y in range(-1, 3):
        for z in range(49, 53):
            mirror_x(part, 6, y, z, C_GOLD_BASE)
            if 0 <= y <= 1 and 50 <= z <= 51:
                mirror_x(part, 7, y, z, C_GOLD_HI)

    # 7. Compact Curved Golden Helmet Crest hugging the crown & back (Z=52..63, exact SIDE VIEW curve!)
    crest_profile = [
        (-4, 58, 59),
        (-3, 59, 61),
        (-2, 59, 62),
        (-1, 60, 63),
        (0,  60, 63),
        (1,  60, 63),
        (2,  60, 63),
        (3,  59, 62),
        (4,  58, 61),
        (5,  56, 60),
        (6,  54, 59),
        (7,  52, 57),
        (8,  52, 54),
    ]
    for y, z0, z1 in crest_profile:
        for z in range(z0, z1 + 1):
            col = C_GOLD_HI if z == z1 else (C_GOLD_BRIGHT if z == z1 - 1 else C_GOLD_BASE)
            part.set(0, y, z, col)
            if -2 <= y <= 5 and z <= z1 - 1:
                mirror_x(part, 1, y, z, C_GOLD_BASE if z >= z1 - 2 else C_GOLD_SHAD)


def build_torso_hd(part: VoxPart) -> None:
    """
    Broad Layered Slate-Steel Breastplate with Antique-Gold Winged Cross Chest Emblem,
    Brown Leather Belt with Rectangular Gold Buckle, and Front + Rear Gold-Rimmed Tassets (Z = 18..45).
    Strictly bounded to |x| <= 8 and y <= +5 so:
      - Arm_L / Arm_R (|x| >= 11) keep >= 2 empty voxel gap!
      - Cape (y >= +7) keeps >= 1 empty voxel gap!
    """
    # 1. Neck & Golden Collar Gorget (Z=43..45)
    fill_segment_cylinder(part, (0, 0, 43), (0, 0, 45.2), 3.6, 3.3, C_IRON_DARKEST)
    for x in range(-5, 6):
        for y in range(-4, 5):
            r = math.sqrt((x / 5.4) ** 2 + (y / 4.2) ** 2)
            if 0.65 <= r <= 1.02:
                part.set(x, y, 44, C_GOLD_BRIGHT if y <= 0 else C_GOLD_BASE)
                part.set(x, y, 43, C_GOLD_BASE if y <= 0 else C_GOLD_SHAD)

    # 2. Broad Heroic Layered Slate-Steel Cuirass (Z=31..43, |x|<=8, y<=5)
    for z in range(31, 44):
        t = (z - 31) / 12.0
        rx = 6.2 + t * 1.9   # 6.2 -> 8.1 (clamped <= 8)
        ry = 4.3 + t * 0.8   # 4.3 -> 5.1 (clamped <= 5)
        for x in range(-8, 9):
            for y in range(-6, 6):
                front_extra = 0.85 if (y < 0 and 35 <= z <= 42 and abs(x) <= 6) else 0.0
                d2 = (x / rx) ** 2 + (y / (ry + front_extra)) ** 2
                if d2 <= 1.0:
                    if y <= -4:
                        col = C_STEEL_HI if (z >= 37 and abs(x) <= 5) else C_STEEL_MID
                    elif y >= 3:
                        col = C_STEEL_SHAD if z < 39 else C_STEEL_BASE
                    else:
                        col = C_STEEL_BASE
                    part.set(x, y, z, col)

    # Layered Armor Seam Lines & Golden Shoulder / Midriff Trim (matching FRONT VIEW)
    # Shoulder strap gold edges (Z=42..43)
    for x in (5, 6, 7):
        for y in range(-4, 5):
            if (x, y, 43) in part.voxels:
                mirror_x(part, x, y, 43, C_GOLD_HI if y <= -1 else C_GOLD_BASE)
    # Horizontal gold chest band (Z=41, upper collar frame)
    for x in range(-6, 7):
        for y in (-6, -5):
            if (x, y, 41) in part.voxels:
                part.set(x, y, 41, C_GOLD_BRIGHT if abs(x) <= 4 else C_GOLD_BASE)
                break
    # Dark segmented abdominal plate groove (Z=33..34) with subtle gold center line
    for x in range(-5, 6):
        if (x, -5, 34) in part.voxels:
            part.set(x, -5, 34, C_STEEL_SHAD)
        if (x, -5, 32) in part.voxels:
            part.set(x, -5, 32, C_GOLD_BASE if abs(x) <= 3 else C_STEEL_SHAD)

    # SIGNATURE ANTIQUE-GOLD WINGED CROSS / SWORD CHEST EMBLEM (Z=35..40, matching FRONT VIEW!)
    emblem_pixels = [
        # Vertical center sword pillar
        (0, 35, C_GOLD_BRIGHT), (0, 36, C_GOLD_HI), (0, 37, C_GOLD_HI),
        (0, 38, C_GOLD_HI),     (0, 39, C_GOLD_HI), (0, 40, C_GOLD_BRIGHT),
        # Horizontal winged arms
        (-1, 38, C_GOLD_HI),    (1, 38, C_GOLD_HI),
        (-2, 38, C_GOLD_BRIGHT),(2, 38, C_GOLD_BRIGHT),
        (-3, 39, C_GOLD_HI),    (3, 39, C_GOLD_HI),
        (-4, 39, C_GOLD_BRIGHT),(4, 39, C_GOLD_BRIGHT),
        (-2, 37, C_GOLD_BASE),  (2, 37, C_GOLD_BASE),
        (-1, 37, C_GOLD_BRIGHT),(1, 37, C_GOLD_BRIGHT),
    ]
    for ex, ez, ecol in emblem_pixels:
        yf = -6 if (ex, -6, ez) in part.voxels else -5
        part.set(ex, yf, ez, ecol)

    # 3. Warm Brown Leather Belt with Rectangular Gold Buckle (Z=28..30)
    for z in range(28, 31):
        for x in range(-7, 8):
            for y in range(-5, 6):
                d2 = (x / 6.6) ** 2 + (y / 4.7) ** 2
                if d2 <= 1.0:
                    if d2 >= 0.66:
                        col = C_LEATHER_LIGHT if (z == 29 and y <= -2) else (C_LEATHER_BASE if z >= 29 else C_LEATHER_DARK)
                    else:
                        col = C_IRON_DARKEST
                    part.set(x, y, z, col)
    # Rectangular Antique-Gold Belt Buckle (x=-2..2, y=-5..-6, Z=28..30)
    for z in range(28, 31):
        for x in range(-2, 3):
            is_frame = (abs(x) == 2 or z in (28, 30))
            part.set(x, -5, z, C_GOLD_HI if is_frame else C_LEATHER_DARK)
            if is_frame:
                part.set(x, -6, z, C_GOLD_BRIGHT)
    part.set(1, -6, 29, C_GOLD_BASE)  # belt buckle tongue

    # 4. Pelvis Core (Z=25..27, center |x|<=2 so zero overlap with Leg_L/Leg_R at |x|>=3)
    part.fill_box(-2, -2, 25, 2, 2, 27, C_IRON_DARK)

    # 5. Front & Back Slate-Steel Armored Battle-Skirt / Tassets (Z=18..27)
    # Front center V-pointed slate-blue groin tabard with gold trim
    for z in range(18, 28):
        t = (27 - z) / 9.0
        hw = max(0, int(round(3.1 - t * 2.4)))
        y_f = -5 - (1 if z <= 22 else 0)
        for x in range(-hw, hw + 1):
            is_edge = (abs(x) == hw or z <= 19)
            col = C_GOLD_HI if z == 18 else (C_GOLD_BRIGHT if is_edge else (C_STEEL_MID if abs(x) <= 1 else C_STEEL_BASE))
            part.set(x, y_f, z, col)
            if not is_edge and z >= 21:
                part.set(x, y_f + 1, z, C_STEEL_SHAD)

    # Left & Right Layered Front-Side Hip Tassets (y=-5/-6, |x|=4..8, Z=19..27)
    for side in (-1, 1):
        for z in range(19, 28):
            t = (27 - z) / 8.0
            x_out = 7 + int(round(t * 1.0))  # <= 8
            y_f = -5 - (1 if z <= 23 else 0)
            for ax in range(4, x_out + 1):
                is_edge = (ax in (4, x_out) or z == 19)
                is_tier = (z in (22, 25))
                if is_edge:
                    col = C_GOLD_BRIGHT
                elif is_tier:
                    col = C_STEEL_SHAD
                else:
                    col = C_STEEL_MID if ax <= 6 else C_STEEL_BASE
                part.set(side * ax, y_f, z, col)

        # Side outer thigh flaps (|x|=8, y=-4..+4, Z=20..27 — clear of legs at |x|<=7!)
        for z in range(20, 28):
            for y in range(-4, 5):
                is_edge = (z == 20 or abs(y) == 4)
                part.set(side * 8, y, z, C_GOLD_BASE if is_edge else (C_STEEL_SHAD if z in (23, 25) else C_STEEL_BASE))

    # Prominent Rectangular Gold-Rimmed Rear Tasset Plate (Z=19..27, y=+5 — clearly visible under short half-cape in BACK VIEW!)
    for z in range(19, 28):
        for x in range(-7, 8):
            is_edge = (abs(x) == 7 or z == 19)
            is_split = (abs(x) == 4 and z <= 25)
            if is_edge:
                col = C_GOLD_BRIGHT if z == 19 else C_GOLD_BASE
            elif is_split:
                col = C_GOLD_SHAD
            else:
                col = C_STEEL_BASE if abs(x) <= 3 else C_STEEL_SHAD
            part.set(x, 5, z, col)


def build_arm_hd(part: VoxPart, side: int) -> None:
    """
    Arm_L (side=+1) / Arm_R (side=-1) matching ./refs/hero_3view.jpg:
      - Double-tiered stepped slate-steel & gold pauldrons (Z=37..46)
      - Warm dark brown leather upper-arm sleeves (Z=32..37)
      - Slate-steel forearm vambraces with twin gold bands (Z=26..32)
      - Dark charcoal iron gloves in clean A-Pose (Z=21..25)
      - Torso max |x| = 8; every voxel here has |x| >= 11 -> strictly >= 2 empty voxel gap!
    """
    # 1. Double-Tiered Stepped Slate-Steel & Gold Pauldron (Z=37..46, |x|=11..17)
    def pauldron_col(x, y, z, d2):
        ax = abs(x)
        if ax < 11 or z < 37:
            return None
        # Bottom flared gold rim
        if z <= 38:
            return C_GOLD_HI if (ax >= 15 or y <= -2) else C_GOLD_BRIGHT
        # Second-tier gold horizontal trim band (matches model sheet!)
        if z == 41:
            return C_GOLD_HI if y <= -1 else C_GOLD_BRIGHT
        # Inner collar gold ridge
        if ax == 11 and z >= 43 and abs(y) <= 2:
            return C_GOLD_HI
        return C_STEEL_HI if (z >= 43 and y <= 0) else (C_STEEL_MID if y <= 0 else C_STEEL_BASE)

    fill_ellipsoid(part, side * 13.8, 0.0, 41.2, 3.8, 4.2, 4.8, pauldron_col)

    # 2. Warm Brown Leather Upper-Arm Sleeve (Z=32..38, exact match to FRONT & BACK views!)
    def upper_arm_col(x, y, z, tc, rn):
        if abs(x) < 11:
            return None
        if tc > 0.80:
            return C_GOLD_BRIGHT if rn > 0.65 else C_LEATHER_DARK
        return C_LEATHER_LIGHT if (y <= -1 and rn > 0.5) else (C_LEATHER_BASE if y <= 0 else C_LEATHER_DARK)

    fill_segment_cylinder(
        part, (side * 13.6, 0.0, 38.2), (side * 15.8, 0.0, 32.0), 2.4, 2.2, upper_arm_col
    )

    # 3. Slate-Steel Forearm Vambrace with Twin Gold Bands (Z=25..32)
    def forearm_col(x, y, z, tc, rn):
        if abs(x) < 11:
            return None
        if tc < 0.18 or tc > 0.82 or (0.46 <= tc <= 0.56):
            return C_GOLD_HI if y <= -1 else C_GOLD_BRIGHT
        return C_STEEL_HI if (y <= -1 and rn > 0.55) else (C_STEEL_MID if y <= 0 else C_STEEL_BASE)

    fill_segment_cylinder(
        part, (side * 15.8, 0.0, 32.0), (side * 18.3, -0.4, 25.5), 2.4, 2.1, forearm_col
    )

    # 4. Dark Charcoal Iron Gauntlet Hand in clean A-Pose (Z=21..25)
    fill_ellipsoid(
        part, side * 18.8, -0.7, 23.8, 1.9, 1.9, 2.1,
        lambda x, y, z, d2: C_IRON_MID if y <= -1 else C_IRON_DARK
    )
    part.fill_box(side * 17, -2, 23, side * 17, -1, 24, C_IRON_MID)  # thumb
    for ax in (18, 19):
        part.set(side * ax, -2, 22, C_IRON_DARK)
        part.set(side * ax, -1, 21, C_IRON_DARKEST)
        part.set(side * ax, 0, 22, C_IRON_DARKEST)
    part.set(side * 20, -1, 22, C_IRON_DARK)


def build_leg_hd(part: VoxPart, side: int) -> None:
    """
    Armored Slate-Steel Leg_L (side=+1) / Leg_R (side=-1), Z = 0..27.
    Chunky gold-rimmed square-rounded knee pads, slate-steel greaves, gold ankle collars & sturdy boots.
    Bounded to |x| in [3..7], y in [-3..+3] above knees so zero overlap with Torso skirt!
    """
    cx = side * 5.2

    # 1. Sturdy Slate-Steel & Charcoal Armored Boot (Z=0..6)
    fill_segment_cylinder(
        part, (cx, 1.2, 1.8), (cx, -5.2, 1.4), 2.7, 2.2,
        lambda x, y, z, tc, rn: (
            None if z < 0 else (
                C_IRON_DARKEST if z == 0 else (
                    C_GOLD_BRIGHT if (z == 3 and tc > 0.68) else (
                        C_STEEL_MID if (z >= 2 and y <= -2) else C_STEEL_SHAD
                    )
                )
            )
        ),
    )
    # Boot ankle shaft + gold collar (Z=3..6)
    fill_segment_cylinder(
        part, (cx, 0.0, 2.5), (cx, 0.0, 6.5), 2.6, 2.5,
        lambda x, y, z, tc, rn: (
            C_GOLD_HI if (z == 6 and y <= -1) else (
                C_GOLD_BRIGHT if z == 6 else (
                    C_STEEL_MID if y <= -1 else C_STEEL_SHAD
                )
            )
        ),
    )

    # 2. Tapered Slate-Steel Greave (Z=7..16)
    fill_segment_cylinder(
        part, (cx, 0.0, 7.0), (cx, -0.2, 17.0), 2.5, 3.0,
        lambda x, y, z, tc, rn: (
            C_STEEL_HI if (y <= -2 and abs(x - cx) <= 1.2) else (
                C_STEEL_MID if y <= 0 else C_IRON_DARK
            )
        ),
    )

    # 3. Chunky Square-Rounded Gold-Rimmed Knee Guard (Z=16..21, protruding to y=-4)
    for z in range(16, 22):
        for dx in range(-2, 3):
            for y in (-4, -3, -2):
                if abs(dx) == 2 and z in (16, 21):
                    continue
                is_trim = (abs(dx) == 2 or z in (16, 21))
                col = C_GOLD_HI if (is_trim and y == -4) else (
                    C_GOLD_BRIGHT if is_trim else (C_STEEL_HI if z >= 19 else C_STEEL_MID)
                )
                part.set(int(round(cx)) + dx, y, z, col)

    # 4. Dark Charcoal-Iron Upper Thighs (Z=20..27, tucked inside |x|=3..7, y=-3..+3)
    fill_segment_cylinder(
        part, (cx, 0.0, 19.5), (cx * 0.94, 0.0, 27.0), 2.9, 3.0,
        lambda x, y, z, tc, rn: (
            None if (abs(y) >= 4 or abs(x) < 3 or abs(x) > 7) else (
                C_IRON_MID if y <= -1 else C_IRON_DARK
            )
        ),
    )


def build_cape_hd(part: VoxPart) -> None:
    """
    Signature Short Half-Cape / Shoulder Mantle (Z=27..44) matching BACK VIEW & SIDE VIEW of ./refs/hero_3view.jpg!
    Drapes across shoulders with a cowl fold down to waist level, ending in a crisp W-scalloped gold hem
    so the rear gold-rimmed battle skirt & legs remain cleanly visible!
    Torso back ends at y=+5; Cape starts at y=+7 -> strictly >= 1 empty voxel layer (y=6) gap!
    """
    prev_y = None
    for z in range(44, 25, -1):
        t = (44 - z) / 18.0
        half_w = int(round(7.5 + t * 2.8))   # 8 at shoulders -> 10 at bottom hem
        y_base = 7 + int(round(t * 3.5))     # diagonal drape y=7 -> y=10..11

        y_connect = [y_base]
        if prev_y is not None and y_base > prev_y:
            y_connect.append(prev_y)

        for x in range(-half_w, half_w + 1):
            # Scalloped W-notch bottom hem matching BACK VIEW (slightly higher at center x=0 & dips at |x|=5..10)
            z_bottom = 27 if abs(x) <= 2 else (26 if abs(x) <= 6 else 27)
            if z < z_bottom:
                continue

            is_border = (abs(x) == half_w or z == z_bottom)
            is_cowl = (z >= 41)

            if is_border:
                col = C_GOLD_HI if (z == z_bottom) else C_GOLD_BRIGHT
                for yb in y_connect:
                    part.set(x, yb, z, col)
                    part.set(x, yb + 1, z, C_GOLD_BASE)
            else:
                wave = math.sin(x * 0.85)
                fold = 1 if (wave > 0.45 and 30 <= z <= 40 and y_base <= 9) else 0
                y_pos = max(7, y_base + fold)
                if is_cowl:
                    col = C_CAPE_FOLD if z == 42 else C_CAPE_BASE
                elif wave > 0.3:
                    col = C_CAPE_FOLD
                elif wave > -0.3:
                    col = C_CAPE_BASE
                else:
                    col = C_CAPE_DEEP
                part.set(x, y_pos, z, col)
                part.set(x, y_pos + 1, z, C_CAPE_DARKEST)
                if prev_y is not None and y_base > prev_y:
                    part.set(x, max(7, prev_y), z, C_CAPE_DEEP)

        prev_y = y_base


def build_hero_hd(palette_data: dict) -> VoxScene:
    scene = VoxScene()
    scene.load_palette_dict(palette_data)

    head = scene.add_part("Head")
    torso = scene.add_part("Torso")
    arm_l = scene.add_part("Arm_L")
    arm_r = scene.add_part("Arm_R")
    leg_l = scene.add_part("Leg_L")
    leg_r = scene.add_part("Leg_R")
    cape = scene.add_part("Cape")

    build_head_hd(head)
    build_torso_hd(torso)
    build_arm_hd(arm_l, side=+1)
    build_arm_hd(arm_r, side=-1)
    build_leg_hd(leg_l, side=+1)
    build_leg_hd(leg_r, side=-1)
    build_cape_hd(cape)

    all_zs = [p[2] for part in scene.parts for p in part.voxels]
    total_h = max(all_zs) - min(all_zs) + 1
    assert total_h == 64, f"Expected HD hero height 64 voxels, got {total_h}"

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
    assert gap_l >= 2 and gap_r >= 2, f"HD Arm-Torso gap < 2 voxels: L={gap_l}, R={gap_r}"

    torso_max_y = max(y for (_, y, _) in torso.voxels)
    cape_min_y = min(y for (_, y, _) in cape.voxels)
    cape_gap = cape_min_y - torso_max_y - 1
    assert cape_gap >= 1, f"HD Cape-Torso gap < 1 voxel: {cape_gap}"

    print(
        f"[Hero_Concept_HD Spec OK] Height={total_h} vox ({total_h * 0.028:.2f}m), "
        f"Groups={len(scene.parts)}, ArmGap=({gap_l},{gap_r}) vox, CapeGap={cape_gap} vox"
    )
    return scene


def build_weapon_sword_hd(palette_data: dict) -> VoxScene:
    """
    Matches SWORD / 剑 (Front & Side) on ./refs/hero_3view.jpg:
      - Slate-steel pommel with gold collar, brown leather grip
      - Ornate gold winged crossguard with glowing cyan center gem
      - Broad radiant emerald-green blade with bright white-green core
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    sword = scene.add_part("Weapon_Sword_HD")

    # Slate-steel pommel + gold collar (Z=0..3)
    sword.fill_box(-1, -1, 0, 1, 1, 1, C_STEEL_MID)
    sword.set(0, -1, 0, C_STEEL_HI)
    sword.set(0, 1, 0, C_STEEL_HI)
    sword.fill_box(-1, -1, 2, 1, 1, 2, C_GOLD_BRIGHT)

    # Dark Brown Leather Grip (Z=3..9)
    for z in range(3, 10):
        for x in (-1, 0, 1):
            for y in (-1, 0, 1):
                if abs(x) == 1 and abs(y) == 1:
                    continue
                sword.set(x, y, z, C_LEATHER_LIGHT if (z % 2 == 0 and y <= 0) else C_LEATHER_DARK)

    # Winged Gold Crossguard with Glowing Cyan Gem (Z=10..13, x=-6..6)
    for x in range(-5, 6):
        z_g = 11 if abs(x) <= 3 else 12
        for y in (-1, 0, 1):
            sword.set(x, y, z_g, C_GOLD_HI if y == -1 else C_GOLD_BRIGHT)
            if abs(x) <= 3:
                sword.set(x, y, z_g - 1, C_GOLD_BASE)
    mirror_x(sword, 6, 0, 12, C_GOLD_HI)
    mirror_x(sword, 6, 0, 13, C_GOLD_BRIGHT)
    # Glowing cyan diamond gem in crossguard center (front & back)
    for y in (-2, 2):
        sword.set(0, y, 11, E_CYAN_CORE)
        mirror_x(sword, 1, y, 11, C_GOLD_HI)
        sword.set(0, y, 12, C_GOLD_BRIGHT)
        sword.set(0, y, 10, C_GOLD_BASE)

    # Broad Radiant Emerald Blade (Z=13..42)
    for z in range(13, 43):
        if z <= 15:
            hw = 3
        elif z <= 35:
            hw = 2
        elif z <= 40:
            hw = 1
        else:
            hw = 0
        for x in range(-hw, hw + 1):
            if x == 0:
                sword.set(0, 0, z, E_EMERALD_CORE)
                if z <= 39:
                    sword.set(0, -1, z, E_EMERALD_CORE if z <= 36 else E_EMERALD_BLADE)
                    sword.set(0, 1, z, E_EMERALD_CORE if z <= 36 else E_EMERALD_BLADE)
            elif abs(x) == 1:
                sword.set(x, 0, z, E_EMERALD_BLADE)
                if z <= 33:
                    sword.set(x, -1, z, E_EMERALD_BLADE if z <= 27 else E_EMERALD_EDGE)
                    sword.set(x, 1, z, E_EMERALD_BLADE if z <= 27 else E_EMERALD_EDGE)
            else:
                sword.set(x, 0, z, E_EMERALD_EDGE if (z <= 15 or z % 3 == 0) else E_EMERALD_BLADE)

    return scene


def build_weapon_rune_shield_hd(palette_data: dict) -> VoxScene:
    """
    Matches SHIELD / 盾 (Front & Back) on ./refs/hero_3view.jpg:
      - Circular slate-steel & antique-gold rimmed round shield (diameter 25 voxels)
      - FRONT: Deep cosmic-blue face + dotted glowing cyan inner rune circle + radiant 4-point cyan-white star!
      - BACK:  Vertical warm wooden planks (53/54) + steel rim + centered vertical brown leather handle!
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    sh = scene.add_part("Weapon_RuneShield_HD")

    cz = 12
    for x in range(-12, 13):
        for z in range(0, 25):
            dx = x
            dz = z - cz
            r = math.sqrt(dx * dx + dz * dz)
            if r > 12.2:
                continue

            # Outer Rim (r in [10.0, 12.2]): Antique gold front bevel + slate-steel edge & back rim
            if r >= 10.0:
                is_outer_gold = (r >= 10.6)
                sh.set(x, -1, z, C_GOLD_HI if is_outer_gold else C_GOLD_BASE)
                sh.set(x, 0, z, C_GOLD_BASE if is_outer_gold else C_STEEL_BASE)
                sh.set(x, 1, z, C_STEEL_MID if r >= 10.8 else C_STEEL_SHAD)
                continue

            # Inner Front Face (y=-1, 0): Deep slate-navy with dotted cyan ring & radiant 4-point star
            sh.set(x, 0, z, C_STEEL_SHAD)
            ang = math.atan2(dz, dx)
            front_col = C_CAPE_DEEP if r > 5.5 else C_STEEL_BASE

            # Dotted glowing cyan inner arcane circle (r in [7.6, 8.9])
            if 7.6 <= r <= 8.9:
                tick = int(round((ang + math.pi) / (math.pi / 8.0)))
                if tick % 2 == 0:
                    front_col = E_CYAN_MID if 8.0 <= r <= 8.6 else E_CYAN_DEEP

            # Radiant 4-point star rune core (cardinal spikes + diagonal sub-rays)
            ax, az = abs(dx), abs(dz)
            if ax + az <= 2:
                front_col = E_CYAN_CORE
            elif (ax == 0 and az <= 7) or (az == 0 and ax <= 7):
                front_col = E_CYAN_CORE if max(ax, az) <= 4 else (E_CYAN_MID if max(ax, az) <= 6 else E_CYAN_DEEP)
            elif (ax == 1 and az <= 4) or (az == 1 and ax <= 4):
                front_col = E_CYAN_MID if max(ax, az) <= 3 else E_CYAN_DEEP
            elif ax == az and ax <= 4:
                front_col = E_CYAN_MID if ax <= 3 else E_CYAN_DEEP

            sh.set(x, -1, z, front_col)

            # Back Face (y=+1): Authentic vertical warm wooden planks with dark plank seams!
            is_plank_seam = ((x + 12) % 4 == 0)
            wood_col = C_LEATHER_DARK if is_plank_seam else (C_WOOD_LIGHT if ((x + 12) // 4) % 2 == 0 else C_WOOD_DARK)
            sh.set(x, 1, z, wood_col)

    # Vertical Brown Leather Arm Handle on Back (y=+2..+3, Z=8..16 — exact match to SHIELD back view!)
    for z in range(8, 17):
        sh.set(0, 2, z, C_LEATHER_BASE if 10 <= z <= 14 else C_IRON_MID)
        if 9 <= z <= 15:
            sh.set(0, 3, z, C_LEATHER_LIGHT if 10 <= z <= 14 else C_LEATHER_DARK)

    return scene


def main() -> None:
    palette_data = load_palette()
    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)

    hero_path = os.path.join(VOX_OUT_DIR, "Hero_Concept_HD.vox")
    sword_path = os.path.join(VOX_OUT_DIR, "Weapon_Sword_HD.vox")
    shield_path = os.path.join(VOX_OUT_DIR, "Weapon_RuneShield_HD.vox")

    hero_scene = build_hero_hd(palette_data)
    sword_scene = build_weapon_sword_hd(palette_data)
    shield_scene = build_weapon_rune_shield_hd(palette_data)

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

    body_prev = render_turnaround(hero_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Concept_HD_3view.png"), scale=8)
    shield_prev = render_turnaround(shield_path, os.path.join(PREVIEW_OUT_DIR, "Weapon_RuneShield_HD_3view.png"), scale=10)
    sheet_prev = render_hero_full_sheet(
        hero_path, sword_path, shield_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Concept_HD_Sheet.png"), scale=8
    )
    print(f"Rendered official-sheet HD previews:\n  - {body_prev}\n  - {shield_prev}\n  - {sheet_prev}")


if __name__ == "__main__":
    main()
