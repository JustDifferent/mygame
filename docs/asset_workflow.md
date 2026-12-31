# 霓虹微缩体素（Neon Voxel）技术方案与资产生产工作流

> **适用项目**：类《灵魂石幸存者（Soulstone Survivors）》×《我的世界：地下城（Minecraft Dungeons）》风格 3D 体素肉鸽幸存者游戏  
> **目标引擎**：Unity（URP — Universal Render Pipeline），兼顾 **PC 桌面端** 与 **移动端（iOS / Android）**  
> **当前阶段**：基于「概念三视图 → Python/MagicaVoxel 0.99 自动化生成 → H5 Three.js URP 模拟预览台 → Blender / Unity 交接」闭环，逐项沉淀即拖即用的标准资产。

---

## 1. 核心美术与技术路线（已收敛基准）

经过多轮体素精度、材质与光影实测，项目正式锁定以下 **5 条不可动摇的技术与美术基准**：

| 维度 | 收敛方案 | 避坑经验（为何如此选型） |
| :--- | :--- | :--- |
| **体素精度路线** | **唯一主力：32~48 级块面体素**（英雄总高 **36 Voxels**，`1 Voxel = 0.05m`，实高 `1.80m`；场景地砖 `16 Voxels = 1.0m`） | **已放弃 256 级高密体素**：在 40° 战棋俯视角（角色占屏 ~15%）下，超高密度体素只会产生严重高频噪点、摩尔纹锯齿和结构畸变，完全丧失微缩体素的干净块面感。 |
| **配色与视觉比例** | **80% 深海军蓝/暗石底色 + 15% 暖金镶边过渡 + 5% 青绿/冰蓝霓虹发光** | 清理上臂棕色杂块等无关色相，确保远景剪影清晰，视觉焦点 100% 集中在头盔眼缝、光剑与光盾。 |
| **三类 PBR 材质强隔离** | ① **哑光盔甲/石材**（`roughness 0.75~0.90`，`metalness 0~0.10`，`emissive 0`）<br>② **非发光金属金边**（`metalness 0.85`，`roughness 0.25~0.35`，`emissive 0`）<br>③ **纯自发光通道**（仅 240–255 号段，HDR 触发 Bloom） | 彻底根治头盔顶冠、胸甲、腰带泛白黄雾晕的问题：金属只能靠高光反射，**绝对禁止带自发光**。 |
| **实心体素与 VFX 剥离** | 角色本体、护腕、剑柄与金护手使用**实心体素**；**能量圆盾**、**纤细能量剑刃**、**斩击刀光**全部剥离为轻量级透明/发光特效组件 | 实心体素盾过于厚重且遮挡半边身体；剥离为 `AdditiveBlending` + 中心镂空符文光环后，可透过光盾隐约看到后方蓝金护甲，通透灵动。 |
| **骨骼分层与动态姿态** | `.vox` 源文件保持**空手标准 A-Pose** 并按骨骼独立分组；预览台与引擎内装配为 **9 骨骼层级 + 3 段分层披风**，默认展示**前倾动态战斗待机姿** | 避免披风像硬木板水平插在背后，同时确保 `.vox` 源文件可直接导入 Blender/Unity 自动绑骨，无需二次拆分网格。 |

---

## 2. 端到端工具链架构与目录规范

```mermaid
flowchart LR
    A["1. 概念与三视图<br/>refs/ & docs/reference_concept.jpg"] --> B["2. 统一调色板<br/>config/palette.json<br/>assets/palette/"]
    B --> C1["3A. 角色/武器生成<br/>generators/gen_hero.py<br/>tools/vox_writer.py"]
    B --> C2["3B. 场景/道具生成<br/>scripts/generate_*.py<br/>.voxel.json"]
    B --> C3["3C. 2D天空与VFX贴图<br/>assets/env/ & assets/vfx/"]
    C1 --> D["output/vox/*.vox<br/>MagicaVoxel 0.99"]
    D --> E["4. 正交像素三视图自检<br/>tools/vox_preview.py<br/>output/previews/"]
    E -->|轮廓/配色偏差| C1
    D --> F["5. 资产路径索引打包<br/>scripts/build_asset_index.py<br/>manifest.json & asset_index.js"]
    C2 --> F
    C3 --> F
    F --> G["6. H5 实时 URP 验收台<br/>tools/voxel-viewer/index.html<br/>45°近景 / 40°战棋15%视角"]
    G -->|一键导出 .GLB| H["7. Blender / Unity URP<br/>模型、动画、VFX 落地"]
```

