# -*- coding: utf-8 -*-
"""
JSON 增强配置 ↔ Albumentations Compose 转换（核心兼容层）。

关键：输出的 transforms 列表格式 {"name","params","p"} 完全兼容
现有训练流程 gui_app/aug_dataset.py 的 _build_transform，
可直接粘贴到 albumentations_config 字段使用。
"""
import os
import numpy as np


# ============================================================
#  Albumentations 1.x → 2.x 参数适配层
#  让旧 JSON 配置（训练流程）在新版 albumentations 上工作。
#  返回 (params, name) —— name 可能被映射为新变换名。
# ============================================================
_PARAM_ADAPTATIONS = {
    # GaussNoise: var_limit=(10,30) → std_range=(sqrt(10)/255, sqrt(30)/255) 近似
    "GaussNoise": lambda p: {
        "std_range": (
            float((p.get("var_limit", (10, 30))[0]) ** 0.5) / 255.0,
            float((p.get("var_limit", (10, 30))[1]) ** 0.5) / 255.0,
        ),
        "mean_range": (0.0, 0.0),
    },
    # CoarseDropout: 旧 max_holes/max_height/max_width/fill_value
    "CoarseDropout": lambda p: {
        "num_holes_range": (
            int(p.get("min_holes", p.get("max_holes", 1))),
            int(p.get("max_holes", p.get("min_holes", 1))) + 1,
        ),
        "hole_height_range": (
            int(p.get("min_height", 0)),
            int(p.get("max_height", 32)) + 1,
        ),
        "hole_width_range": (
            int(p.get("min_width", 0)),
            int(p.get("max_width", 32)) + 1,
        ),
        "fill": p.get("fill_value", p.get("fill", 0)),
    },
    # ImageCompression: quality_lower → quality_range
    "ImageCompression": lambda p: {
        "quality_range": (
            int(p.get("quality_lower", 70)),
            int(p.get("quality_upper", 100)),
        ),
    },
}


def _adapt_params(name, params):
    """把旧参数转换为新版 albumentations 参数；无法识别的原样返回。"""
    adapt = _PARAM_ADAPTATIONS.get(name)
    if adapt:
        try:
            return adapt(params)
        except Exception:
            return params
    # 通用：移除已废弃的 always_apply
    p = dict(params)
    p.pop("always_apply", None)
    return p


def build_compose(transforms_cfg, seed=42, additional_targets=None):
    """
    从配置构建 Albumentations Compose（语义分割标准用法）。

    transforms_cfg: list of {"name","params","p"}
        - name: Albumentations 变换名 或 染色专用名（HEDJitter 等）
        - params: dict 参数
        - p: float 概率
    seed: int 随机种子，固定保证可复现
    additional_targets: 不再使用（保持签名向后兼容）。
        语义分割标准用法：mask 作为 'mask' 关键字传入，几何变换自动同步、
        颜色/模糊/噪声变换自动不碰 mask（image-only），无需 additional_targets。

    返回 (Compose 对象 或 None, error_msg)
    """
    try:
        import albumentations as A
        from albumentations.core.composition import Compose
    except Exception as e:
        return None, "无法加载 albumentations (可能 torch/cuda 环境问题): {}".format(
            str(e).replace(str(os.linesep), " ")[:80])

    # 局部导入染色变换（避免 albumentations 缺失时 import 失败）
    try:
        from stain_transforms import STAIN_CLASSES
    except Exception:
        STAIN_CLASSES = {}

    if seed is not None:
        try:
            import random as _r
            _r.seed(seed)
            np.random.seed(seed)
            try:
                import torch as _t
                _t.manual_seed(seed)
            except Exception:
                pass
        except Exception:
            pass

    transforms = []
    errors = []
    for item in (transforms_cfg or []):
        name = item.get("name", "")
        params = dict(item.get("params", {}))
        p = float(item.get("p", 0.5))

        # 染色专用变换优先（image-only，不碰 mask）
        if name in STAIN_CLASSES:
            try:
                transforms.append(STAIN_CLASSES[name](**_adapt_params(name, params), p=p))
            except Exception as e:
                errors.append("{}: {}".format(name, str(e)[:40]))
            continue

        # 标准 Albumentations 变换（应用 1.x→2.x 参数适配）
        cls = getattr(A, name, None)
        if cls is None:
            errors.append("{}: 未知变换".format(name))
            continue
        try:
            adapted = _adapt_params(name, params)
            transforms.append(cls(**adapted, p=p))
        except Exception as e:
            errors.append("{}: {}".format(name, str(e)[:40]))

    if not transforms:
        return None, "无有效变换" + ("（错误: {}）".format("; ".join(errors)) if errors else "")

    try:
        # 语义分割标准用法：mask 作为 'mask' 关键字。
        # is_check_shapes=False 允许 image(HxWx3) 与 mask(HxW) 共存。
        comp = Compose(transforms, is_check_shapes=False)
        return comp, ""
    except Exception as e:
        return None, "Compose 构建失败: {}".format(str(e)[:60])


def apply_compose(comp, image_np, mask_np):
    """
    安全应用 Compose。
    image_np: HxWx3 uint8
    mask_np:  HxW uint8（索引）

    返回 (aug_image, aug_mask, error_msg)
    """
    if comp is None:
        return image_np, mask_np, "无变换"
    try:
        result = comp(image=image_np, mask=mask_np)
        aug_img = result["image"]
        aug_mask = result.get("mask", mask_np)
        return aug_img, aug_mask, ""
    except Exception as e:
        return image_np, mask_np, "变换应用失败: {}".format(str(e)[:60])


# ============================================================
#  配置 <-> UI 状态 转换工具
# ============================================================
def config_to_dict(transforms_list, seed=42, name="custom"):
    """
    将 transforms list 封装为完整配置 JSON 字典（含元信息）。
    transforms 字段兼容训练流程。
    """
    return {
        "version": "1.0",
        "name": name,
        "seed": int(seed),
        "transforms": transforms_list,
    }


def extract_train_compatible(full_config):
    """
    从完整配置中提取训练兼容的 transforms list。
    返回 list of {"name","params","p"}，可直接给 albumentations_config。
    """
    if isinstance(full_config, list):
        return full_config
    if isinstance(full_config, dict):
        return full_config.get("transforms", [])
    return []
