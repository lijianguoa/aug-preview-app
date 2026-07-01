# 🔬 显微染色 · 数据增强预览 (AugPreviewApp)

## 用途

训练语义分割模型时，**不知道哪种数据增强组合效果最好？** 这个工具让你**拖入样本 → 勾选增强 → 立即看到图像和 mask 的前后对比**，调好了再导出参数直接用于训练。

## 核心功能

| 功能 | 说明 |
|------|------|
| **拖拽加载** | 拖入文件夹自动配对 image+mak，侧栏列出全部样本 |
| **2×2 四面板对比** | 原图 / 增强图 / 原 mask / 增强 mask，同步缩放+平移 |
| **5 大类增强** | 颜色类 / 几何空间 / 模糊 / 噪声 / 遮挡，每项复选框 + p 滑块 |
| **🔬 染色专用** | HED 染色抖动、Macenko 染色矩阵扰动、色调曲线（保染色语义，不毁 mask） |
| **实时预览** | 参数一改 → 300ms 防抖 → 自动重算增强 → 刷新四面板 |
| **固定随机种子** | 保证可复现；改种子看同一参数下的多样性 |
| **mask 悬停查询** | 鼠标移到 mask 面板 → 状态栏显示类别名 + 索引 + 像素数 |
| **参数导入/导出** | JSON 格式，`transforms` 字段**完全兼容**训练流程的 `albumentations_config` |
| **导出对比图** | 4 张分图 + 2×2 合成图 + 索引 mask（可训练）+ 彩色 mask（可展示） |

## 快速开始

```bash
# 1. 安装依赖
pip install PyQt5 numpy Pillow opencv-python matplotlib scikit-image albumentations

# 2. 启动（自动加载项目 VOC2007 数据）
python aug_preview_app/main.py

# 3. 或指定其他数据
# 拖入文件夹 → 自动换配 image/mak
```

## 目录结构

```
aug_preview_app/
├── main.py              # 入口
├── app.py               # 主窗口
├── config.py            # 类别定义/调色板/染色注册
├── aug_categories.py    # 5 大类增强注册表
├── alb_builder.py       # JSON↔Albumentations Compose
├── dataset_loader.py    # 数据加载/换配
├── stain_transforms.py  # 染色专用变换（HEDJitter、StainAugment 等）
├── exporters.py         # JSON 导出/对比图导出/mask 双存
├── widgets/
│   ├── linked_view.py   # 2×2 四面板联动缩放
│   ├── aug_panel.py     # 增强控制面板
│   └── sample_list.py   # 样本列表（拖拽/点击）
├── requirements.txt     # 依赖
├── build_exe.bat        # 打包脚本（已有 torch 用这个）
├── build_exe_no_torch.bat  # 无 torch 打包（推荐，减小体积）
├── build_exe.spec       # PyInstaller 配置
└── README.md            # 本文件
```

## 打包为 exe

```bash
# 方式一：标准打包（含 torch）
cd aug_preview_app
build_exe.bat

# 方式二：无 torch 打包（推荐，体积小 200MB+）
build_exe_no_torch.bat

# 输出: dist/AugPreviewApp/AugPreviewApp.exe
```

打包后得到一个**独立文件夹**（~50MB 无 torch / ~250MB 含 torch），无须 Python 环境即可运行。

## 与训练流程集成

调好参数后，点 **"导出参数"** → 得到 `aug_config_train.json`：
```json
[
  {"name": "HueSaturationValue", "params": {"hue_shift_limit": 10, "sat_shift_limit": 20, "val_shift_limit": 10}, "p": 0.3},
  {"name": "HorizontalFlip", "params": {}, "p": 0.5}
]
```
将这份 JSON 直接复制到训练配置的 `albumentations_config` 字段即可。

## 键盘快捷键

| 键 | 功能 |
|----|------|
| `←` / `↑` | 上一个样本 |
| `→` / `↓` | 下一个样本 |
| `R` | 适配窗口 |

## 兼容性

- **数据格式**：VOC2007 布局（`JPEGImages/*.jpg` + `SegmentationClass/*.png`，8-bit 调色板 mask）
- **类别**：`background, small, in, big, out`（5 类），可在 `config.py` 中修改
- **增强库**：Albumentations 1.x/2.x 全兼容，旧参数（`var_limit`、`max_holes` 等）自动适配
- **Python**：3.8+
- **打包**：PyInstaller 6.x+
