#!/usr/bin/env python3
"""
Scan assets/{env,arch,props,chars,vfx}/ for 3D voxel assets (.voxel.json, .vox, .glb, .gltf, .obj)
and build:
  1. assets/manifest.json                (path index consumed over HTTP)
  2. tools/voxel-viewer/asset_index.js   (bundle with inline .voxel.json data so double-clicking index.html works with zero CORS issues)
"""

import json
import os
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT, "assets")
MANIFEST_PATH = os.path.join(ASSETS_DIR, "manifest.json")
VIEWER_INDEX_JS = os.path.join(ROOT, "tools", "voxel-viewer", "asset_index.js")

SCAN_CATEGORIES = [
    ("env",   "环境与平台", 300),
    ("arch",  "建筑与地标", 1500),
    ("props", "交互道具",   1500),
    ("chars", "角色与怪物", 2500),
    ("vfx",   "特效网格",   1500),
]

SUPPORTED_EXTS = (".voxel.json", ".vox", ".glb", ".gltf", ".obj")


def detect_ext(filename: str) -> str:
    low = filename.lower()
    for ext in SUPPORTED_EXTS:
        if low.endswith(ext):
            return ext
    return ""


OUTPUT_VOX_DIR = os.path.join(ROOT, "output", "vox")

OUTPUT_VOX_META = {
    "hero_body": {
        "id": "CHAR-01",
        "name": "霓虹符文骑士（36体素轻量版）",
        "category": "chars",
        "categoryLabel": "角色与怪物",
        "budget": 2500,
        "voxelSize": 0.05,
        "description": "MagicaVoxel 0.99 多部件 .vox（7分组），总高 36 体素 (1.80m)，移动端极轻面数版本。",
    },
    "hero_concept_hd": {
        "id": "CHAR-02",
        "name": "符文骑士精模（64体素三视图版）",
        "category": "chars",
        "categoryLabel": "角色与怪物",
        "budget": 8000,
        "voxelSize": 0.028,
        "description": "严格对照官方三视图精雕的 64 体素高精度 .vox（7分组：冷钢蓝甲、胸口金翼徽、皮革袖、短披风+后战裙、1.79m），支持完整骨骼动画与 HD 剑盾挂载。",
    },
    "hero_concept_256": {
        "id": "CHAR-03",
        "name": "星界符文骑士（256体素三视图重建版）",
        "category": "chars",
        "categoryLabel": "角色与怪物",
        "budget": 80000,
        "voxelSize": 0.007,
        "description": "由 Nano Banana 正交三视图经多视角视觉外壳雕刻 + 法线像素投影重建的 256 体素超精模（7分组，1.79m），含 236 色 PBR 金属/发光材质，自动挂载双持光剑与悬浮星界圆盾！",
    },
    "weapon_sword": {
        "id": "WPN-01",
        "name": "青绿霓虹符文剑（轻量版）",
        "category": "props",
        "categoryLabel": "交互道具",
        "budget": 1500,
        "voxelSize": 0.05,
        "description": "独立武器 .vox（9×3×25 体素，1.25m），金质护手 + 240-242 号段青绿自发光剑刃。",
    },
    "weapon_shield": {
        "id": "WPN-02",
        "name": "冰蓝星芒鸢盾（轻量版）",
        "category": "props",
        "categoryLabel": "交互道具",
        "budget": 1500,
        "voxelSize": 0.05,
        "description": "独立武器 .vox（13×4×18 体素，0.90m），蓝钢金边鸢盾 + 244-246 号段冰蓝八芒星自发光核心。",
    },
    "weapon_sword_hd": {
        "id": "WPN-03",
        "name": "青绿符文长剑（64体素精模）",
        "category": "props",
        "categoryLabel": "交互道具",
        "budget": 1500,
        "voxelSize": 0.028,
        "description": "对照官方设定图的精模长剑（13×5×43 体素，1.20m），冷钢蓝剑首+皮柄+青蓝宝石金护手+青绿霓虹宽刃。",
    },
    "weapon_runeshield_hd": {
        "id": "WPN-04",
        "name": "冰蓝星芒圆盾（木纹背板精模）",
        "category": "props",
        "categoryLabel": "交互道具",
        "budget": 1500,
        "voxelSize": 0.028,
        "description": "对照官方设定图的圆形符文盾（25×5×25 体素，0.70m），正面冰蓝星芒+点阵光环，背面竖拼木板+棕色皮革握柄。",
    },
    "weapon_sword_256": {
        "id": "WPN-05",
        "name": "翠绿霓虹光剑（256体素超精模）",
        "category": "props",
        "categoryLabel": "交互道具",
        "budget": 12000,
        "voxelSize": 0.007,
        "description": "256 精度星界光剑（1.19m），雕花双翼金护手+翠绿宝石+菱形刃口霓虹剑刃。",
    },
    "weapon_astralshield_256": {
        "id": "WPN-06",
        "name": "悬浮星界法阵圆盾（256体素超精模）",
        "category": "props",
        "categoryLabel": "交互道具",
        "budget": 12000,
        "voxelSize": 0.007,
        "description": "还原效果图的悬浮青蓝星界法阵盾（0.78m 直径），双层青蓝能量环+八芒金罗盘核心+发光翡翠晶球。",
    },
}


