#!/usr/bin/env python3
"""
Generate SKY-03 floating voxel asteroid blueprints (.voxel.json) matching
assets/env/sky_03a_asteroid_3view.png and docs/reference_concept.jpg:
  - SKY-03a: Large chunky layered-slab cosmic asteroid (16x16x16 voxels, ~1.0m)
  - SKY-03b: Medium angular stepped voxel rock chunk (11x9x10 voxels, ~0.65m)
  - SKY-03c: Small compact floating rock cube cluster (6x6x6 voxels, ~0.35m)

All colors strictly use assets/palette/palette.json stone indices:
  1  (#161A2B) stone_crevice_dark
  2  (#1E2438) stone_cliff_shadow
  3  (#272F47) stone_tile_base
  4  (#323C59) stone_wall_mid
  5  (#414D70) stone_bevel_light
  7  (#222038) stone_void_purple_dk
  8  (#302B4D) stone_void_purple_mid
  22 (#331E2E) asteroid_plum_shadow
  23 (#4F2E40) asteroid_plum_mid
  24 (#6B3F54) asteroid_plum_light
"""

import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_DIR = os.path.join(ROOT, "assets", "env")


def fill_box(vox: dict, x0, y0, z0, x1, y1, z1, color_fn):
    for x in range(min(x0, x1), max(x0, x1) + 1):
        for y in range(min(y0, y1), max(y0, y1) + 1):
            for z in range(min(z0, z1), max(z0, z1) + 1):
                c = color_fn(x, y, z) if callable(color_fn) else color_fn
                if c == 0:
                    vox.pop((x, y, z), None)
                else:
                    vox[(x, y, z)] = c


def carve_box(vox: dict, x0, y0, z0, x1, y1, z1):
    fill_box(vox, x0, y0, z0, x1, y1, z1, 0)


def greedy_tri_count(vox: dict) -> int:
    """Exact same Greedy Meshing triangle count as tools/voxel-viewer/index.html."""
    if not vox:
        return 0
    xs = [k[0] for k in vox]
    ys = [k[1] for k in vox]
    zs = [k[2] for k in vox]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    sx, sy, sz = max_x - min_x + 1, max_y - min_y + 1, max_z - min_z + 1
    dims = [sx, sy, sz]

    def get_at(x, y, z):
        if x < 0 or y < 0 or z < 0 or x >= sx or y >= sy or z >= sz:
            return 0
        return vox.get((x + min_x, y + min_y, z + min_z), 0)

    quads = 0
    for d in range(3):
        u = (d + 1) % 3
        v = (d + 2) % 3
        x = [0, 0, 0]
        q = [0, 0, 0]
        q[d] = 1
        mask = [0] * (dims[u] * dims[v])

        x[d] = -1
        while x[d] < dims[d]:
            n = 0
            for xv in range(dims[v]):
                x[v] = xv
                for xu in range(dims[u]):
                    x[u] = xu
                    a = get_at(x[0], x[1], x[2]) if x[d] >= 0 else 0
                    b = get_at(x[0] + q[0], x[1] + q[1], x[2] + q[2]) if x[d] < dims[d] - 1 else 0
                    if a != 0 and b != 0:
                        mask[n] = 0
                    elif a != 0:
                        mask[n] = a
                    elif b != 0:
                        mask[n] = -b
                    else:
                        mask[n] = 0
                    n += 1
            x[d] += 1
            n = 0
            for j in range(dims[v]):
                i = 0
                while i < dims[u]:
                    c = mask[n]
                    if c != 0:
                        w = 1
                        while i + w < dims[u] and mask[n + w] == c:
                            w += 1
                        h = 1
                        done = False
                        while j + h < dims[v]:
                            for k in range(w):
                                if mask[n + k + h * dims[u]] != c:
                                    done = True
                                    break
                            if done:
                                break
                            h += 1
                        quads += 1
                        for l in range(h):
                            for k in range(w):
                                mask[n + k + l * dims[u]] = 0
                        i += w
                        n += w
                    else:
                        i += 1
                        n += 1
    return quads * 2