### 目录与核心文件清单

| 目录 / 文件 | 职责说明 |
| :--- | :--- |
| [docs/reference_concept.jpg](reference_concept.jpg) | 项目全局美术风格与光影参考概念图 |
| [docs/neon_voxel_elements_checklist.md](neon_voxel_elements_checklist.md) | 画面全元素拆解与逐项勾选制作清单（`SKY` / `ENV` / `ARCH` / `PROP` / `CHAR` / `VFX` / `UI`） |
| [docs/asset_workflow.md](asset_workflow.md) | 本文档：锁定版技术方案、渲染参数与资产生产工作流 |
| [config/palette.json](../config/palette.json) | **MagicaVoxel 全局 256 色权威色板**（含 PBR 粗糙度/金属度/自发光 `_diffuse` / `_metal` / `_emit` 定义） |
| [assets/palette/palette.json](../assets/palette/palette.json) | 静态场景体素（`.voxel.json`）共享调色板及 `generate_palette_textures.py` 产出的 4 张 `256×1` 贴图 |
| [tools/vox_writer.py](../tools/vox_writer.py) | 零第三方依赖（纯 Python `struct`）MagicaVoxel 0.99 二进制写入器与校验器，支持 `SIZE/XYZI/RGBA/nTRN/nGRP/nSHP/LAYR/MATL` |
| [tools/vox_preview.py](../tools/vox_preview.py) | 正交三视图（正面/侧面/背面）轻量像素渲染器，用于生成后第一时间视觉自检 |
| [generators/gen_hero.py](../generators/gen_hero.py) | 主力 36 体素英雄与能量剑生成器，产出 `output/vox/Hero_Body.vox` 与 `Weapon_Sword.vox` |
| [scripts/build_asset_index.py](../scripts/build_asset_index.py) | 扫描 `assets/` 与主力 `output/vox/`，生成 `assets/manifest.json`（HTTP 热读）与 `tools/voxel-viewer/asset_index.js`（离线直开） |
| [scripts/start_viewer.bat](../scripts/start_viewer.bat) | 一键刷新索引并启动本地 HTTP 预览服务 |
| [tools/voxel-viewer/index.html](../tools/voxel-viewer/index.html) | Three.js 实时 3D 霓虹体素预览与验收台（含 HDR Bloom、烘焙 AO、三点布光、骨骼动画、剑刃拖尾 VFX、战棋视角、GLB 导出与面数预算仪） |
| `refs/` | 角色/道具正交三视图参考（如 `hero_3view.jpg`） |
| `output/vox/` & `output/previews/` | `.vox` 资产与正交三视图预览图输出目录（仅主力资产注册进 Viewer 索引） |

---

## 3. 统一色板与三层 PBR 材质规范

### 3.1 MagicaVoxel 全局 256 色号段约定（[config/palette.json](../config/palette.json)）