def main():
    entries = []
    inline_blueprints = {}

    for cat_key, cat_label, default_budget in SCAN_CATEGORIES:
        cat_dir = os.path.join(ASSETS_DIR, cat_key)
        if not os.path.isdir(cat_dir):
            continue
        for dirpath, _, filenames in os.walk(cat_dir):
            for fname in sorted(filenames):
                ext = detect_ext(fname)
                if not ext:
                    continue
                full_path = os.path.join(dirpath, fname)
                rel_path = os.path.relpath(full_path, ROOT).replace("\\", "/")

                stem = fname[: -len(ext)]
                asset_id = stem.upper()
                display_name = stem
                budget = default_budget
                desc = ""

                if ext == ".voxel.json":
                    try:
                        with open(full_path, "r", encoding="utf-8") as f:
                            bp = json.load(f)
                        asset_id = bp.get("id", asset_id)
                        display_name = bp.get("name", display_name)
                        budget = int(bp.get("budget", default_budget))
                        desc = bp.get("description", "")
                        inline_blueprints[rel_path] = bp
                    except Exception as e:
                        print(f"[WARN] Failed parsing {rel_path}: {e}")

                entries.append({
                    "id": asset_id,
                    "name": display_name,
                    "category": cat_key,
                    "categoryLabel": cat_label,
                    "format": ext.lstrip("."),
                    "path": rel_path,
                    "budget": budget,
                    "description": desc,
                })

    # Also scan output/vox/ generated by our MagicaVoxel pipeline (generators/*.py)
    if os.path.isdir(OUTPUT_VOX_DIR):
        for fname in sorted(os.listdir(OUTPUT_VOX_DIR)):
            ext = detect_ext(fname)
            if not ext:
                continue
            full_path = os.path.join(OUTPUT_VOX_DIR, fname)
            rel_path = os.path.relpath(full_path, ROOT).replace("\\", "/")
            stem = fname[: -len(ext)]
            meta = OUTPUT_VOX_META.get(stem.lower(), {})
            low = stem.lower()
            default_cat = "chars" if ("hero" in low or "enemy" in low or "demon" in low) else "props"
            default_lbl = "角色与怪物" if default_cat == "chars" else "交互道具"
            entries.append({
                "id": meta.get("id", stem.upper()),
                "name": meta.get("name", stem),
                "category": meta.get("category", default_cat),
                "categoryLabel": meta.get("categoryLabel", default_lbl),
                "format": ext.lstrip("."),
                "path": rel_path,
                "budget": int(meta.get("budget", 2500 if default_cat == "chars" else 1500)),
                "voxelSize": float(meta.get("voxelSize", 0.05)),
                "description": meta.get("description", f"自动生成 MagicaVoxel 0.99 资产 ({rel_path})"),
            })

    # Sort by category order then id
    cat_order = {k: i for i, (k, _, _) in enumerate(SCAN_CATEGORIES)}
    entries.sort(key=lambda e: (cat_order.get(e["category"], 99), e["id"], e["path"]))

    manifest = {
        "version": "1.0.0",
        "updatedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "count": len(entries),
        "categories": [
            {"key": k, "label": lbl, "defaultBudget": b}
            for k, lbl, b in SCAN_CATEGORIES
        ],
        "assets": entries,
    }

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    os.makedirs(os.path.dirname(VIEWER_INDEX_JS), exist_ok=True)
    with open(VIEWER_INDEX_JS, "w", encoding="utf-8") as f:
        f.write("// Auto-generated by scripts/build_asset_index.py — DO NOT EDIT MANUALLY\n")
        f.write("window.ASSET_INDEX = ")
        json.dump(
            {"manifest": manifest, "inlineBlueprints": inline_blueprints},
            f,
            ensure_ascii=False,
            indent=2,
        )
        f.write(";\n")

    print(f"Indexed {len(entries)} asset(s) -> assets/manifest.json & tools/voxel-viewer/asset_index.js")


if __name__ == "__main__":
    main()
