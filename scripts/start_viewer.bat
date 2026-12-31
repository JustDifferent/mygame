@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo [1/2] 正在扫描 assets/ 目录并刷新路径索引...
python scripts\build_asset_index.py
echo [2/2] 正在启动本地资产预览服务 http://localhost:8090/tools/voxel-viewer/ ...
start "" "http://localhost:8090/tools/voxel-viewer/"
python -m http.server 8090
