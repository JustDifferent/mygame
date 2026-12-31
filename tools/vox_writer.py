#!/usr/bin/env python3
"""
Pure Python standard-library MagicaVoxel 0.99 (.vox, version 150) writer & verifier.
Zero third-party dependencies (uses only struct, dataclasses, json, os).

Supported chunks:
  - MAIN
  - SIZE  (per-part bounding dimensions, Z-up, max 256 per axis)
  - XYZI  (per-part 1-based voxel list)
  - nTRN  (root transform + named per-part transform nodes with exact _t placement)
  - nGRP  (root group node containing all parts)
  - nSHP  (shape node linking each named transform to its model_id)
  - RGBA  (256-entry palette, with MagicaVoxel's 1-based index offset: slot i-1 -> color i)
  - MATL  (MagicaVoxel 0.99 PBR material dicts: _diffuse, _metal, _emit, _glass)

Coordinate convention:
  - Input voxels use MagicaVoxel Z-up convention: (x=right, y=depth/back, z=up).
  - Each named part is tightly bounded into its own SIZE/XYZI chunk and placed back
    at its exact global position via nTRN _t = (min + size // 2), so MagicaVoxel 0.99.x
    and Blender .vox importers reconstruct every part cleanly in place as separate objects.
"""

from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


RGBA = Tuple[int, int, int, int]
VoxelCoord = Tuple[int, int, int]


def _pack_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<i", len(raw)) + raw


def _pack_dict(mapping: Dict[str, str]) -> bytes:
    parts = [struct.pack("<i", len(mapping))]
    for k, v in mapping.items():
        parts.append(_pack_string(str(k)))
        parts.append(_pack_string(str(v)))
    return b"".join(parts)


def _pack_chunk(chunk_id: str, content: bytes, children: bytes = b"") -> bytes:
    cid = chunk_id.encode("ascii")
    if len(cid) != 4:
        raise ValueError(f"Chunk ID must be 4 ASCII chars, got {chunk_id!r}")
    return cid + struct.pack("<ii", len(content), len(children)) + content + children


@dataclass
class VoxMaterial:
    """MagicaVoxel 0.99 MATL definition for a 1-based palette index (1..255)."""

    index: int
    mat_type: str = "_diffuse"  # _diffuse | _metal | _emit | _glass
    weight: float = 0.0
    rough: float = 0.8
    spec: float = 0.2
    ior: float = 0.3
    metal: Optional[float] = None
    emit: Optional[float] = None
    flux: Optional[float] = None
    ldr: Optional[float] = None
    extra: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, str]:
        props: Dict[str, str] = {
            "_type": self.mat_type,
            "_weight": f"{self.weight:.3f}".rstrip("0").rstrip(".") or "0",
            "_rough": f"{self.rough:.3f}".rstrip("0").rstrip(".") or "0",
            "_spec": f"{self.spec:.3f}".rstrip("0").rstrip(".") or "0",
            "_ior": f"{self.ior:.3f}".rstrip("0").rstrip(".") or "0",
        }
        if self.mat_type == "_metal":
            m_val = self.weight if self.metal is None else self.metal
            props["_metal"] = f"{m_val:.3f}".rstrip("0").rstrip(".") or "0"
        elif self.mat_type == "_emit":
            e_val = self.weight if self.emit is None else self.emit
            props["_emit"] = f"{e_val:.3f}".rstrip("0").rstrip(".") or "0"
            if self.flux is not None:
                props["_flux"] = f"{self.flux:.3f}".rstrip("0").rstrip(".") or "1"
            if self.ldr is not None:
                props["_ldr"] = f"{self.ldr:.3f}".rstrip("0").rstrip(".") or "0"
        for k, v in self.extra.items():
            props[str(k)] = str(v)
        return props


