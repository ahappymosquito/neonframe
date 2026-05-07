"""窗口卡片：Grid 布局中的单元。

* 显示进程名 / 窗口标题 / 实时缩略图 / 当前颜色 chip / 状态徽章
* 提供两个按钮：高亮开关、设为前台目标（``Configure``）
* 使用 ``QGraphicsDropShadowEffect`` 模拟 Fluent 阴影
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..win32.window import WindowInfo
from . import theme
from .thumbnail_widget import ThumbnailWidget


class WindowCard(QFrame):
    """单个窗口的可视化卡片。"""

    highlight_toggled = Signal(int, bool)  # hwnd, enabled
    configure_requested = Signal(int)  # hwnd

    def __init__(
        self,
        info: WindowInfo,
        *,
        is_active: bool,
        accent_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._info: WindowInfo = info
        self._is_active: bool = is_active
        self._accent_color: str = accent_color
        self._configure_property_class()
        self.setMinimumWidth(280)
        self.setMaximumWidth(420)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._build_ui()
        self._apply_shadow()
        self.refresh_status(info, is_active=is_active, accent_color=accent_color)

    # ------------------------------------------------------------------
    # 构建
    # ------------------------------------------------------------------
    def _configure_property_class(self) -> None:
        self.setProperty("class", "NeonCard")
        self.setObjectName("NeonWindowCard")

    def _apply_shadow(self) -> None:
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(shadow)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # 头部：标题 + 状态徽章
        header = QHBoxLayout()
        header.setSpacing(8)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_col.setContentsMargins(0, 0, 0, 0)
        self._title_label = QLabel(self._info.display_name)
        self._title_label.setStyleSheet(
            f"color: {theme.TEXT_PRIMARY}; font-size: 14px; font-weight: 600;"
        )
        self._title_label.setWordWrap(False)
        self._title_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self._title_label.setMinimumWidth(0)
        self._title_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        title_col.addWidget(self._title_label)

        self._subtitle_label = QLabel(self._info.process_name or "未知进程")
        self._subtitle_label.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 11px;")
        title_col.addWidget(self._subtitle_label)
        header.addLayout(title_col, 1)

        self._status_chip = QLabel("已开启")
        self._status_chip.setProperty("class", "NeonChip")
        header.addWidget(self._status_chip, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        # 缩略图
        self._thumbnail = ThumbnailWidget(self._info.hwnd, parent=self)
        root.addWidget(self._thumbnail)

        # 元信息行：尺寸 / 颜色
        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self._size_label = QLabel("")
        self._size_label.setProperty("class", "NeonMuted")
        meta_row.addWidget(self._size_label)
        meta_row.addStretch(1)
        self._color_chip = QLabel("●")
        self._color_chip.setStyleSheet(
            f"color: {self._accent_color}; font-size: 16px;"
        )
        meta_row.addWidget(self._color_chip)
        self._color_label = QLabel(self._accent_color)
        self._color_label.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 11px;")
        meta_row.addWidget(self._color_label)
        root.addLayout(meta_row)

        # 操作行
        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        self._toggle_btn = QPushButton("开启高亮")
        self._toggle_btn.setProperty("class", "NeonPrimary")
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.clicked.connect(self._on_toggle_clicked)
        actions_row.addWidget(self._toggle_btn, 1)

        self._configure_btn = QPushButton("自定义")
        self._configure_btn.setProperty("class", "NeonGhost")
        self._configure_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._configure_btn.clicked.connect(lambda: self.configure_requested.emit(self._info.hwnd))
        actions_row.addWidget(self._configure_btn)
        root.addLayout(actions_row)

    # ------------------------------------------------------------------
    # 数据更新
    # ------------------------------------------------------------------
    def refresh_status(
        self,
        info: WindowInfo,
        *,
        is_active: bool,
        accent_color: str,
    ) -> None:
        self._info = info
        self._is_active = is_active
        self._accent_color = accent_color

        self._title_label.setText(self._elide(info.display_name, 38))
        self._title_label.setToolTip(info.title)
        self._subtitle_label.setText(info.process_name or "未知进程")
        self._size_label.setText(
            f"{info.rect.width} × {info.rect.height} px · hwnd {info.hwnd}"
        )
        self._color_chip.setStyleSheet(f"color: {accent_color}; font-size: 16px;")
        self._color_label.setText(accent_color.upper())

        if info.is_minimized:
            self._status_chip.setText("已最小化")
            self._status_chip.setProperty("class", "NeonChip")
        elif info.is_foreground:
            self._status_chip.setText("前台")
            self._status_chip.setProperty("class", "NeonChipAccent")
        elif is_active:
            self._status_chip.setText("Overlay")
            self._status_chip.setProperty("class", "NeonChipAccent")
        else:
            self._status_chip.setText("未启用")
            self._status_chip.setProperty("class", "NeonChip")
        self._status_chip.style().unpolish(self._status_chip)
        self._status_chip.style().polish(self._status_chip)

        self._toggle_btn.setText("关闭高亮" if is_active else "开启高亮")
        self._toggle_btn.setProperty("class", "NeonGhost" if is_active else "NeonPrimary")
        self._toggle_btn.style().unpolish(self._toggle_btn)
        self._toggle_btn.style().polish(self._toggle_btn)

        # 更新缩略图目标
        self._thumbnail.set_hwnd(info.hwnd)

    def start_thumbnail(self) -> None:
        self._thumbnail.start()

    def stop_thumbnail(self) -> None:
        self._thumbnail.stop()

    @property
    def hwnd(self) -> int:
        return self._info.hwnd

    @property
    def info(self) -> WindowInfo:
        return self._info

    # ------------------------------------------------------------------
    # 事件
    # ------------------------------------------------------------------
    def _on_toggle_clicked(self) -> None:
        self.highlight_toggled.emit(self._info.hwnd, not self._is_active)

    @staticmethod
    def _elide(text: str, max_chars: int) -> str:
        text = text.strip()
        if len(text) <= max_chars:
            return text
        return text[: max(0, max_chars - 1)] + "…"
