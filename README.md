# NeonFrame · Cyber Overlay for Windows

> 现代化、可商业化的 Windows 桌面 Overlay 系统：多窗口霓虹高亮、Win11 Fluent
> 风格 GUI、Cyber Glow 渲染、AI Agent / RPA / OBS 友好。

![Stack](https://img.shields.io/badge/python-3.11%2B-7C5CFF) ![PySide6](https://img.shields.io/badge/Qt-PySide6-00E5FF) ![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-FF3DAA)

## 1. neonframe项目整体架构

```
/
├── neonframe/           # 仓库根目录运行入口：python -m neonframe
│   ├── __init__.py      # 将仓库根目录加入包搜索路径
│   └── __main__.py      # 转发到 main.main
├── main.py              # 入口：DPI、日志、QApplication、信号互联
├── __main__.py          # 父目录运行入口
├── config.py            # AppConfig + ConfigStore（JSON 持久化 + 信号广播）
├── manager.py           # OverlayManager：单 QTimer 驱动多 Overlay 同步
├── overlay.py           # OverlayWindow：Neon Glow / 圆角 / 鼠标穿透
├── animation.py         # BreathingAnimation：QPropertyAnimation 呼吸灯
├── tray.py              # NeonTray：QSystemTrayIcon + 现代菜单
├── ui/
│   ├── theme.py         # 全局 QSS + 调色板
│   ├── main_window.py   # 现代化主窗口（Sidebar + Stack）
│   ├── window_card.py   # 窗口卡片（缩略图 + 状态徽章 + 操作按钮）
│   ├── thumbnail_widget.py  # QScreen.grabWindow 实时缩略图
│   ├── color_picker.py  # HEX/RGB/调色盘/最近色
│   ├── settings_panel.py    # 默认样式 / 动画 / 全局 / 配置 IO
│   └── flow_layout.py   # 自适应换行布局
├── win32/
│   ├── window.py        # EnumWindows + DwmGetWindowAttribute
│   ├── thumbnail.py     # QScreen.grabWindow 封装
│   ├── dpi.py           # Per-Monitor V2 DPI
│   └── styles.py        # WS_EX_LAYERED / TRANSPARENT / TOOLWINDOW / NOACTIVATE
├── assets/
└── utils/
```

## 2. 模块职责

- **`config.py`**：单一可信源，所有 UI / Manager 通过 `ConfigStore.changed` 信号刷新。
- **`win32/`**：所有 ctypes / pywin32 调用集中此处，便于单元替换。
- **`overlay.py`**：唯一负责绘制；多层 Glow 由 `_GLOW_LAYER_FACTORS` 控制。
- **`manager.py`**：单 `QTimer` 节流，仅在窗口几何或状态变化时 `setGeometry` / `update`。
- **`ui/`**：全部使用 QSS + `QGraphicsDropShadowEffect`，遵循 Fluent / Linear 风格。
- **`tray.py`**：动态绘制图标，避免依赖二进制资源。

## 3. 安装与运行

```powershell
# 进入仓库根目录
Set-Location D:\code\neonframe

python -m venv .venv
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install --upgrade -r requirements.txt

# 在当前目录启动
python -m neonframe

# 或直接：
python -m neonframe.main --log-level DEBUG --minimized
```

> Python 3.11 或更新版本。仅支持 Windows 10 / 11。

## 4. 核心能力

| 能力 | 说明 |
| --- | --- |
| 多窗口同时高亮 | `OverlayManager` 维护 `Dict[hwnd, OverlayWindow]` |
| 自动跟随 | 单 `QTimer`，60~120 FPS 可调 |
| 鼠标穿透 | `WS_EX_TRANSPARENT` + `Qt.WA_TransparentForMouseEvents` |
| 不抢焦点 | `WS_EX_NOACTIVATE` + `WS_EX_TOOLWINDOW` |
| Win11 圆角 | `DwmGetWindowAttribute(DWMWA_WINDOW_CORNER_PREFERENCE)` |
| Neon Glow | 6 层 Alpha 衰减 + 内侧高光 |
| 呼吸灯 | `QPropertyAnimation`（`InOutSine`），可调速度 / 振幅 |
| 仅前台模式 | `GetForegroundWindow()` 实时切换目标 |
| 多显示器 + DPI | Per-Monitor V2，`DwmGetWindowAttribute(EXTENDED_FRAME_BOUNDS)` 取实际矩形 |
| 配置 | JSON：`%APPDATA%/NeonFrame/config.json`，支持导入/导出/重置 |

## 5. 性能优化

- 单 `QTimer` + 几何 / 状态签名比较，避免重复 `setGeometry`。
- Glow 多层一次性 `QPainter` 完成，无离屏缓冲。
- `breath_phase` 使用 Qt 原生属性动画，CPU 负载稳定 < 2%。
- `enumerate_top_level_windows` 在独立 750ms 节流 timer 中运行，不阻塞 60+ FPS 帧循环。
- 缩略图固定 2Hz（`ThumbnailWidget`），即使列出 30+ 窗口也不会卡顿。

## 6. 后续扩展方向

- DWM Thumbnail API（`DwmRegisterThumbnail`）替换 `QScreen.grabWindow`，达到 60FPS 镜像。
- Per-Window Settings 弹窗（按 process_name / class_name 持久化）。
- 全局快捷键（Ctrl+Shift+H 切换 Overlay）。
- WinRT `UISettings` 跟随系统 Accent Color。
- macOS / Linux 抽象层（`win32/` 下增加平台子模块 + 工厂）。
- 内置 OBS Source 桥接（NDI / Spout）。
- 自动化测试 hooks：暴露 JSON-RPC 接口，便于 Agent / RPA 调用。

## 7. 调试

- 日志文件：`%APPDATA%/NeonFrame/logs/neonframe.log`
- 启动参数：`--log-level DEBUG`
- 配置文件被破坏时会自动回退默认值，并在日志中输出警告。

## 8. License

可自由用于开源与商业项目。详见仓库 `LICENSE`（如未提供，请按所在团队需求添加）。
