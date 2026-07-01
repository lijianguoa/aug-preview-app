# -*- coding: utf-8 -*-
"""
2×2 四面板联动 QGraphicsView。

- 4 个 ZoomableGraphicsView 共享一个 SyncController。
- 任一面板滚轮缩放（以鼠标为中心）/鼠标拖动平移，其余 3 个同步。
- 支持大图（3584×2748）：QGraphicsPixmapItem + 设备缓存。
- 悬停查询：鼠标移到 mask 面板，发出 hover_pixel 信号。
"""
import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal, QRectF
from PyQt5.QtGui import QPixmap, QImage, QPainter
from PyQt5.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QGraphicsItem,
    QLabel, QWidget, QGridLayout, QSizePolicy, QFrame,
)


def numpy_to_qpixmap(arr):
    """numpy HxWx3 uint8 → QPixmap（RGB）。"""
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        # 单通道转 RGB
        arr = np.repeat(arr[:, :, None], 3, axis=2)
    # QImage 需要 RGB888 且内存连续
    data = np.ascontiguousarray(arr).tobytes()
    qimg = QImage(data, w, h, 3 * w, QImage.Format_RGB888)
    pm = QPixmap.fromImage(qimg)
    # 持有 data 引用，防止被回收
    pm._data = data
    return pm


class ZoomableGraphicsView(QGraphicsView):
    """单个可缩放/可拖动的 GraphicsView。"""

    # 信号：本面板缩放/平移变化（缩放中心场景坐标, 缩放倍数）
    sync_request = pyqtSignal(float, float, float)  # scene_cx, scene_cy, zoom
    # 信号：鼠标悬停像素（图像坐标 x, y）
    hover_pixel = pyqtSignal(int, int)
    # 信号：鼠标位置变化的场景坐标
    hover_scene = pyqtSignal(float, float)

    def __init__(self, title="", mask_mode=False, parent=None):
        super().__init__(parent)
        self.title = title
        self.mask_mode = mask_mode  # mask 面板：发悬停查询
        self._pixmap_item = None
        self._zoom = 1.0
        self._syncing = False  # 防止递归同步
        self._dragging = False
        self._last_pos = None

        self.setRenderHint(QPainter.SmoothPixmapTransform, False)
        self.setRenderHint(QPainter.Antialiasing, False)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setFrameStyle(QFrame.Box)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 150)

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        # 标题
        self._title_label = QLabel(title, self)
        self._title_label.setStyleSheet(
            "background:rgba(0,0,0,140);color:white;padding:2px 6px;"
            "font:bold 11px;"
        )
        self._title_label.move(4, 4)

    def set_image(self, arr):
        """设置图像（numpy HxWx3 或 HxW uint8）。"""
        self._scene.clear()
        self._pixmap_item = None
        if arr is None:
            self.update()
            return
        pm = numpy_to_qpixmap(arr)
        self._pixmap_item = QGraphicsPixmapItem(pm)
        # NoCache 适用于不断更新的预览场景；真实桌面无需额外缓存也能流畅拖拽
        self._pixmap_item.setCacheMode(QGraphicsItem.NoCache)
        self._scene.addItem(self._pixmap_item)
        self._scene.setSceneRect(QRectF(pm.rect()))

    def reset_view(self):
        """适应窗口。"""
        self._zoom = 1.0
        self.resetTransform()
        self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)

    def set_zoom_centered(self, scene_cx, scene_cy, zoom):
        """按外部同步指令设置缩放（以场景坐标为中心）。不发出 sync_request。"""
        self._syncing = True
        try:
            self.resetTransform()
            self.scale(zoom, zoom)
            self._zoom = zoom
            self.centerOn(scene_cx, scene_cy)
        finally:
            self._syncing = False

    # ---------- 缩放 ----------
    def wheelEvent(self, event):
        if self._pixmap_item is None:
            return
        # 鼠标处的场景坐标（缩放中心）
        mouse_scene = self.mapToScene(event.pos())
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        new_zoom = self._zoom * factor
        # 限制缩放范围
        new_zoom = max(0.05, min(new_zoom, 40.0))
        if abs(new_zoom - self._zoom) < 1e-4:
            return
        self._zoom = new_zoom
        self.resetTransform()
        self.scale(self._zoom, self._zoom)
        self.centerOn(mouse_scene)
        # 广播同步
        if not self._syncing:
            self.sync_request.emit(mouse_scene.x(), mouse_scene.y(), self._zoom)

    # ---------- 拖动平移 ----------
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self._pixmap_item is not None:
            self._dragging = True
            self._last_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._last_pos is not None:
            delta = event.pos() - self._last_pos
            self._last_pos = event.pos()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y())
            # 广播同步（平移）
            if not self._syncing:
                center = self.mapToScene(self.viewport().rect().center())
                self.sync_request.emit(center.x(), center.y(), self._zoom)
        # 悬停查询（图像坐标）
        if self.mask_mode or True:
            scene_pt = self.mapToScene(event.pos())
            if self._pixmap_item is not None:
                rect = self._pixmap_item.boundingRect()
                ix, iy = int(scene_pt.x()), int(scene_pt.y())
                if 0 <= ix < rect.width() and 0 <= iy < rect.height():
                    self.hover_pixel.emit(ix, iy)
                    self.hover_scene.emit(scene_pt.x(), scene_pt.y())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = False
            self._last_pos = None
            self.setCursor(Qt.ArrowCursor)
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._title_label.move(4, 4)


