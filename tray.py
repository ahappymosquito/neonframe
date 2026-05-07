"""系统托盘。

* 使用 ``QSystemTrayIcon`` 提供常驻入口；
* 自定义图标在内存中绘制（无需 assets 资源），保证项目可即下即跑；
* 菜单项与 ``ConfigStore`` 状态保持双向同步。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .config import ConfigStore


def _build_tray_icon() -> QIcon:
    """生成一个霓虹风格的托盘图标。"""

    sizes = (16, 24, 32, 48, 64)
    icon = QIcon()
    for size in sizes:
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, size, size)
        gradient.setColorAt(0.0, QColor("#00E5FF"))
        gradient.setColorAt(1.0, QColor("#7C5CFF"))
        painter.setBrush(gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        margin = max(1, size // 8)
        radius = max(2, size // 4)
        painter.drawRoundedRect(margin, margin, size - margin * 2, size - margin * 2, radius, radius)
        # 内部高光
        highlight = QColor(255, 255, 255, 80)
        painter.setBrush(highlight)
        painter.drawRoundedRect(
            margin + 2,
            margin + 2,
            size - margin * 2 - 4,
            (size - margin * 2 - 4) // 2,
            max(1, radius - 2),
            max(1, radius - 2),
        )
        painter.end()
        icon.addPixmap(pixmap)
    return icon


class NeonTray(QObject):
    """统一封装托盘菜单与状态同步。"""

    show_window_requested = Signal()
    quit_requested = Signal()

    def __init__(self, store: ConfigStore, *, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._store: ConfigStore = store
        self._tray = QSystemTrayIcon(_build_tray_icon(), self)
        self._tray.setToolTip("NeonFrame · Cyber Overlay")
        self._tray.activated.connect(self._on_activated)

        self._menu = QMenu()
        self._menu.setObjectName("NeonTrayMenu")
        self._build_menu()
        self._tray.setContextMenu(self._menu)

        self._store.changed.connect(self._sync_states)
        self._sync_states()

    # ------------------------------------------------------------------
    # 公开 API
    # ------------------------------------------------------------------
    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def show_message(
        self,
        title: str,
        message: str,
        *,
        icon: QSystemTrayIcon.MessageIcon = QSystemTrayIcon.MessageIcon.Information,
        timeout: int = 3500,
    ) -> None:
        self._tray.showMessage(title, message, icon, timeout)

    # ------------------------------------------------------------------
    # 菜单
    # ------------------------------------------------------------------
    def _build_menu(self) -> None:
        self._action_show = QAction("打开主界面", self)
        self._action_show.triggered.connect(self.show_window_requested.emit)
        self._menu.addAction(self._action_show)
        self._menu.addSeparator()

        self._action_overlay = QAction("启用 Overlay", self, checkable=True)
        self._action_overlay.toggled.connect(
            lambda v: self._store.update(overlay_enabled=bool(v))
        )
        self._menu.addAction(self._action_overlay)

        self._action_active_only = QAction("仅高亮前台窗口", self, checkable=True)
        self._action_active_only.toggled.connect(
            lambda v: self._store.update(highlight_active_only=bool(v))
        )
        self._menu.addAction(self._action_active_only)

        self._action_glow = QAction("启用 Glow", self, checkable=True)
        self._action_glow.toggled.connect(lambda v: self._store.update(glow_enabled=bool(v)))
        self._menu.addAction(self._action_glow)

        self._action_anim = QAction("启用动画", self, checkable=True)
        self._action_anim.toggled.connect(
            lambda v: self._store.update(animations_enabled=bool(v))
        )
        self._menu.addAction(self._action_anim)
        self._menu.addSeparator()

        # FPS 子菜单
        fps_menu = self._menu.addMenu("目标 FPS")
        self._fps_group = QActionGroup(self)
        self._fps_group.setExclusive(True)
        self._fps_actions: dict[int, QAction] = {}
        for fps in (30, 60, 90, 120, 144):
            action = QAction(f"{fps} fps", self, checkable=True)
            action.setData(fps)
            action.triggered.connect(
                lambda _checked=False, value=fps: self._store.update(target_fps=value)
            )
            self._fps_group.addAction(action)
            fps_menu.addAction(action)
            self._fps_actions[fps] = action
        self._menu.addSeparator()

        action_quit = QAction("退出 NeonFrame", self)
        action_quit.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(action_quit)

    # ------------------------------------------------------------------
    # 状态同步
    # ------------------------------------------------------------------
    def _sync_states(self) -> None:
        config = self._store.config
        for action, value in (
            (self._action_overlay, config.overlay_enabled),
            (self._action_active_only, config.highlight_active_only),
            (self._action_glow, config.glow_enabled),
            (self._action_anim, config.animations_enabled),
        ):
            action.blockSignals(True)
            action.setChecked(bool(value))
            action.blockSignals(False)

        # FPS：选择最近的可用项
        target_fps = int(config.target_fps)
        nearest = min(self._fps_actions.keys(), key=lambda v: abs(v - target_fps))
        for fps, action in self._fps_actions.items():
            action.blockSignals(True)
            action.setChecked(fps == nearest)
            action.blockSignals(False)

    # ------------------------------------------------------------------
    # 事件
    # ------------------------------------------------------------------
    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window_requested.emit()
