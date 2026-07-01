# -*- coding: utf-8 -*-
"""
导出/导入：
1. 参数 JSON 导入/导出（兼容训练流程的 albumentations_config）
2. 索引 PNG + 彩色 PNG 双存（mask）
3. 当前对比图导出（4 张分图 + 2×2 合成图）

所有导出默认写到 config.OUTPUT_DIR，不污染原数据集。
"""
import os
import json
import numpy as np


# ============================================================
#  参数 JSON 导入/导出
# ============================================================
def export_config_json(full_config, path):
    """导出完整配置 JSON（含 transforms/seed/version）。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(full_config, f, ensure_ascii=False, indent=2)
    return path


def import_config_json(path):
    """
    导入配置 JSON。
    支持两种格式：
    - 完整 {"version","seed","transforms":[...]}
    - 仅 transforms list [{"name","params","p"}, ...]（直接兼容训练流程）
    返回 (full_config_dict, error_msg)
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception as e:
        return None, "读取失败: {}".format(str(e)[:60])

    if isinstance(raw, list):
        # 直接是 transforms list
        return {"version": "1.0", "name": "imported", "seed": 42, "transforms": raw}, ""
    if isinstance(raw, dict):
        # 兼容旧字段 albumentations_config
        if "transforms" not in raw and "albumentations_config" in raw:
            raw = {
                "version": "1.0", "name": "imported",
                "seed": raw.get("seed", 42),
                "transforms": raw["albumentations_config"],
            }
        return raw, ""
    return None, "格式不支持"


def export_train_config_txt(full_config, path):
    """
    导出仅训练兼容的 transforms JSON（list 格式），
    可直接粘贴到 gui_app 的 albumentations_config 字段。
    """
    from alb_builder import extract_train_compatible
    tlist = extract_train_compatible(full_config)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(tlist, f, ensure_ascii=False, indent=2)
    return path


# ============================================================
#  mask 双存（索引 PNG + 彩色 PNG）
# ============================================================
def save_mask_index_png(mask_np, path):
    """保存单通道索引 PNG（像素=类别索引，可直接训练）。"""
    from PIL import Image
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(mask_np.astype(np.uint8), mode="L").save(path)
    return path


def save_mask_color_png(mask_np, path, num_classes=None, palette=None):
    """保存 RGB 彩色 PNG（展示用）。"""
    from config import colorize_mask
    from PIL import Image
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    rgb = colorize_mask(mask_np, num_classes=num_classes, palette=palette)
    Image.fromarray(rgb, mode="RGB").save(path)
    return path


def save_image_png(image_np, path):
    """保存 RGB image。"""
    from PIL import Image
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(image_np.astype(np.uint8), mode="RGB").save(path)
    return path


# ============================================================
#  对比图导出（4 分图 + 2×2 合成图）
# ============================================================
def export_comparison(orig_img, aug_img, orig_mask, aug_mask,
                      out_dir, stem, num_classes=None, palette=None,
                      class_names=None):
    """
    导出当前样本的完整对比：
    - {stem}_00_original.png
    - {stem}_01_augmented.png
    - {stem}_02_mask_original_color.png
    - {stem}_03_mask_augmented_color.png
    - {stem}_comparison.png  (2×2 合成图)
    - {stem}_mask_aug_index.png  (索引 mask, 可训练)
    返回输出文件列表。
    """
    from config import colorize_mask
    os.makedirs(out_dir, exist_ok=True)
    out = []

    p = os.path.join(out_dir, "{}_00_original.png".format(stem))
    save_image_png(orig_img, p); out.append(p)

    p = os.path.join(out_dir, "{}_01_augmented.png".format(stem))
    save_image_png(aug_img, p); out.append(p)

    om = colorize_mask(orig_mask, num_classes=num_classes, palette=palette)
    p = os.path.join(out_dir, "{}_02_mask_original_color.png".format(stem))
    save_image_png(om, p); out.append(p)

    am = colorize_mask(aug_mask, num_classes=num_classes, palette=palette)
    p = os.path.join(out_dir, "{}_03_mask_augmented_color.png".format(stem))
    save_image_png(am, p); out.append(p)

    p = os.path.join(out_dir, "{}_mask_aug_index.png".format(stem))
    save_mask_index_png(aug_mask, p); out.append(p)

    # 2×2 合成图
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(2, 2, figsize=(10, 10))
        axes[0, 0].imshow(orig_img); axes[0, 0].set_title("Original", fontsize=11)
        axes[0, 1].imshow(aug_img); axes[0, 1].set_title("Augmented", fontsize=11)
        axes[1, 0].imshow(om); axes[1, 0].set_title("Mask Original", fontsize=11)
        axes[1, 1].imshow(am); axes[1, 1].set_title("Mask Augmented", fontsize=11)
        for ax in axes.flat:
            ax.axis("off")
        plt.tight_layout()
        p = os.path.join(out_dir, "{}_comparison.png".format(stem))
        plt.savefig(p, dpi=150, bbox_inches="tight")
        plt.close()
        out.append(p)
    except Exception as e:
        print("[export] 合成图导出失败: {}".format(e))

    return out


def export_mask_only(mask_np, out_dir, stem, suffix, num_classes=None, palette=None):
    """
    仅导出某个 mask 的双存（用户单独点"导出 mask"按钮）。
    suffix: 'original' 或 'augmented'
    """
    os.makedirs(out_dir, exist_ok=True)
    idx_p = os.path.join(out_dir, "{}_mask_{}_index.png".format(stem, suffix))
    col_p = os.path.join(out_dir, "{}_mask_{}_color.png".format(stem, suffix))
    save_mask_index_png(mask_np, idx_p)
    save_mask_color_png(mask_np, col_p, num_classes=num_classes, palette=palette)
    return idx_p, col_p
