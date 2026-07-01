# -*- coding: utf-8 -*-
"""
数据增强 5 大类注册表（核心数据结构）。

每个变换项结构：
{
    "key":     str,  Albumentations 变换名或染色自定义名
    "label":   str,  显示名
    "group":   str,  "color" | "spatial" | "blur" | "noise" | "dropout"
                    color/spatial 决定是否联动 mask
    "default_p": float,
    "params":  dict, 默认参数（用户不暴露详细参数，走预设）
    "image_only": bool, True 表示只作用于 image，不碰 mask（保染色/亮度语义）
    "stain":   bool, 是否染色专用（注册到颜色类折叠区）
}

分组顺序即 UI 显示顺序。
"""
from config import STAIN_TRANSFORMS

# group → 是否作用于 mask（spatial 类需要 mask 同步几何变换）
GROUP_MASK_BEHAVIOR = {
    "color":   "noop",    # 颜色变换对 mask 无副作用
    "spatial": "sync",    # 几何变换必须 mask 同步
    "crop":    "sync",    # 裁剪变换必须 mask 同步
    "blur":    "noop",
    "noise":   "noop",
    "dropout": "noop",
}

# ============================================================
#  5 大类变换定义
# ============================================================
AUG_CATEGORIES = [
    {
        "name": "① 像素颜色类",
        "group": "color",
        "items": [
            {"key": "RandomBrightnessContrast", "label": "亮度对比度",
             "default_p": 0.5, "params": {"brightness_limit": 0.2, "contrast_limit": 0.2}},
            {"key": "HueSaturationValue", "label": "色调饱和度",
             "default_p": 0.3, "params": {"hue_shift_limit": 10, "sat_shift_limit": 20, "val_shift_limit": 10}},
            {"key": "RandomGamma", "label": "Gamma校正",
             "default_p": 0.3, "params": {"gamma_limit": (80, 120)}},
            {"key": "CLAHE", "label": "CLAHE增强",
             "default_p": 0.3, "params": {"clip_limit": 2.0, "tile_grid_size": (8, 8)}},
            {"key": "Equalize", "label": "直方图均衡",
             "default_p": 0.2, "params": {}},
            {"key": "ChannelShuffle", "label": "通道打乱",
             "default_p": 0.1, "params": {}},
        ],
    },
    {
        "name": "🔬 染色专用类",   # 折叠区，含 image_only 染色变换
        "group": "color",
        "collapsible": True,
        "stain": True,
        "items": [
            {"key": "HEDJitter", "label": "HED染色抖动",
             "default_p": 0.3, "params": STAIN_TRANSFORMS["HEDJitter"]["params"],
             "image_only": True, "stain": True},
            {"key": "HSVJitter", "label": "HSV染色抖动",
             "default_p": 0.3, "params": STAIN_TRANSFORMS["HSVJitter"]["params"],
             "image_only": True, "stain": True},
            {"key": "StainAugment", "label": "Macenko染色扰动",
             "default_p": 0.3, "params": STAIN_TRANSFORMS["StainAugment"]["params"],
             "image_only": True, "stain": True},
            {"key": "RandomToneCurve", "label": "色调曲线扰动",
             "default_p": 0.2, "params": STAIN_TRANSFORMS["RandomToneCurve"]["params"],
             "image_only": True, "stain": True},
        ],
    },
    {
        "name": "② 几何空间类",
        "group": "spatial",
        "items": [
            {"key": "HorizontalFlip", "label": "水平翻转",
             "default_p": 0.5, "params": {}},
            {"key": "VerticalFlip", "label": "垂直翻转",
             "default_p": 0.5, "params": {}},
            {"key": "RandomRotate90", "label": "90度随机旋转",
             "default_p": 0.3, "params": {}},
            {"key": "ShiftScaleRotate", "label": "平移缩放旋转",
             "default_p": 0.3, "params": {"shift_limit": 0.0625, "scale_limit": 0.1, "rotate_limit": 15,
                                          "border_mode": 0}},
            {"key": "ElasticTransform", "label": "弹性变形",
             "default_p": 0.2, "params": {"alpha_affine": 20, "border_mode": 0}},
            {"key": "GridDistortion", "label": "网格扭曲",
             "default_p": 0.2, "params": {"border_mode": 0}},
        ],
    },
    {
        "name": "③ 模糊类",
        "group": "blur",
        "items": [
            {"key": "Blur", "label": "模糊",
             "default_p": 0.3, "params": {"blur_limit": 3}},
            {"key": "GaussianBlur", "label": "高斯模糊",
             "default_p": 0.3, "params": {"blur_limit": (3, 5)}},
            {"key": "MotionBlur", "label": "运动模糊",
             "default_p": 0.2, "params": {"blur_limit": 3}},
            {"key": "DefocusBlur", "label": "散焦模糊",
             "default_p": 0.2, "params": {}},
        ],
    },
    {
        "name": "④ 噪声类",
        "group": "noise",
        "items": [
            {"key": "GaussNoise", "label": "高斯噪声",
             "default_p": 0.2, "params": {"var_limit": (10.0, 30.0)}},
            {"key": "ISONoise", "label": "ISO噪声",
             "default_p": 0.2, "params": {}},
            {"key": "ImageCompression", "label": "JPEG压缩",
             "default_p": 0.2, "params": {"quality_lower": 70}},
            {"key": "MultiplicativeNoise", "label": "乘性噪声",
             "default_p": 0.2, "params": {"multiplier": (0.9, 1.1)}},
        ],
    },
    {
        "name": "⑤ 遮挡/损坏类",
        "group": "dropout",
        "items": [
            {"key": "CoarseDropout", "label": "随机遮挡",
             "default_p": 0.1, "params": {"max_holes": 4, "max_height": 32, "max_width": 32, "fill_value": 128}},
            {"key": "GridDropout", "label": "网格遮挡",
             "default_p": 0.1, "params": {"ratio": 0.5}},
        ],
    },
    {
        "name": "⑥ 裁剪类",
        "group": "crop",
        "items": [
            {"key": "RandomCrop", "label": "随机裁剪",
             "default_p": 0.4, "params": {"height": 1024, "width": 1024}},
            {"key": "CenterCrop", "label": "中心裁剪",
             "default_p": 0.4, "params": {"height": 1024, "width": 1024}},
            {"key": "RandomResizedCrop", "label": "缩放后随机裁剪",
             "default_p": 0.3, "params": {"height": 1024, "width": 1024,
                                            "scale": (0.5, 1.0), "ratio": (0.75, 1.33)}},
            {"key": "CropNonEmptyMaskIfExists", "label": "按非空Mask裁剪",
             "default_p": 0.3, "params": {"height": 1024, "width": 1024}},
        ],
    },
]