| 色号段 | 用途 | 材质类型（`MATL`） | PBR 参数范围 |
| :--- | :--- | :--- | :--- |
| `1 ~ 9` | 暗黑地牢石砖、浮岛岩层、深紫陨石 | `_diffuse` | `rough: 0.72~0.92`, `metal: 0`, `emissive: 0` |
| `10 ~ 19` | **英雄深海军蓝/钴蓝哑光盔甲** | `_diffuse` | `rough: 0.75~0.90`, `metal: 0.04~0.10`, `emissive: 0` |
| `20 ~ 24` | **英雄暖金镶边 / 头冠 / 护肩金边** | `_metal` | `metal: 0.85`, `rough: 0.25~0.35`, `emissive: 0` |
| `30 ~ 35` | 深炭铁关节/战靴（哑光）与银白金属（宝箱） | `_diffuse` / `_metal` | 关节哑光 `rough 0.75~0.84`；银甲金属 `metal 0.85` |
| `40 ~ 49` | 英雄深海蓝披风布料 | `_diffuse` | `rough: 0.80~0.90`, `metal: 0` |
| `50 ~ 55` | 皮革腰带、剑柄握把、面甲内部深黑空腔 | `_diffuse` | `rough: 0.76~0.96`, `metal: 0` |
| `60 ~ 79` | 恶魔系深紫/猩红盔甲 | `_diffuse` / `_metal` | 预留敌方单位主色 |
| `80 ~ 99` | 翡翠宝箱、木料、道具基底 | `_diffuse` | `rough: 0.40~0.84` |
| **`240 ~ 255`** | **纯自发光霓虹通道（唯一允许触发 Bloom）** | **`_emit`** | `240~243` 青绿剑刃/眼缝；`244~246` 冰蓝盾心/传送门；`247~249` 暖金符文；`250~252` 敌方绯红预警 |

> **关键防呆原则**：在预览台与 Unity 材质中，仅色号 `240 ~ 255`（或 `Emission Map` 非黑像素）进入 HDR 自发光通道；金边和蓝甲严禁配置自发光或过低粗糙度，避免金属镜面高光误触 Bloom。

### 3.2 Unity URP 调色板贴图导入设置速查
当把 `assets/palette/` 下由 `scripts/generate_palette_textures.py` 生成的 3 张 `256×1` 贴图（`albedo` / `emission` / `metallic`）导入 Unity URP 时，统一应用：
- `Filter Mode` = **Point (no filter)**（杜绝双线性插值导致体素边缘串色）
- `Wrap Mode` = **Clamp**
- `Generate Mip Maps` = **关闭（False）**
- `Compression` = **None**
- `palette_albedo.png` 勾选 `sRGB`；`palette_metallic.png`（`R=Metallic, A=Smoothness`）关闭 `sRGB`；`palette_emission.png` 配合材质 `HDR Intensity = 2.5 ~ 3.5`。

---

## 4. 渲染管线、光影与视角验收标准（Viewer ↔ Unity URP 对齐）

预览台（[tools/voxel-viewer/index.html](../tools/voxel-viewer/index.html)）已按 Unity URP 后处理与布光规范校准，未来建 Unity 工程时可直接按以下参数复刻：

### 4.1 HDR 选择性 Bloom 与色调映射
- **渲染缓冲**：真 HDR `HalfFloatType`（4× MSAA），Unity 对应 URP Asset 开启 **HDR**。
- **Tone Mapping**：`ACESFilmicToneMapping`，默认曝光度 `Exposure = 1.00`。
- **Bloom 参数**：
  - `Threshold = 1.65`（确保所有非发光物体——含金属高光与浅色表面——亮度均低于阈值，**零误触发**）
  - `Strength = 0.45`（紧致克制的霓虹晕染）
  - `Radius = 0.30`
- **自发光通道强度**：`emissiveIntensity = 3.1`（局部强核心可达 HDR `1.5 ~ 3.2`），仅头盔眼缝、能量剑刃、符文光盾和刀光拖尾产生干净的青绿/冰蓝泛光。

### 4.2 体素立体感与三点微缩布光
1. **体素顶点 AO（4 角遮挡烘焙）**：`buildVoxelGeometryWithAO()` 在构面时检测每个外露面 4 个顶点的相邻实心体素（双边 + 对角），自动压暗盔甲接缝、护肩凹槽与砖缝，并按 AO 对角线自动翻转三角剖分方向防止阴影插值失真。
2. **三点布光 + 低强度环境反射**：
   - **环境底光**：暗蓝紫半球光 `HemisphereLight(#3a4d8f, #0b091c, intensity: 0.36)` + 极弱 IBL（`envMapIntensity: 0.34`），保留暗部厚度，避免画面洗灰。
   - **主方向光（Key Light）**：暖白光 `#fff1dc`，`intensity: 1.15`，位于左上方 `(-4.6, 8.6, 5.4)`（刻意错开右前方 45° 摄像机镜面反射角，避免金属金边过曝），开启软阴影（`1024×1024 PCFSoft`）。
   - **双侧后轮廓光（Rim Lights）**：左后青蓝光 `#00d8ff`（`0.72`）+ 右后弱暖橙光 `#ff9b38`（`0.34`），将深海军蓝盔甲从深空背景下清晰抠出。
