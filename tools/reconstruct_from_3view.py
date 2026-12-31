#!/usr/bin/env python3
"""
Multi-View Orthographic Visual-Hull Voxel Reconstructor (Nano Banana 3-View -> MagicaVoxel 0.99 .vox)

Pipeline:
  1. Load a clean solid-white-background 3-view orthographic sheet (Front | Side facing right | Back).
  2. Flood-fill background to extract exact alpha silhouettes + dilate interior RGB to prevent white edge halos.
  3. Normalize all 3 views to target voxel height (default: 256 voxels) on a shared boot baseline.
  4. Perform Zone-Aware Super-Elliptical Visual-Hull Carving:
       - Head & swept plume: true 3D rounded helmet + tapered curved feather crest from Front x Side
       - Torso & split battle-skirt: smooth super-elliptical cuirass/waist/skirt from Front x Side body core
       - Arms (A-Pose): natural elliptical limb cross-sections (zero flat-wing extrusion artifacts!)
       - Legs & boots: exact Front x Side leg/knee/boot depth profile with protruding toes
       - Cape: curved 3D billowing mantle extracted from Side trailing profile x Back cape width
  5. Project surface RGBs cleanly by 3D surface normal (Front / Side / Back), auto-map neon cyan/green
     eyes & chest gems to emissive slots 240..255 (_emit), quantize armor/cloth/leather into a rich
     220-color PBR palette (auto-tagging gold & blue-steel as _metal), and split into 7 MagicaVoxel groups:
       Head, Torso, Arm_L, Arm_R, Leg_L, Leg_R, Cape.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from collections import deque
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.vox_writer import VoxMaterial, VoxPart, VoxScene, inspect_vox
from tools.vox_preview import render_hero_full_sheet, render_turnaround

PALETTE_PATH = os.path.join(ROOT, "config", "palette.json")
REF_3VIEW_PATH = os.path.join(ROOT, "refs", "hero_concept_3view_nb.png")
VOX_OUT_DIR = os.path.join(ROOT, "output", "vox")
PREVIEW_OUT_DIR = os.path.join(ROOT, "output", "previews")


def extract_foreground_mask(rgb: np.ndarray, white_thresh: int = 236) -> np.ndarray:
    """Flood-fill near-white background from image borders to get exact foreground mask."""
    H, W, _ = rgb.shape
    is_white = (rgb[:, :, 0] > white_thresh) & (rgb[:, :, 1] > white_thresh) & (rgb[:, :, 2] > white_thresh)
    bg = np.zeros((H, W), dtype=bool)
    q = deque()
    for x in range(W):
        if is_white[0, x]:
            bg[0, x] = True
            q.append((0, x))
        if is_white[H - 1, x]:
            bg[H - 1, x] = True
            q.append((H - 1, x))
    for y in range(H):
        if is_white[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if is_white[y, W - 1]:
            bg[y, W - 1] = True
            q.append((y, W - 1))
    while q:
        cy, cx = q.popleft()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H and 0 <= nx < W and not bg[ny, nx] and is_white[ny, nx]:
                bg[ny, nx] = True
                q.append((ny, nx))
    return ~bg


def dilate_rgb_from_fg(rgb: np.ndarray, fg: np.ndarray, iterations: int = 4) -> np.ndarray:
    """Push interior foreground colors outward over anti-aliased white fringes to eliminate white halos."""
    # Erode 1px first to strip pale anti-aliased boundary pixels
    eroded = fg.copy()
    eroded[1:, :] &= fg[:-1, :]
    eroded[:-1, :] &= fg[1:, :]
    eroded[:, 1:] &= fg[:, :-1]
    eroded[:, :-1] &= fg[:, 1:]

    out = rgb.copy()
    valid = eroded.copy()
    for _ in range(iterations):
        nxt_valid = valid.copy()
        nxt_out = out.copy()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            src_y0 = max(0, -dy)
            src_y1 = rgb.shape[0] - max(0, dy)
            src_x0 = max(0, -dx)
            src_x1 = rgb.shape[1] - max(0, dx)
            dst_y0 = max(0, dy)
            dst_y1 = rgb.shape[0] - max(0, -dy)
            dst_x0 = max(0, dx)
            dst_x1 = rgb.shape[1] - max(0, -dx)

            need = (~nxt_valid[dst_y0:dst_y1, dst_x0:dst_x1]) & valid[src_y0:src_y1, src_x0:src_x1]
            nxt_out[dst_y0:dst_y1, dst_x0:dst_x1][need] = out[src_y0:src_y1, src_x0:src_x1][need]
            nxt_valid[dst_y0:dst_y1, dst_x0:dst_x1][need] = True
        out = nxt_out
        valid = nxt_valid
    return out


def split_three_views(rgb: np.ndarray, fg: np.ndarray):
    """Extract Front, Side, Back tight crops with shared global top/bottom baseline."""
    H, W, _ = rgb.shape
    col_has = fg.any(axis=0)
    spans = []
    in_s = False
    s = 0
    for x in range(W):
        if col_has[x] and not in_s:
            s = x
            in_s = True
        elif not col_has[x] and in_s:
            if x - s > 40:
                spans.append((s, x - 1))
            in_s = False
    if in_s and W - s > 40:
        spans.append((s, W - 1))
    if len(spans) != 3:
        raise ValueError(f"Expected 3 orthographic views in sheet, found {len(spans)}: {spans}")

    ys_all = np.where(fg.any(axis=1))[0]
    y_top, y_bot = int(ys_all[0]), int(ys_all[-1])

    clean_rgb = dilate_rgb_from_fg(rgb, fg, iterations=5)
    views = []
    for x0, x1 in spans:
        v_rgb = clean_rgb[y_top : y_bot + 1, x0 : x1 + 1]
        v_fg = fg[y_top : y_bot + 1, x0 : x1 + 1]
        views.append((v_rgb, v_fg))
    return views  # [Front, Side, Back]


def resample_view(v_rgb: np.ndarray, v_fg: np.ndarray, target_h: int) -> Tuple[np.ndarray, np.ndarray]:
    """Resample a view crop to exact target_h pixels tall preserving aspect ratio."""
    h, w = v_fg.shape
    target_w = max(8, int(round(w * target_h / h)))
    rgb_im = Image.fromarray(v_rgb, mode="RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)
    fg_im = Image.fromarray((v_fg.astype(np.uint8) * 255), mode="L").resize((target_w, target_h), Image.Resampling.BILINEAR)
    # Flip vertically so index z=0 is feet (bottom) and z=target_h-1 is plume tip (top)
    rgb_zup = np.array(rgb_im)[::-1, :, :].copy()
    fg_zup = (np.array(fg_im)[::-1, :] >= 120).copy()
    return rgb_zup, fg_zup


def row_spans(mask_1d: np.ndarray, min_len: int = 2) -> List[Tuple[int, int]]:
    """Return contiguous True spans [(a, b), ...] in a 1D boolean array."""
    spans = []
    n = len(mask_1d)
    i = 0
    while i < n:
        if mask_1d[i]:
            j = i
            while j + 1 < n and mask_1d[j + 1]:
                j += 1
            if j - i + 1 >= min_len:
                spans.append((i, j))
            i = j + 1
        else:
            i += 1
    return spans


def reconstruct_hero_from_3view(
    sheet_path: str,
    target_h: int = 256,
) -> Tuple[VoxScene, dict]:
    im = Image.open(sheet_path).convert("RGB")
    rgb = np.array(im)
    fg = extract_foreground_mask(rgb, white_thresh=236)
    (f_rgb_raw, f_fg_raw), (s_rgb_raw, s_fg_raw), (b_rgb_raw, b_fg_raw) = split_three_views(rgb, fg)

    f_rgb, f_fg = resample_view(f_rgb_raw, f_fg_raw, target_h)
    s_rgb, s_fg = resample_view(s_rgb_raw, s_fg_raw, target_h)
    b_rgb_r, b_fg_r = resample_view(b_rgb_raw, b_fg_raw, target_h)
    # Horizontally mirror Back so x aligns with Front!
    b_rgb = b_rgb_r[:, ::-1, :].copy()
    b_fg = b_fg_r[:, ::-1].copy()

    # Align Front & Back horizontally on the same width canvas
    W_fb = max(f_fg.shape[1], b_fg.shape[1])
    if W_fb % 2 == 0:
        W_fb += 1
    cx_fb = W_fb // 2

    def center_pad_x(arr_rgb, arr_fg, out_w):
        h, w = arr_fg.shape
        xs_c = np.where(arr_fg[int(h * 0.60) : int(h * 0.90), :].any(axis=0))[0]
        cur_cx = int(round(0.5 * (xs_c[0] + xs_c[-1]))) if len(xs_c) else w // 2
        shift = (out_w // 2) - cur_cx
        out_r = np.zeros((h, out_w, 3), dtype=np.uint8)
        out_m = np.zeros((h, out_w), dtype=bool)
        for x in range(w):
            nx = x + shift
            if 0 <= nx < out_w:
                out_r[:, nx, :] = arr_rgb[:, x, :]
                out_m[:, nx] = arr_fg[:, x]
        return out_r, out_m

    f_rgb, f_fg = center_pad_x(f_rgb, f_fg, W_fb)
    b_rgb, b_fg = center_pad_x(b_rgb, b_fg, W_fb)

    # In Side view (hero faces RIGHT):
    #   larger side_x = FRONT (-Y in MagicaVoxel)
    #   smaller side_x = BACK (+Y in MagicaVoxel)
    # Find spine center from shin/ankle band (z in 10%..24%, where neither cape nor plume interferes)
    s_h, s_w = s_fg.shape
    ankle_band = s_fg[int(target_h * 0.10) : int(target_h * 0.24), :]
    ankle_xs = np.where(ankle_band)[1]
    spine_sx = int(round(np.median(ankle_xs))) if len(ankle_xs) else s_w // 2

    # Convert Side view into MagicaVoxel Y coordinates: y = spine_sx - sx (front is -Y, back is +Y)
    # Determine Y grid range
    all_sy = spine_sx - np.where(s_fg)[1]
    y_min = int(all_sy.min()) - 2
    y_max = int(all_sy.max()) + 2
    W_y = y_max - y_min + 1
    y_zero_idx = -y_min

    # Map Side view into (z, y_idx) arrays
    side_fg_zy = np.zeros((target_h, W_y), dtype=bool)
    side_rgb_zy = np.zeros((target_h, W_y, 3), dtype=np.uint8)
    for sx in range(s_w):
        wy = spine_sx - sx
        yi = wy - y_min
        if 0 <= yi < W_y:
            side_fg_zy[:, yi] = s_fg[:, sx]
            side_rgb_zy[:, yi, :] = s_rgb[:, sx, :]

    # ==================== Detect Key Anatomical Z Landmarks ====================
    # Neck = narrowest single-span row in [68%..82%] height
    z_neck = int(target_h * 0.74)
    best_neck_w = 9999
    for z in range(int(target_h * 0.68), int(target_h * 0.80)):
        sp = row_spans(f_fg[z])
        if len(sp) == 1:
            w = sp[0][1] - sp[0][0]
            if w < best_neck_w:
                best_neck_w = w
                z_neck = z

    # Head plume transition = where head narrows dramatically above helmet dome ([82%..95%])
    z_helm_top = int(target_h * 0.88)
    for z in range(int(target_h * 0.80), int(target_h * 0.96)):
        sp = row_spans(f_fg[z])
        if sp and (sp[0][1] - sp[0][0]) < best_neck_w * 0.95:
            z_helm_top = z
            break

    # Armpit / torso separation & cape bottom from Side view
    z_shoulder_top = z_neck + int(target_h * 0.015)
    z_waist = int(target_h * 0.49)
    z_crotch = int(target_h * 0.30)

    # Separate Side view into [Body/Leg Core] vs [Trailing Cape] per row z
    body_y0 = np.full(target_h, np.nan, dtype=np.float32)
    body_y1 = np.full(target_h, np.nan, dtype=np.float32)
    cape_y0 = np.full(target_h, np.nan, dtype=np.float32)
    cape_y1 = np.full(target_h, np.nan, dtype=np.float32)

    for z in range(target_h):
        spans = row_spans(side_fg_zy[z], min_len=2)
        if not spans:
            continue
        wspans = [(a + y_min, b + y_min) for (a, b) in spans]
        if z >= z_neck - 10:
            # Head, collar & plume: merge all spans into continuous head/neck/plume profile
            body_y0[z] = wspans[0][0]
            body_y1[z] = wspans[-1][1]
        else:
            # Only treat a rear span as trailing Cape if it sits clearly behind the spine (start > 6.0)
            body_spans = [sp for sp in wspans if sp[0] <= 6.0]
            cape_spans = [sp for sp in wspans if sp[0] > 6.0]
            if not body_spans:
                body_spans = [wspans[0]]
                cape_spans = wspans[1:]

            body_y0[z] = body_spans[0][0]
            max_body_back = 18.0 if z >= int(target_h * 0.50) else (16.0 if z >= z_crotch else 14.0)
            if cape_spans:
                body_y1[z] = min(body_spans[-1][1], max_body_back + 4.0)
                cape_y0[z] = cape_spans[0][0]
                cape_y1[z] = cape_spans[-1][1]
            else:
                b_b = body_spans[-1][1]
                if z >= int(target_h * 0.16) and z <= int(target_h * 0.72) and b_b > max_body_back:
                    body_y1[z] = max_body_back
                    cape_y0[z] = max_body_back + 1.0
                    cape_y1[z] = b_b
                else:
                    body_y1[z] = b_b

    # Find top valid Side row so plume top tapers smoothly into Front plume tip instead of a flat box
    valid_side_zs = np.where(~np.isnan(body_y0))[0]
    z_side_top = int(valid_side_zs[-1]) if len(valid_side_zs) else target_h - 1
    if z_side_top < target_h - 1:
        top_cy = 0.5 * (body_y0[z_side_top] + body_y1[z_side_top])
        top_ry = max(2.0, 0.5 * (body_y1[z_side_top] - body_y0[z_side_top]))
        for z in range(z_side_top + 1, target_h):
            t = (z - z_side_top) / max(1.0, (target_h - 1 - z_side_top))
            # Taper plume tip smoothly upward & slightly forward toward crest apex
            r_cur = max(1.5, top_ry * (1.0 - 0.75 * t))
            cy_cur = top_cy * (1.0 - 0.45 * t)
            body_y0[z] = cy_cur - r_cur
            body_y1[z] = cy_cur + r_cur

    # Fill any tiny interior NaN holes in body_y0 / body_y1 by linear interpolation
    for arr in (body_y0, body_y1):
        nans = np.isnan(arr)
        if nans.any() and (~nans).any():
            idx = np.arange(len(arr))
            arr[nans] = np.interp(idx[nans], idx[~nans], arr[~nans])

    # Smooth slight jitters in body/cape Y curves
    def smooth_1d(arr, win=5):
        out = arr.copy()
        valid = ~np.isnan(arr)
        for i in range(len(arr)):
            if not valid[i]:
                continue
            lo = max(0, i - win // 2)
            hi = min(len(arr), i + win // 2 + 1)
            vals = arr[lo:hi][valid[lo:hi]]
            if len(vals):
                out[i] = np.mean(vals)
        return out

    body_y0 = smooth_1d(body_y0, 3)
    body_y1 = smooth_1d(body_y1, 3)
    cape_y0 = smooth_1d(cape_y0, 5)
    cape_y1 = smooth_1d(cape_y1, 5)

    # ==================== 3D Volume Carving (part_id grid: 0=empty, 1..7=parts) ====================
    # Part IDs: 1=Head, 2=Torso, 3=Arm_L (+X), 4=Arm_R (-X), 5=Leg_L (+X), 6=Leg_R (-X), 7=Cape
    PART_HEAD, PART_TORSO, PART_ARML, PART_ARMR, PART_LEGL, PART_LEGR, PART_CAPE = 1, 2, 3, 4, 5, 6, 7
    vol_part = np.zeros((W_fb, W_y, target_h), dtype=np.uint8)

    X_vec = np.arange(W_fb, dtype=np.float32) - cx_fb
    Y_vec = np.arange(W_y, dtype=np.float32) + y_min

    # Pre-detect torso shoulder X half-width at chest/armpit band for clean Arm vs Torso separation
    armpit_torso_hw = int(target_h * 0.115)  # ~29 voxels half-width for 256-tall knight
    for z in range(int(target_h * 0.50), int(target_h * 0.64)):
        sp = row_spans(f_fg[z], min_len=3)
        if len(sp) >= 3:
            # Middle span is Torso!
            mid = min(sp, key=lambda ab: abs(0.5 * (ab[0] + ab[1]) - cx_fb))
            armpit_torso_hw = max(armpit_torso_hw, int(round((mid[1] - mid[0]) * 0.52)))

    # 1. Carve Head, Torso, Arms, Legs slice by slice
    for z in range(target_h):
        # Merge Front silhouette softly with Back for core consistency, but trust Front for arms/legs/skirt
        row_mask = f_fg[z].copy()
        spans = row_spans(row_mask, min_len=2)
        if not spans:
            continue

        yb0 = float(body_y0[z])
        yb1 = float(body_y1[z])
        cy_b = 0.5 * (yb0 + yb1)
        ry_b = max(1.5, 0.5 * (yb1 - yb0))

        # --- HEAD & PLUME ---
        if z >= z_neck:
            for xa, xb in spans:
                cx = 0.5 * (xa + xb) - cx_fb
                rx = max(1.2, 0.5 * (xb - xa))
                p_exp = 2.0 if z >= z_helm_top else 2.5
                dx = np.abs((X_vec[xa : xb + 1] - cx) / rx)[:, None]
                dy = np.abs((Y_vec - cy_b) / ry_b)[None, :]
                inside = (dx ** p_exp + dy ** p_exp) <= 1.0
                # Strictly carve curved Side plume silhouette so zero rectangular overhang exists!
                if z <= z_side_top:
                    inside &= side_fg_zy[z][None, :]
                vol_part[xa : xb + 1, :, z][inside] = PART_HEAD
            continue

        # --- BELOW NECK: Separate Core Body/Skirt, Arms, and Legs ---
        for xa, xb in spans:
            c_rel = 0.5 * (xa + xb) - cx_fb
            w = xb - xa + 1
            x_rel_a = xa - cx_fb
            x_rel_b = xb - cx_fb

            # Check if this span is an outer Arm span (separated from torso in A-Pose!)
            is_outer_arm = (z >= int(target_h * 0.34)) and (
                (x_rel_a > armpit_torso_hw * 0.72) or (x_rel_b < -armpit_torso_hw * 0.72)
            )
            if is_outer_arm:
                pid = PART_ARML if c_rel > 0 else PART_ARMR
                rx = max(1.5, 0.5 * w)
                # Natural rounded arm depth aligned with Side-view arm centerline
                ry_arm = min(ry_b * 0.90, max(2.5, rx * 1.12))
                cy_arm = 0.5 * (yb0 + min(yb1, 16.0)) * 0.35
                dx = np.abs((X_vec[xa : xb + 1] - c_rel) / rx)[:, None]
                dy = np.abs((Y_vec - cy_arm) / ry_arm)[None, :]
                inside = (dx ** 2.3 + dy ** 2.3) <= 1.0
                vol_part[xa : xb + 1, :, z][inside] = pid
                continue

            # Lower legs & boots (any distinct non-center span below waist-skirt split!)
            span_has_center = (xa <= cx_fb <= xb)
            if z < int(target_h * 0.36) and (not span_has_center) and abs(c_rel) > 4.0:
                # Ignore outer floating cape tips in Front view (they are built in the 3D Cape pass!)
                if abs(c_rel) > armpit_torso_hw * 1.35:
                    continue
                pid = PART_LEGL if c_rel > 0 else PART_LEGR
                rx = max(1.5, 0.5 * w)
                dx = np.abs((X_vec[xa : xb + 1] - c_rel) / rx)[:, None]
                dy = np.abs((Y_vec - cy_b) / ry_b)[None, :]
                inside = (dx ** 2.4 + dy ** 2.4) <= 1.0
                vol_part[xa : xb + 1, :, z][inside] = pid
                continue

            # Center Torso + Pauldron Shoulder Region + Upper Battle-Skirt
            if z >= int(target_h * 0.54):
                rx_full = max(2.0, 0.5 * w)
                for xi in range(xa, xb + 1):
                    xr = xi - cx_fb
                    axr = abs(xr)
                    if axr <= armpit_torso_hw:
                        # Torso core (seamless silhouette — no ugly dark vertical cut line!)
                        dx_t = abs(xr / max(armpit_torso_hw + 3.0, 1.0))
                        ry_local = ry_b * math.pow(max(0.0, 1.0 - (dx_t * 0.88) ** 2.5), 1.0 / 2.5)
                        if ry_local < 1.0:
                            continue
                        dy_mask = np.abs(Y_vec - cy_b) <= ry_local
                        vol_part[xi, dy_mask, z] = PART_TORSO
                    else:
                        # Sculpted 3D rounded shoulder pauldron dome (independent Arm_L / Arm_R!)
                        p_start = armpit_torso_hw + 1
                        p_center = p_start + 0.5 * max(4.0, (rx_full - p_start))
                        p_rx = max(3.5, 0.5 * max(6.0, (rx_full - armpit_torso_hw)))
                        dx_p = abs((axr - p_center) / (p_rx + 0.8))
                        if dx_p <= 1.0:
                            ry_p = min(ry_b * 0.96, p_rx * 1.18) * math.pow(max(0.0, 1.0 - dx_p ** 2.4), 1.0 / 2.4)
                            if ry_p >= 1.2:
                                dy_mask = np.abs(Y_vec - (cy_b * 0.45)) <= ry_p
                                vol_part[xi, dy_mask, z] = PART_ARML if xr > 0 else PART_ARMR
            else:
                # Waist / Hip Battle-Skirt (continuous across z_crotch with zero horizontal notch!)
                skirt_max_x = int(round(armpit_torso_hw * (1.05 + 0.35 * max(0.0, (z_waist - z) / max(1, z_waist - z_crotch)))))
                xa_c = max(xa, cx_fb - skirt_max_x)
                xb_c = min(xb, cx_fb + skirt_max_x)
                if xb_c >= xa_c:
                    rx = max(2.0, 0.5 * (xb_c - xa_c))
                    cx_c = 0.5 * (xa_c + xb_c) - cx_fb
                    dx = np.abs((X_vec[xa_c : xb_c + 1] - cx_c) / rx)[:, None]
                    dy = np.abs((Y_vec - cy_b) / ry_b)[None, :]
                    inside = (dx ** 2.4 + dy ** 2.4) <= 1.0
                    if z < z_crotch:
                        for idx_x, xi in enumerate(range(xa_c, xb_c + 1)):
                            xr = xi - cx_fb
                            if abs(xr) >= 2:
                                vol_part[xi, inside[idx_x], z] = PART_LEGL if xr > 0 else PART_LEGR
                    else:
                        vol_part[xa_c : xb_c + 1, :, z][inside] = PART_TORSO

    # Guarantee smooth neck-to-torso collar continuity right around z_neck
    for z_fix in range(max(1, z_neck - 2), min(target_h - 1, z_neck + 2)):
        for xi in range(cx_fb - 14, cx_fb + 15):
            if not vol_part[xi, :, z_fix].any():
                # Bridge from neighbor slice
                donor = vol_part[xi, :, z_fix - 1] if vol_part[xi, :, z_fix - 1].any() else vol_part[xi, :, z_fix + 1]
                vol_part[xi, :, z_fix] = donor

    # 2. Carve Graceful 3D Flowing Cape from Side Trailing Profile x Back Cape Width
    # Guarantee >= 2 voxel air gap behind torso/legs while matching Back & Side silhouettes!
    for z in range(int(target_h * 0.14), int(target_h * 0.72)):
        if np.isnan(cape_y0[z]) or np.isnan(cape_y1[z]):
            continue
        b_spans = row_spans(b_fg[z], min_len=3)
        if not b_spans:
            continue
        # Cape span in Back view: widest central span (or full outer span below arms!)
        if z >= int(target_h * 0.44):
            # Above hands: ignore outstretched A-pose arms beyond shoulder/cape width
            max_cape_hw = int(round(armpit_torso_hw * (1.05 + 0.55 * (int(target_h * 0.72) - z) / (target_h * 0.28))))
            mid_sp = min(b_spans, key=lambda ab: abs(0.5 * (ab[0] + ab[1]) - cx_fb))
            xa = max(mid_sp[0], cx_fb - max_cape_hw)
            xb = min(mid_sp[1], cx_fb + max_cape_hw)
        else:
            # Below arms: full flowing cape width in Back view (includes flared bottom corners!)
            xa = b_spans[0][0]
            xb = b_spans[-1][1]
            # At lower cape split (z < 26%), preserve the exact scalloped arch cutouts in Back view!

        if xb <= xa + 2:
            continue
        hw = max(4.0, 0.5 * (xb - xa))
        yc_back = float(cape_y1[z])
        yc_front = max(float(body_y1[z]) + 2.5, float(cape_y0[z]))
        cloth_thick = max(3.5, min(6.5, yc_back - yc_front + 1.5))

        for xi in range(xa, xb + 1):
            if not b_fg[z, xi]:
                continue
            xr = xi - cx_fb
            # Subtle graceful 3D wrap curvature (edges curve slightly forward around flanks, staying behind body!)
            u = min(1.0, abs(xr) / hw)
            wrap_shift = (u * u) * (4.5 if z > int(target_h * 0.45) else 7.0)
            y_hi = yc_back - wrap_shift
            y_lo = y_hi - cloth_thick
            # Ensure clean separation from any existing Torso/Leg voxel at this (xi, z)
            existing_y = np.where(vol_part[xi, :, z] > 0)[0]
            if len(existing_y):
                min_allowed_y = (int(existing_y.max()) + y_min) + 2.2
                if y_lo < min_allowed_y:
                    shift_back = min_allowed_y - y_lo
                    y_lo += shift_back
                    y_hi += shift_back
            ymask = (Y_vec >= y_lo) & (Y_vec <= y_hi)
            vol_part[xi, ymask, z] = PART_CAPE

    # ==================== Surface Normal Color Projection & Palette Quantization ====================
    occ = vol_part > 0
    # Compute 3D gradient normals on occupied voxels (pointing OUTWARD from solid to air)
    occ_f = occ.astype(np.float32)
    nx = np.zeros_like(occ_f)
    ny = np.zeros_like(occ_f)
    nx[1:-1, :, :] = occ_f[:-2, :, :] - occ_f[2:, :, :]
    ny[:, 1:-1, :] = occ_f[:, :-2, :] - occ_f[:, 2:, :]
    # Identify surface voxels (any 6-neighbor empty)
    interior = np.zeros_like(occ)
    interior[1:-1, 1:-1, 1:-1] = (
        occ[:-2, 1:-1, 1:-1] & occ[2:, 1:-1, 1:-1]
        & occ[1:-1, :-2, 1:-1] & occ[1:-1, 2:, 1:-1]
        & occ[1:-1, 1:-1, :-2] & occ[1:-1, 1:-1, 2:]
    )
    surface = occ & (~interior)

    # Project exact RGB onto every occupied voxel (interior inherits nearest front/back so cross-sections stay clean)
    sx_idx, sy_idx, sz_idx = np.nonzero(occ)
    n_vox = len(sx_idx)
    vox_rgb = np.zeros((n_vox, 3), dtype=np.uint8)
    vox_part = vol_part[sx_idx, sy_idx, sz_idx]
    v_nx = nx[sx_idx, sy_idx, sz_idx]
    v_ny = ny[sx_idx, sy_idx, sz_idx]

    # Sample Front, Back, and Side RGBs at each voxel's projected (x, z) / (y, z)
    c_front = f_rgb[sz_idx, sx_idx]
    c_back = b_rgb[sz_idx, sx_idx]
    c_side = side_rgb_zy[sz_idx, sy_idx]
    in_side = side_fg_zy[sz_idx, sy_idx]

    # Selection priority:
    # - Cape takes Back RGB on back face & Side RGB on side edges
    # - Back-facing surface (ny > 0.25) -> Back RGB
    # - Front-facing surface (ny < -0.25) -> Front RGB
    # - Side-facing surface (including outer arms & pauldrons!) -> Side RGB when valid!
    is_cape = vox_part == PART_CAPE
    use_back = (is_cape & (np.abs(v_nx) < 0.55)) | (v_ny > 0.25) | ((np.abs(v_ny) <= 0.25) & (sy_idx > y_zero_idx) & (~in_side))
    use_side = (np.abs(v_ny) <= 0.35) & (np.abs(v_nx) > 0.22) & in_side

    vox_rgb[:] = c_front
    vox_rgb[use_back] = c_back[use_back]
    vox_rgb[use_side] = c_side[use_side]

    # ==================== Detect Neon Emissive Voxels (240..255) & Quantize 220 PBR Colors ====================
    R = vox_rgb[:, 0].astype(np.int32)
    G = vox_rgb[:, 1].astype(np.int32)
    B = vox_rgb[:, 2].astype(np.int32)
    # Vivid glowing cyan/emerald eyes & chest gem
    is_emit = (G >= 145) & ((G + B) >= (R * 2.25 + 80)) & ((G - R) >= 40)

    # Quantize non-emissive surface RGBs cleanly into 220 exact colors via PIL median-cut
    non_emit_rgb = vox_rgb[~is_emit]
    sample_n = min(len(non_emit_rgb), 120000)
    rng = np.random.default_rng(42)
    sample_idx = rng.choice(len(non_emit_rgb), size=sample_n, replace=False)
    sample_strip = non_emit_rgb[sample_idx].reshape(1, sample_n, 3)
    quant_im = Image.fromarray(sample_strip, mode="RGB").quantize(colors=220, method=Image.Quantize.MEDIANCUT)
    pal_raw = quant_im.getpalette()[: 220 * 3]
    pal_arr = np.array(pal_raw, dtype=np.uint8).reshape(220, 3)

    # Map every non-emissive voxel to nearest palette index (1..220) in vectorized chunks
    vox_idx = np.zeros(n_vox, dtype=np.uint8)
    pal_f = pal_arr.astype(np.float32)
    non_emit_positions = np.where(~is_emit)[0]
    chunk = 40000
    for start in range(0, len(non_emit_positions), chunk):
        sub_pos = non_emit_positions[start : start + chunk]
        pts = vox_rgb[sub_pos].astype(np.float32)
        # Weighted perceptual RGB distance
        d2 = (
            2.0 * (pts[:, None, 0] - pal_f[None, :, 0]) ** 2
            + 4.0 * (pts[:, None, 1] - pal_f[None, :, 1]) ** 2
            + 3.0 * (pts[:, None, 2] - pal_f[None, :, 2]) ** 2
        )
        vox_idx[sub_pos] = (np.argmin(d2, axis=1) + 1).astype(np.uint8)

    # Map emissive cyan/emerald pixels to reserved 240..246 slots
    emit_positions = np.where(is_emit)[0]
    if len(emit_positions):
        er = vox_rgb[emit_positions, 0].astype(np.float32)
        eg = vox_rgb[emit_positions, 1].astype(np.float32)
        eb = vox_rgb[emit_positions, 2].astype(np.float32)
        lum = 0.299 * er + 0.587 * eg + 0.114 * eb
        # Brightest core -> 246 (cyan core), mid -> 243 (visor cyan-green), deep -> 245 (ice cyan)
        e_codes = np.where(lum > 205, 246, np.where(eg >= eb, 243, 245)).astype(np.uint8)
        vox_idx[emit_positions] = e_codes

    # ==================== Build MagicaVoxel 0.99 Scene with 7 Named Parts & Auto PBR MATL ====================
    with open(PALETTE_PATH, "r", encoding="utf-8") as f:
        base_pal = json.load(f)

    scene = VoxScene()
    # Load emissive 240..255 definitions from config/palette.json
    for entry in base_pal.get("colors", []):
        idx = int(entry["index"])
        if idx >= 240:
            hx = entry["hex"].lstrip("#")
            scene.set_color(idx, int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), 255)
            scene.set_material(
                VoxMaterial(
                    index=idx,
                    mat_type="_emit",
                    weight=1.0,
                    rough=float(entry.get("rough", 0.1)),
                    spec=0.6,
                    emit=float(entry.get("emit", 0.95)),
                    flux=float(entry.get("flux", 3.6)),
                    ldr=float(entry.get("ldr", 0.4)),
                )
            )

    # Register quantized 1..220 colors with automatic PBR classification (_metal for gold & blue steel)
    for i in range(220):
        idx = i + 1
        r, g, b = int(pal_arr[i, 0]), int(pal_arr[i, 1]), int(pal_arr[i, 2])
        scene.set_color(idx, r, g, b, 255)
        is_gold = (r > b + 28) and (g > b + 14) and (r > 95) and (r < 245)
        is_steel = (b > r + 15) and (b > 65) and ((r + g + b) > 130)
        if is_gold:
            scene.set_material(VoxMaterial(idx, "_metal", weight=0.82, rough=0.28, spec=0.78, metal=0.82))
        elif is_steel:
            scene.set_material(VoxMaterial(idx, "_metal", weight=0.65, rough=0.34, spec=0.62, metal=0.65))
        else:
            scene.set_material(VoxMaterial(idx, "_diffuse", weight=0.0, rough=0.84, spec=0.14))

    part_names = {
        PART_HEAD: "Head",
        PART_TORSO: "Torso",
        PART_ARML: "Arm_L",
        PART_ARMR: "Arm_R",
        PART_LEGL: "Leg_L",
        PART_LEGR: "Leg_R",
        PART_CAPE: "Cape",
    }
    part_objs = {pid: scene.add_part(name) for pid, name in part_names.items()}

    xs_w = (sx_idx - cx_fb).tolist()
    ys_w = (sy_idx + y_min).tolist()
    zs_w = sz_idx.tolist()
    ps_w = vox_part.tolist()
    cs_w = vox_idx.tolist()

    for x, y, z, pid, c in zip(xs_w, ys_w, zs_w, ps_w, cs_w):
        part_objs[pid].voxels[(x, y, z)] = c

    stats = {
        "height": target_h,
        "total_voxels": n_vox,
        "emissive_voxels": int(len(emit_positions)),
        "landmarks": {"z_neck": z_neck, "z_helm_top": z_helm_top, "z_waist": z_waist, "z_crotch": z_crotch},
        "part_counts": {name: len(part_objs[pid].voxels) for pid, name in part_names.items()},
    }
    return scene, stats


def main() -> None:
    t0 = time.perf_counter()
    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)

    scene, stats = reconstruct_hero_from_3view(REF_3VIEW_PATH, target_h=256)
    hero_path = os.path.join(VOX_OUT_DIR, "Hero_Concept_256.vox")
    scene.save(hero_path, center_xy=True, ground_z=True)

    info = inspect_vox(hero_path)
    print(f"Reconstructed 256-voxel hero from Nano Banana 3-view in {time.perf_counter() - t0:.2f}s")
    print(f"Stats: {json.dumps(stats, ensure_ascii=False)}")
    print(
        f"[VOX Verified] {os.path.basename(hero_path)}: {info['bytes']:,}B, v{info['version']}, "
        f"parts={info['part_names']}, voxels={info['total_voxels']:,}, MATL={info['material_type_counts']}"
    )

    t1 = time.perf_counter()
    sword_path = os.path.join(VOX_OUT_DIR, "Weapon_Sword_256.vox")
    shield_path = os.path.join(VOX_OUT_DIR, "Weapon_AstralShield_256.vox")
    prev_3 = render_turnaround(hero_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Concept_256_3view.png"), scale=3)
    if os.path.isfile(sword_path) and os.path.isfile(shield_path):
        prev_sheet = render_hero_full_sheet(
            hero_path, sword_path, shield_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Concept_256_Sheet.png"), scale=3
        )
        print(f"Rendered previews in {time.perf_counter() - t1:.2f}s:\n  - {prev_3}\n  - {prev_sheet}")
    else:
        print(f"Rendered preview in {time.perf_counter() - t1:.2f}s:\n  - {prev_3}")


if __name__ == "__main__":
    main()