class LinkedQuadView(QWidget):
    """
    2×2 四面板联动视图。
    布局:
      [原图]      [增强图]
      [原 mask]   [增强 mask]
    """
    hover_changed = pyqtSignal(int, int)  # 当前悬停像素（图像坐标）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view_orig = ZoomableGraphicsView("原图", mask_mode=False)
        self.view_aug = ZoomableGraphicsView("增强图", mask_mode=False)
        self.view_mask = ZoomableGraphicsView("原 Mask", mask_mode=True)
        self.view_mask_aug = ZoomableGraphicsView("增强 Mask", mask_mode=True)

        self.views = [
            self.view_orig, self.view_aug, self.view_mask, self.view_mask_aug
        ]

        grid = QGridLayout(self)
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setSpacing(2)
        grid.addWidget(self.view_orig, 0, 0)
        grid.addWidget(self.view_aug, 0, 1)
        grid.addWidget(self.view_mask, 1, 0)
        grid.addWidget(self.view_mask_aug, 1, 1)
        for v in self.views:
            grid.setRowStretch(grid.indexOf(v) // 2, 1)

        # 联动：任一面板缩放/平移 → 广播给其余
        for src in self.views:
            src.sync_request.connect(self._on_sync)
            src.hover_pixel.connect(self._on_hover)

        self._initial_fit = True

    def _on_sync(self, cx, cy, zoom):
        """接收某面板的同步请求，广播给其他面板。"""
        for v in self.views:
            if v is self.sender():
                continue
            v.set_zoom_centered(cx, cy, zoom)

    def _on_hover(self, ix, iy):
        self.hover_changed.emit(ix, iy)

    # ---------- 对外接口 ----------
    def set_all_images(self, orig_img, aug_img, orig_mask_color, aug_mask_color,
                       reset=True):
        """一次性设置 4 个面板的图像。mask 传彩色 RGB。"""
        self.view_orig.set_image(orig_img)
        self.view_aug.set_image(aug_img)
        self.view_mask.set_image(orig_mask_color)
        self.view_mask_aug.set_image(aug_mask_color)
        if reset or self._initial_fit:
            self.fit_all()
            self._initial_fit = False

    def fit_all(self):
        """4 个面板都适应窗口（同步）。"""
        for v in self.views:
            v.reset_view()
        # 以原图为基准，让其他面板对齐
        if self.view_orig._pixmap_item is not None:
            center = self.view_orig._pixmap_item.boundingRect().center()
            self._on_sync(center.x(), center.y(), 1.0)

    def clear_all(self):
        for v in self.views:
            v.set_image(None)

    def zoom_all(self, factor):
        """工具栏：统一放大/缩小。"""
        for v in self.views:
            if v._pixmap_item is None:
                continue
            new_zoom = max(0.05, min(v._zoom * factor, 40.0))
            center = self.view_orig._pixmap_item.boundingRect().center() \
                if self.view_orig._pixmap_item else None
            if center:
                v.set_zoom_centered(center.x(), center.y(), new_zoom)
