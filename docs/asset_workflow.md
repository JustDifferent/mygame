# 霓虹微缩体素 — 单资产制作、预览与 Unity URP 验收工作流

本文档定义我们在**正式创建 Unity 工程之前**，如何逐个产出、实时预览、按跨端预算验收，并沉淀为“拖进 Unity URP 即用”的标准资产。

---

## 1. 统一调色板资产（Single Source of Truth）

所有体素资产共享一套 51 色主色板（保留 256 槽位，与 MagicaVoxel 1-based 编号完全兼容）：

- **色板源文件**：`assets/palette/palette.json`
- **贴图生成脚本**：`scripts/generate_palette_textures.py`（修改 `palette.json` 后重新运行即可刷新全套贴图）
- **生成产物**：
  - `assets/palette/palette_albedo.png`（`256×1` RGBA，sRGB）→ Unity URP Lit **`Base Map`**，同时可直接拖入 MagicaVoxel 作为项目色板
  - `assets/palette/palette_emission.png`（`256×1` RGBA，自发光遮罩）→ Unity URP Lit **`Emission Map`**（HDR Intensity 设为 `3.0 ~ 5.0` 即可激活霓虹 Bloom）
  - `assets/palette/palette_metallic.png`（`256×1` RGBA，`R = Metallic`，`A = Smoothness`）→ Unity URP Lit **`Metallic Map`**（Source 选 `Metallic Alpha`）
  - `assets/palette/palette_swatch.png` → 可视化色卡参考图（底部带白条的色块为自发光色）

> **Unity URP 导入设置速查**（将来导入 Unity 时统一应用在 3 张 `256×1` 贴图上）：
> - `Filter Mode` = **Point (no filter)**
> - `Wrap Mode` = **Clamp**
> - `Generate Mip Maps` = **关闭（False）**
> - `Compression` = **None**（防止压缩导致相邻色块串色）

---

## 2. 实时 3D 霓虹预览与验收台（路径索引列表模式）

所有资产均通过**路径索引清单**统一管理，**无需手动拖入或选择文件**，在左侧列表点击即可按路径切换加载：

- **推荐启动方式（支持全部格式实时热读）**：双击 [scripts/start_viewer.bat](../scripts/start_viewer.bat)（自动扫描 `assets/` 刷新索引 → 启动本地预览服务 → 打开浏览器）
- **离线直开方式**：也可直接双击 [tools/voxel-viewer/index.html](../tools/voxel-viewer/index.html)（`.voxel.json` 已通过 `asset_index.js` 自动内联，零跨域报错；若要加载 `.glb / .vox / .obj` 二进制文件则使用 `start_viewer.bat`）
- **自动索引脚本**：每新增或修改资产后运行 `python scripts/build_asset_index.py`（我每次为你产出新资产时也会自动执行），自动更新：
  - `assets/manifest.json`（标准路径索引清单，供 HTTP 实时读取）
  - `tools/voxel-viewer/asset_index.js`（离线索引包，供 `file://` 直接打开）

### 核心功能
1. **分类筛选与列表秒切**：按 `全部 / 环境 / 建筑 / 道具 / 角色 / 特效` 筛选或关键词搜索，每行展示 `[编号] 名称`、格式标签与相对路径（如 `assets/env/sample_calibration_tile.voxel.json`），点击即加载。
2. **多格式路径自动解析**：支持 `.voxel.json`、`.vox` (MagicaVoxel)、`.glb / .gltf`、`.obj` 路径直读。
3. **自动 Greedy Meshing 优化**：加载 `.voxel.json` 或 `.vox` 时，自动执行**隐藏面剔除 + 同色共面合并**，并将原点归位到 **Bottom Center（底面中心）**、按 `16 体素 = 1 米` 缩放到 Unity 标准单位。
4. **PC + 移动端面数预算仪**：根据资产清单里的 `budget` 自动匹配预算上限，实时给出绿/黄/红验收灯。
5. **一键导出 Unity `.GLB`**：确认效果满意后，点击 **「导出 Unity .GLB」** 即可导出可直接拖入 Unity URP 的标准模型。

---

## 3. `.voxel.json` 轻量化体素蓝图格式

在还没定死某类资产用外部建模还是代码生成时，我们可以先用 `.voxel.json` 极速搭建、微调并产出标准 `.glb`：

```json
{
  "name": "arch_05_stone_lantern",
  "category": "arch",
  "boxes": [
    { "from": [2, 0, 2], "to": [13, 3, 13], "color": 4 },
    { "from": [4, 4, 4], "to": [11, 10, 11], "color": 60, "hollow": false }
  ],
  "voxels": [
    [7, 11, 7, 62],
    [2, 3, 2, 0]
  ]
}
```
- `boxes`：按起止体素坐标 `[x, y, z]` 批量填充实心/空心方块（`Y` 轴朝上，`color` 对应 `palette.json` 里的 `1~62` 色号）。
- `voxels`：单格精修或镂空（`color: 0` 表示挖空该体素，非常适合雕琢符文槽与磨损缺口）。

---

## 4. 单资产逐项推进标准流程（循环执行）

每做一个清单里的元素（如 `ENV-01`、`ARCH-05`、`PROP-02`、`CHAR-01`）：

1. **定尺寸与结构**：对照清单确定体素长宽高（按 `16 体素 = 1m`）与发光部位。
2. **产出初版**：生成 `.voxel.json`（或用 MagicaVoxel / Blender 制作 `.vox / .glb`）并保存到 `assets/<分类>/`。
3. **打开预览台验收**：
   - 切到 **45° 微缩视角** + 开启 **1m 棋盘格** 与 **1.4m 主角标尺** 对照比例。
   - 调节 Bloom 强度确认自发光部位层次分明、不糊成一团。
   - 检查面数预算条为 **绿色（移动端友好）**。
4. **微调迭代**：按你的视觉反馈调整轮廓、倒角高光、符文亮度，满意后一键导出 `.glb` 归档。
5. **勾选清单**：在 `docs/neon_voxel_elements_checklist.md` 中把对应项标记为 `[x]`，进入下一个元素！
