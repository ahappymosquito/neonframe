"""NeonFrame 程序入口。

执行流程
~~~~~~~~
1. ``enable_per_monitor_dpi_awareness()`` —— 必须在 Qt 之前
2. 配置 loguru
3. 创建 ``QApplication``、加载 QSS
4. 实例化 ``ConfigStore`` / ``OverlayManager`` / ``MainWindow`` / ``NeonTray``
5. 信号互联：托盘 ↔ 主窗口 ↔ 配置 ↔ Manager
6. 进入事件循环
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional

from loguru import logger

from .win32.dpi import enable_per_monitor_dpi_awareness


def _configure_logging(level: str) -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=level.upper(),
        format=(
            "<green>{time:HH:mm:ss.SSS}</green> "
            "<level>{level: <7}</level> "
            "<cyan>{name}</cyan>:<cyan>{line}</cyan> | {message}"
        ),
        enqueue=False,
    )
    log_dir = Path(os.environ.get("APPDATA", str(Path.home()))) / "NeonFrame" / "logs"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_dir / "neonframe.log",
            level="DEBUG",
            rotation="2 MB",
            retention=5,
            encoding="utf-8",
        )
    except OSError as exc:  # pragma: no cover
        logger.warning(f"日志文件不可用: {exc}")


def _parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="neonframe", description="NeonFrame Overlay")
    parser.add_argument("--minimized", action="store_true", help="启动时直接最小化到托盘")
    parser.add_argument("--log-level", default="INFO", help="日志级别 (DEBUG/INFO/WARNING)")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = _parse_args(argv)
    _configure_logging(args.log_level)

    # 必须在 QApplication 创建前
    enable_per_monitor_dpi_awareness()

    # 延迟导入，确保 DPI 设置先生效
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("NeonFrame")
    app.setOrganizationName("NeonFrame")
    app.setQuitOnLastWindowClosed(False)

    from .config import ConfigStore
    from .manager import OverlayManager
    from .tray import NeonTray
    from .ui.main_window import MainWindow
    from .ui.theme import GLOBAL_QSS

    app.setStyleSheet(GLOBAL_QSS)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            "NeonFrame",
            "当前系统不支持系统托盘，无法启动 NeonFrame。",
        )
        return 1

    store = ConfigStore()
    manager = OverlayManager(store)
    window = MainWindow(store, manager)
    tray = NeonTray(store)

    # 信号互联
    tray.show_window_requested.connect(window.show)
    tray.show_window_requested.connect(window.raise_)
    tray.show_window_requested.connect(window.activateWindow)
    tray.quit_requested.connect(window.request_quit)
    window.closing_to_tray.connect(
        lambda: tray.show_message(
            "NeonFrame 仍在后台运行",
            "通过托盘菜单可继续访问，或选择退出 NeonFrame。",
            icon=QSystemTrayIcon.MessageIcon.Information,
            timeout=2500,
        )
    )

    tray.show()
    manager.start()

    if args.minimized or store.config.start_minimized:
        logger.info("以最小化模式启动")
    else:
        window.show()

    def _on_quit() -> None:
        manager.shutdown()
        tray.hide()

    app.aboutToQuit.connect(_on_quit)
    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
