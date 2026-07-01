@echo off
REM ============================================================
REM AugPreviewApp — 无 Torch 打包脚本
REM 适用：包含 torch 但 DLL 异常的环境
REM 方案：排除 torch，保持其他增强功能
REM ============================================================
echo ====================================
echo  AugPreviewApp — 无Torch打包
REM ====================================

where pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [错误] 未找到 pyinstaller
    exit /b 1
)

rmdir /s /q dist\AugPreviewApp 2>nul
rmdir /s /q build 2>nul

pyinstaller --noconfirm ^
    --onedir ^
    --windowed ^
    --name AugPreviewApp ^
    --exclude-module torch ^
    --exclude-module torchvision ^
    --hidden-import albumentations ^
    --hidden-import albumentations.augmentations ^
    --hidden-import skimage.color ^
    --hidden-import matplotlib.backends.backend_agg ^
    main.py

if %ERRORLEVEL% neq 0 (
    echo [错误] 打包失败
    exit /b 1
)

echo 输出目录: %CD%\dist\AugPreviewApp\
echo ====================================
