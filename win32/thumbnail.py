"""窗口缩略图采集。

主路径使用 ``QScreen.grabWindow``；该方案兼容性最好（相比 DWM Thumbnail
不会要求子进程承载窗口宿主），且与 Qt 渲染管线集成简单。
"""

from __future__ import annotations

from typing import Optional

from loguru import logger
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication, QPixmap


def grab_window_thumbnail(hwnd: int, target_size: QSize) -> Optional[QPixmap]:
    """抓取指定窗口的缩略图，并按 ``target_size`` 等比缩放。

    Parameters
    ----------
    hwnd:
        目标窗口句柄。
    target_size:
        目标尺寸（设备无关像素）。
    """

    if not hwnd:
        return None
    screen = QGuiApplication.primaryScreen()
    if screen is None:  # pragma: no cover - 极端情况
        return None
    try:
        pixmap = screen.grabWindow(hwnd)
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"grabWindow 失败 hwnd={hwnd}: {exc}")
        return None
    if pixmap is None or pixmap.isNull() or pixmap.width() == 0:
        return None
    return pixmap.scaled(
        target_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
