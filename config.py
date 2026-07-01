# -*- coding: utf-8 -*-
"""
配置：类别定义、颜色调色板、染色专用变换注册。

保持与原项目兼容：
- 类别名与 gui_app/config_schema.py、model_data/unet.yaml 一致：
  background, small, in, big, out （共 5 类，索引 0=背景）
- mask 为单通道 8-bit 索引图，像素值 = 类别索引。
"""
import os

# ============================================================
#  类别定义（与原项目 model_data/unet.yaml 一致）
# ============================================================
DEFAULT_CLASSES = ["background", "small", "in", "big", "out"]

# ============================================================
#  离散彩色调色板（用于 mask 可视化）
#  固定颜色，确保不同样本视觉一致；背景=黑
# ============================================================
DEFAULT_PALETTE = [
    (0, 0, 0),        # 0 background  黑
    (255, 0, 0),      # 1 small       红
    (0, 255, 0),      # 2 in          绿
    (0, 128, 255),    # 3 big         橙蓝
    (255, 0, 255),    # 4 out         品红
    # 预留扩展
    (255, 255, 0),
    (0, 255, 255),
    (128, 0, 255),
    (255, 128, 0),
    (128, 255, 0),
]

def colorize_mask(mask_np, num_classes=None, palette=None):
    """
    将单通道索引 mask 转为 RGB 彩色图（numpy HxWx3 uint8）。
    超出调色板的索引用白色兜底。
    """
    import numpy as np
    if palette is None:
        palette = DEFAULT_PALETTE
    pal = np.array(palette, dtype=np.uint8)
    m = np.asarray(mask_np)
    if num_classes is not None:
        m = np.clip(m, 0, num_classes - 1)
    out = np.zeros((m.shape[0], m.shape[1], 3), dtype=np.uint8)
    for idx in range(min(len(pal), int(m.max()) + 1) if m.size else 0):
        out[m == idx] = pal[idx]
    # 超出调色板的索引 → 白色
    if m.size and int(m.max()) >= len(pal):
        out[m >= len(pal)] = (255, 255, 255)
    return out


def class_pixel_counts(mask_np, num_classes=None):
    """统计每个类别的像素数，返回 dict {idx: count}。"""
    import numpy as np
    m = np.asarray(mask_np)
    counts = {}
    upper = (num_classes or (int(m.max()) + 1)) if m.size else 0
    for idx in range(upper):
        counts[idx] = int(np.sum(m == idx))
    return counts


# ============================================================
#  染色专用变换注册（名称 → 是否作用于 mask）
#  真正的类实现见 stain_transforms.py，这里只做登记
# ============================================================
# key 是否为染色专用变换（image-only，不碰 mask）
STAIN_TRANSFORMS = {
    "HEDJitter": {
        "image_only": True,
        "params": {"alpha": 0.05, "beta": 0.05},
        "label": "HED染色抖动(HE)",
        "desc": "分离H/E/D染色通道后抖动，保染色语义，适合H&E/染色切片",
    },
    "HSVJitter": {
        "image_only": True,
        "params": {"max_hsv_shift": (10, 20, 10)},
        "label": "HSV染色抖动",
        "desc": "染色色调/饱和/明度联合抖动",
    },
    "StainAugment": {
        "image_only": True,
        "params": {"sigma1": 0.2, "sigma2": 0.2, "alpha1": 0.2, "alpha2": 0.2},
        "label": "Macenko染色矩阵扰动",
        "desc": "SVD分解染色矩阵后扰动，需参考图，回退为均值扰动",
    },
    "RandomToneCurve": {
        "image_only": True,
        "params": {"scale": 0.1},
        "label": "色调曲线扰动",
        "desc": "对R/G/B分别施加随机平滑色调曲线",
    },
}


# ============================================================
#  路径
# ============================================================
APP_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(APP_DIR, "output")
DEFAULT_VOC_PATH = os.path.join(
    os.path.dirname(APP_DIR), "VOCdevkit", "VOC2007"
)
