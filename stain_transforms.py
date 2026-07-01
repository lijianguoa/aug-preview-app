# -*- coding: utf-8 -*-
"""
显微染色专用数据增强变换（image-only，不碰 mask）。

设计原则：
- 染色图像（H&E、IHC 等）的颜色具有语义（不同染色对应不同光谱特征），
  通用 HSV 抖动会破坏染色特异性，因此提供染色感知的扰动。
- 全部继承 albumentations.ImageOnlyTransform，仅作用于 image。
- 失败时优雅回退到原图，不中断流程。
"""
import numpy as np

try:
    from albumentations import ImageOnlyTransform
except Exception:  # albumentations 未安装时定义占位基类，便于 import 测试
    class ImageOnlyTransform(object):
        def __init__(self, always_apply=False, p=0.5):
            self.always_apply = always_apply
            self.p = p

        def apply(self, img, **params):
            return img

        def get_params(self):
            return {}


# ============================================================
#  HED 染色抖动（适合 H&E 染色）
#  参考 Tellez et al. "Quantifying the effects of data augmentation..."
# ============================================================
class HEDJitter(ImageOnlyTransform):
    """
    在 HED 颜色空间对 H/E/D 三通道独立施加随机缩放（alpha）和偏置（beta）。
    alpha 控制染色浓度变化，beta 控制染色色调偏移。
    """

    def __init__(self, alpha=0.05, beta=0.05, p=0.5):
        super().__init__(p=p)
        self.alpha = float(alpha)
        self.beta = float(beta)
        self._he_mat = np.array([
            [0.65, 0.70, 0.29],
            [0.07, 0.99, 0.11],
            [0.27, 0.57, 0.78],
        ], dtype=np.float32)
        self._he_inv = np.linalg.inv(self._he_mat)
        # 最大 alpha/beta 缩放范围
        self._alpha_range = (1.0 - alpha, 1.0 + alpha)
        self._beta_range = (-beta, beta)

    def apply(self, img, **params):
        try:
            img = img.astype(np.float32)
            # 归一化到 [0,1]
            img_n = img / 255.0
            # 去对数 → OD 空间
            od = -np.log(np.clip(img_n, 1e-6, 1.0) + 1e-6)
            # 转 HED
            hed = od @ np.linalg.inv(self._he_mat).T

            rng = np.random
            alpha_factors = rng.uniform(*self._alpha_range, size=3)
            beta_factors = rng.uniform(*self._beta_range, size=3)
            hed = hed * alpha_factors + beta_factors

            od_back = hed @ self._he_mat.T
            img_back = np.exp(-od_back)
            img_back = np.clip(img_back * 255.0, 0, 255).astype(np.uint8)
            return img_back
        except Exception:
            return img.astype(np.uint8)

    def get_params_dependent_on_targets(self, targets):
        return {}


# ============================================================
#  HSV 染色抖动（联合抖动，比独立 HSV 抖动更温和）
# ============================================================
class HSVJitter(ImageOnlyTransform):
    def __init__(self, max_hsv_shift=(10, 20, 10), p=0.5):
        super().__init__(p=p)
        self.max_hsv_shift = tuple(max_hsv_shift)

    def apply(self, img, **params):
        try:
            import cv2
            img = img.astype(np.uint8)
            hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV).astype(np.int16)
            h_shift = np.random.randint(-self.max_hsv_shift[0], self.max_hsv_shift[0] + 1)
            s_shift = np.random.randint(-self.max_hsv_shift[1], self.max_hsv_shift[1] + 1)
            v_shift = np.random.randint(-self.max_hsv_shift[2], self.max_hsv_shift[2] + 1)
            hsv[..., 0] = (hsv[..., 0] + h_shift) % 180
            hsv[..., 1] = np.clip(hsv[..., 1] + s_shift, 0, 255)
            hsv[..., 2] = np.clip(hsv[..., 2] + v_shift, 0, 255)
            return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
        except Exception:
            return img.astype(np.uint8)


# ============================================================
#  Macenko 染色矩阵扰动（StainAugment）
#  简化版：用平均染色矩阵 + SVD 扰动；完整 Macenko 需参考图，开销大
# ============================================================
class StainAugment(ImageOnlyTransform):
    """
    基于 Tellez 的 stain augmentation 简化实现：
    用标准 H&E 染色矩阵做 SVD 扰动。
    sigma1/sigma2 控制染色浓度波动，alpha1/alpha2 控制染色比例波动。
    """

    def __init__(self, sigma1=0.2, sigma2=0.2, alpha1=0.2, alpha2=0.2,
                 p=0.5):
        super().__init__(p=p)
        self.sigma1 = float(sigma1)
        self.sigma2 = float(sigma2)
        self.alpha1 = float(alpha1)
        self.alpha2 = float(alpha2)
        self._he_mat = np.array([
            [0.5626, 0.2159],
            [0.7201, 0.8012],
            [0.4062, 0.6453],
        ], dtype=np.float32)

    def apply(self, img, **params):
        try:
            img = img.astype(np.float32)
            img_n = img / 255.0
            od = -np.log(np.clip(img_n, 1e-6, 1.0) + 1e-6)

            # 扰动染色矩阵
            h = self._he_mat[:, 0]
            e = self._he_mat[:, 1]
            he_new = np.stack([h, e], axis=1)
            he_new[:, 0] *= np.clip(np.random.uniform(1 - self.sigma1, 1 + self.sigma1), 0.5, 1.5)
            he_new[:, 1] *= np.clip(np.random.uniform(1 - self.sigma2, 1 + self.sigma2), 0.5, 1.5)

            # 用最小二乘反解浓度
            concentrations, *_ = np.linalg.lstsq(he_new, od.reshape(-1, 3).T, rcond=None)
            od_new = (he_new @ concentrations).T.reshape(od.shape)
            img_back = np.exp(-od_new)
            img_back = np.clip(img_back * 255.0, 0, 255).astype(np.uint8)
            return img_back
        except Exception:
            return img.astype(np.uint8)


# ============================================================
#  随机色调曲线扰动
# ============================================================
class RandomToneCurve(ImageOnlyTransform):
    def __init__(self, scale=0.1, p=0.5):
        super().__init__(p=p)
        self.scale = float(scale)

    def apply(self, img, **params):
        try:
            img = img.astype(np.uint8)
            out = img.copy()
            for c in range(3):
                lut = np.arange(256, dtype=np.float32)
                # 随机平滑扰动
                knots = np.linspace(0, 255, 6)
                vals = knots + np.random.uniform(-self.scale * 255, self.scale * 255, size=6)
                vals = np.sort(np.clip(vals, 0, 255))
                from numpy import interp
                lut = interp(np.arange(256), knots, vals)
                out[..., c] = np.clip(lut[img[..., c]], 0, 255).astype(np.uint8)
            return out
        except Exception:
            return img.astype(np.uint8)


# ============================================================
#  注册表：名称 → 类
# ============================================================
STAIN_CLASSES = {
    "HEDJitter": HEDJitter,
    "HSVJitter": HSVJitter,
    "StainAugment": StainAugment,
    "RandomToneCurve": RandomToneCurve,
}