def build_sky_03a_large():
    """
    Chunky 16x16x16 hero asteroid faithfully sculpted from sky_03a_asteroid_3view.png:
      - Compact stepped spherical-cube core with crisp dark recessed shadow trenches
      - Stepped dusty-plum top cap (y=13..15)
      - Cool charcoal slate underside (y=0..2)
      - Front (+Z): thick stepped slab + signature 2x2 slate center knob + cool grey-blue lower-left corner
      - Right (+X): wide flat protruding dusty-plum slab (like the Side turnaround view)
      - Left  (-X): thick stepped flanking slab with lower slate bevel
      - Back  (-Z): stepped dusty-plum back slab + upper-left offset tab (like the Back turnaround view)
    """
    vox = {}

    # 1. Deep inner core (dark crevices / recessed shadows)
    fill_box(vox, 3, 2, 3, 12, 13, 12, 22)
    fill_box(vox, 2, 3, 3, 13, 12, 12, 22)
    fill_box(vox, 3, 3, 2, 12, 12, 13, 22)

    # Dark underside layers (y=0..2) in cool charcoal navy/slate
    fill_box(vox, 4, 1, 4, 11, 2, 11, 3)
    fill_box(vox, 5, 0, 5, 10, 0, 10, 2)
    # Asymmetric lower-left stepped slate corner visible in Front view
    fill_box(vox, 2, 2, 9, 5, 5, 13, 5)
    fill_box(vox, 4, 1, 10, 7, 2, 12, 4)

    # 2. Upper shoulder & stepped Top Cap (y=13..15)
    fill_box(vox, 4, 14, 4, 11, 14, 11, 23)
    fill_box(vox, 5, 15, 5, 10, 15, 10, 24)

    # 3. FRONT FACE (+Z, z=12..15) — matches Left view of 3-view sheet & crop
    fill_box(vox, 4, 4, 13, 11, 11, 14, 23)
    fill_box(vox, 4, 4, 14, 7, 11, 14, 8)      # cooler slate-violet left half
    # Signature 2x2 protruding center slate-blue knob
    fill_box(vox, 7, 6, 15, 8, 7, 15, 5)
    # Lower front stepped slate blocks under the slab
    fill_box(vox, 5, 2, 13, 10, 3, 13, 4)

    # 4. RIGHT SIDE FACE (+X, x=13..15) — wide flat dusty-plum side slab (Center view)
    fill_box(vox, 14, 4, 4, 15, 11, 11, 23)
    fill_box(vox, 15, 8, 4, 15, 11, 11, 24)

    # 5. LEFT SIDE FACE (-X, x=0..2) — stepped dusty-plum + cool slate shoulder
    fill_box(vox, 1, 4, 4, 1, 11, 11, 23)
    fill_box(vox, 0, 5, 5, 0, 9, 10, 22)

    # 6. BACK FACE (-Z, z=0..2) — matches Right view of 3-view sheet
    fill_box(vox, 4, 4, 1, 11, 11, 1, 23)
    fill_box(vox, 4, 8, 1, 11, 11, 1, 24)
    # Small 2x2 stepped square tab on upper-left of back slab (matches Back view!)
    fill_box(vox, 5, 9, 0, 6, 10, 0, 24)

    return {
        "id": "SKY-03A",
        "name": "大型悬浮体素陨石（主块）",
        "category": "env",
        "budget": 300,
        "description": "对照 sky_03a_asteroid_3view.png 雕刻的 16×16×16 粗颗粒多层石板陨石（~1.0m），暗紫红+冷灰蓝哑光太空岩，零自发光。",
        "voxels": [[x, y, z, c] for (x, y, z), c in sorted(vox.items())],
    }


def build_sky_03b_medium():
    """Medium angular floating voxel rock chunk (11x9x10 voxels, ~0.65m)."""
    vox = {}
    fill_box(vox, 2, 2, 2, 8, 6, 7, 22)
    fill_box(vox, 1, 3, 3, 9, 5, 6, 23)
    fill_box(vox, 3, 1, 3, 7, 7, 6, 7)
    # Upper stepped plum ridge
    fill_box(vox, 3, 7, 3, 8, 7, 5, 24)
    fill_box(vox, 4, 8, 3, 7, 8, 5, 23)
    # Front protruding slate-plum ledge
    fill_box(vox, 3, 3, 8, 7, 5, 8, 4)
    fill_box(vox, 4, 4, 9, 6, 5, 9, 5)
    # Back angled rock nose
    fill_box(vox, 2, 2, 1, 6, 5, 1, 23)
    fill_box(vox, 3, 3, 0, 5, 4, 0, 24)
    # Underside dark slate bevel
    fill_box(vox, 4, 0, 3, 7, 0, 6, 2)
    fill_box(vox, 0, 3, 4, 0, 4, 5, 3)
    fill_box(vox, 10, 4, 4, 10, 5, 5, 24)
    # Carve diagonal step
    carve_box(vox, 1, 6, 6, 2, 7, 7)
    carve_box(vox, 8, 1, 2, 9, 2, 3)

    return {
        "id": "SKY-03B",
        "name": "中型悬浮体素碎岩块",
        "category": "env",
        "budget": 300,
        "description": "11×9×10 不规则切角太空浮岩（~0.65m），搭配主陨石围绕平台外围漂浮。",
        "voxels": [[x, y, z, c] for (x, y, z), c in sorted(vox.items())],
    }


def build_sky_03c_small():
    """Small compact floating cube fragment (6x6x6 voxels, ~0.35m) — matches tiny cubes near hero asteroid."""
    vox = {}
    fill_box(vox, 1, 1, 1, 4, 4, 4, 7)
    fill_box(vox, 1, 4, 1, 4, 5, 4, 23)
    fill_box(vox, 2, 5, 2, 4, 5, 3, 24)
    fill_box(vox, 0, 2, 2, 0, 3, 4, 4)
    fill_box(vox, 5, 2, 1, 5, 4, 3, 22)
    fill_box(vox, 2, 2, 5, 4, 3, 5, 5)
    fill_box(vox, 2, 0, 2, 3, 0, 3, 2)
    carve_box(vox, 1, 5, 4, 1, 5, 4)

    return {
        "id": "SKY-03C",
        "name": "小型悬浮体素浮石碎片",
        "category": "env",
        "budget": 300,
        "description": "6×6×6 紧凑体素碎石块（~0.35m），成群伴随大中型陨石与浮岛底侧虚空漂浮。",
        "voxels": [[x, y, z, c] for (x, y, z), c in sorted(vox.items())],
    }


def main():
    os.makedirs(ENV_DIR, exist_ok=True)
    builders = [
        ("sky_03a_asteroid_large.voxel.json", build_sky_03a_large),
        ("sky_03b_asteroid_medium.voxel.json", build_sky_03b_medium),
        ("sky_03c_asteroid_small.voxel.json", build_sky_03c_small),
    ]
    for fname, fn in builders:
        bp = fn()
        vox_map = {(x, y, z): c for x, y, z, c in bp["voxels"]}
        tris = greedy_tri_count(vox_map)
        out_path = os.path.join(ENV_DIR, fname)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(bp, f, ensure_ascii=False, indent=2)
        print(f"Wrote {fname}: {len(vox_map)} voxels, {tris} tris (budget < {bp['budget']})")


if __name__ == "__main__":
    main()
