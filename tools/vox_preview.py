#!/usr/bin/env python3
"""
Lightweight orthographic MagicaVoxel (.vox) preview renderer using Pillow + numpy.
Parses the actual binary .vox file (SIZE, XYZI, nTRN, nGRP, nSHP, RGBA, MATL),
reconstructs exact world-space voxel coordinates from nTRN _t, and renders
crisp pixel-accurate Front / Side (facing right) / Back orthographic previews
with subtle AO shading and soft neon bloom on _emit (240..255) voxels.
"""

from __future__ import annotations

import os
import struct
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _read_string(buf: bytes, offset: int) -> Tuple[str, int]:
    (length,) = struct.unpack_from("<i", buf, offset)
    offset += 4
    return buf[offset : offset + length].decode("utf-8"), offset + length


def _read_dict(buf: bytes, offset: int) -> Tuple[Dict[str, str], int]:
    (n,) = struct.unpack_from("<i", buf, offset)
    offset += 4
    out: Dict[str, str] = {}
    for _ in range(n):
        k, offset = _read_string(buf, offset)
        v, offset = _read_string(buf, offset)
        out[k] = v
    return out, offset


def load_vox_world(filepath: str):
    """Load binary .vox and return (world_voxels, palette_rgb, emit_indices, parts_info)."""
    with open(filepath, "rb") as f:
        data = f.read()
    if data[:4] != b"VOX ":
        raise ValueError(f"Not a valid VOX file: {filepath}")
    main_content, main_children = struct.unpack_from("<ii", data, 12)
    pos = 20 + main_content
    end = pos + main_children

    models: List[Tuple[Tuple[int, int, int], List[Tuple[int, int, int, int]]]] = []
    pending_size = (0, 0, 0)
    trn_nodes: Dict[int, dict] = {}
    grp_nodes: Dict[int, List[int]] = {}
    shp_nodes: Dict[int, List[int]] = {}
    palette: Dict[int, Tuple[int, int, int]] = {}
    emit_indices = set()

    while pos < end:
        cid = data[pos : pos + 4].decode("ascii")
        c_size, ch_size = struct.unpack_from("<ii", data, pos + 4)
        c_start = pos + 12

        if cid == "SIZE":
            pending_size = struct.unpack_from("<iii", data, c_start)
        elif cid == "XYZI":
            (cnt,) = struct.unpack_from("<i", data, c_start)
            vlist = []
            off = c_start + 4
            for _ in range(cnt):
                vlist.append((data[off], data[off + 1], data[off + 2], data[off + 3]))
                off += 4
            models.append((pending_size, vlist))
        elif cid == "nTRN":
            (nid,) = struct.unpack_from("<i", data, c_start)
            attrs, off = _read_dict(data, c_start + 4)
            child_id, _, layer_id, n_frames = struct.unpack_from("<iiii", data, off)
            off += 16
            frame_attrs = {}
            if n_frames > 0:
                frame_attrs, off = _read_dict(data, off)
            t = (0, 0, 0)
            if "_t" in frame_attrs:
                parts = [int(v) for v in frame_attrs["_t"].split()]
                t = (parts[0], parts[1], parts[2])
            trn_nodes[nid] = {
                "name": attrs.get("_name", f"node_{nid}"),
                "child": child_id,
                "t": t,
            }
        elif cid == "nGRP":
            (nid,) = struct.unpack_from("<i", data, c_start)
            _, off = _read_dict(data, c_start + 4)
            (n_ch,) = struct.unpack_from("<i", data, off)
            off += 4
            grp_nodes[nid] = list(struct.unpack_from(f"<{n_ch}i", data, off))
        elif cid == "nSHP":
            (nid,) = struct.unpack_from("<i", data, c_start)
            _, off = _read_dict(data, c_start + 4)
            (n_m,) = struct.unpack_from("<i", data, off)
            off += 4
            mids = []
            for _ in range(n_m):
                (mid,) = struct.unpack_from("<i", data, off)
                _, off = _read_dict(data, off + 4)
                mids.append(mid)
            shp_nodes[nid] = mids
        elif cid == "RGBA":
            for i in range(255):
                off = c_start + i * 4
                palette[i + 1] = (data[off], data[off + 1], data[off + 2])
        elif cid == "MATL":
            (mid,) = struct.unpack_from("<i", data, c_start)
            props, _ = _read_dict(data, c_start + 4)
            if props.get("_type") == "_emit":
                emit_indices.add(mid)

        pos = c_start + c_size + ch_size

    # Traverse scene graph to reconstruct world voxels
    world_voxels: Dict[Tuple[int, int, int], int] = {}
    parts_info: List[Tuple[str, int]] = []

    def walk(nid: int, tx: int, ty: int, tz: int, cur_name: str):
        if nid in trn_nodes:
            node = trn_nodes[nid]
            dx, dy, dz = node["t"]
            walk(node["child"], tx + dx, ty + dy, tz + dz, node["name"])
        elif nid in grp_nodes:
            for cid in grp_nodes[nid]:
                walk(cid, tx, ty, tz, cur_name)
        elif nid in shp_nodes:
            for mid in shp_nodes[nid]:
                (sx, sy, sz), vlist = models[mid]
                ox, oy, oz = sx // 2, sy // 2, sz // 2
                for lx, ly, lz, c in vlist:
                    wx = tx + lx - ox
                    wy = ty + ly - oy
                    wz = tz + lz - oz
                    world_voxels[(wx, wy, wz)] = c
                parts_info.append((cur_name, len(vlist)))

    if 0 in trn_nodes:
        walk(0, 0, 0, 0, "root")
    else:
        for mid, ((sx, sy, sz), vlist) in enumerate(models):
            for lx, ly, lz, c in vlist:
                world_voxels[(lx, ly, lz)] = c
            parts_info.append((f"model_{mid}", len(vlist)))

    return world_voxels, palette, emit_indices, parts_info


