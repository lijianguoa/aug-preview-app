# -*- coding: utf-8 -*-
"""
左侧增强控制面板：
- 5 大类分组，每类多个复选框 + p 滑块
- 染色专用类折叠区
- 预设按钮（全选/全不选/light/medium/heavy）
- 随机种子输入
- 参数导入/导出按钮
"""
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QCheckBox, QDoubleSpinBox, QSpinBox,
    QPushButton, QHBoxLayout, QGroupBox, QScrollArea, QFrame,
    QFileDialog, QMessageBox, QToolButton,
)
from aug_categories import AUG_CATEGORIES, PRESETS, PRESET_KEYS, all_items_flat


class TransformRow(QWidget):
    """单个变换行：复选框 + p 滑块 + 数值。"""
    changed = pyqtSignal()

    def __init__(self, key, label, default_p, parent=None):
        super().__init__(parent)
        self.key = key
        self._enabled = True
        self._p = float(default_p)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        self.check = QCheckBox(label)
        self.check.setChecked(False)
        self.check.stateChanged.connect(lambda: self.changed.emit())
        lay.addWidget(self.check, 1)

        self.spin = QDoubleSpinBox()
        self.spin.setRange(0.0, 1.0)
        self.spin.setSingleStep(0.05)
        self.spin.setDecimals(2)
        self.spin.setValue(default_p)
        self.spin.setFixedWidth(60)
        self.spin.valueChanged.connect(lambda: self.changed.emit())
        lay.addWidget(self.spin)

    def is_on(self):
        return self.check.isChecked()

    def p(self):
        return float(self.spin.value())

    def set_on(self, on, p=None):
        self.check.setChecked(bool(on))
        if p is not None:
            self.spin.setValue(float(p))


class AugPanel(QWidget):
    """增强参数控制面板。"""
    config_changed = pyqtSignal()       # 任何参数变化（防抖后触发预览）
    seed_changed = pyqtSignal(int)
    import_requested = pyqtSignal(str)  # 用户选了导入文件
    export_requested = pyqtSignal()     # 用户点了导出参数

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = {}  # key → TransformRow

        # 防抖定时器
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(300)
        self._debounce.timeout.connect(self.config_changed.emit)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)

        title = QLabel("🎛 数据增强配置")
        title.setStyleSheet("font:bold 12px;")
        outer.addWidget(title)

        # 种子行
        seed_row = QHBoxLayout()
        seed_row.addWidget(QLabel("随机种子:"))
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 999999)
        self.seed_spin.setValue(42)
        self.seed_spin.valueChanged.connect(self._on_change)
        seed_row.addWidget(self.seed_spin)
        seed_row.addStretch()
        self.btn_seed_rand = QPushButton("🎲")
        self.btn_seed_rand.setFixedWidth(32)
        self.btn_seed_rand.setToolTip("随机一个种子")
        self.btn_seed_rand.clicked.connect(self._rand_seed)
        seed_row.addWidget(self.btn_seed_rand)
        outer.addLayout(seed_row)

        # 预设按钮行
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("预设:"))
        for name in ["全选", "全不选", "light", "medium", "heavy"]:
            b = QPushButton(name)
            b.clicked.connect(lambda _=False, n=name: self.apply_preset(n))
            preset_row.addWidget(b)
        outer.addLayout(preset_row)

        # 可滚动变换列表
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameStyle(QFrame.NoFrame)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(2, 2, 2, 2)
        inner_layout.setSpacing(4)

        for cat in AUG_CATEGORIES:
            box = QGroupBox(cat["name"])
            blay = QVBoxLayout(box)
            blay.setContentsMargins(6, 8, 6, 6)
            blay.setSpacing(2)
            for it in cat["items"]:
                row = TransformRow(it["key"], it["label"], it["default_p"])
                row.changed.connect(self._on_change)
                self._rows[it["key"]] = row
                blay.addWidget(row)
            box.setLayout(blay)
            inner_layout.addWidget(box)
        inner_layout.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        # 导入导出按钮
        io_row = QHBoxLayout()
        self.btn_import = QPushButton("📥 导入参数")
        self.btn_export = QPushButton("💾 导出参数")
        self.btn_import.clicked.connect(self._on_import)
        self.btn_export.clicked.connect(self.export_requested.emit)
        io_row.addWidget(self.btn_import)
        io_row.addWidget(self.btn_export)
        outer.addLayout(io_row)

    def _rand_seed(self):
        import random
        self.seed_spin.setValue(random.randint(0, 999999))

    def _on_change(self):
        self._debounce.start()  # 防抖 300ms

    # ---------- 预设 ----------
    def apply_preset(self, name):
        if name in PRESET_KEYS:
            keys = PRESET_KEYS[name]
            for k, row in self._rows.items():
                row.set_on(k in keys)
        elif name == "全选":
            for row in self._rows.values():
                row.set_on(True)
        elif name == "全不选":
            for row in self._rows.values():
                row.set_on(False)
        self._on_change()

    # ---------- 状态读写 ----------
    def get_selected_transforms(self):
        """
        返回 list of {"name","params","p"}（仅勾选项）。
        params 取自 aug_categories 的默认参数（用户不暴露详细参数）。
        """
        from aug_categories import item_lookup
        lookup = item_lookup()
        out = []
        for key, row in self._rows.items():
            if row.is_on():
                it = lookup.get(key, {})
                out.append({
                    "name": key,
                    "params": dict(it.get("params", {})),
                    "p": round(row.p(), 3),
                })
        return out

    def get_seed(self):
        return int(self.seed_spin.value())

    def set_seed(self, s):
        self.seed_spin.setValue(int(s))

    def set_transforms_state(self, transforms_list):
        """
        从 list of {"name","p"} 恢复 UI 勾选状态（用于导入）。
        """
        on_map = {}
        for t in transforms_list:
            nm = t.get("name", "")
            on_map[nm] = float(t.get("p", 0.5))
        for key, row in self._rows.items():
            if key in on_map:
                row.set_on(True, p=on_map[key])
            else:
                row.set_on(False)

    def _on_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "导入增强参数 JSON", "", "JSON Files (*.json)")
        if path:
            self.import_requested.emit(path)

    def import_from_config(self, full_config):
        """由主窗口调用：把导入的配置应用到 UI。"""
        from alb_builder import extract_train_compatible
        tlist = extract_train_compatible(full_config)
        self.set_transforms_state(tlist)
        if isinstance(full_config, dict):
            self.set_seed(full_config.get("seed", 42))
        self._on_change()