# ============================================================
#  预设（沿用 gui_app/aug_dataset.py PRESETS）
# ============================================================
PRESETS = {
    "light": [
        {"name": "Blur", "params": {"blur_limit": 3}, "p": 0.3},
        {"name": "RandomBrightnessContrast",
         "params": {"brightness_limit": 0.15, "contrast_limit": 0.15}, "p": 0.5},
    ],
    "medium": [
        {"name": "Blur", "params": {"blur_limit": 3}, "p": 0.3},
        {"name": "RandomBrightnessContrast",
         "params": {"brightness_limit": 0.2, "contrast_limit": 0.2}, "p": 0.5},
        {"name": "GaussNoise", "params": {"var_limit": (10.0, 30.0)}, "p": 0.2},
        {"name": "CLAHE", "params": {"clip_limit": 2.0, "tile_grid_size": (8, 8)}, "p": 0.3},
        {"name": "HueSaturationValue",
         "params": {"hue_shift_limit": 10, "sat_shift_limit": 20, "val_shift_limit": 10}, "p": 0.3},
    ],
    "heavy": [
        {"name": "Blur", "params": {"blur_limit": 5}, "p": 0.4},
        {"name": "RandomBrightnessContrast",
         "params": {"brightness_limit": 0.3, "contrast_limit": 0.3}, "p": 0.6},
        {"name": "GaussNoise", "params": {"var_limit": (10.0, 50.0)}, "p": 0.3},
        {"name": "CLAHE", "params": {"clip_limit": 3.0, "tile_grid_size": (8, 8)}, "p": 0.4},
        {"name": "HueSaturationValue",
         "params": {"hue_shift_limit": 20, "sat_shift_limit": 30, "val_shift_limit": 20}, "p": 0.4},
        {"name": "Sharpen", "params": {"alpha": (0.2, 0.5), "lightness": (0.5, 1.0)}, "p": 0.2},
        {"name": "RandomGamma", "params": {"gamma_limit": (80, 120)}, "p": 0.3},
        {"name": "CoarseDropout",
         "params": {"max_holes": 4, "max_height": 32, "max_width": 32, "fill_value": 128}, "p": 0.1},
    ],
}

# 预设 → 该启用哪些 key（用于 UI 勾选映射）
PRESET_KEYS = {
    "light":   {"Blur", "RandomBrightnessContrast"},
    "medium":  {"Blur", "RandomBrightnessContrast", "GaussNoise", "CLAHE", "HueSaturationValue"},
    "heavy":   {"Blur", "RandomBrightnessContrast", "GaussNoise", "CLAHE", "HueSaturationValue",
                "Sharpen", "RandomGamma", "CoarseDropout"},
}


def all_items_flat():
    """展平所有变换项，返回 list of dict。"""
    out = []
    for cat in AUG_CATEGORIES:
        for it in cat["items"]:
            out.append(dict(it))
    return out


def item_lookup():
    """key → item dict，便于按 key 取默认参数。"""
    return {it["key"]: it for it in all_items_flat()}


def is_image_only(key):
    """该变换是否仅作用于 image（不碰 mask）。"""
    it = item_lookup().get(key)
    if it and it.get("image_only"):
        return True
    if key in STAIN_TRANSFORMS and STAIN_TRANSFORMS[key]["image_only"]:
        return True
    return False