def render_ortho_view(
    world_voxels: Dict[Tuple[int, int, int], int],
    palette: Dict[int, Tuple[int, int, int]],
    emit_indices: set,
    view: str = "front",
    scale: int = 14,
    pad: int = 3,
    bg_rgb: Tuple[int, int, int] = (28, 34, 54),
    fixed_z_range: Tuple[int, int] | None = None,
) -> Image.Image:
    """
    Render a crisp orthographic pixel view of Z-up MagicaVoxel voxels.
      - 'front': looking from -Y toward +Y (X left->right, Z bottom->top)
      - 'side':  looking from -X toward +X (hero faces RIGHT: +Y on left, -Y on right)
      - 'back':  looking from +Y toward -Y (X right->left, Z bottom->top)
    """
    xs = [p[0] for p in world_voxels]
    ys = [p[1] for p in world_voxels]
    zs = [p[2] for p in world_voxels]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = fixed_z_range if fixed_z_range else (min(zs), max(zs))

    if view == "front":
        u_min, u_max = min_x, max_x
    elif view == "back":
        u_min, u_max = -max_x, -min_x
    elif view == "side":
        u_min, u_max = -max_y, -min_y
    else:
        raise ValueError(f"Unknown view: {view}")

    grid_w = (u_max - u_min + 1) + pad * 2
    grid_h = (max_z - min_z + 1) + pad * 2

    # Track closest voxel per (col, row)
    best: Dict[Tuple[int, int], Tuple[int, Tuple[int, int, int], int]] = {}
    for (x, y, z), c in world_voxels.items():
        if view == "front":
            u, depth = x, y  # smaller y is closer
        elif view == "back":
            u, depth = -x, -y  # larger y is closer
        else:  # side (facing right)
            u, depth = -y, x  # smaller x is closer
        col = (u - u_min) + pad
        row = (max_z - z) + pad
        if not (0 <= col < grid_w and 0 <= row < grid_h):
            continue
        prev = best.get((col, row))
        if prev is None or depth < prev[0]:
            best[(col, row)] = (depth, (x, y, z), c)

    # Depth range for subtle depth cueing
    depths = [v[0] for v in best.values()]
    d_min, d_max = (min(depths), max(depths)) if depths else (0, 1)
    d_span = max(1, d_max - d_min)

    img_arr = np.zeros((grid_h, grid_w, 3), dtype=np.float32)
    img_arr[:, :] = bg_rgb
    emit_arr = np.zeros((grid_h, grid_w, 3), dtype=np.float32)

    for (col, row), (depth, (x, y, z), c) in best.items():
        base = np.array(palette.get(c, (160, 160, 160)), dtype=np.float32)
        if c in emit_indices:
            img_arr[row, col] = np.clip(base * 1.12, 0, 255)
            emit_arr[row, col] = base
        else:
            # Subtle orthographic depth + neighbor AO + top-lit bevel shading
            depth_t = (depth - d_min) / d_span
            shade = 1.08 - 0.30 * depth_t

            # Check camera-side step-edge AO
            if view == "front":
                occl = sum(
                    1
                    for dx, dz in ((-1, 0), (1, 0), (0, 1), (0, -1))
                    if (x + dx, y - 1, z + dz) in world_voxels
                )
                top_open = (x, y, z + 1) not in world_voxels
            elif view == "back":
                occl = sum(
                    1
                    for dx, dz in ((-1, 0), (1, 0), (0, 1), (0, -1))
                    if (x + dx, y + 1, z + dz) in world_voxels
                )
                top_open = (x, y, z + 1) not in world_voxels
            else:
                occl = sum(
                    1
                    for dy, dz in ((-1, 0), (1, 0), (0, 1), (0, -1))
                    if (x - 1, y + dy, z + dz) in world_voxels
                )
                top_open = (x, y, z + 1) not in world_voxels

            shade *= 1.0 - 0.085 * occl
            if top_open:
                shade *= 1.08
            img_arr[row, col] = np.clip(base * shade, 0, 255)

    # Upscale with crisp nearest-neighbor pixel edges
    base_img = Image.fromarray(img_arr.astype(np.uint8), mode="RGB").resize(
        (grid_w * scale, grid_h * scale), Image.Resampling.NEAREST
    )

    # Add soft bloom halo for _emit voxels
    if emit_arr.max() > 0:
        glow_img = Image.fromarray(emit_arr.astype(np.uint8), mode="RGB").resize(
            (grid_w * scale, grid_h * scale), Image.Resampling.NEAREST
        )
        glow_blur = glow_img.filter(ImageFilter.GaussianBlur(radius=max(3, scale * 0.75)))
        comp = np.clip(
            np.array(base_img, dtype=np.float32) + np.array(glow_blur, dtype=np.float32) * 0.70,
            0,
            255,
        ).astype(np.uint8)
        base_img = Image.fromarray(comp, mode="RGB")

    return base_img


