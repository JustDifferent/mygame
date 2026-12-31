#!/usr/bin/env python3
"""
Primary Hero Voxel Asset Generator — 36-Voxel Miniature Diorama Knight (Minecraft Dungeons aesthetic).

Design convergence (strict 80/15/5 color & material discipline):
  - ~80% Deep matte navy / cobalt blue armor & cloth (roughness 0.76~0.90, metalness <= 0.10, emissive = 0)
  - ~15% Crisp warm antique gold trim / helmet crest / pauldron lip / belt buckle (metalness 0.85, roughness 0.25~0.35, emissive = 0)
  - ~5%  Pure emissive channel ONLY on helmet visor eyes (in body) + slender neon sword & rune shield (mounted as VFX)
  - Zero muddy brown blocks on arms/legs; compact heroic proportions (36 voxels tall = 1.80m at 0.05m/vox)
  - 9 articulated MagicaVoxel 0.99 groups:
      Head, Torso, Arm_L, Arm_R, Leg_L, Leg_R, Cape_Upper, Cape_Mid, Cape_Lower
    so the cape drapes as a naturally curved 3-segment thin cloth chain instead of a rigid wooden board!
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
VOX_OUT_DIR = os.path.join(ROOT, "output", "vox")
PREVIEW_OUT_DIR = os.path.join(ROOT, "output", "previews")

# Matte Deep Navy / Cobalt Armor (roughness 0.76..0.90, metalness <= 0.10, emissive = 0)
C_NAVY_ABYSS = 10
C_NAVY_SHAD = 11
C_NAVY_BASE = 12
C_NAVY_MID = 13
C_NAVY_EDGE = 14

# Crisp Antique Gold Trim (metalness 0.85, roughness 0.25..0.35, emissive = 0)
C_GOLD_DEEP = 20
C_GOLD_SHAD = 21
C_GOLD_BASE = 22
C_GOLD_BRIGHT = 23
C_GOLD_HI = 24

# Dark Charcoal Iron Boots / Joints / Gauntlets (matte)
C_IRON_DARKEST = 30
C_IRON_DARK = 31
C_IRON_MID = 32
C_IRON_LIGHT = 33

# Deep Midnight Cape Cloth (matte)
C_CAPE_DARKEST = 40
C_CAPE_DEEP = 41
C_CAPE_BASE = 42
C_CAPE_FOLD = 43

C_VISOR_BLACK = 55

# Pure Emissive Band (240..255 -> MATL _emit ONLY!)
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


def build_head(part: VoxPart) -> None:
    """
    Compact Heroic Knight Helmet (Z = 24..35).
    80% matte deep navy dome, crisp non-emissive antique gold brow & swept plume crest,
    pure emissive cyan-green visor eyes ONLY (E_VISOR_EYE).
    """
    # 1. Matte deep navy helmet dome (x=-3..3, y=-3..3, Z=24..32)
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
                    col = C_NAVY_EDGE if abs(x) <= 1 else C_NAVY_MID
                elif y <= -2:
                    col = C_NAVY_MID if abs(x) <= 2 else C_NAVY_BASE
                elif y >= 2:
                    col = C_NAVY_SHAD if abs(x) >= 2 else C_NAVY_BASE
                else:
                    col = C_NAVY_BASE
                part.set(x, y, z, col)

    # Subtle gold nape rim at Z=24
    for x in range(-2, 3):
        part.set(x, 3, 24, C_GOLD_SHAD)

    # 2. Recessed dark visor cavity (y=-3)
    for x in range(-2, 3):
        part.set(x, -3, 27, C_VISOR_BLACK)
        part.set(x, -3, 28, C_VISOR_BLACK)
    for z in range(24, 27):
        for x in (-1, 0, 1):
            part.set(x, -3, z, C_VISOR_BLACK)

    # 3. ONLY emissive element on Head: crisp glowing cyan-green eye slits (Z=27)
    for x in (-2, -1, 1, 2):
        part.set(x, -3, 27, E_VISOR_EYE)

    # 4. Crisp Cheek Guards & Sharp Warm-Gold T-Visor Brow / Nasal Bar (non-emissive _metal!)
    for z in range(24, 27):
        mirror_x(part, 2, -3, z, C_NAVY_MID)
        mirror_x(part, 2, -4, z, C_NAVY_BASE if z < 26 else C_NAVY_MID)
        mirror_x(part, 3, -3, z, C_NAVY_BASE)
    for x in range(-3, 4):
        part.set(x, -4, 29, C_GOLD_BRIGHT if abs(x) <= 1 else C_GOLD_BASE)
    mirror_x(part, 3, -4, 28, C_GOLD_SHAD)
    for z in range(25, 31):
        part.set(0, -4, z, C_GOLD_BRIGHT if z >= 29 else C_GOLD_BASE)

    # Compact gold side ear-studs (x=±4, Z=27..28)
    mirror_x(part, 4, 0, 27, C_GOLD_BASE)
    mirror_x(part, 4, 0, 28, C_GOLD_BRIGHT)
    mirror_x(part, 4, -1, 27, C_GOLD_SHAD)

    # 5. Sleek Non-Emissive Golden Swept Crest (x=0, arching to Z=35)
    crest = [
        (-2, 32, 33),
        (-1, 33, 35),
        (0,  33, 35),
        (1,  33, 35),
        (2,  32, 34),
        (3,  31, 33),
        (4,  28, 32),
        (5,  26, 30),
    ]
    for y, z0, z1 in crest:
        for z in range(z0, z1 + 1):
            col = C_GOLD_BRIGHT if z == z1 else (C_GOLD_BASE if z == z1 - 1 else C_GOLD_SHAD)
            part.set(0, y, z, col)


def build_torso(part: VoxPart) -> None:
    """
    Matte Deep-Navy Cuirass with Crisp Restraint Gold Trim & Split Battle-Skirt (Z = 10..23).
    ZERO emissive pixels on torso/belt so Bloom NEVER halos the chest or waist!
    """
    # 1. Dark iron collar + subtle gold rim (Z=23)
    part.fill_box(-2, -2, 23, 2, 2, 23, C_IRON_DARKEST)
    for x in range(-2, 3):
        part.set(x, -3, 23, C_GOLD_BASE)
        part.set(x, 3, 23, C_GOLD_SHAD)

    # 2. Matte Deep-Navy Breastplate (Z=16..22, |x|<=4, y=-3..+3)
    for z in range(16, 23):
        max_x = 4 if z >= 18 else 3
        for x in range(-max_x, max_x + 1):
            for y in range(-3, 4):
                if abs(x) == max_x and abs(y) == 3:
                    continue
                if y <= -2:
                    col = C_NAVY_MID if z >= 19 else C_NAVY_BASE
                elif y >= 2:
                    col = C_NAVY_SHAD
                else:
                    col = C_NAVY_BASE
                part.set(x, y, z, col)

    # Sculpted breastplate front plane (y=-4, Z=18..22) — predominantly deep matte navy!
    for z in range(18, 23):
        w = 3 if z >= 19 else 2
        for x in range(-w, w + 1):
            col = C_NAVY_EDGE if (z >= 21 and abs(x) <= 2) else C_NAVY_MID
            part.set(x, -4, z, col)

    # Sharp, restrained warm-gold trim (15% ratio, ZERO emission!):
    # Subtle golden chest V-chevron & collar shoulder edges
    mirror_x(part, 3, -3, 22, C_GOLD_BASE)
    mirror_x(part, 4, -2, 22, C_GOLD_BASE)
    mirror_x(part, 2, -4, 18, C_GOLD_SHAD)
    mirror_x(part, 1, -4, 18, C_GOLD_BASE)
    part.set(0, -4, 17, C_GOLD_BRIGHT)
    # Minimal antique-gold center cross sigil on breastplate (non-emissive!)
    part.set(0, -4, 20, C_GOLD_BRIGHT)
    part.set(0, -4, 21, C_GOLD_BASE)
    part.set(0, -4, 19, C_GOLD_BASE)
    mirror_x(part, 1, -4, 20, C_GOLD_BASE)

    # 3. Clean Dark-Iron Belt with Crisp Gold Buckle (no muddy brown!) (Z=14..15)
    for z in (14, 15):
        for x in range(-4, 5):
            for y in range(-3, 4):
                if abs(x) == 4 and abs(y) == 3:
                    continue
                is_outer = (abs(x) == 4 or abs(y) == 3)
                col = (C_IRON_DARK if z == 15 else C_IRON_DARKEST) if is_outer else C_NAVY_ABYSS
                part.set(x, y, z, col)
    # Crisp rectangular gold belt buckle (non-emissive!)
    for x in (-1, 0, 1):
        part.set(x, -4, 15, C_GOLD_BRIGHT if x == 0 else C_GOLD_BASE)
        part.set(x, -4, 14, C_GOLD_BASE)
    part.set(0, -4, 14, C_IRON_DARKEST)

    # 4. Pelvis Core (Z=12..13, center |x|<=1)
    part.fill_box(-1, -1, 12, 1, 1, 13, C_IRON_DARKEST)

    # 5. Deep-Navy Armored Battle Skirt / Tassets with Fine Gold Lower Edge (Z=10..13)
    for z, half_w in ((13, 1), (12, 1), (11, 1), (10, 0)):
        for x in range(-half_w, half_w + 1):
            col = C_GOLD_BASE if z == 10 else (C_NAVY_MID if x == 0 else C_NAVY_BASE)
            part.set(x, -3, z, col)
        if z >= 11:
            part.set(0, -2, z, C_NAVY_SHAD)

    for side in (-1, 1):
        for z in range(10, 14):
            for ax in (2, 3, 4):
                if ax == 2 and z == 10:
                    continue
                is_edge = (z == 10 or (ax == 4 and z <= 12))
                col = C_GOLD_BASE if is_edge else (C_NAVY_MID if ax == 3 else C_NAVY_BASE)
                part.set(side * ax, -3, z, col)
        for z in range(11, 14):
            for ax in (1, 2, 3):
                part.set(side * ax, 3, z, C_GOLD_SHAD if z == 11 else C_NAVY_SHAD)
    for z in range(11, 14):
        part.set(0, 3, z, C_GOLD_SHAD if z == 11 else C_NAVY_SHAD)


def build_arm(part: VoxPart, side: int) -> None:
    """
    Clean Matte Deep-Navy Arm_L (side=+1) / Arm_R (side=-1) — zero brown patches!
    Pauldron with crisp thin gold lip, dark navy-iron upper arm, navy vambrace with fine gold wrist cuff.
    Torso max |x|=4; Arm starts at |x|=6 (clean 1-voxel separation on pauldron inner edge, >=2 below shoulder!).
    """
    # 1. Rounded Matte Deep-Navy Pauldron with Crisp Single Gold Lower Rim (Z=20..24, |x|=6..9)
    for z in range(20, 25):
        for ax in range(6, 10):
            for y in range(-2, 3):
                if z == 24 and not (ax in (7, 8) and abs(y) <= 1):
                    continue
                if z == 23 and ax == 9 and abs(y) == 2:
                    continue
                if z == 20 and ax == 6 and abs(y) == 2:
                    continue
                if z == 20 and (ax == 9 or y == -2 or y == 2):
                    col = C_GOLD_BRIGHT if y == -2 else C_GOLD_BASE
                elif ax == 6 and z == 23 and abs(y) <= 1:
                    col = C_GOLD_BASE
                elif z >= 23:
                    col = C_NAVY_EDGE if y <= 0 else C_NAVY_MID
                else:
                    col = C_NAVY_MID if y <= 0 else C_NAVY_BASE
                part.set(side * ax, y, z, col)

    # 2. Clean Dark-Navy/Charcoal Upper Arm (Z=18..19 — ZERO brown!)
    for z in (18, 19):
        x_lo = 7 if z == 19 else 7
        x_hi = 9 if z == 19 else 9
        for ax in range(x_lo, x_hi + 1):
            for y in (-1, 0, 1):
                col = C_NAVY_SHAD if (z == 19 and y <= 0) else C_IRON_DARK
                part.set(side * ax, y, z, col)

    # 3. Matte Navy Vambrace / Bracer with Crisp Thin Gold Wrist Cuff (Z=15..17)
    for z, is_cuff in ((17, False), (16, False), (15, True)):
        for ax in (7, 8, 9):
            for y in (-1, 0, 1):
                if is_cuff and (ax in (7, 9) or abs(y) == 1):
                    col = C_GOLD_BRIGHT if y == -1 else C_GOLD_BASE
                else:
                    col = C_NAVY_MID if y <= 0 else C_NAVY_BASE
                part.set(side * ax, y, z, col)

    # 4. Dark Charcoal-Iron Gauntlet Hand (Z=12..14)
    for z in (13, 14):
        for ax in (7, 8, 9):
            for y in (-1, 0, 1):
                if ax == 9 and z == 13 and y == 1:
                    continue
                part.set(side * ax, y, z, C_IRON_MID if (z == 14 and y == -1) else C_IRON_DARK)
    part.set(side * 8, -1, 12, C_IRON_DARK)
    part.set(side * 8, 0, 12, C_IRON_DARKEST)


def build_leg(part: VoxPart, side: int) -> None:
    """
    Sturdy Matte Deep-Navy Armored Leg_L (side=+1) / Leg_R (side=-1), Z = 0..13.
    Clean dark charcoal boots, gold ankle trim, navy greaves, crisp gold-rimmed knee guard.
    """
    # 1. Sturdy Dark Charcoal-Iron Boot (Z=0..1, |x|=2..4, y=-3..+1)
    for z in (0, 1):
        for ax in (2, 3, 4):
            for y in range(-3, 2):
                if z == 1 and y == -3:
                    continue
                if ax == 4 and y == -3:
                    continue
                col = C_IRON_MID if (y <= -2 and z == 0) else (C_IRON_DARK if z == 1 else C_IRON_DARKEST)
                part.set(side * ax, y, z, col)

    # 2. Thin Gold Ankle Collar (Z=2)
    for ax in (2, 3, 4):
        for y in range(-2, 2):
            part.set(side * ax, y, 2, C_GOLD_BASE if (y == -2 or ax == 4) else C_NAVY_SHAD)

    # 3. Matte Deep-Navy Greaves (Z=3..6)
    for z in range(3, 7):
        for ax in (2, 3, 4):
            for y in range(-2, 2):
                if ax == 4 and y == 1:
                    continue
                col = C_NAVY_EDGE if (y == -2 and ax == 3) else (C_NAVY_MID if y <= -1 else (C_IRON_DARK if y == 1 else C_NAVY_BASE))
                part.set(side * ax, y, z, col)

    # 4. Crisp Gold-Rimmed Matte Navy Knee Guard (Z=7..9)
    for z in range(7, 10):
        for ax in (2, 3, 4):
            for y in range(-2, 2):
                part.set(side * ax, y, z, C_NAVY_BASE if y < 1 else C_IRON_DARK)
    for ax in (2, 3, 4):
        part.set(side * ax, -3, 8, C_NAVY_EDGE if ax == 3 else C_NAVY_MID)
        part.set(side * ax, -3, 9, C_GOLD_BASE if ax == 3 else C_GOLD_SHAD)
        part.set(side * ax, -3, 7, C_GOLD_SHAD)

    # 5. Matte Dark-Navy Upper Thighs (Z=10..13)
    for z in range(10, 14):
        for ax in (2, 3, 4):
            for y in (-1, 0, 1):
                part.set(side * ax, y, z, C_NAVY_SHAD if y <= 0 else C_IRON_DARKEST)


def build_layered_cape(upper: VoxPart, mid: VoxPart, lower: VoxPart) -> None:
    """
    3-Segment Thin Curved Knight Cape (Cape_Upper Z=17..22, Cape_Mid Z=11..16, Cape_Lower Z=6..10).
    Each segment is a 1-voxel-thin gracefully arched cloth sheet with subtle pleats and fine gold border,
    designed to chain hierarchically (Cape_Upper -> Cape_Mid -> Cape_Lower) so it drapes & flows organically
    instead of sticking out like a rigid straight board!
    """
    def paint_band(part: VoxPart, z_hi: int, z_lo: int):
        for z in range(z_hi, z_lo - 1, -1):
            t = (22 - z) / 16.0
            half_w = int(round(4.2 + t * 2.8))  # gentle taper 4 -> 7
            # Subtle concave/convex S-drape curve in Y (1 voxel thin!)
            y_curve = 5 + int(round(t * 2.4))
            for x in range(-half_w, half_w + 1):
                is_hem = (z == 6)
                is_side = (abs(x) == half_w)
                # Subtle organic cloth wave along X (never adds board thickness)
                pleat = 1 if (abs(x) in (2, 5) and 8 <= z <= 19) else 0
                y = y_curve + pleat
                if is_hem:
                    col = C_GOLD_BRIGHT if abs(x) % 2 == 0 else C_GOLD_BASE
                elif is_side:
                    col = C_GOLD_BASE if z % 2 == 0 else C_GOLD_SHAD
                elif pleat:
                    col = C_CAPE_FOLD
                elif abs(x) <= 1:
                    col = C_CAPE_BASE
                else:
                    col = C_CAPE_DEEP
                part.set(x, y, z, col)

    paint_band(upper, 22, 17)
    paint_band(mid, 16, 11)
    paint_band(lower, 10, 6)


def build_hero_body(palette_data: dict) -> VoxScene:
    scene = VoxScene()
    scene.load_palette_dict(palette_data)

    head = scene.add_part("Head")
    torso = scene.add_part("Torso")
    arm_l = scene.add_part("Arm_L")
    arm_r = scene.add_part("Arm_R")
    leg_l = scene.add_part("Leg_L")
    leg_r = scene.add_part("Leg_R")
    cape_1 = scene.add_part("Cape_Upper")
    cape_2 = scene.add_part("Cape_Mid")
    cape_3 = scene.add_part("Cape_Lower")

    build_head(head)
    build_torso(torso)
    build_arm(arm_l, side=+1)
    build_arm(arm_r, side=-1)
    build_leg(leg_l, side=+1)
    build_leg(leg_r, side=-1)
    build_layered_cape(cape_1, cape_2, cape_3)

    # Geometric assertions
    all_zs = [p[2] for part in scene.parts for p in part.voxels]
    total_h = max(all_zs) - min(all_zs) + 1
    assert total_h == 36, f"Expected hero height 36 voxels, got {total_h}"

    seen: Dict[Tuple[int, int, int], str] = {}
    for part in scene.parts:
        for coord in part.voxels:
            if coord in seen:
                raise AssertionError(f"Voxel collision at {coord} between {seen[coord]} and {part.name}")
            seen[coord] = part.name

    # Verify ONLY Head visor eyes use emissive indices (240..255) on body!
    body_emits = [
        (part.name, coord, c)
        for part in scene.parts
        for coord, c in part.voxels.items()
        if c >= 240
    ]
    assert all(name == "Head" for name, _, _ in body_emits), f"Unexpected body emission: {body_emits}"

    print(
        f"[Hero_Body v2 Spec OK] Height={total_h} vox ({total_h * 0.05:.2f}m), "
        f"Groups={len(scene.parts)}, EmissiveBodyVoxels={len(body_emits)} (Head eyes only)"
    )
    return scene


def build_weapon_sword_hilt(palette_data: dict) -> VoxScene:
    """
    Slender Neon Sword Voxel Hilt + Reference Blade (./output/vox/Weapon_Sword.vox).
    In the H5 Viewer, the hilt & golden crossguard use voxel blocks while the blade
    is rendered as a sleek slender dual-layer glowing energy blade!
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    hilt = scene.add_part("Weapon_Sword_Hilt")
    blade = scene.add_part("Weapon_Sword_Blade")

    # Compact Gold Pommel (Z=0..1)
    hilt.fill_box(-1, 0, 0, 1, 0, 0, C_GOLD_BASE)
    hilt.set(0, -1, 0, C_GOLD_BRIGHT)
    hilt.set(0, 1, 0, C_GOLD_SHAD)
    hilt.set(0, 0, 1, C_GOLD_BASE)

    # Dark Iron/Navy Wrapped Grip (Z=2..5)
    for z in range(2, 6):
        hilt.set(0, 0, z, C_IRON_DARK if z % 2 == 0 else C_IRON_DARKEST)

    # Crisp Winged Antique-Gold Crossguard (Z=6..7, x=-3..3) — ZERO emission!
    for x in range(-3, 4):
        hilt.set(x, 0, 6, C_GOLD_BRIGHT if abs(x) <= 1 else C_GOLD_BASE)
    hilt.set(0, -1, 6, C_GOLD_HI)
    hilt.set(0, 1, 6, C_GOLD_SHAD)
    mirror_x(hilt, 3, 0, 7, C_GOLD_HI)
    mirror_x(hilt, 2, 0, 7, C_GOLD_BASE)

    # Slender Glowing Emerald Reference Blade (1x1 core + tapered tip for .vox export)
    for z in range(7, 26):
        blade.set(0, 0, z, E_EMERALD_CORE if z <= 23 else E_EMERALD_BLADE)
        if 8 <= z <= 21:
            mirror_x(blade, 1, 0, z, E_EMERALD_BLADE if z <= 18 else E_EMERALD_EDGE)

    return scene


def main() -> None:
    palette_data = load_palette()
    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)

    hero_path = os.path.join(VOX_OUT_DIR, "Hero_Body.vox")
    sword_path = os.path.join(VOX_OUT_DIR, "Weapon_Sword.vox")

    hero_scene = build_hero_body(palette_data)
    sword_scene = build_weapon_sword_hilt(palette_data)

    hero_scene.save(hero_path, center_xy=True, ground_z=True)
    sword_scene.save(sword_path, center_xy=True, ground_z=True)

    for p in (hero_path, sword_path):
        info = inspect_vox(p)
        print(
            f"[VOX Verified] {os.path.basename(p)}: {info['bytes']}B, v{info['version']}, "
            f"parts={info['part_names']}, voxels={info['total_voxels']}, MATL={info['material_type_counts']}"
        )

    body_prev = render_turnaround(hero_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Body_3view.png"), scale=14)
    print(f"Rendered updated hero 3-view: {body_prev}")


if __name__ == "__main__":
    main()
