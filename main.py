# -*- coding: utf-8 -*-
"""
数据增强预览 GUI 入口。

用法:
    python main.py
"""
import sys
import os

# 确保同目录模块可导入（PyInstaller 打包后也生效）
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

# 高 DPI 支持
try:
    from PyQt5.QtCore import Qt
    try:
        from PyQt5.QtWidgets import QApplication
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    except Exception:
        pass
except Exception:
    pass


def main():
    from PyQt5.QtWidgets import QApplication
    from app import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Aug Preview")

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
