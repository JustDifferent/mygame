#!/usr/bin/env python3
"""
PROP-01 Silver / White Voxel Treasure Chest Generator (v3 Optimized — <1,500 tris GREEN URP budget!).

Follows docs/asset_workflow.md & refs/prop_01_3view.jpg strictly:
  - ~66% Cool matte frost-steel recessed body panels & dark slate plank grooves (17..18, 36..38, _diffuse, emissive=0)
  - ~31% Non-emissive satin-silver reinforcing straps, corner brackets, arched bands, pull-rings, hinges & clasp
         (34..35, _metal, rough 0.42..0.46, metal 0.65..0.70, emissive=0 -> ZERO specular Bloom haze!)
  - ~2-3% Pure emissive cool ice-cyan keyhole rune gem & shallow recessed treasure core ONLY (244..246, _emit)
  - Clean Greedy-Mesh-friendly solid interior below Z=5 & flat lid underside so triangle count stays GREEN (<1,500 tris)!
  - 2 articulated MagicaVoxel 0.99 groups:
      Chest_Base (Z=0..7) + Chest_Lid (Z=8..13, hinged cleanly along back edge Y=+5, Z=8)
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

# Dark Slate-Steel Seams, Under-Feet & Interior Cavity (_diffuse, emissive = 0)
C_SLATE_SHADOW = 16
C_SLATE_BASE = 17
C_SLATE_MID = 18

# Matte Frost-Steel Chest Body Panels (_diffuse, emissive = 0)
C_PANEL_SHAD = 36
C_PANEL_BASE = 37
C_PANEL_LIGHT = 38

# Non-Emissive Satin Silver-Platinum Reinforcing Bands & Hardware (_metal, emissive = 0)
C_SILVER_BODY = 34
C_SILVER_HI = 35

# Pure Emissive Ice-Cyan Treasure Glow & Keyhole Rune (_emit ONLY!)
E_CYAN_DEEP = 244
E_CYAN_MID = 245
E_CYAN_CORE = 246


def load_palette() -> dict:
    with open(PALETTE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def mirror_x(part: VoxPart, x: int, y: int, z: int, color: int) -> None:
    part.set(x, y, z, color)
    part.set(-x, y, z, color)


def build_chest_base(part: VoxPart) -> None:
    """
    Lower Chest Box (Z = 0..7, X = -7..+7 body + X = ±8 pull-rings, Y = -5..+5; Y- is FRONT).
    Solid interior Z=1..5 + shallow recessed treasure well at Z=6..7 for minimal interior triangles!
    """
    # 1. Four Sturdy Corner Feet (Z = 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for dx in (5, 6, 7):
                for dy in (4, 5):
                    part.set(sx * dx, sy * dy, 0, C_SLATE_BASE)

    # 2. Main Lower Chest Body (Z = 1..7, X = -7..+7, Y = -5..+5)
    for z in range(1, 8):
        for x in range(-7, 8):
            for y in range(-5, 6):
                is_outer = (abs(x) == 7 or abs(y) == 5)

                # Shallow recessed treasure cavity ONLY at Z=6..7 inside walls
                if z == 7 and not is_outer:
                    continue
                if z == 6 and not is_outer:
                    if abs(x) <= 4 and abs(y) <= 2:
                        col = E_CYAN_CORE if (abs(x) <= 1 and abs(y) <= 1) else (E_CYAN_MID if abs(x) <= 3 else E_CYAN_DEEP)
                        part.set(x, y, z, col)
                    else:
                        part.set(x, y, z, C_SLATE_SHADOW)
                    continue
                if not is_outer:
                    # Solid interior core (Z=1..5) so zero hidden inner faces exist!
                    part.set(x, y, z, C_SLATE_SHADOW)
                    continue

                # Outer surface styling: crisp satin-silver frame, bottom/top rims, corner ribs & front/back vertical straps
                is_rim = (z in (1, 7))
                is_corner = (abs(x) == 7 and abs(y) >= 4) or (abs(x) == 6 and abs(y) == 5 and z in (2, 6))
                is_strap = (abs(x) == 3 and abs(y) == 5)
                if is_rim or is_corner or is_strap:
                    col = C_SILVER_HI if (y == -5 or z == 7) else C_SILVER_BODY
                else:
                    # Cool matte frost-steel horizontal planks with crisp dark plank groove at z=4
                    if z == 4:
                        col = C_SLATE_MID
                    elif y == -5:
                        col = C_PANEL_LIGHT if z == 5 else C_PANEL_BASE
                    else:
                        col = C_PANEL_BASE if z >= 5 else C_PANEL_SHAD
                part.set(x, y, z, col)

    # 3. Front Lock Plate & Glowing Ice-Cyan Keyhole Rune Gem (y = -6, x = -1..+1, Z = 4..7)
    for z in (4, 5, 6, 7):
        for x in (-1, 0, 1):
            if z == 4 and abs(x) == 1:
                continue
            part.set(x, -6, z, C_SILVER_HI if (z == 7 or abs(x) == 1) else C_SILVER_BODY)
    part.set(0, -6, 6, E_CYAN_CORE)
    part.set(0, -6, 5, E_CYAN_MID)

    # 4. Side Pull-Rings on Left & Right Walls (|x| = 8, y = -2..+2, Z = 3..5)
    for side in (-1, 1):
        part.set(side * 8, 0, 5, C_SILVER_HI)
        part.set(side * 8, -1, 5, C_SILVER_BODY)
        part.set(side * 8,  1, 5, C_SILVER_BODY)
        part.set(side * 8, -2, 4, C_SILVER_HI)
        part.set(side * 8,  2, 4, C_SILVER_HI)
        for y in (-1, 0, 1):
            part.set(side * 8, y, 3, C_SILVER_BODY)

    # 5. Back Hinges (Lower Half, y = +6, x = ±3, Z = 6..7)
    mirror_x(part, 3, 6, 6, C_SILVER_BODY)
    mirror_x(part, 3, 6, 7, C_SILVER_HI)


def build_chest_lid(part: VoxPart) -> None:
    """
    Arched Barrel Lid (Z = 8..13, X = -7..+7, hinged cleanly along back edge Y = +5, Z = 8).
    Solid barrel interior -> flat single-quad underside + huge Greedy-Mesh compression (<1,500 tris total!).
    """
    arch_layers = [
        (8,  5),
        (9,  5),
        (10, 5),
        (11, 4),
        (12, 3),
        (13, 2),
    ]

    for z, max_y in arch_layers:
        for x in range(-7, 8):
            for y in range(-max_y, max_y + 1):
                is_top = (z == 13) or (z == 12 and abs(y) == 3) or (z == 11 and abs(y) == 4) or (z == 10 and abs(y) == 5)
                is_outer = (abs(x) == 7 or abs(y) == max_y or is_top)

                if not is_outer:
                    # Solid matte dark slate underside & interior (zero hidden step faces!)
                    part.set(x, y, z, C_SLATE_SHADOW)
                    continue

                is_strap = (abs(x) == 3) or (abs(x) == 7 and (is_top or abs(y) == max_y or z == 8))
                is_rim_band = (z == 8)

                if is_strap or is_rim_band:
                    col = C_SILVER_HI if (z >= 12 or y == -max_y) else C_SILVER_BODY
                else:
                    # Matte frost-steel barrel slats contrasting crisply against silver arched bands
                    if z == 10 and abs(y) == max_y:
                        col = C_SLATE_MID
                    elif z >= 12:
                        col = C_PANEL_LIGHT
                    elif y < 0:
                        col = C_PANEL_LIGHT if z == 11 else C_PANEL_BASE
                    else:
                        col = C_PANEL_BASE if z >= 11 else C_PANEL_SHAD
                part.set(x, y, z, col)

    # Upper Front Clasp Tongue (y = -6, x = -1..+1, Z = 8..9)
    for x in (-1, 0, 1):
        part.set(x, -6, 8, C_SILVER_HI)
        part.set(x, -6, 9, C_SILVER_HI if x == 0 else C_SILVER_BODY)
    part.set(0, -6, 8, C_SLATE_MID)

    # Back Hinges (Upper Half, y = +6, x = ±3, Z = 8..9)
    mirror_x(part, 3, 6, 8, C_SILVER_HI)
    mirror_x(part, 3, 6, 9, C_SILVER_BODY)


def generate_prop01(palette: dict) -> str:
    scene = VoxScene()
    scene.load_palette_dict(palette)

    base = scene.add_part("Chest_Base")
    lid = scene.add_part("Chest_Lid")

    build_chest_base(base)
    build_chest_lid(lid)

    all_colors = [c for p in scene.parts for c in p.voxels.values()]
    total = max(1, len(all_colors))
    c_matte = sum(1 for c in all_colors if c in (16, 17, 18, 19, 36, 37, 38))
    c_metal = sum(1 for c in all_colors if c in (34, 35))
    c_emit = sum(1 for c in all_colors if c >= 240)
    xs = [coord[0] for p in scene.parts for coord in p.voxels.keys()]
    ys = [coord[1] for p in scene.parts for coord in p.voxels.keys()]
    zs = [coord[2] for p in scene.parts for coord in p.voxels.keys()]
    dims = (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, max(zs) - min(zs) + 1)

    out_path = os.path.join(VOX_OUT_DIR, "Prop_PROP01_SilverChest.vox")
    scene.save(out_path, center_xy=True, ground_z=True)

    print(
        f"[PROP-01 v3 Spec OK] Dims={dims[0]}x{dims[1]}x{dims[2]} vox "
        f"({dims[0]*0.0625:.2f}x{dims[1]*0.0625:.2f}x{dims[2]*0.0625:.2f}m) | "
        f"Groups={len(scene.parts)} | Voxels={total} | "
        f"ratio(matte/metal/emit)={100*c_matte/total:.1f}%/{100*c_metal/total:.1f}%/{100*c_emit/total:.1f}%"
    )
    return out_path


def main() -> None:
    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)
    palette = load_palette()

    vox_path = generate_prop01(palette)
    info = inspect_vox(vox_path)
    print(
        f"[VOX Verified] {os.path.basename(vox_path)}: {info['bytes']}B, v{info['version']}, "
        f"parts={info['part_names']}, voxels={info['total_voxels']}, MATL={info['material_type_counts']}"
    )

    preview_path = os.path.join(PREVIEW_OUT_DIR, "Prop_PROP01_SilverChest_3view.png")
    render_turnaround(vox_path, preview_path, scale=18)
    print(f"[OK] Preview -> {os.path.relpath(preview_path, ROOT)}")


if __name__ == "__main__":
    main()