3. **脚底接触阴影（Contact Shadow）**：角色脚底叠加径向柔暗贴片 + 深蓝灰石板底面，彻底消除“浮空感”。

### 4.3 双视角验收标准
- **`45°近景`（默认检视）**：`FOV 30°`，用于逐体素检查头盔、肩甲、金边锐度、披风弧度与武器挂点。
- **`战棋视角 (15%)`（真实游戏距离验收）**：固定 **40° 俯角**、方位角 `38°`，按视锥自动计算距离使角色占据屏幕高度约 **15%**，强制显示深蓝灰石板底面——**任何角色/怪物必须在该视角下通过轮廓、配色、动态剪影与无摩尔纹验收**。

---

## 5. 角色规范、骨骼层级与武器 VFX 方案

### 5.1 `.vox` 角色源文件规范（以 `Hero_Body.vox` 为例）
- **标准尺寸**：高约 `36 Voxels`（`1 Voxel = 0.05m` → `1.80m`），Pivot 归位于底面中心（Bottom Center）。
- **静态姿势**：空手标准 **A-Pose**，手臂与躯干留出至少 **2 体素空隙**，披风与背部留 **1 体素间隙**，防止绑骨蒙皮粘连。
- **9 独立分组（`nTRN / nGRP / nSHP`）**：
  - `Head`、`Torso`、`Arm_L`、`Arm_R`、`Leg_L`、`Leg_R`
  - **3 段分层弧形披风**：`Cape_Upper`、`Cape_Mid`、`Cape_Lower`（呈父子链级联，自然微弧下垂与动态飘摆，告别硬木板感）。
- **本体发光克制**：全身仅头盔眼缝 4 颗体素使用自发光色号（`243`），盔甲与金边 100% 零自发光。

### 5.2 骨骼层级与动态姿态
运行时按独立 Group 装配完整骨骼树，摆脱单一正交体素网格束缚：
```text
Hero_Rig (rootRig)
├── torso (upperBody)
│   ├── torso_mesh (Torso)
│   ├── head (Head)
│   ├── leftArm (Arm_L) ──► bracerL ──► EnergyRuneShield (半透明青色符文圆盾)
│   ├── rightArm (Arm_R) ──► handR ──► weapon (体素剑柄 + 纤细能量剑刃)
│   │                                   ├── bladeBase (剑根挂点)
│   │                                   └── bladeTip  (剑尖挂点)
│   └── cape (Cape_Upper) ──► cape_mid (Cape_Mid) ──► cape_lower (Cape_Lower)
├── leftLeg (Leg_L)
├── rightLeg (Leg_R)
└── swordSlashTrail (32段剑刃驱动 3D 刀光拖尾条带)
```
- **内置 4 套验收动画**：`战斗待机 Idle`（双脚前后错开、躯干前倾 ~13°、左臂举盾、右臂侧后持剑）、`奔跑 Jog`（含 3 段披风波浪飘动）、`斩击 Attack`（蓄力 → 斜横斩 → 打击定格 → 回位）、`静态 A-Pose`（用于核对原始绑骨结构）。