@dataclass
class VoxPart:
    """A single named voxel part (exported as an independent nTRN + nSHP + SIZE/XYZI)."""

    name: str
    voxels: Dict[VoxelCoord, int] = field(default_factory=dict)
    layer_id: int = 0
    hidden: bool = False

    def set(self, x: int, y: int, z: int, color_index: int) -> None:
        if color_index <= 0:
            self.voxels.pop((int(x), int(y), int(z)), None)
        else:
            if not (1 <= color_index <= 255):
                raise ValueError(f"MagicaVoxel color index must be 1..255, got {color_index}")
            self.voxels[(int(x), int(y), int(z))] = int(color_index)

    def fill_box(
        self,
        x0: int,
        y0: int,
        z0: int,
        x1: int,
        y1: int,
        z1: int,
        color_index: int,
    ) -> None:
        xa, xb = (x0, x1) if x0 <= x1 else (x1, x0)
        ya, yb = (y0, y1) if y0 <= y1 else (y1, y0)
        za, zb = (z0, z1) if z0 <= z1 else (z1, z0)
        for x in range(xa, xb + 1):
            for y in range(ya, yb + 1):
                for z in range(za, zb + 1):
                    self.set(x, y, z, color_index)

    def bounds(self) -> Optional[Tuple[int, int, int, int, int, int]]:
        if not self.voxels:
            return None
        xs = [p[0] for p in self.voxels]
        ys = [p[1] for p in self.voxels]
        zs = [p[2] for p in self.voxels]
        return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


