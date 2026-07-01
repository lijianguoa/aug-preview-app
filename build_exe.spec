# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec — AugPreviewApp (onedir, windowed)
用法: pyinstaller --noconfirm build_exe.spec

注意：若环境有 torch 但 DLL 异常，请在运行前设置：
    set EXCLUDE_TORCH=1   (将自动排除 torch 模块)
"""

import os, sys

_block_cipher = None

# 根据环境变量决定是否排除 torch
EXCLUDE_MODULES = []
if os.environ.get("EXCLUDE_TORCH", "").strip() in ("1", "yes", "true"):
    EXCLUDE_MODULES = ["torch", "torchvision", "torchaudio"]

HIDDEN_IMPORTS = [
    "albumentations",
    "albumentations.augmentations",
    "albumentations.augmentations.transforms",
    "skimage",
    "skimage.color",
    "skimage.morphology",
    "matplotlib",
    "matplotlib.backends.backend_agg",
]

a = Analysis(
    ['main.py'],
    pathex=[os.path.abspath(os.path.dirname(__file__))],
    binaries=[],
    datas=[],
    hiddenimports=HIDDEN_IMPORTS,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDE_MODULES + ["_tkinter"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=_block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=_block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="AugPreviewApp",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
