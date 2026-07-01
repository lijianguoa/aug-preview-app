# -*- coding: utf-8 -*-
"""
数据集加载：拖文件夹自动配对 image/mask。

约定（与原项目 VOC2007 布局兼容）：
- image 后缀: .jpg .jpeg .png .bmp .tif .tiff
- mask  后缀: .png（单通道索引）
- 按 stem（去后缀文件名）配对，同名 image/mask 配为一组。
- 也支持单独拖入 image 或 mask 文件，自动在同级目录找配对。
"""
import os

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff")
MASK_EXTS = (".png",)


class SamplePair(object):
    """一组 image+mask 配对。"""
    __slots__ = ("stem", "image_path", "mask_path")

    def __init__(self, stem, image_path, mask_path):
        self.stem = stem
        self.image_path = image_path
        self.mask_path = mask_path

    @property
    def has_mask(self):
        return self.mask_path is not None and os.path.exists(self.mask_path)

    def __repr__(self):
        flag = "✓" if self.has_mask else "✗"
        return "{} [mask {}]".format(self.stem, flag)


def _candidate_image_files(folder):
    out = []
    for f in os.listdir(folder):
        ext = os.path.splitext(f)[1].lower()
        if ext in IMAGE_EXTS:
            out.append(f)
    return sorted(out)


def _find_mask_for(stem, folder, hint_ext=None):
    """在同一目录下找 mask。优先与 image 不同后缀的 .png（避免 image 本身是 .png 时把自己当 mask）。"""
    # 优先 .png
    for ext in MASK_EXTS:
        p = os.path.join(folder, stem + ext)
        if os.path.exists(p):
            return p
    return None


def scan_folder(folder):
    """
    扫描文件夹，自动配对 image/mask。
    返回 list of SamplePair（按 stem 排序）。
    """
    pairs = []
    if not folder or not os.path.isdir(folder):
        return pairs

    seen_stems = set()
    for f in _candidate_image_files(folder):
        stem, ext = os.path.splitext(f)
        if stem in seen_stems:
            continue
        seen_stems.add(stem)
        img_path = os.path.join(folder, f)
        mask_path = _find_mask_for(stem, folder)
        # 避免把 image 本身（如 xxx.png）当作自己的 mask：要求 mask 与 image 不是同一文件
        if mask_path and os.path.abspath(mask_path) == os.path.abspath(img_path):
            mask_path = None
        pairs.append(SamplePair(stem, img_path, mask_path))
    return pairs


def scan_voc(voc_root):
    """
    扫描 VOC2007 布局：VOC2007/JPEGImages/*.jpg + VOC2007/SegmentationClass/*.png。
    返回 list of SamplePair。
    """
    img_dir = os.path.join(voc_root, "JPEGImages")
    seg_dir = os.path.join(voc_root, "SegmentationClass")
    pairs = []
    if not os.path.isdir(img_dir):
        return pairs
    seg_dir_ok = os.path.isdir(seg_dir)
    for f in sorted(os.listdir(img_dir)):
        ext = os.path.splitext(f)[1].lower()
        if ext not in IMAGE_EXTS:
            continue
        stem = os.path.splitext(f)[0]
        mask_path = None
        if seg_dir_ok:
            for mext in MASK_EXTS:
                mp = os.path.join(seg_dir, stem + mext)
                if os.path.exists(mp):
                    mask_path = mp
                    break
        pairs.append(SamplePair(stem, os.path.join(img_dir, f), mask_path))
    return pairs


def find_pair_for_single_file(file_path):
    """
    拖入单个文件时，在同目录找配对。
    返回 SamplePair 或 None。
    """
    if not file_path or not os.path.exists(file_path):
        return None
    folder = os.path.dirname(file_path)
    stem, ext = os.path.splitext(os.path.basename(file_path))
    ext = ext.lower()

    if ext in IMAGE_EXTS:
        img_path = file_path
        mask_path = _find_mask_for(stem, folder)
        if mask_path and os.path.abspath(mask_path) == os.path.abspath(img_path):
            mask_path = None
        return SamplePair(stem, img_path, mask_path)

    # 拖入的是 mask，反查 image
    mask_path = file_path
    img_path = None
    for iext in IMAGE_EXTS:
        ip = os.path.join(folder, stem + iext)
        if os.path.exists(ip):
            img_path = ip
            break
    if img_path is None:
        return None
    return SamplePair(stem, img_path, mask_path)


def load_image_rgb(path):
    """加载为 RGB numpy uint8。"""
    from PIL import Image
    import numpy as np
    img = Image.open(path)
    if img.mode != "RGB":
        img = img.convert("RGB")
    return np.array(img)


def load_mask_index(path):
    """
    加载 mask 为单通道类别索引 numpy uint8。

    关键：项目 mask 是 mode='P' 的 8-bit indexed palette PNG，
    真正的类别索引是 palette 的索引值（如 [0,1,2,3,4]），
    不是 convert('L') 后的灰度值（如 [0,15,38,75,113]）。
    因此必须直接读 mode='P' 的索引，不能 convert('L')。
    对于已经是 'L' 模式的 mask，则直接读取（值即索引）。
    """
    from PIL import Image
    import numpy as np
    img = Image.open(path)
    if img.mode == "P":
        # 8-bit 调色板：像素值就是类别索引
        return np.array(img)
    if img.mode == "L":
        # 已经是单通道索引（值即类别索引）
        return np.array(img)
    # RGB/RGBA 等其他模式：无法直接得到索引，转灰度兜底（可能不准，会警告）
    import warnings
    warnings.warn("mask 不是索引或灰度模式 ({}), 已转灰度，类别索引可能不准: {}".format(img.mode, path))
    return np.array(img.convert("L"))