### 5.3 能量武器与剑刃挂载刀光 VFX 方案
1. **青色符文圆盾（`createEnergyRuneShield`）**：挂载于 `leftArm` 护腕外侧，由 Canvas 动态绘制 `512×512` 镂空同心符文光环 + 独立旋转内环，`AdditiveBlending` + `depthWrite: false`，通透不遮挡身体。
2. **纤细霓虹绿能量剑（`createSlenderEnergySword`）**：剑柄与金色飞翼护手读取 `Weapon_Sword.vox` 实心体素；剑刃改为双层菱形尖锥几何体（`1.06m` 高能白绿内芯 + `1.12m` 半透明青绿外晕）。
3. **剑刃驱动 3D 斩击刀光（`createSwordTrailVfx` + `updateSwordSlashTrail`）**：
   - 在 `weapon` 内直接定义 `bladeBase` 与 `bladeTip` 两个局部锚点。
   - 斩击激活窗口（`cycle ∈ [0.26, 0.68]`）内，通过 `applyAttackPoseAtCycle` 在 `[tailC, headC]` 区间进行 **32 段子步采样**，每步读取 `bladeBase` / `bladeTip` 的真实世界坐标并 `worldToLocal` 转入 `rootRig` 构建月牙形条带网格（尾端向剑尖收尖 28%）。
   - **优势**：帧率完全无关（不因卡顿或低帧率出现折线锯齿），前缘与剑刃 **100% 物理贴合零脱节**，且与「能量剑盾」开关强联动。

---

## 6. 三类资产的标准化生产流程（SOP）

### 流程 A：角色与怪物（`.vox` 自动化管线）
1. **定三视图与比例**：参考 `docs/reference_concept.jpg`，产出或确认正交三视图存入 `refs/`（如 `refs/hero_3view.jpg`），确定总高（主力 `24~36 Voxels`）与 `80/15/5` 配色。
2. **编写/更新生成脚本**：在 `generators/` 下编写脚本（参考 [gen_hero.py](../generators/gen_hero.py)），读取 `config/palette.json`，调用 `tools/vox_writer.py` 输出带分组与 `MATL` 材质块的 `.vox` 到 `output/vox/`。
3. **正交像素三视图自检闭环**：
   ```powershell
   python generators/gen_hero.py
   python tools/vox_preview.py output/vox/Hero_Body.vox output/previews/Hero_Body_3view.png
   ```
   打开 `output/previews/` 对比 `refs/` 三视图，修正头身比、肩甲、轮廓、缝隙与配色，直到满意。
4. **注册主力资产并刷新索引**：在 `scripts/build_asset_index.py` 的 `ALLOWED_OUTPUT_VOX` 与 `OUTPUT_VOX_META` 中登记主力资产，运行：
   ```powershell
   python scripts/build_asset_index.py
   ```
5. **预览台多视角 + 动画验收**：
   - 确认无白黄 Bloom 泛光、金边锐利、AO 立体、战棋视角（15%）剪影清晰、斩击刀光紧贴武器。
   - 满意后点击 **「导出 Unity .GLB」** 归档，并在 `docs/neon_voxel_elements_checklist.md` 勾选 `[x]`。

### 流程 B：场景体素块、建筑与交互道具（`.voxel.json` / `.vox`）
1. **确定尺寸与面数预算**：按 `16 Voxels = 1.0m` 对照清单预算（地砖/碎石 `< 300 tris`；宝箱/灯柱/拱门 `< 1,500 tris`；大型传送门 `< 4,000 tris`）。
2. **编写生成器或蓝图**：在 `scripts/` 下编写生成脚本（参考 [generate_sky03_asteroids.py](../scripts/generate_sky03_asteroids.py)）输出 `.voxel.json` 到 `assets/<分类>/`（`env` / `arch` / `props` / `vfx`）。
   ```json
   {
     "id": "ARCH-05",
     "name": "体素石灯柱",
     "category": "arch",
     "budget": 1500,
     "boxes": [{ "from": [2, 0, 2], "to": [13, 3, 13], "color": 4 }],
     "voxels": [[7, 11, 7, 62], [2, 3, 2, 0]]
   }
   ```
3. **刷新索引与预览验收**：运行 `python scripts/build_asset_index.py`，在 Viewer 中开启自动 Greedy Meshing，检查 **URP 跨端面数预算条为绿色** 与发光层次，导出 `.glb` 并勾选清单。

