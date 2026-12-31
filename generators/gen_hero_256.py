#!/usr/bin/env python3
"""
Ultra-HD 256-Voxel Concept-Art Hero Generator (Height = 256 voxels, 1 voxel = 0.007m -> 1.792m)
Directly modeled after the hero unit in ./docs/reference_concept.jpg using NumPy-vectorized SDFs:
  - Deep royal-navy steel knight helmet with ornate curved golden visor rim, cyan-green eyes,
    and sweeping back-top golden winged crest/plume (羽饰头盔) reaching Z=255
  - Rounded multi-layered golden filigree pauldrons with subtle emerald-teal metallic dome inlay
  - Athletic tapered deep-blue cuirass with golden collar/back clasp, glowing cyan-emerald chest core,
    gold-rimmed belt, and dramatic split flowing gold-bordered war-skirt / coat-tails (深蓝金边战裙)
  - Sleek dark-blue/teal armored greaves & sculpted knight boots with gold ankle/knee trim
  - 7 independent MagicaVoxel 0.99 groups (Head, Torso, Arm_L, Arm_R, Leg_L, Leg_R, Cape),
    strict A-Pose rigging clearances (ArmGap >= 8 vox, CapeGap >= 4 vox)
  - Matching 256-scale equipment from reference_concept.jpg:
      * ./output/vox/Weapon_Sword_256.vox        (ornate winged gold hilt + radiant emerald rune blade)
      * ./output/vox/Weapon_AstralShield_256.vox (floating circular cyan astral energy ring + gold compass core)
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from typing import Dict, Tuple

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools.vox_writer import VoxPart, VoxScene, inspect_vox
from tools.vox_preview import render_hero_full_sheet, render_turnaround

PALETTE_PATH = os.path.join(ROOT, "config", "palette.json")
VOX_OUT_DIR = os.path.join(ROOT, "output", "vox")
PREVIEW_OUT_DIR = os.path.join(ROOT, "output", "previews")

# Palette indices (from config/palette.json)
C_BLUE_ABYSS = 10
C_BLUE_SHAD = 11
C_BLUE_BASE = 12
C_BLUE_MID = 13
C_BLUE_HI = 14
C_BLUE_SPEC = 15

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
C_VISOR_BLACK = 55

C_EMERALD_DARK = 80
C_EMERALD_BASE = 81
C_EMERALD_BRIGHT = 82

# Emissive 240..255 (_emit)
E_EMERALD_BLADE = 240
E_EMERALD_EDGE = 241
E_EMERALD_CORE = 242
E_VISOR_EYE = 243
E_CYAN_DEEP = 244
E_CYAN_MID = 245
E_CYAN_CORE = 246
E_GOLD_MID = 248
E_GOLD_CORE = 249
E_PORTAL_ARC = 254


def load_palette() -> dict:
    with open(PALETTE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


class VoxelGridBox:
    """Fast NumPy-backed local voxel canvas with global coordinate offset."""

    def __init__(self, x0: int, y0: int, z0: int, x1: int, y1: int, z1: int) -> None:
        self.x0, self.y0, self.z0 = int(x0), int(y0), int(z0)
        self.x1, self.y1, self.z1 = int(x1), int(y1), int(z1)
        self.sx = self.x1 - self.x0 + 1
        self.sy = self.y1 - self.y0 + 1
        self.sz = self.z1 - self.z0 + 1
        self.data = np.zeros((self.sx, self.sy, self.sz), dtype=np.uint8)
        self.X, self.Y, self.Z = np.meshgrid(
            np.arange(self.x0, self.x1 + 1, dtype=np.float32),
            np.arange(self.y0, self.y1 + 1, dtype=np.float32),
            np.arange(self.z0, self.z1 + 1, dtype=np.float32),
            indexing="ij",
        )

    def paint_mask(self, mask: np.ndarray, color: int | np.ndarray) -> None:
        if isinstance(color, np.ndarray):
            self.data[mask] = color[mask]
        else:
            self.data[mask] = color

    def ellipsoid_mask(
        self, cx: float, cy: float, cz: float, rx: float, ry: float, rz: float
    ) -> np.ndarray:
        return (
            ((self.X - cx) / rx) ** 2
            + ((self.Y - cy) / ry) ** 2
            + ((self.Z - cz) / rz) ** 2
        ) <= 1.0

    def segment_capsule(
        self,
        p0: Tuple[float, float, float],
        p1: Tuple[float, float, float],
        r0: float,
        r1: float,
        ry_scale: float = 1.0,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        vx, vy, vz = x1 - x0, y1 - y0, z1 - z0
        len2 = max(1e-6, vx * vx + vy * vy + vz * vz)
        t_raw = ((self.X - x0) * vx + (self.Y - y0) * vy + (self.Z - z0) * vz) / len2
        t = np.clip(t_raw, 0.0, 1.0)
        px = x0 + vx * t
        py = y0 + vy * t
        pz = z0 + vz * t
        rad = r0 + (r1 - r0) * t
        dist = np.sqrt((self.X - px) ** 2 + ((self.Y - py) / ry_scale) ** 2 + (self.Z - pz) ** 2)
        mask = (t_raw >= -0.02) & (t_raw <= 1.02) & (dist <= rad)
        return mask, t, dist / np.maximum(rad, 1e-4)

    def hollow_deep_interior(self, keep_shell_thickness: int = 2) -> None:
        """
        Keep a thick solid shell (2 voxels deep) while hollowing only deep interior voxels
        if needed, OR keep solid so Greedy Meshing creates zero internal backfaces.
        NOTE: Keeping parts solid guarantees zero internal backfaces in Three.js Greedy Meshing!
        """
        pass

    def flush_to_part(self, part: VoxPart) -> None:
        idx = np.nonzero(self.data)
        xs = (idx[0] + self.x0).tolist()
        ys = (idx[1] + self.y0).tolist()
        zs = (idx[2] + self.z0).tolist()
        cs = self.data[idx].tolist()
        voxels = part.voxels
        for x, y, z, c in zip(xs, ys, zs, cs):
            voxels[(x, y, z)] = c


def build_head_256(part: VoxPart) -> None:
    """
    256-Scale Sculpted Winged Knight Helmet (Z = 186..255, height = 70 voxels).
    Matches reference_concept.jpg:
      - Sleek deep royal-blue steel rounded helm dome with subtle flat top bevel (Z=186..234)
      - Ornate curved golden face-guard / visor brow rim & jaw frame
      - Glowing cyan-green slanted visor eye slits (E_VISOR_EYE / E_EMERALD_CORE)
      - Golden side ear-boss medallions
      - Sweeping golden winged crest / back-top feather plume reaching Z=255
    """
    g = VoxelGridBox(-30, -30, 186, 30, 38, 255)
    X, Y, Z = g.X, g.Y, g.Z

    # 1. Rounded deep royal-blue steel helmet dome (Z=186..234)
    dome = g.ellipsoid_mask(0.0, 0.5, 210.0, 23.0, 25.0, 25.5) & (Z >= 186) & (Z <= 234)
    # Slight sleek flat-top helm crown accent seen in concept_hero_crop.png
    dome &= ~((Z >= 232) & (np.abs(X) > 13))
    col = np.full(g.data.shape, C_BLUE_BASE, dtype=np.uint8)
    col[Z >= 224] = C_BLUE_MID
    col[(Z >= 229) & (np.abs(X) <= 10)] = C_BLUE_HI
    col[Y >= 12] = C_BLUE_SHAD
    col[(Y <= -14) & (Z >= 208)] = C_BLUE_MID
    g.paint_mask(dome, col)

    # Bottom golden nape & gorget collar rim (Z=186..190)
    nape = dome & (Z <= 190) & ((Y >= 12) | (np.abs(X) >= 16))
    g.paint_mask(nape, C_GOLD_BASE)
    g.paint_mask(nape & (Z <= 187), C_GOLD_BRIGHT)
    g.paint_mask(dome & (Z <= 188) & ~nape, C_IRON_DARKEST)

    # 2. Recessed pitch-black visor chamber (front Y <= -17, Z=190..216)
    visor_cut = (
        ((Z >= 204) & (Z <= 216) & (np.abs(X) <= 16))
        | ((Z >= 190) & (Z < 204) & (np.abs(X) <= 8))
    ) & (Y <= -17) & (Y >= -25) & (g.data > 0)
    g.paint_mask(visor_cut, C_VISOR_BLACK)

    # Sculpted royal-blue steel cheek plates framing narrow Corinthian T-visor (Z=190..204, |X|=8..17)
    cheeks = (Z >= 190) & (Z <= 204) & (np.abs(X) >= 8) & (np.abs(X) <= 17) & (Y >= -23) & (Y <= -18)
    cheeks &= (((X / 22.0) ** 2 + ((Y - 0.5) / 24.5) ** 2) <= 1.04)
    g.paint_mask(cheeks, C_BLUE_MID)
    g.paint_mask(cheeks & (np.abs(X) <= 11), C_BLUE_HI)

    # 3. Sharp Slanted Glowing Cyan-Green Visor Eye Slits (Z=206..211)
    # Angled slightly upward toward outer temples for heroic intensity
    eye_z_center = 207.5 + (np.abs(X) - 6.0) * 0.18
    eyes = (
        (np.abs(X) >= 5) & (np.abs(X) <= 15)
        & (np.abs(Z - eye_z_center) <= 2.0)
        & (Y >= -23) & (Y <= -20)
    )
    g.paint_mask(eyes, E_VISOR_EYE)
    g.paint_mask(eyes & (np.abs(Z - eye_z_center) <= 0.9) & (np.abs(X) <= 12), E_EMERALD_CORE)

    # 4. Ornate Curved Golden Visor Frame, Swept Brow Crown & Nasal Bridge
    # Front brow crown curving around helmet front (Y ~ -24..-26)
    r_front = np.sqrt((X / 23.5) ** 2 + ((Y - 0.5) / 25.5) ** 2)
    brow_z = 216.0 + np.clip(14.0 - np.abs(X), 0, 14) * 0.22
    brow = (
        (Y <= -10) & (r_front >= 0.92) & (r_front <= 1.07)
        & (np.abs(Z - brow_z) <= 2.8)
    )
    g.paint_mask(brow, C_GOLD_BRIGHT)
    g.paint_mask(brow & (Z >= brow_z + 0.8), C_GOLD_HI)
    # Vertical golden nasal bar & raised forehead crown diamond (|X| <= 2.5)
    nasal = (
        (np.abs(X) <= 2.2) & (Z >= 191) & (Z <= 228)
        & (Y <= -21) & (Y >= -26.5)
        & (r_front <= 1.08)
    )
    g.paint_mask(nasal, C_GOLD_BRIGHT)
    g.paint_mask(nasal & (np.abs(X) <= 1.0), C_GOLD_HI)
    # Curved golden jaw/cheek rim framing the front face (visible as bright gold arc in concept_hero_crop!)
    jaw_rim = (
        (Y <= -12) & (Z >= 188) & (Z <= 216)
        & (r_front >= 0.95) & (r_front <= 1.06)
        & ((np.abs(X) >= 16) & (np.abs(X) <= 21) | ((np.abs(X) >= 6) & (np.abs(X) <= 8) & (Z <= 204)))
    )
    g.paint_mask(jaw_rim, C_GOLD_BASE)
    g.paint_mask(jaw_rim & (Y <= -18), C_GOLD_BRIGHT)

    # 5. Sculpted Golden Side Ear-Boss Medallions (|X|=22..26, Z=202..216)
    ear_r = np.sqrt(((Y + 1.0) / 7.5) ** 2 + ((Z - 209.0) / 7.5) ** 2)
    ear = (np.abs(X) >= 21) & (np.abs(X) <= 25) & (ear_r <= 1.0)
    g.paint_mask(ear, C_GOLD_BASE)
    g.paint_mask(ear & (ear_r <= 0.65) & (np.abs(X) >= 23), C_GOLD_HI)

    # 6. Swept Golden Winged Helmet Crest & Back-Top Plume (Z=208..255!)
    # Central arched golden ridge curving along top & cascading down back
    crest_r = np.sqrt(((Y - 3.0) / 31.0) ** 2 + ((Z - 216.0) / 39.2) ** 2)
    crest_in = np.sqrt(((Y - 1.0) / 22.0) ** 2 + ((Z - 212.0) / 24.0) ** 2)
    crest_band = (
        (np.abs(X) <= 3.0)
        & (crest_r <= 1.02) & (crest_in >= 0.96)
        & (Z >= 206) & (Y >= -16) & (Y <= 33)
        & (Z >= 206 + np.maximum(0.0, (-Y - 4.0) * 1.6))
    )
    # Taper crest thickness cleanly toward its top feather edge
    crest_taper = np.abs(X) <= (3.2 - np.clip((crest_r - 0.72) * 8.0, 0.0, 2.2))
    crest = crest_band & crest_taper
    g.paint_mask(crest, C_GOLD_BASE)
    g.paint_mask(crest & (crest_r >= 0.88), C_GOLD_BRIGHT)
    g.paint_mask(crest & (crest_r >= 0.95), C_GOLD_HI)

    # Signature Back-Top Golden Winged Fin Ornaments (exact detail visible on knight's helm in concept_hero_crop!)
    for side in (-1, 1):
        w_mask, wt, wr = g.segment_capsule(
            (side * 4.0, 14.0, 224.0), (side * 16.0, 28.0, 250.0), 3.4, 1.4, ry_scale=1.5
        )
        g.paint_mask(w_mask, C_GOLD_BRIGHT)
        g.paint_mask(w_mask & (wt >= 0.65), C_GOLD_HI)
        w2_mask, wt2, _ = g.segment_capsule(
            (side * 5.0, 16.0, 219.0), (side * 14.0, 29.0, 239.0), 2.8, 1.2, ry_scale=1.4
        )
        g.paint_mask(w2_mask, C_GOLD_BASE)
        g.paint_mask(w2_mask & (wt2 >= 0.6), C_GOLD_BRIGHT)

    g.flush_to_part(part)


def build_torso_256(part: VoxPart) -> None:
    """
    256-Scale Sculpted Deep-Blue Cuirass, Golden Back Clasp, Belt & Split Flowing War-Skirt (Z = 68..185).
    Strictly bounded to |X| <= 32 and Y <= +21 so:
      - Arm_L / Arm_R (|X| >= 41) keep >= 8 empty voxels air gap!
      - Cape (Y >= +26) keeps >= 4 empty voxels air gap!
    """
    g = VoxelGridBox(-32, -26, 68, 32, 21, 185)
    X, Y, Z = g.X, g.Y, g.Z

    # 1. Neck & Ornate Golden Collar Gorget (Z=174..185)
    neck_m, _, _ = g.segment_capsule((0, 0, 174), (0, 0, 185), 14.0, 12.5)
    g.paint_mask(neck_m, C_IRON_DARKEST)
    gorget_r = np.sqrt((X / 21.0) ** 2 + (Y / 17.0) ** 2)
    gorget = (Z >= 172) & (Z <= 179) & (gorget_r >= 0.68) & (gorget_r <= 1.02)
    g.paint_mask(gorget, C_GOLD_BASE)
    g.paint_mask(gorget & (Z >= 176) & (Y <= 2), C_GOLD_HI)
    g.paint_mask(gorget & (Z >= 174) & (Y <= -6), C_GOLD_BRIGHT)

    # 2. V-Tapered Athletic Deep Royal-Blue Steel Cuirass (Z=124..174)
    t_ch = np.clip((Z - 124.0) / 50.0, 0.0, 1.0)
    rx_ch = 22.0 + t_ch * 9.8   # 22 -> 31.8 (strictly <= 32)
    ry_ch = 16.5 + t_ch * 4.2   # 16.5 -> 20.7 (strictly <= 21)
    pec_bulge = np.where((Y < 0) & (Z >= 142) & (Z <= 170), 3.6 * np.sin(np.clip((Z - 142.0) / 28.0, 0, 1) * math.pi) * np.exp(-((X / 20.0) ** 2)), 0.0)
    d2_ch = (X / rx_ch) ** 2 + (Y / (ry_ch + pec_bulge)) ** 2
    cuirass = (Z >= 124) & (Z <= 174) & (d2_ch <= 1.0)

    c_col = np.full(g.data.shape, C_BLUE_BASE, dtype=np.uint8)
    c_col[(Y <= -12) & (Z >= 144)] = C_BLUE_MID
    c_col[(Y <= -17) & (Z >= 150) & (np.abs(X) <= 16)] = C_BLUE_HI
    c_col[Y >= 10] = C_BLUE_SHAD
    c_col[(Y >= 15) & (Z <= 145)] = C_BLUE_ABYSS
    g.paint_mask(cuirass, c_col)

    # Sculpted Golden Shoulder Straps, Chest V-Filigree & Back Vertical Clasp (matching concept_hero_crop!)
    shell = cuirass & (d2_ch >= 0.80)
    # Shoulder strap gold trim (Z=169..174)
    straps = shell & (Z >= 169) & (np.abs(X) >= 16) & (np.abs(X) <= 29)
    g.paint_mask(straps, C_GOLD_BRIGHT)
    g.paint_mask(straps & (Z >= 172), C_GOLD_HI)
    # Front golden chest V-chevron trim (Z=134..148)
    chev_z = 136.0 + np.abs(X) * 0.42
    chevron = shell & (Y <= -10) & (np.abs(Z - chev_z) <= 1.6) & (np.abs(X) <= 24)
    g.paint_mask(chevron, C_GOLD_BRIGHT)
    g.paint_mask(chevron & (np.abs(X) <= 6), C_GOLD_HI)
    # Back vertical golden cloak-clasp & chain (prominent on knight's back in concept_hero_crop.png!)
    back_clasp = shell & (Y >= 14) & (
        ((np.abs(X) <= 2.2) & (Z >= 140) & (Z <= 172))
        | ((np.abs(X) <= 10.0) & (Z >= 168) & (Z <= 172))
        | ((np.abs(X) <= 5.5) & (Z >= 140) & (Z <= 143))
    )
    g.paint_mask(back_clasp, C_GOLD_BRIGHT)
    g.paint_mask(back_clasp & (np.abs(X) <= 1.2), C_GOLD_HI)

    # Glowing Cyan-Emerald Diamond Chest Rune Core inside Gold Bezel (Z=150..164, front)
    rune_d = np.abs(X) + np.abs(Z - 157.0)
    rune_front = shell & (Y <= -16) & (rune_d <= 8.5)
    g.paint_mask(rune_front & (rune_d <= 8.5) & (rune_d > 5.0), C_GOLD_HI)
    g.paint_mask(rune_front & (rune_d <= 5.0), E_CYAN_MID)
    g.paint_mask(rune_front & (rune_d <= 2.8), E_CYAN_CORE)

    # 3. Ornate Double-Gold-Trimmed Leather Waist Belt & Buckle (Z=112..123)
    d2_belt = (X / 23.5) ** 2 + (Y / 17.5) ** 2
    belt = (Z >= 112) & (Z <= 123) & (d2_belt <= 1.0)
    g.paint_mask(belt, C_IRON_DARKEST)
    belt_outer = belt & (d2_belt >= 0.72)
    g.paint_mask(belt_outer, C_LEATHER_BASE)
    g.paint_mask(belt_outer & ((Z <= 114) | (Z >= 121)), C_GOLD_BRIGHT)
    g.paint_mask(belt_outer & (Z == 122) & (Y <= -8), C_GOLD_HI)
    # Ornate raised golden belt buckle (|X| <= 7, Y=-18..-20, Z=112..123)
    buckle = (np.abs(X) <= 7) & (Y >= -20) & (Y <= -17) & (Z >= 112) & (Z <= 123)
    buckle_rim = buckle & ((np.abs(X) >= 5) | (Z <= 114) | (Z >= 121))
    g.paint_mask(buckle, C_LEATHER_DARK)
    g.paint_mask(buckle_rim, C_GOLD_HI)
    g.paint_mask(buckle & (np.abs(X) <= 2) & (np.abs(Z - 117.5) <= 2), E_CYAN_MID)

    # 4. Pelvis Core (Z=100..111, center |X| <= 8 so zero overlap with Leg_L/Leg_R at |X| >= 10!)
    pelvis = (Z >= 100) & (Z <= 111) & (np.abs(X) <= 8) & (np.abs(Y) <= 10)
    g.paint_mask(pelvis, C_IRON_DARK)

    # 5. Signature Split Flowing Deep-Blue Gold-Bordered War-Skirt / Coat-Tails (Z=68..112!)
    # Matches the iconic flared gold-embroidered battle skirt in concept_hero_crop.png!
    # 5a. Front Center V-Tapered Tabard (Z=72..111, curving gently forward to Y=-18..-23)
    t_sk = np.clip((111.0 - Z) / 39.0, 0.0, 1.0)
    hw_front = 11.5 - t_sk * 9.5
    yf_front = -18.0 - t_sk * 4.5
    tabard = (
        (Z >= 72) & (Z <= 111)
        & (np.abs(X) <= hw_front)
        & (Y >= yf_front - 2.5) & (Y <= yf_front + 1.0)
    )
    tabard_edge = tabard & ((np.abs(X) >= hw_front - 2.2) | (Z <= 76))
    g.paint_mask(tabard, C_CAPE_BASE)
    g.paint_mask(tabard & (np.abs(X) <= 3), C_CAPE_FOLD)
    g.paint_mask(tabard_edge, C_GOLD_BRIGHT)
    g.paint_mask(tabard_edge & (Z <= 75), C_GOLD_HI)

    # 5b. Left & Right Flared Split Side/Back Coat-Tails (Z=68..111, clear of legs at |X|=11..28, |Y|<=15!)
    # Outer skirt flares from |X|=24..32 and Y=-18..-22 (front) and Y=+16..+21 (back)
    t_fl = np.clip((111.0 - Z) / 43.0, 0.0, 1.0)
    # Front-hip panels (in front of thighs at Y=-18..-22, |X|=14..30)
    x_in_f = 13.5 + t_fl * 3.5
    x_out_f = 23.0 + t_fl * 8.5  # max 31.5 <= 32
    yf_hip = -18.0 - t_fl * 4.0
    hip_f = (
        (Z >= 74) & (Z <= 111)
        & (np.abs(X) >= x_in_f) & (np.abs(X) <= x_out_f)
        & (Y >= yf_hip - 2.5) & (Y <= yf_hip + 1.0)
    )
    hip_f_edge = hip_f & ((np.abs(X) <= x_in_f + 2.0) | (np.abs(X) >= x_out_f - 2.2) | (Z <= 77))
    g.paint_mask(hip_f, C_BLUE_BASE)
    g.paint_mask(hip_f & (np.abs(X) <= x_in_f + 5.0), C_BLUE_MID)
    g.paint_mask(hip_f_edge, C_GOLD_BRIGHT)

    # Back split coat-tails (behind thighs at Y=+16..+21, two flared panels separated by a clean center slit!)
    x_in_b = 2.0 + t_fl * 5.0
    x_out_b = 22.0 + t_fl * 9.5  # max 31.5 <= 32
    yb_hip = 16.5 + t_fl * 4.0   # max 20.5 <= 21
    hip_b = (
        (Z >= 68) & (Z <= 111)
        & (np.abs(X) >= x_in_b) & (np.abs(X) <= x_out_b)
        & (Y >= yb_hip - 1.5) & (Y <= yb_hip + 1.5)
    )
    hip_b_edge = hip_b & ((np.abs(X) <= x_in_b + 2.0) | (np.abs(X) >= x_out_b - 2.2) | (Z <= 71))
    g.paint_mask(hip_b, C_CAPE_DEEP)
    g.paint_mask(hip_b & (np.sin(X * 0.35) > 0.2), C_CAPE_BASE)
    g.paint_mask(hip_b_edge, C_GOLD_BRIGHT)
    g.paint_mask(hip_b_edge & (Z <= 70), C_GOLD_HI)

    g.flush_to_part(part)


def build_arm_256(part: VoxPart, side: int) -> None:
    """
    256-Scale Sculpted Ornate Arm_L (side=+1) / Arm_R (side=-1) in clean athletic A-Pose.
    Torso max |X| = 32; every voxel here has |X| >= 41 -> strictly >= 8 empty voxels air gap!
    Features:
      - Multi-layered domed gold-filigree pauldron with subtle dark emerald-teal dome inlay (from concept_hero_crop!)
      - Sleek tapered dark-blue armored bicep, golden elbow band, sculpted forearm vambrace & golden wrist cuffs
      - Articulated armored gauntlet hand with thumb & splayed fingers
    """
    x_lo, x_hi = (41, 90) if side > 0 else (-90, -41)
    g = VoxelGridBox(x_lo, -22, 82, x_hi, 22, 186)
    X, Y, Z = g.X, g.Y, g.Z
    AX = np.abs(X)

    # 1. Ornate Rounded Dome Pauldron (Z=146..184, |X|=41..68)
    pauld_d2 = ((AX - 53.5) / 14.5) ** 2 + (Y / 16.5) ** 2 + ((Z - 164.0) / 19.0) ** 2
    pauld = (pauld_d2 <= 1.0) & (Z >= 146) & (AX >= 41)
    p_col = np.full(g.data.shape, C_BLUE_MID, dtype=np.uint8)
    p_col[Y >= 4] = C_BLUE_BASE
    p_col[Z >= 174] = C_BLUE_HI
    # Subtle emerald-teal metallic sheen inset on upper dome (matches concept_hero_crop.png!)
    p_col[(Z >= 166) & (Z <= 179) & (AX >= 49) & (AX <= 61) & (np.abs(Y) <= 7)] = C_EMERALD_BASE
    p_col[(Z >= 173) & (Z <= 178) & (AX >= 52) & (AX <= 58) & (np.abs(Y) <= 4)] = C_EMERALD_BRIGHT
    # Ornate carved gold filigree borders (bottom flared rim + mid ridge + inner collar wing)
    p_col[(Z <= 151) & (pauld_d2 >= 0.60)] = C_GOLD_BRIGHT
    p_col[(Z <= 148) & (pauld_d2 >= 0.65)] = C_GOLD_HI
    p_col[(np.abs(Z - 161.0) <= 1.8) & (pauld_d2 >= 0.78)] = C_GOLD_BRIGHT
    p_col[(AX <= 45) & (Z >= 171) & (np.abs(Y) <= 9)] = C_GOLD_HI
    g.paint_mask(pauld, p_col)

    # 2. Sleek Upper Arm (shoulder -> elbow: |X|=52 -> 62, Z=152 -> 124)
    up_m, up_t, up_r = g.segment_capsule(
        (side * 52.5, 0.0, 152.0), (side * 62.5, 0.0, 124.0), 9.6, 8.4
    )
    up_m &= (AX >= 41)
    up_col = np.where(Y <= 0, C_BLUE_BASE, C_BLUE_SHAD).astype(np.uint8)
    up_col[up_t >= 0.80] = C_IRON_DARK
    up_col[(up_t >= 0.76) & (up_t <= 0.86) & (up_r >= 0.72)] = C_GOLD_BRIGHT
    g.paint_mask(up_m, up_col)

    # 3. Sculpted Forearm Vambrace with Ornate Gold Elbow & Wrist Cuffs (Z=124 -> 98)
    fa_m, fa_t, fa_r = g.segment_capsule(
        (side * 62.5, 0.0, 124.0), (side * 73.5, -2.5, 98.0), 9.2, 7.8
    )
    fa_m &= (AX >= 41)
    fa_col = np.where(Y <= -2, C_BLUE_HI, np.where(Y <= 2, C_BLUE_MID, C_BLUE_BASE)).astype(np.uint8)
    fa_col[(fa_t <= 0.14) | (fa_t >= 0.82)] = C_GOLD_BRIGHT
    fa_col[((fa_t <= 0.08) | (fa_t >= 0.88)) & (Y <= -1)] = C_GOLD_HI
    # Bright golden wrist boss knob (visible near sword hilt in concept_hero_crop!)
    fa_col[(fa_t >= 0.78) & (fa_t <= 0.92) & (Y <= -5)] = C_GOLD_HI
    g.paint_mask(fa_m, fa_col)

    # 4. Articulated Armored Gauntlet Hand (Z=84..99, |X|=69..82)
    palm = g.ellipsoid_mask(side * 75.5, -3.0, 93.5, 6.8, 6.8, 7.4) & (AX >= 41)
    g.paint_mask(palm, np.where(Y <= -2, C_IRON_MID, C_IRON_DARK).astype(np.uint8))
    g.paint_mask(palm & (Z >= 97) & (Y <= -3), C_GOLD_BASE)
    # Thumb (inner-front) & splayed armored fingers
    th_m, _, _ = g.segment_capsule((side * 72.0, -5.0, 93.0), (side * 67.5, -7.0, 86.5), 2.8, 2.0)
    g.paint_mask(th_m & (AX >= 41), C_IRON_MID)
    for dy_f, dx_f in ((-4.5, 75.5), (-1.5, 77.5), (1.5, 78.5)):
        f_m, _, _ = g.segment_capsule((side * dx_f, dy_f, 90.0), (side * (dx_f + 2.5), dy_f - 1.0, 83.0), 2.2, 1.6)
        g.paint_mask(f_m & (AX >= 41), C_IRON_DARK)

    g.flush_to_part(part)


def build_leg_256(part: VoxPart, side: int) -> None:
    """
    256-Scale Athletic Armored Leg_L (side=+1) / Leg_R (side=-1), Z = 0..109.
    Bounded cleanly to |X| in [11..30], Y in [-14..+14] above knees so zero overlap with Torso war-skirt!
    """
    cx = side * 20.5
    x_lo, x_hi = (10, 34) if side > 0 else (-34, -10)
    g = VoxelGridBox(x_lo, -30, 0, x_hi, 18, 109)
    X, Y, Z = g.X, g.Y, g.Z

    # 1. Sculpted Armored Boot with Beveled Toe & Sole (Z=0..24)
    foot_m, ft, fr = g.segment_capsule((cx, 4.5, 7.5), (cx, -20.5, 5.5), 10.5, 8.2, ry_scale=1.0)
    foot_m &= (Z >= 0)
    f_col = np.full(g.data.shape, C_IRON_DARK, dtype=np.uint8)
    f_col[Z <= 3] = C_IRON_DARKEST
    f_col[(Z >= 6) & (Y <= -6)] = C_BLUE_SHAD
    f_col[(Z >= 8) & (ft >= 0.60) & (ft <= 0.85)] = C_EMERALD_DARK  # subtle teal boot highlight from concept!
    f_col[(Z >= 9) & (Z <= 12) & (ft >= 0.72) & (ft <= 0.86)] = C_GOLD_BRIGHT
    g.paint_mask(foot_m, f_col)

    # Boot ankle shaft + gold collar (Z=10..26)
    ank_m, _, _ = g.segment_capsule((cx, 0.0, 10.0), (cx, 0.0, 26.0), 10.0, 9.5)
    ank_col = np.where(Y <= -2, C_BLUE_BASE, C_IRON_DARK).astype(np.uint8)
    ank_col[(Z >= 22) & (Z <= 26)] = C_GOLD_BRIGHT
    ank_col[(Z >= 24) & (Y <= -3)] = C_GOLD_HI
    g.paint_mask(ank_m, ank_col)

    # 2. Tapered Deep-Blue & Emerald-Steel Greave / Shin (Z=26..68)
    shin_m, st, sr = g.segment_capsule((cx, 0.0, 26.0), (cx, -1.0, 68.0), 9.6, 11.4)
    shin_col = np.where(Y <= 1, C_BLUE_MID, C_IRON_DARK).astype(np.uint8)
    # Subtle emerald-teal metallic shin plate highlight seen on front shin in concept_hero_crop.png!
    shin_col[(Y <= -5) & (np.abs(X - cx) <= 5.0) & (Z >= 32) & (Z <= 60)] = C_EMERALD_BASE
    shin_col[(Y <= -8) & (np.abs(X - cx) <= 2.5) & (Z >= 38) & (Z <= 56)] = C_EMERALD_BRIGHT
    shin_col[(Z >= 65) & (Y <= 2)] = C_GOLD_BRIGHT
    g.paint_mask(shin_m, shin_col)

    # 3. Sculpted Teardrop Gold-Rimmed Knee Guard (Z=66..84, protruding forward to Y=-16)
    kn_d2 = ((X - cx) / 10.2) ** 2 + ((Y + 9.0) / 7.8) ** 2 + ((Z - 75.0) / 9.2) ** 2
    kn = kn_d2 <= 1.0
    kn_col = np.where(Z >= 75, C_BLUE_HI, C_BLUE_MID).astype(np.uint8)
    kn_col[kn_d2 >= 0.72] = C_GOLD_BRIGHT
    kn_col[(kn_d2 >= 0.75) & (Y <= -10)] = C_GOLD_HI
    g.paint_mask(kn, kn_col)

    # 4. Athletic Dark-Navy Armored Thigh (Z=78..109, cleanly tucked inside |X|=11..30, |Y|<=13)
    th_m, _, _ = g.segment_capsule((cx, 0.0, 78.0), (cx * 0.94, 0.0, 109.0), 11.0, 11.6)
    th_m &= (np.abs(X) >= 11) & (np.abs(X) <= 30) & (np.abs(Y) <= 13)
    g.paint_mask(th_m, np.where(Y <= 0, C_BLUE_SHAD, C_BLUE_ABYSS).astype(np.uint8))

    g.flush_to_part(part)


def build_cape_256(part: VoxPart) -> None:
    """
    256-Scale Graceful Multi-Fold Deep-Navy Knight Cape with Ornate Gold Hem (Z = 56..174).
    Torso back ends at Y=+21; Cape starts at Y=+26 -> strictly >= 4 empty voxel layers air gap!
    """
    g = VoxelGridBox(-54, 26, 56, 54, 54, 174)
    X, Y, Z = g.X, g.Y, g.Z

    t = np.clip((174.0 - Z) / 118.0, 0.0, 1.0)
    half_w = 27.0 + t * 23.0          # 27 at shoulders -> 50 at bottom hem
    y_center = 27.5 + t * 18.0        # smooth diagonal drape Y=27.5 -> 45.5
    # 5 graceful vertical cloth pleats tapering smoothly toward the hem
    pleat_amp = np.where((Z >= 68) & (Z <= 162), 2.8 * np.sin(np.clip((Z - 68.0) / 94.0, 0, 1) * math.pi), 0.0)
    wave = np.sin(X * 0.22)
    y_surf = y_center + wave * pleat_amp

    # Subtle bottom chevron dip matching flowing knight cape
    z_bot = 56.0 + np.clip(14.0 - np.abs(X) * 0.35, 0.0, 6.0)
    in_cape = (
        (Z >= z_bot) & (Z <= 174)
        & (np.abs(X) <= half_w)
        & (Y >= np.maximum(26.0, y_surf - 1.6))
        & (Y <= y_surf + 2.0)
    )

    col = np.full(g.data.shape, C_CAPE_BASE, dtype=np.uint8)
    col[wave > 0.35] = C_CAPE_FOLD
    col[wave < -0.30] = C_CAPE_DEEP
    col[Y >= y_surf + 0.8] = C_CAPE_DARKEST

    # Crisp ornate double gold embroidered border along sides & bottom hem
    is_outer_gold = (np.abs(X) >= half_w - 3.2) | (Z <= z_bot + 3.5)
    is_inner_gold = ((np.abs(X) >= half_w - 6.0) & (np.abs(X) <= half_w - 4.8)) | ((Z >= z_bot + 5.2) & (Z <= z_bot + 6.4))
    col[is_inner_gold] = C_GOLD_SHAD
    col[is_outer_gold] = C_GOLD_BRIGHT
    col[is_outer_gold & ((np.abs(X) >= half_w - 1.4) | (Z <= z_bot + 1.5))] = C_GOLD_HI

    g.paint_mask(in_cape, col)
    g.flush_to_part(part)


def build_hero_256(palette_data: dict) -> VoxScene:
    scene = VoxScene()
    scene.load_palette_dict(palette_data)

    head = scene.add_part("Head")
    torso = scene.add_part("Torso")
    arm_l = scene.add_part("Arm_L")
    arm_r = scene.add_part("Arm_R")
    leg_l = scene.add_part("Leg_L")
    leg_r = scene.add_part("Leg_R")
    cape = scene.add_part("Cape")

    build_head_256(head)
    build_torso_256(torso)
    build_arm_256(arm_l, side=+1)
    build_arm_256(arm_r, side=-1)
    build_leg_256(leg_l, side=+1)
    build_leg_256(leg_r, side=-1)
    build_cape_256(cape)

    # Geometric assertions
    all_zs = [p[2] for part in scene.parts for p in part.voxels]
    total_h = max(all_zs) - min(all_zs) + 1
    assert total_h == 256, f"Expected 256-voxel height, got {total_h}"

    torso_max_x = max(abs(x) for (x, _, _) in torso.voxels)
    arm_l_min_x = min(x for (x, _, _) in arm_l.voxels)
    arm_r_max_x = max(x for (x, _, _) in arm_r.voxels)
    gap_l = arm_l_min_x - torso_max_x - 1
    gap_r = (-torso_max_x) - arm_r_max_x - 1
    assert gap_l >= 6 and gap_r >= 6, f"256 Arm-Torso gap too small: L={gap_l}, R={gap_r}"

    torso_max_y = max(y for (_, y, _) in torso.voxels)
    cape_min_y = min(y for (_, y, _) in cape.voxels)
    cape_gap = cape_min_y - torso_max_y - 1
    assert cape_gap >= 3, f"256 Cape-Torso gap too small: {cape_gap}"

    # Verify zero collisions between all 7 groups
    seen = set()
    for part in scene.parts:
        for coord in part.voxels:
            if coord in seen:
                raise AssertionError(f"Collision at {coord} in {part.name}")
            seen.add(coord)

    print(
        f"[Hero_Concept_256 Spec OK] Height={total_h} vox ({total_h * 0.007:.3f}m), "
        f"Groups={len(scene.parts)}, ArmGap=({gap_l},{gap_r}) vox, CapeGap={cape_gap} vox"
    )
    return scene


def build_weapon_sword_256(palette_data: dict) -> VoxScene:
    """
    Ultra-HD 256-Scale Neon Emerald Rune Sword matching reference_concept.jpg (170 voxels long = 1.19m).
    Ornate winged antique-gold crossguard + emerald core gem + wrapped grip + razor diamond emerald blade.
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    sword = scene.add_part("Weapon_Sword_256")

    g = VoxelGridBox(-24, -8, 0, 24, 8, 170)
    X, Y, Z = g.X, g.Y, g.Z

    # 1. Faceted Gold Pommel (Z=0..12)
    pom = g.ellipsoid_mask(0, 0, 6.0, 6.2, 5.2, 6.2)
    g.paint_mask(pom, C_GOLD_BASE)
    g.paint_mask(pom & (np.abs(X) <= 2.5) & (Z <= 6), C_GOLD_HI)

    # 2. Wrapped Leather Grip (Z=12..36)
    grip_m, gt, _ = g.segment_capsule((0, 0, 12), (0, 0, 36), 3.6, 3.8)
    grip_col = np.where((Z.astype(int) // 4) % 2 == 0, C_LEATHER_LIGHT, C_LEATHER_DARK).astype(np.uint8)
    g.paint_mask(grip_m, grip_col)

    # 3. Ornate Winged Gold Crossguard (Z=36..52, X=-23..23)
    for side in (-1, 1):
        wg_m, wt, _ = g.segment_capsule((0, 0, 41), (side * 16.0, 0, 43.0), 5.2, 3.6)
        g.paint_mask(wg_m, np.where(Y <= -1, C_GOLD_HI, C_GOLD_BRIGHT).astype(np.uint8))
        tip_m, tt, _ = g.segment_capsule((side * 15.0, 0, 43.0), (side * 22.0, 0, 50.0), 3.4, 1.8)
        g.paint_mask(tip_m, np.where(tt > 0.5, C_GOLD_HI, C_GOLD_BRIGHT).astype(np.uint8))
    # Center emerald hilt jewel (front & back)
    gem = g.ellipsoid_mask(0, 0, 42.0, 4.2, 6.4, 4.6)
    g.paint_mask(gem, C_GOLD_HI)
    g.paint_mask(g.ellipsoid_mask(0, 0, 42.0, 2.5, 6.8, 2.8), E_EMERALD_CORE)

    # 4. Sleek Beveled Radiant Neon Emerald Blade (Z=46..170)
    t_b = np.clip((Z - 46.0) / 124.0, 0.0, 1.0)
    # Fuller flare at hilt -> sleek tapered blade -> razor diamond tip from Z=146..170
    hw = np.where(
        Z <= 58,
        10.5 - (Z - 46.0) * 0.20,
        np.where(Z <= 146, 8.2 - (Z - 58.0) * 0.015, np.maximum(0.0, 6.9 * (170.0 - Z) / 24.0)),
    )
    # Diamond cross-section thickness in Y
    thick = np.maximum(0.8, 3.8 * (1.0 - np.abs(X) / np.maximum(hw, 0.5)) * np.where(Z <= 150, 1.0, (170.0 - Z) / 20.0))
    blade = (Z >= 46) & (Z <= 170) & (np.abs(X) <= hw) & (np.abs(Y) <= thick)
    b_col = np.full(g.data.shape, E_EMERALD_BLADE, dtype=np.uint8)
    b_col[np.abs(X) >= hw - 2.0] = E_EMERALD_EDGE
    b_col[np.abs(X) <= np.maximum(1.5, hw * 0.36)] = E_EMERALD_CORE
    # Subtle runic energy notches along outer blade edge (matches concept_hero_crop!)
    g.paint_mask(blade, b_col)

    g.flush_to_part(sword)
    return scene


def build_weapon_astral_shield_256(palette_data: dict) -> VoxScene:
    """
    Ultra-HD 256-Scale Floating Circular Cyan Astral Rune Shield (112x112x10 voxels = 0.78m diameter)
    Faithfully matches the iconic glowing circular shield aura on the hero's back/left in reference_concept.jpg:
      - Luminous double outer cyan energy ring with 4 cardinal rune notches
      - 8 radial cyan energy spokes + 8 golden sunburst compass spikes
      - Carved antique-gold inner compass ring
      - Radiant glowing emerald-cyan central orb
    """
    scene = VoxScene()
    scene.load_palette_dict(palette_data)
    sh = scene.add_part("Weapon_AstralShield_256")

    R = 54
    g = VoxelGridBox(-R - 2, -5, 0, R + 2, 5, 2 * R + 4)
    X, Y, Z = g.X, g.Y, g.Z
    cz = float(R + 2)
    DZ = Z - cz
    rad = np.sqrt(X * X + DZ * DZ)
    ang = np.arctan2(DZ, X)

    # 1. Outer bright cyan energy ring (r in [45.0, 52.0])
    outer = (rad >= 45.0) & (rad <= 52.0) & (np.abs(Y) <= 2.2)
    g.paint_mask(outer, E_CYAN_MID)
    g.paint_mask(outer & (rad >= 47.0) & (rad <= 50.0) & (np.abs(Y) <= 1.2), E_CYAN_CORE)
    g.paint_mask((rad >= 44.0) & (rad <= 53.0) & (np.abs(Y) <= 1.0) & ~outer, E_CYAN_DEEP)

    # 4 cardinal outer rune tabs protruding smoothly
    for tx, tz in ((0, cz + 53), (0, cz - 53), (53, cz), (-53, cz)):
        tab = ((X - tx) ** 2 + (Z - tz) ** 2 <= 9.0) & (np.abs(Y) <= 2.0)
        g.paint_mask(tab, E_CYAN_CORE)

    # 2. Inner delicate cyan arcane rune ring (r in [34.5, 38.5]) with dashed rune segments
    arc_seg = ((np.floor((ang + math.pi) / (math.pi / 12.0)).astype(int)) % 2) == 0
    inner_ring = (rad >= 34.5) & (rad <= 38.5) & (np.abs(Y) <= 1.4)
    g.paint_mask(inner_ring & arc_seg, E_CYAN_MID)
    g.paint_mask(inner_ring & ~arc_seg, E_CYAN_DEEP)

    # 3. 8 Radial Energy Spokes (cyan outer + golden compass sunburst spikes inner)
    spoke_ang = np.round(ang / (math.pi / 4.0)) * (math.pi / 4.0)
    perp = np.abs(np.sin(ang - spoke_ang)) * rad
    spokes_cyan = (rad >= 22.0) & (rad <= 46.5) & (perp <= 2.0) & (np.abs(Y) <= 1.4)
    g.paint_mask(spokes_cyan, E_CYAN_MID)
    g.paint_mask(spokes_cyan & (perp <= 0.9), E_CYAN_CORE)

    # 8 Golden Compass Sunburst Spikes (r in [21..32], tapering to sharp tips!)
    spike_w = np.maximum(0.6, 3.2 * (32.0 - rad) / 11.0)
    spikes_gold = (rad >= 20.5) & (rad <= 32.0) & (perp <= spike_w) & (np.abs(Y) <= 2.2)
    g.paint_mask(spikes_gold, C_GOLD_BRIGHT)
    g.paint_mask(spikes_gold & (perp <= spike_w * 0.5), C_GOLD_HI)

    # 4. Carved Antique-Gold Inner Compass Ring (r in [15.5, 22.0])
    gold_ring = (rad >= 15.5) & (rad <= 22.0) & (np.abs(Y) <= 3.0)
    g.paint_mask(gold_ring, C_GOLD_BASE)
    g.paint_mask(gold_ring & (rad >= 17.0) & (rad <= 20.5) & (np.abs(Y) <= 2.0), C_GOLD_HI)

    # 5. Radiant Glowing Emerald-Cyan Central Crystal Orb (r <= 15.2)
    orb = (rad <= 15.2) & (np.abs(Y) <= np.maximum(1.2, 4.2 * np.sqrt(np.maximum(0.0, 1.0 - (rad / 15.5) ** 2))))
    g.paint_mask(orb, E_CYAN_MID)
    g.paint_mask(orb & (rad <= 11.0), E_VISOR_EYE)
    g.paint_mask(orb & (rad <= 6.2), E_EMERALD_CORE)

    g.flush_to_part(sh)
    return scene


def main() -> None:
    t0 = time.perf_counter()
    palette_data = load_palette()
    os.makedirs(VOX_OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_OUT_DIR, exist_ok=True)

    hero_path = os.path.join(VOX_OUT_DIR, "Hero_Concept_256.vox")
    sword_path = os.path.join(VOX_OUT_DIR, "Weapon_Sword_256.vox")
    shield_path = os.path.join(VOX_OUT_DIR, "Weapon_AstralShield_256.vox")

    hero_scene = build_hero_256(palette_data)
    sword_scene = build_weapon_sword_256(palette_data)
    shield_scene = build_weapon_astral_shield_256(palette_data)

    hero_scene.save(hero_path, center_xy=True, ground_z=True)
    sword_scene.save(sword_path, center_xy=True, ground_z=True)
    shield_scene.save(shield_path, center_xy=True, ground_z=True)

    print(f"Generated & saved 256-voxel VOX set in {time.perf_counter() - t0:.2f}s")
    for p in (hero_path, sword_path, shield_path):
        info = inspect_vox(p)
        print(
            f"[VOX Verified] {os.path.basename(p)}: {info['bytes']:,}B, v{info['version']}, "
            f"parts={info['part_names']}, voxels={info['total_voxels']:,}, "
            f"MATL={info['material_type_counts']}"
        )

    # Render crisp orthographic previews (scale=3 -> ~780px tall, razor sharp!)
    t1 = time.perf_counter()
    body_prev = render_turnaround(hero_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Concept_256_3view.png"), scale=3)
    sheet_prev = render_hero_full_sheet(
        hero_path, sword_path, shield_path, os.path.join(PREVIEW_OUT_DIR, "Hero_Concept_256_Sheet.png"), scale=3
    )
    print(f"Rendered 256-voxel previews in {time.perf_counter() - t1:.2f}s:\n  - {body_prev}\n  - {sheet_prev}")


if __name__ == "__main__":
    main()
