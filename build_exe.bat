@echo off
REM ============================================================
REM AugPreviewApp — 一键打包脚本 (PyInstaller onedir)
REM ============================================================
echo ====================================
echo  AugPreviewApp — 开始打包
echo ====================================
echo.

REM 检查 pyinstaller
where pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [错误] 未找到 pyinstaller，请先安装: pip install pyinstaller
    exit /b 1
)

REM 安装必要依赖
echo [1/3] 检查依赖...
pip install -r requirements.txt -q

REM 清理旧构建
rmdir /s /q dist\AugPreviewApp 2>nul
rmdir /s /q build 2>nul

REM 打包
echo [2/3] 打包中...
pyinstaller --noconfirm ^
    --onedir ^
    --windowed ^
    --name AugPreviewApp ^
    --add-data "README.md;." ^
    --hidden-import albumentations ^
    --hidden-import albumentations.augmentations ^
    --hidden-import skimage.color ^
    --hidden-import matplotlib.backends.backend_agg ^
    main.py

if %ERRORLEVEL% neq 0 (
    echo [错误] 打包失败
    exit /b 1
)

echo [3/3] 打包完成！
echo.
echo 输出目录: %CD%\dist\AugPreviewApp\
echo 运行: %CD%\dist\AugPreviewApp\AugPreviewApp.exe
echo.
echo 提示：如果目标机器没有 CUDA/GPU，可能需要排除 torch
echo 编辑 build_exe_no_torch.bat 或使用 pyinstaller --exclude-module torch
echo ====================================
