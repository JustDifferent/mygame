#!/usr/bin/env python3
"""
Generate Unity URP-ready 256x1 palette PNG textures and a visual swatch card
from assets/palette/palette.json using only Python's standard library (zlib + struct).

Outputs:
  - assets/palette/palette_albedo.png      (256x1 RGBA, sRGB BaseMap & MagicaVoxel compatible)
  - assets/palette/palette_emission.png    (256x1 RGBA, Emission Color Mask; scale in Unity URP HDR)
  - assets/palette/palette_metallic.png    (256x1 RGBA, R=Metallic, A=Smoothness=1-Roughness for Unity URP Lit)
  - assets/palette/palette_swatch.png      (visual reference grid 512x160)
"""

import json
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PALETTE_DIR = os.path.join(ROOT, "assets", "palette")
PALETTE_JSON = os.path.join(PALETTE_DIR, "palette.json")


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def write_png(path: str, width: int, height: int, rgba_rows: list[bytes]):
    """Write an uncompressed-filter RGBA PNG with zero external dependencies."""
    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        chunk = chunk_type + data
        crc = zlib.crc32(chunk) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + row for row in rgba_rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    png = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", zlib.compress(raw, level=9))
        + png_chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)


def main():
    with open(PALETTE_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Ensure asset folders exist
    for sub in ["palette", "env", "arch", "props", "chars", "vfx", "ui"]:
        os.makedirs(os.path.join(ROOT, "assets", sub), exist_ok=True)

    albedo = bytearray(256 * 4)
    emission = bytearray(256 * 4)
    metallic_smooth = bytearray(256 * 4)

    # Default unused slots: neutral dark transparent-safe fallback
    for i in range(256):
        albedo[i * 4 : i * 4 + 4] = bytes([22, 26, 43, 255])
        emission[i * 4 : i * 4 + 4] = bytes([0, 0, 0, 255])
        metallic_smooth[i * 4 : i * 4 + 4] = bytes([0, 0, 0, 51])  # smooth 0.2

    by_index = {}
    for c in data["colors"]:
        idx = int(c["index"])
        if not (1 <= idx <= 255):
            continue
        by_index[idx] = c
        r, g, b = hex_to_rgb(c["hex"])
        pos = (idx - 1) * 4

        # Albedo
        albedo[pos : pos + 4] = bytes([r, g, b, 255])

        # Emission (normalized to max emissive 5.2 -> scale by ~5.0 in Unity URP Emission HDR color)
        em = float(c.get("emissive", 0.0))
        if em > 0.0:
            scale = min(1.0, em / 5.2)
            er = max(1, min(255, int(round(r * scale))))
            eg = max(1, min(255, int(round(g * scale))))
            eb = max(1, min(255, int(round(b * scale))))
            emission[pos : pos + 4] = bytes([er, eg, eb, 255])
        else:
            emission[pos : pos + 4] = bytes([0, 0, 0, 255])

        # Unity URP MetallicGlossMap: R = Metallic, A = Smoothness (1 - roughness)
        met = max(0, min(255, int(round(float(c.get("metallic", 0.0)) * 255))))
        smooth = max(0, min(255, int(round((1.0 - float(c.get("roughness", 0.8))) * 255))))
        metallic_smooth[pos : pos + 4] = bytes([met, 0, 0, smooth])

    write_png(os.path.join(PALETTE_DIR, "palette_albedo.png"), 256, 1, [bytes(albedo)])
    write_png(os.path.join(PALETTE_DIR, "palette_emission.png"), 256, 1, [bytes(emission)])
    write_png(os.path.join(PALETTE_DIR, "palette_metallic.png"), 256, 1, [bytes(metallic_smooth)])

    # Generate visual swatch grid (8 cols x 8 rows = 64 cells, each 64x40 px -> 512x320)
    cols, rows_n = 8, 8
    cw, ch = 64, 40
    sw, sh = cols * cw, rows_n * ch
    swatch_rows = []
    for py in range(sh):
        row = bytearray(sw * 4)
        gy = py // ch
        ly = py % ch
        for px in range(sw):
            gx = px // cw
            lx = px % cw
            idx = gy * cols + gx + 1
            if lx < 2 or lx >= cw - 2 or ly < 2 or ly >= ch - 2:
                col = (11, 15, 38, 255)
            elif idx in by_index:
                c = by_index[idx]
                r, g, b = hex_to_rgb(c["hex"])
                # Bottom bar indicates emissive (cyan-white dot) or metallic
                if ly >= ch - 6 and float(c.get("emissive", 0.0)) > 0.0:
                    col = (255, 255, 255, 255)
                else:
                    col = (r, g, b, 255)
            else:
                col = (20, 24, 38, 255)
            row[px * 4 : px * 4 + 4] = bytes(col)
        swatch_rows.append(bytes(row))

    write_png(os.path.join(PALETTE_DIR, "palette_swatch.png"), sw, sh, swatch_rows)
    print(f"Generated 4 palette PNGs in {PALETTE_DIR} ({len(by_index)} defined colors).")


if __name__ == "__main__":
    main()