def render_turnaround(
    vox_path: str,
    out_path: str,
    scale: int = 14,
    views: Tuple[str, ...] = ("front", "side", "back"),
    bg_rgb: Tuple[int, int, int] = (28, 34, 54),
) -> str:
    world_voxels, palette, emit_indices, _ = load_vox_world(vox_path)
    zs = [p[2] for p in world_voxels]
    z_range = (min(zs), max(zs))

    panels = [
        render_ortho_view(
            world_voxels, palette, emit_indices, view=v, scale=scale, pad=3, bg_rgb=bg_rgb, fixed_z_range=z_range
        )
        for v in views
    ]
    gap = scale * 2
    total_w = sum(p.width for p in panels) + gap * (len(panels) + 1)
    total_h = max(p.height for p in panels) + scale * 3

    canvas = Image.new("RGB", (total_w, total_h), bg_rgb)
    draw = ImageDraw.Draw(canvas)
    x_cur = gap
    for v, p in zip(views, panels):
        y_off = total_h - p.height - scale
        canvas.paste(p, (x_cur, y_off))
        draw.text((x_cur + 8, 8), v.upper(), fill=(170, 190, 230))
        x_cur += p.width + gap

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, "PNG")
    return out_path


def render_hero_full_sheet(
    body_vox: str,
    sword_vox: str,
    shield_vox: str,
    out_path: str,
    scale: int = 14,
    bg_rgb: Tuple[int, int, int] = (28, 34, 54),
) -> str:
    """Render a 4-column comparison sheet matching ./refs/hero_3view.jpg layout."""
    b_vox, b_pal, b_emit, _ = load_vox_world(body_vox)
    s_vox, s_pal, s_emit, _ = load_vox_world(sword_vox)
    sh_vox, sh_pal, sh_emit, _ = load_vox_world(shield_vox)

    bz = [p[2] for p in b_vox]
    z_range = (min(bz), max(bz))

    p_front = render_ortho_view(b_vox, b_pal, b_emit, "front", scale=scale, pad=2, bg_rgb=bg_rgb, fixed_z_range=z_range)
    p_side = render_ortho_view(b_vox, b_pal, b_emit, "side", scale=scale, pad=2, bg_rgb=bg_rgb, fixed_z_range=z_range)
    p_back = render_ortho_view(b_vox, b_pal, b_emit, "back", scale=scale, pad=2, bg_rgb=bg_rgb, fixed_z_range=z_range)
    p_sword = render_ortho_view(s_vox, s_pal, s_emit, "front", scale=scale, pad=2, bg_rgb=bg_rgb)
    p_shield = render_ortho_view(sh_vox, sh_pal, sh_emit, "front", scale=scale, pad=2, bg_rgb=bg_rgb)

    gap = scale * 2
    total_w = p_front.width + p_side.width + p_back.width + p_sword.width + p_shield.width + gap * 6
    total_h = max(p_front.height, p_sword.height, p_shield.height) + scale * 4

    canvas = Image.new("RGB", (total_w, total_h), bg_rgb)
    draw = ImageDraw.Draw(canvas)

    items = [
        ("FRONT (A-POSE)", p_front, total_h - p_front.height - scale),
        ("SIDE", p_side, total_h - p_side.height - scale),
        ("BACK", p_back, total_h - p_back.height - scale),
        ("SWORD", p_sword, (total_h - p_sword.height) // 2 + scale),
        ("SHIELD", p_shield, (total_h - p_shield.height) // 2 + scale),
    ]
    x_cur = gap
    for label, img, y_pos in items:
        canvas.paste(img, (x_cur, y_pos))
        draw.text((x_cur + 6, 10), label, fill=(185, 205, 240))
        x_cur += img.width + gap

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(out_path, "PNG")
    return out_path
