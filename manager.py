"""``OverlayManager``：协调多窗口 Overlay 的生命周期。

职责
~~~~
* 根据 ``ConfigStore`` 中的 ``selected_hwnds`` / ``highlight_active_only``
  等开关决定哪些 hwnd 需要 Overlay。
* 通过单一 ``QTimer`` 驱动所有 Overlay 的 geometry 同步（避免 N 个 timer 抢调度）。
* 监听窗口最小化 / 最大化 / 销毁，自动隐藏或销毁 Overlay。
* 暴露 ``windows_snapshot`` 信号，供 UI 实时刷新窗口卡片列表。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set

import win32gui
from loguru import logger
from PySide6.QtCore import QObject, Qt, QTimer, Signal

from .config import AppConfig, ConfigStore, HighlightStyle
from .overlay import OverlayWindow
from .win32.window import (
    WindowInfo,
    enumerate_top_level_windows,
    estimate_corner_radius,
    get_foreground_hwnd,
    get_window_info,
)


# 60~120 FPS 区间内的 timer 间隔（毫秒）
_MIN_INTERVAL_MS = 8
_MAX_INTERVAL_MS = 33


@dataclass
class _OverlayEntry:
    overlay: OverlayWindow
    last_signature: tuple = ()


def _window_signature(info: WindowInfo) -> tuple:
    """生成可比较的窗口几何签名，用于跳过无效 repaint。"""

    return (
        info.rect.x,
        info.rect.y,
        info.rect.width,
        info.rect.height,
        info.is_minimized,
        info.is_maximized,
        info.is_foreground,
    )


class OverlayManager(QObject):
    """负责创建、更新、销毁 OverlayWindow。"""

    # 当前已枚举到的所有顶层窗口（供 UI 列表刷新）
    windows_snapshot = Signal(list)
    # 状态变化（开关、目标列表变化）—— 让 UI 刷新激活态
    state_changed = Signal()

    def __init__(self, store: ConfigStore, *, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._store: ConfigStore = store
        self._overlays: Dict[int, _OverlayEntry] = {}
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)  # Qt.PreciseTimer
        self._timer.timeout.connect(self._tick)

        self._enum_timer = QTimer(self)
        self._enum_timer.setInterval(750)  # 列表刷新节流：750ms 一次
        self._enum_timer.timeout.connect(self._refresh_window_list)

        self._cached_windows: List[WindowInfo] = []

        self._store.changed.connect(self._on_config_changed)
        self._apply_timer_interval()

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        if not self._enum_timer.isActive():
            self._enum_timer.start()
        self._refresh_window_list()
        logger.info("OverlayManager 启动")

    def shutdown(self) -> None:
        self._timer.stop()
        self._enum_timer.stop()
        for entry in list(self._overlays.values()):
            entry.overlay.hide_overlay()
            entry.overlay.deleteLater()
        self._overlays.clear()
        logger.info("OverlayManager 已关闭")

    # ------------------------------------------------------------------
    # 公开访问
    # ------------------------------------------------------------------
    @property
    def cached_windows(self) -> List[WindowInfo]:
        return list(self._cached_windows)

    def active_overlay_hwnds(self) -> List[int]:
        return list(self._overlays.keys())

    def force_refresh(self) -> None:
        self._refresh_window_list()
        self._tick()

    # ------------------------------------------------------------------
    # 内部：定时驱动
    # ------------------------------------------------------------------
    def _apply_timer_interval(self) -> None:
        fps = max(30, min(int(self._store.config.target_fps), 144))
        interval = max(_MIN_INTERVAL_MS, min(_MAX_INTERVAL_MS, int(1000 / fps)))
        self._timer.setInterval(interval)

    def _on_config_changed(self) -> None:
        self._apply_timer_interval()
        self._sync_overlays()
        self.state_changed.emit()

    # ------------------------------------------------------------------
    # 内部：枚举 & 缓存
    # ------------------------------------------------------------------
    def _refresh_window_list(self) -> None:
        windows = enumerate_top_level_windows()
        self._cached_windows = windows
        self.windows_snapshot.emit(windows)

    # ------------------------------------------------------------------
    # 内部：每帧同步
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        config = self._store.config
        if not config.overlay_enabled:
            self._hide_all()
            return

        target_hwnds = self._compute_target_hwnds(config)
        # 创建 / 销毁 Overlay
        self._reconcile_overlays(target_hwnds)

        # 同步几何
        for hwnd, entry in list(self._overlays.items()):
            info = get_window_info(hwnd)
            if info is None:
                self._destroy_overlay(hwnd)
                continue
            if info.is_minimized:
                entry.overlay.hide_overlay()
                continue
            signature = _window_signature(info)
            if signature == entry.last_signature and entry.overlay.isVisible():
                continue
            entry.last_signature = signature
            self._apply_style_to_overlay(entry.overlay, info)
            entry.overlay.update_geometry_for_target(info.rect)
            entry.overlay.show_overlay()

    # ------------------------------------------------------------------
    # 内部：目标计算
    # ------------------------------------------------------------------
    def _compute_target_hwnds(self, config: AppConfig) -> Set[int]:
        if config.highlight_active_only:
            fg = get_foreground_hwnd()
            return {fg} if fg else set()
        return {hwnd for hwnd in config.selected_hwnds if hwnd}

    def _reconcile_overlays(self, target_hwnds: Set[int]) -> None:
        # 销毁不再需要的
        for hwnd in list(self._overlays.keys()):
            if hwnd not in target_hwnds or not win32gui.IsWindow(hwnd):
                self._destroy_overlay(hwnd)
        # 创建新 Overlay
        for hwnd in target_hwnds:
            if hwnd in self._overlays:
                continue
            if not win32gui.IsWindow(hwnd):
                continue
            overlay = OverlayWindow(hwnd)
            self._overlays[hwnd] = _OverlayEntry(overlay=overlay)
            logger.info(f"创建 Overlay hwnd={hwnd}")

    def _destroy_overlay(self, hwnd: int) -> None:
        entry = self._overlays.pop(hwnd, None)
        if entry is None:
            return
        entry.overlay.hide_overlay()
        entry.overlay.deleteLater()
        logger.info(f"销毁 Overlay hwnd={hwnd}")

    def _hide_all(self) -> None:
        for entry in self._overlays.values():
            entry.overlay.hide_overlay()
        # 同时清空，方便重新启用时重建
        for hwnd in list(self._overlays.keys()):
            self._destroy_overlay(hwnd)

    # ------------------------------------------------------------------
    # 内部：样式应用
    # ------------------------------------------------------------------
    def _apply_style_to_overlay(self, overlay: OverlayWindow, info: WindowInfo) -> None:
        config = self._store.config
        style = self._resolve_style(info)
        auto_radius = estimate_corner_radius(info.hwnd, info.is_maximized)
        overlay.apply_style(
            style,
            auto_corner_radius=auto_radius,
            animations_enabled=config.animations_enabled,
            glow_enabled=config.glow_enabled,
        )

    def _resolve_style(self, info: WindowInfo) -> HighlightStyle:
        config = self._store.config
        # 优先使用 process_name，其次 title，便于跨会话保持
        keys = []
        if info.process_name:
            keys.append(info.process_name.lower())
        if info.title:
            keys.append(info.title)
        for key in keys:
            if key in config.per_window_styles:
                return config.per_window_styles[key].clone()
        return config.default_style.clone()

    def _sync_overlays(self) -> None:
        # 配置变化时立即重新评估目标列表与样式
        self._tick()