### 流程 C：2D 深空背景、星空粒子与特效贴图（`SKY` / `VFX` / `UI`）
1. **规范输出格式**：
   - 背景板（如 `SKY-01`）：16:9 高清无 UI PNG，深暗底色不抢前景角色视觉重心。
   - Additive 粒子图集（如 `SKY-02` `sky_02_starfield_sprites.png`）：**纯黑 `#000000` 底色**、2×2 规则网格切分，方便 Shader 直接按亮度做 `AdditiveBlending`。
   - UI 图标/卡牌：透明底 `@2x` PNG。
2. **接入预览台联调**：将背景与粒子接入 `tools/voxel-viewer/index.html` 的 `SKY-01 / SKY-02 / SKY-03` 图层，在统一暗黑深空环境下联调亮度与视差。

---

## 7. 日常操作命令速查与验收清单

### 常用命令（Windows PowerShell）

```powershell
# 1. 重新生成主力英雄与武器 .vox 资产
python generators/gen_hero.py

# 2. 渲染正交三视图预览图做轮廓/配色自检
python tools/vox_preview.py output/vox/Hero_Body.vox output/previews/Hero_Body_3view.png

# 3. 刷新全局资产索引（每次新增或改动资产后必跑）
python scripts/build_asset_index.py

# 4. 启动本地 H5 实时预览与验收台（默认 http://localhost:8090/tools/voxel-viewer/）
python -m http.server 8090
# 或直接双击 scripts/start_viewer.bat

# 5. 提交并推送至 GitHub Pages（如本地使用系统代理 127.0.0.1:7892）
git add .
git commit -m "feat(assets): <简要说明>"
git -c http.proxy=http://127.0.0.1:7892 -c https.proxy=http://127.0.0.1:7892 push
```

### 上线 / 交付验收 6 项红线
- [ ] **Bloom 纯净度**：头盔顶冠、胸甲、腰带与非发光金属金边周围**零白黄雾晕**；仅自发光眼缝、能量刃、符文盾、刀光泛光。
- [ ] **材质层次**：深蓝盔甲哑光厚重、金边锐利有金属反射、体素接缝 AO 清晰、脚底有柔和接触阴影。
- [ ] **特效通透与贴合**：符文圆盾镂空半透明不挡身；斩击刀光从护手剑根到剑尖紧贴剑刃无悬空偏移。
- [ ] **战棋俯视角（15%）通过**：切至 40° 俯角战棋视角，剪影与持盾挥剑动势清晰，无高频锯齿/摩尔纹。
- [ ] **预算与兼容性**：面数符合跨端预算（支持 Greedy Meshing / 后续减面合批），浏览器控制台 0 报错，支持一键导出 `.GLB`。
- [ ] **清单同步**：完成项在 [docs/neon_voxel_elements_checklist.md](neon_voxel_elements_checklist.md) 勾选 `[x]`，并同步推送更新在线预览页（https://justdifferent.github.io/mygame/tools/voxel-viewer/）。

---

## 8. 后续 Blender / Unity URP 交接映射速查

| 预览台模块 | Unity URP 正式工程落地方案 |
| :--- | :--- |
| `Hero_Body.vox`（9 分组） | 经 Blender 导入 `.vox`（按分组保留独立 Object/骨骼层级）→ 导出 `.fbx / .glb` → Unity Humanoid/Generic Rig |
| `config/palette.json` + 顶点 AO | 单张 `256×1` Point-Filter 调色板贴图 + `Emission Mask` + `Metallic/Smoothness Map` + Shader 乘顶点色 AO（全场景体素合批 SRP Batcher） |
| HDR `UnrealBloomPass(1.65 / 0.45 / 0.30)` | URP Volume → `Tonemapping (ACES)` + `Bloom (Threshold 1.5~1.7, Intensity 0.4~0.55, Scatter 0.35)` |
| `EnergyRuneShield` & `SlenderEnergySword` | 挂在 `LeftArm_Bracer` / `RightArm_Hand` 骨骼挂点下的 URP Unlit Additive Shader / VFX Graph Prefab |
| `swordSlashTrail`（`bladeBase`/`bladeTip`） | Unity 剑刃双空节点 `BladeBase`/`BladeTip` 驱动自定义 Mesh Trail / VFX Graph Ribbon（与本预览台完全同构） |