class VoxScene:
    """Container for multi-part MagicaVoxel 0.99 scenes with palette and MATL chunks."""

    def __init__(self) -> None:
        self.parts: List[VoxPart] = []
        # 1-based palette index (1..255) -> (r, g, b, a)
        self.palette: Dict[int, RGBA] = {}
        self.materials: Dict[int, VoxMaterial] = {}

    def add_part(self, name: str, layer_id: int = 0) -> VoxPart:
        part = VoxPart(name=name, layer_id=layer_id)
        self.parts.append(part)
        return part

    def set_color(self, index: int, r: int, g: int, b: int, a: int = 255) -> None:
        if not (1 <= index <= 255):
            raise ValueError(f"Palette index must be 1..255, got {index}")
        self.palette[index] = (
            max(0, min(255, int(r))),
            max(0, min(255, int(g))),
            max(0, min(255, int(b))),
            max(0, min(255, int(a))),
        )

    def set_material(self, mat: VoxMaterial) -> None:
        if not (1 <= mat.index <= 255):
            raise ValueError(f"Material index must be 1..255, got {mat.index}")
        self.materials[mat.index] = mat

    def load_palette_dict(self, palette_data: dict) -> None:
        """Load colors and materials from config/palette.json structure."""
        for entry in palette_data.get("colors", []):
            idx = int(entry["index"])
            if not (1 <= idx <= 255):
                continue
            hx = entry["hex"].lstrip("#")
            r = int(hx[0:2], 16)
            g = int(hx[2:4], 16)
            b = int(hx[4:6], 16)
            a = int(entry.get("alpha", 255))
            self.set_color(idx, r, g, b, a)

            mat_type = entry.get("mat_type", "_diffuse")
            self.set_material(
                VoxMaterial(
                    index=idx,
                    mat_type=mat_type,
                    weight=float(entry.get("weight", 0.0)),
                    rough=float(entry.get("rough", 0.8)),
                    spec=float(entry.get("spec", 0.2)),
                    ior=float(entry.get("ior", 0.3)),
                    metal=entry.get("metal"),
                    emit=entry.get("emit"),
                    flux=entry.get("flux"),
                    ldr=entry.get("ldr"),
                )
            )

    def _build_rgba_chunk(self) -> bytes:
        buf = bytearray(256 * 4)
        for idx in range(1, 256):
            r, g, b, a = self.palette.get(idx, (28, 32, 48, 255))
            pos = (idx - 1) * 4
            buf[pos : pos + 4] = bytes((r, g, b, a))
        # Slot 255 is unused terminator in MagicaVoxel RGBA chunk
        buf[255 * 4 : 256 * 4] = bytes((0, 0, 0, 0))
        return _pack_chunk("RGBA", bytes(buf))

    def _build_matl_chunks(self) -> bytes:
        chunks: List[bytes] = []
        for idx in sorted(self.materials.keys()):
            mat = self.materials[idx]
            content = struct.pack("<i", idx) + _pack_dict(mat.to_dict())
            chunks.append(_pack_chunk("MATL", content))
        return b"".join(chunks)

    def _build_layr_chunk(self, layer_id: int = 0, name: str = "Default") -> bytes:
        content = struct.pack("<i", layer_id) + _pack_dict({"_name": name}) + struct.pack("<i", -1)
        return _pack_chunk("LAYR", content)

    def to_bytes(self, center_xy: bool = True, ground_z: bool = True) -> bytes:
        """
        Serialize the full multi-part scene to MagicaVoxel 0.99 (.vox) bytes.
        If center_xy=True, shifts all parts so overall X/Y center is near 0.
        If ground_z=True, shifts all parts so overall min Z sits at 0.
        """
        active_parts = [p for p in self.parts if p.voxels]
        if not active_parts:
            raise ValueError("Cannot serialize an empty VoxScene (no voxels in any part).")

        # Compute global bounds across all active parts
        all_bounds = [p.bounds() for p in active_parts]
        g_min_x = min(b[0] for b in all_bounds if b)
        g_min_y = min(b[1] for b in all_bounds if b)
        g_min_z = min(b[2] for b in all_bounds if b)
        g_max_x = max(b[3] for b in all_bounds if b)
        g_max_y = max(b[4] for b in all_bounds if b)

        shift_x = -((g_min_x + g_max_x) // 2) if center_xy else 0
        shift_y = -((g_min_y + g_max_y) // 2) if center_xy else 0
        shift_z = -g_min_z if ground_z else 0

        children_chunks: List[bytes] = []
        part_transforms: List[Tuple[VoxPart, int, Tuple[int, int, int]]] = []

        # 1. Emit SIZE + XYZI for each part (model_id = 0..N-1)
        for model_id, part in enumerate(active_parts):
            min_x, min_y, min_z, max_x, max_y, max_z = part.bounds()  # type: ignore[misc]
            sx = max_x - min_x + 1
            sy = max_y - min_y + 1
            sz = max_z - min_z + 1
            if sx > 256 or sy > 256 or sz > 256:
                raise ValueError(
                    f"Part {part.name!r} exceeds MagicaVoxel 256 limit: ({sx}, {sy}, {sz})"
                )

            children_chunks.append(_pack_chunk("SIZE", struct.pack("<iii", sx, sy, sz)))

            xyzi_buf = bytearray(4 + len(part.voxels) * 4)
            struct.pack_into("<i", xyzi_buf, 0, len(part.voxels))
            offset = 4
            for (gx, gy, gz), c in part.voxels.items():
                xyzi_buf[offset] = gx - min_x
                xyzi_buf[offset + 1] = gy - min_y
                xyzi_buf[offset + 2] = gz - min_z
                xyzi_buf[offset + 3] = c
                offset += 4
            children_chunks.append(_pack_chunk("XYZI", bytes(xyzi_buf)))

            # Exact MagicaVoxel 0.99 nTRN translation:
            # world = t + local - (size // 2) => t = (min + shift) + (size // 2)
            tx = (min_x + shift_x) + (sx // 2)
            ty = (min_y + shift_y) + (sy // 2)
            tz = (min_z + shift_z) + (sz // 2)
            part_transforms.append((part, model_id, (tx, ty, tz)))

        # 2. Scene Graph: Root nTRN (0) -> Root nGRP (1) -> per-part [nTRN (2+2i) -> nSHP (3+2i)]
        # Root nTRN (node_id=0)
        root_trn = (
            struct.pack("<i", 0)
            + _pack_dict({})
            + struct.pack("<iiii", 1, -1, -1, 1)
            + _pack_dict({})
        )
        children_chunks.append(_pack_chunk("nTRN", root_trn))

        # Root nGRP (node_id=1)
        child_trn_ids = [2 + 2 * i for i in range(len(part_transforms))]
        root_grp = (
            struct.pack("<i", 1)
            + _pack_dict({})
            + struct.pack("<i", len(child_trn_ids))
            + struct.pack(f"<{len(child_trn_ids)}i", *child_trn_ids)
        )
        children_chunks.append(_pack_chunk("nGRP", root_grp))

        # Per-part nTRN + nSHP
        for i, (part, model_id, (tx, ty, tz)) in enumerate(part_transforms):
            trn_id = 2 + 2 * i
            shp_id = 3 + 2 * i
            trn_attrs = {"_name": part.name}
            if part.hidden:
                trn_attrs["_hidden"] = "1"
            frame_attrs = {"_t": f"{tx} {ty} {tz}"}
            trn_content = (
                struct.pack("<i", trn_id)
                + _pack_dict(trn_attrs)
                + struct.pack("<iiii", shp_id, -1, part.layer_id, 1)
                + _pack_dict(frame_attrs)
            )
            children_chunks.append(_pack_chunk("nTRN", trn_content))

            shp_content = (
                struct.pack("<i", shp_id)
                + _pack_dict({})
                + struct.pack("<i", 1)
                + struct.pack("<i", model_id)
                + _pack_dict({})
            )
            children_chunks.append(_pack_chunk("nSHP", shp_content))

        # 3. Default layer + RGBA palette + MATL material definitions
        children_chunks.append(self._build_layr_chunk(0, "Hero"))
        children_chunks.append(self._build_rgba_chunk())
        children_chunks.append(self._build_matl_chunks())

        main_chunk = _pack_chunk("MAIN", b"", b"".join(children_chunks))
        return b"VOX " + struct.pack("<i", 150) + main_chunk

    def save(self, filepath: str, center_xy: bool = True, ground_z: bool = True) -> int:
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        blob = self.to_bytes(center_xy=center_xy, ground_z=ground_z)
        with open(filepath, "wb") as f:
            f.write(blob)
        return len(blob)


# ==================== Built-in Binary Verifier ====================

def _read_string(buf: bytes, offset: int) -> Tuple[str, int]:
    (length,) = struct.unpack_from("<i", buf, offset)
    offset += 4
    s = buf[offset : offset + length].decode("utf-8")
    return s, offset + length


def _read_dict(buf: bytes, offset: int) -> Tuple[Dict[str, str], int]:
    (n,) = struct.unpack_from("<i", buf, offset)
    offset += 4
    out: Dict[str, str] = {}
    for _ in range(n):
        k, offset = _read_string(buf, offset)
        v, offset = _read_string(buf, offset)
        out[k] = v
    return out, offset


def inspect_vox(filepath: str) -> dict:
    """Parse a .vox binary file and return structural verification metadata."""
    with open(filepath, "rb") as f:
        data = f.read()
    if data[:4] != b"VOX ":
        raise ValueError("Invalid VOX magic header")
    (version,) = struct.unpack_from("<i", data, 4)
    if data[8:12] != b"MAIN":
        raise ValueError("Missing MAIN chunk")
    main_content, main_children = struct.unpack_from("<ii", data, 12)
    pos = 20 + main_content
    end = pos + main_children

    chunks: Dict[str, int] = {}
    sizes: List[Tuple[int, int, int]] = []
    voxel_counts: List[int] = []
    part_names: List[str] = []
    mat_types: Dict[str, int] = {}

    while pos < end:
        cid = data[pos : pos + 4].decode("ascii")
        c_size, ch_size = struct.unpack_from("<ii", data, pos + 4)
        c_start = pos + 12
        chunks[cid] = chunks.get(cid, 0) + 1

        if cid == "SIZE":
            sizes.append(struct.unpack_from("<iii", data, c_start))
        elif cid == "XYZI":
            (cnt,) = struct.unpack_from("<i", data, c_start)
            voxel_counts.append(cnt)
        elif cid == "nTRN":
            _, attrs_off = struct.unpack_from("<i", data, c_start), c_start + 4
            attrs, _ = _read_dict(data, attrs_off)
            if "_name" in attrs:
                part_names.append(attrs["_name"])
        elif cid == "MATL":
            _, mat_off = struct.unpack_from("<i", data, c_start), c_start + 4
            props, _ = _read_dict(data, mat_off)
            t = props.get("_type", "_diffuse")
            mat_types[t] = mat_types.get(t, 0) + 1

        pos = c_start + c_size + ch_size

    return {
        "file": filepath,
        "bytes": len(data),
        "version": version,
        "chunks": chunks,
        "part_count": len(sizes),
        "part_names": part_names,
        "sizes": sizes,
        "total_voxels": sum(voxel_counts),
        "voxel_counts": voxel_counts,
        "material_type_counts": mat_types,
    }


if __name__ == "__main__":
    # Quick self-test
    scene = VoxScene()
    scene.set_color(1, 30, 50, 120)
    scene.set_color(240, 50, 255, 160)
    scene.set_material(VoxMaterial(1, "_metal", weight=0.8, rough=0.3))
    scene.set_material(VoxMaterial(240, "_emit", weight=1.0, rough=0.1, flux=3.0))
    p = scene.add_part("Test_Part")
    p.fill_box(0, 0, 0, 2, 2, 2, 1)
    p.set(1, 1, 3, 240)
    raw = scene.to_bytes()
    print(f"vox_writer self-test OK: {len(raw)} bytes serialized.")
