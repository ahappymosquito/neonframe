"""窗口缩略图控件。

* 使用单一 ``QTimer`` 驱动 ``QScreen.grabWindow`` 抓取，无外部依赖。
* 抓取频率默认 ``2Hz``，避免 GPU/Disk 过载。
* 失败时降级为占位渐变与文字。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QStackedLayout

from ..win32.thumbnail import grab_window_thumbnail
from . import theme


class ThumbnailWidget(QFrame):
    """单个窗口的实时缩略图。"""

    def __init__(self, hwnd: int, *, parent: Optional[QFrame] = None) -> None:
        super().__init__(parent)
        self._hwnd: int = hwnd
        self.setObjectName("NeonThumbnail")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(120)
        self.setStyleSheet(
            """
            QFrame#NeonThumbnail {
                background-color: #0F1320;
                border: 1px solid #222838;
                border-radius: 12px;
            }
            """
        )

        self._image_label = QLabel(self)
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setScaledContents(False)

        self._placeholder = QLabel("无法获取缩略图", self)
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 12px;")

        layout = QStackedLayout(self)
        layout.setStackingMode(QStackedLayout.StackingMode.StackOne)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._image_label)
        layout.addWidget(self._placeholder)
        self._layout = layout

        self._timer = QTimer(self)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._refresh)

    # ------------------------------------------------------------------
    def set_hwnd(self, hwnd: int) -> None:
        if hwnd != self._hwnd:
            self._hwnd = hwnd
            self._refresh()

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        self._refresh()

    def stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()

    # ------------------------------------------------------------------
    def _refresh(self) -> None:
        size = self._image_label.size()
        if size.width() <= 4 or size.height() <= 4:
            size = QSize(280, 140)
        pixmap = grab_window_thumbnail(self._hwnd, size)
        if pixmap is None or pixmap.isNull():
            self._show_placeholder()
            return
        self._image_label.setPixmap(pixmap)
        self._layout.setCurrentWidget(self._image_label)

    def _show_placeholder(self) -> None:
        size = self._image_label.size()
        if size.width() <= 4 or size.height() <= 4:
            size = QSize(280, 140)
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, size.width(), size.height())
        gradient.setColorAt(0.0, QColor("#1A1F30"))
        gradient.setColorAt(1.0, QColor("#0F1320"))
        painter.fillRect(pixmap.rect(), gradient)
        painter.setPen(QPen(QColor(theme.TEXT_MUTED)))
        font = QFont(painter.font())
        font.setPointSize(10)
        painter.setFont(font)
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "无可用预览")
        painter.end()
        self._image_label.setPixmap(pixmap)
        self._layout.setCurrentWidget(self._image_label)
