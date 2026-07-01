# -*- coding: utf-8 -*-
"""
主窗口：组合样本列表 + 增强面板 + 2×2 联动视图。

功能：
- 实时自动预览（参数/种子/换样本变化 → 防抖 → 重算增强）
- mask 彩色 + 悬停查询（状态栏显示类别名/索引/像素数）
- 工具栏：适应窗口 / 放大 / 缩小
- 导出：参数 JSON（含训练兼容格式）/ 当前对比图 / mask 双存
"""
import os
import numpy as np

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QAction, QLabel, QStatusBar, QFileDialog, QMessageBox, QToolBar,
)

from config import (
    DEFAULT_CLASSES, DEFAULT_PALETTE, DEFAULT_VOC_PATH, OUTPUT_DIR,
    colorize_mask, class_pixel_counts,
)
from dataset_loader import load_image_rgb, load_mask_index, SamplePair
from alb_builder import build_compose, apply_compose, config_to_dict
from exporters import (
    export_config_json, import_config_json, export_train_config_txt,
    export_comparison, export_mask_only,
)
from widgets.linked_view import LinkedQuadView
from widgets.sample_list import SampleListWidget
from widgets.aug_panel import AugPanel


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("显微染色 · 数据增强预览 (Aug Preview)")
        self.resize(1500, 950)

        self.num_classes = len(DEFAULT_CLASSES)
        self._current_orig_img = None      # HxWx3 uint8
        self._current_aug_img = None
        self._current_orig_mask = None     # HxW uint8 索引
        self._current_aug_mask = None
        self._current_stem = ""

        self._build_ui()
        self._build_toolbar()
        self._build_statusbar()

        # 启动后自动加载 VOC2007（若存在）
        QTimer.singleShot(300, self._auto_load_voc)

    # ---------- UI ----------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main = QHBoxLayout(central)
        main.setContentsMargins(4, 4, 4, 4)

        splitter = QSplitter(Qt.Horizontal)
        main.addWidget(splitter)

        # 左：样本列表
        self.sample_list = SampleListWidget()
        self.sample_list.sample_selected.connect(self._on_sample_changed)
        self.sample_list.btn_folder.clicked.connect(self._on_load_folder)
        self.sample_list.btn_voc.clicked.connect(self._on_load_voc)
        splitter.addWidget(self.sample_list)

        # 中：增强面板
        self.aug_panel = AugPanel()
        self.aug_panel.config_changed.connect(self._recompute_preview)
        self.aug_panel.seed_changed.connect(lambda s: self._recompute_preview())
        self.aug_panel.import_requested.connect(self._on_import_config)
        self.aug_panel.export_requested.connect(self._on_export_config)
        splitter.addWidget(self.aug_panel)

        # 右：2×2 联动视图
        self.quad_view = LinkedQuadView()
        self.quad_view.hover_changed.connect(self._on_hover_pixel)
        splitter.addWidget(self.quad_view)

        splitter.setStretchFactor(0, 1)   # 样本列表
        splitter.setStretchFactor(1, 2)   # 增强面板
        splitter.setStretchFactor(2, 6)   # 视图
        splitter.setSizes([220, 320, 960])

    def _build_toolbar(self):
        tb = QToolBar("视图", self)
        tb.setMovable(False)
        self.addToolBar(Qt.TopToolBarArea, tb)

        a_fit = QAction("🖼 适应窗口", self)
        a_fit.triggered.connect(self.quad_view.fit_all)
        tb.addAction(a_fit)

        a_zoom_in = QAction("🔍＋ 放大", self)
        a_zoom_in.triggered.connect(lambda: self.quad_view.zoom_all(1.3))
        tb.addAction(a_zoom_in)

        a_zoom_out = QAction("🔍－ 缩小", self)
        a_zoom_out.triggered.connect(lambda: self.quad_view.zoom_all(1 / 1.3))
        tb.addAction(a_zoom_out)

        tb.addSeparator()

        a_export_img = QAction("📷 导出对比图", self)
        a_export_img.triggered.connect(self._on_export_comparison)
        tb.addAction(a_export_img)

        a_export_mask = QAction("🎭 导出增强Mask", self)
        a_export_mask.triggered.connect(self._on_export_mask)
        tb.addAction(a_export_mask)

    def _build_statusbar(self):
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.lbl_hover = QLabel("鼠标悬停 mask 查看像素类别")
        self.lbl_aug = QLabel("")
        sb.addWidget(self.lbl_hover, 2)
        sb.addPermanentWidget(self.lbl_aug)

    # ---------- 自动加载 ----------
    def _auto_load_voc(self):
        if os.path.isdir(DEFAULT_VOC_PATH):
            try:
                self.sample_list.load_voc(DEFAULT_VOC_PATH)
            except Exception as e:
                self._warn("自动加载 VOC2007 失败: {}".format(str(e)[:80]))

    # ---------- 数据加载 ----------
    def _on_load_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "选择数据集文件夹")
        if folder:
            self.sample_list.load_from_folder(folder)

    def _on_load_voc(self):
        folder = QFileDialog.getExistingDirectory(
            self, "选择 VOC2007 根目录", os.path.dirname(DEFAULT_VOC_PATH))
        if folder:
            self.sample_list.load_voc(folder)

    def _on_sample_changed(self, index):
        pair = self.sample_list.get_pair(index)
        if pair is None:
            return
        self._load_sample(pair)

    def _load_sample(self, pair):
        try:
            if pair.image_path and os.path.exists(pair.image_path):
                self._current_orig_img = load_image_rgb(pair.image_path)
            else:
                self._current_orig_img = None
            if pair.has_mask:
                self._current_orig_mask = load_mask_index(pair.mask_path)
            else:
                self._current_orig_mask = None
            self._current_stem = pair.stem
            self._recompute_preview()
        except Exception as e:
            self._warn("加载样本失败: {}".format(str(e)[:80]))

    # ---------- 核心预览计算 ----------
    def _recompute_preview(self):
        if self._current_orig_img is None:
            return
        orig_img = self._current_orig_img
        orig_mask = self._current_orig_mask

        # 若无 mask，构造全 0 mask 占位
        if orig_mask is None:
            orig_mask = np.zeros(orig_img.shape[:2], dtype=np.uint8)

        # 构建增强
        transforms = self.aug_panel.get_selected_transforms()
        seed = self.aug_panel.get_seed()
        n_sel = len(transforms)
        if transforms:
            comp, err = build_compose(transforms, seed=seed)
            if comp is not None:
                aug_img, aug_mask, e2 = apply_compose(comp, orig_img, orig_mask)
                if e2:
                    self.lbl_aug.setText("增强警告: {}".format(e2[:40]))
            else:
                aug_img, aug_mask = orig_img.copy(), orig_mask.copy()
                self.lbl_aug.setText("增强失败: {}".format((err or "")[:40]))
        else:
            aug_img, aug_mask = orig_img.copy(), orig_mask.copy()

        self._current_aug_img = aug_img
        self._current_aug_mask = aug_mask

        # 着色 mask
        orig_mask_color = colorize_mask(orig_mask, self.num_classes)
        aug_mask_color = colorize_mask(aug_mask, self.num_classes)

        self.quad_view.set_all_images(
            orig_img, aug_img, orig_mask_color, aug_mask_color, reset=False)
        self.lbl_aug.setText("已选 {} 个变换 | 种子 {} | img {}×{}".format(
            n_sel, seed, orig_img.shape[1], orig_img.shape[0]))

    # ---------- 悬停查询 ----------
    def _on_hover_pixel(self, ix, iy):
        if self._current_aug_mask is None:
            return
        h, w = self._current_aug_mask.shape[:2]
        if not (0 <= ix < w and 0 <= iy < h):
            return
        idx = int(self._current_aug_mask[iy, ix])
        idx_o = int(self._current_orig_mask[iy, ix]) if self._current_orig_mask is not None else -1
        name = DEFAULT_CLASSES[idx] if 0 <= idx < len(DEFAULT_CLASSES) else "未知"
        counts = class_pixel_counts(self._current_aug_mask, self.num_classes)
        cnt = counts.get(idx, 0)
        self.lbl_hover.setText(
            "像素({},{}) → 增强 mask: 类{}={} (索引{}) 像素数 {} | 原 mask 索引 {}".format(
                ix, iy, idx, name, idx, cnt, idx_o))

    # ---------- 导出 ----------
    def _on_export_config(self):
        transforms = self.aug_panel.get_selected_transforms()
        if not transforms:
            self._info("未选择任何变换，无需导出")
            return
        full = config_to_dict(transforms, seed=self.aug_panel.get_seed(), name="custom")
        default_path = os.path.join(OUTPUT_DIR, "aug_config.json")
        path, _ = QFileDialog.getSaveFileName(
            self, "导出增强参数 JSON", default_path, "JSON Files (*.json)")
        if not path:
            return
        try:
            export_config_json(full, path)
            # 额外导出训练兼容格式
            train_path = os.path.splitext(path)[0] + "_train.json"
            export_train_config_txt(full, train_path)
            self._info("已导出:\n{}\n训练兼容格式:\n{}".format(path, train_path))
        except Exception as e:
            self._warn("导出失败: {}".format(str(e)[:80]))

    def _on_import_config(self, path):
        full, err = import_config_json(path)
        if full is None:
            self._warn("导入失败: {}".format(err))
            return
        self.aug_panel.import_from_config(full)
        self._info("已导入参数: {} ({} 个变换)".format(path, len(full.get("transforms", []))))

    def _on_export_comparison(self):
        if self._current_orig_img is None:
            self._info("请先加载样本")
            return
        default_dir = os.path.join(OUTPUT_DIR, "comparison")
        out_dir = QFileDialog.getExistingDirectory(
            self, "选择对比图输出目录", default_dir)
        if not out_dir:
            return
        try:
            files = export_comparison(
                self._current_orig_img, self._current_aug_img,
                self._current_orig_mask if self._current_orig_mask is not None
                    else np.zeros(self._current_orig_img.shape[:2], dtype=np.uint8),
                self._current_aug_mask,
                out_dir, self._current_stem or "sample",
                num_classes=self.num_classes)
            self._info("已导出 {} 个文件到:\n{}".format(len(files), out_dir))
        except Exception as e:
            self._warn("导出对比图失败: {}".format(str(e)[:80]))

    def _on_export_mask(self):
        if self._current_aug_mask is None:
            self._info("请先加载样本")
            return
        default_dir = os.path.join(OUTPUT_DIR, "masks")
        out_dir = QFileDialog.getExistingDirectory(
            self, "选择 Mask 输出目录", default_dir)
        if not out_dir:
            return
        try:
            idx_p, col_p = export_mask_only(
                self._current_aug_mask, out_dir,
                self._current_stem or "sample", "augmented",
                num_classes=self.num_classes)
            self._info("已导出:\n索引(可训练): {}\n彩色(展示): {}".format(idx_p, col_p))
        except Exception as e:
            self._warn("导出 mask 失败: {}".format(str(e)[:80]))

    # ---------- 键盘 ----------
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_Right or key == Qt.Key_Down:
            self.sample_list.select_next()
        elif key == Qt.Key_Left or key == Qt.Key_Up:
            self.sample_list.select_prev()
        elif key == Qt.Key_R:
            self.quad_view.fit_all()
        else:
            super().keyPressEvent(event)

    # ---------- 辅助 ----------
    def _warn(self, msg):
        QMessageBox.warning(self, "提示", msg)

    def _info(self, msg):
        QMessageBox.information(self, "完成", msg)
