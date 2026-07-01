# -*- coding: utf-8 -*-
"""
侧栏样本列表 + 拖拽接收。
支持拖入文件夹（自动配对）/ 单文件。
"""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QAbstractItemView, QFileDialog, QPushButton, QHBoxLayout,
)


class SampleListWidget(QWidget):
    """样本列表 + 加载按钮。"""
    sample_selected = pyqtSignal(int)  # 索引
    folder_loaded = pyqtSignal(str)    # 加载的文件夹路径

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pairs = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        title = QLabel("📂 样本列表")
        title.setStyleSheet("font:bold 12px;")
        layout.addWidget(title)

        # 加载按钮
        btn_row = QHBoxLayout()
        self.btn_folder = QPushButton("加载文件夹")
        self.btn_folder.setToolTip("选择 VOC2007 根目录 或 任意含 image/mask 的文件夹")
        self.btn_voc = QPushButton("加载 VOC2007")
        self.btn_voc.setToolTip("直接加载项目 VOCdevkit/VOC2007")
        btn_row.addWidget(self.btn_folder)
        btn_row.addWidget(self.btn_voc)
        layout.addLayout(btn_row)

        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list_widget.itemSelectionChanged.connect(self._on_sel)
        self.list_widget.setAcceptDrops(True)
        layout.addWidget(self.list_widget, 1)

        self.info = QLabel("拖入文件夹/文件 或 点按钮加载")
        self.info.setStyleSheet("color:#666;font:10px;")
        self.info.setWordWrap(True)
        layout.addWidget(self.info)

        self.setAcceptDrops(True)

    # ---------- 拖拽 ----------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if not urls:
            return
        path = urls[0].toLocalFile()
        import os
        if os.path.isdir(path):
            self.load_from_folder(path)
        elif os.path.isfile(path):
            from dataset_loader import find_pair_for_single_file
            pair = find_pair_for_single_file(path)
            if pair:
                self.set_pairs([pair])
                self.folder_loaded.emit(os.path.dirname(path))

    # ---------- 加载 ----------
    def load_from_folder(self, folder):
        """通用：先尝试 VOC2007 布局，否则平铺配对。"""
        import os
        from dataset_loader import scan_folder, scan_voc
        # 检测是否 VOC 布局
        jpeg = os.path.join(folder, "JPEGImages")
        if os.path.isdir(jpeg):
            pairs = scan_voc(folder)
        elif os.path.isdir(os.path.join(folder, "VOC2007")):
            pairs = scan_voc(os.path.join(folder, "VOC2007"))
        else:
            pairs = scan_folder(folder)
        self.set_pairs(pairs)
        self.folder_loaded.emit(folder)

    def load_voc(self, voc_root):
        from dataset_loader import scan_voc
        pairs = scan_voc(voc_root)
        self.set_pairs(pairs)
        self.folder_loaded.emit(voc_root)

    def set_pairs(self, pairs):
        self._pairs = pairs
        self.list_widget.clear()
        n_with = sum(1 for p in pairs if p.has_mask)
        for i, p in enumerate(pairs):
            flag = "✓" if p.has_mask else "✗"
            item = QListWidgetItem("{:04d}  {} [mask {}]".format(i + 1, p.stem, flag))
            self.list_widget.addItem(item)
        self.info.setText("共 {} 个样本（{} 个有 mask）".format(len(pairs), n_with))
        if pairs:
            self.list_widget.setCurrentRow(0)

    def get_pair(self, index):
        if 0 <= index < len(self._pairs):
            return self._pairs[index]
        return None

    def current_pair(self):
        row = self.list_widget.currentRow()
        return self.get_pair(row)

    def _on_sel(self):
        row = self.list_widget.currentRow()
        if row >= 0:
            self.sample_selected.emit(row)

    def select_next(self):
        row = self.list_widget.currentRow()
        if row + 1 < self.list_widget.count():
            self.list_widget.setCurrentRow(row + 1)

    def select_prev(self):
        row = self.list_widget.currentRow()
        if row - 1 >= 0:
            self.list_widget.setCurrentRow(row - 1)
