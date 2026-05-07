"""Neon Glow Overlay 窗口。

OverlayWindow 是一个无边框、置顶、鼠标穿透的 ``QWidget``，
它跟随某个目标 ``hwnd`` 实时绘制：

* 多层外发光（Neon Glow）
* 半透明描边（Border）
* Win11 圆角自动适配
* 呼吸灯（Breathing）alpha 调制

性能策略
~~~~~~~~
* 仅在 ``geometry`` 真实变化时调用 ``setGeometry``（避免高频 repaint）
* 仅在样式改变 / breath_phase 变化时调用 ``update()``
* 隐藏目标窗口（最小化、cloaked）时立即 ``hide()`` Overlay
* 多层 glow 的 alpha 在 ``QPainter`` 内一次绘制完成，避免多次 GPU upload
"""

from __future__ import annotations

from typing import Optional

from loguru import logger
from PySide6.QtCore import (
    Property,
    QMargins,
    QRect,
    QRectF,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import QWidget

from .animation import BreathingAnimation
from .config import HighlightStyle
from .win32.styles import apply_overlay_ex_style
from .win32.window import WindowRect


# 每层 glow 的衰减系数（从内到外）。该序列基于多次视觉调优确定，
# 模拟 OBS / Linear 等 Cyberpunk 风格的发光质感。
_GLOW_LAYER_FACTORS: tuple[float, ...] = (1.00, 0.72, 0.48, 0.30, 0.18, 0.10)


class OverlayWindow(QWidget):
    """单个目标窗口的发光 Overlay。"""

    def __init__(self, hwnd: int, *, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._hwnd: int = hwnd
        self._style: HighlightStyle = HighlightStyle()
        self._auto_corner_radius: int = 0
        self._breath_phase: float = 1.0
        self._glow_enabled: bool = True
        self._animations_enabled: bool = True

        self.setWindowTitle(f"NeonFrame Overlay {hwnd}")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysStackOnTop, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )

        self._breathing = BreathingAnimation(self, parent=self)

    # ------------------------------------------------------------------
    # Qt 属性：用于 QPropertyAnimation 驱动
    # ------------------------------------------------------------------
    def _get_breath_phase(self) -> float:
        return self._breath_phase

    def _set_breath_phase(self, value: float) -> None:
        if abs(value - self._breath_phase) < 1e-3:
            return
        self._breath_phase = float(value)
        self.update()

    breath_phase = Property(float, _get_breath_phase, _set_breath_phase)

    # ------------------------------------------------------------------
    # 公共 API
    # ------------------------------------------------------------------
    @property
    def hwnd(self) -> int:
        return self._hwnd

    @property
    def style(self) -> HighlightStyle:
        return self._style

    def apply_style(
        self,
        style: HighlightStyle,
        *,
        auto_corner_radius: int,
        animations_enabled: bool,
        glow_enabled: bool,
    ) -> None:
        """整体应用样式与全局开关。"""

        self._style = style.clone()
        self._auto_corner_radius = max(0, int(auto_corner_radius))
        self._animations_enabled = animations_enabled
        self._glow_enabled = glow_enabled

        self._breathing.set_speed(self._style.breathing_speed)
        if (
            self._animations_enabled
            and self._style.breathing_enabled
            and self._style.enabled
        ):
            self._breathing.start()
        else:
            self._breathing.stop()
        self.update()

    def update_geometry_for_target(self, rect: WindowRect) -> None:
        """根据目标窗口矩形更新 Overlay 位置。

        外扩 ``glow_radius`` 像素以容纳发光范围，避免边缘被裁剪。
        """

        margin = max(self._style.glow_radius, 8) + max(self._style.border_width, 0)
        new_geom = QRect(
            rect.x - margin,
            rect.y - margin,
            rect.width + margin * 2,
            rect.height + margin * 2,
        )
        # 仅当几何确实变化时更新，避免触发不必要的 repaint
        if self.geometry() != new_geom:
            self.setGeometry(new_geom)

    def show_overlay(self) -> None:
        if not self.isVisible():
            self.show()
            # show() 后窗口句柄才存在，必须再次应用 Win32 扩展样式
            self._apply_native_styles()

    def hide_overlay(self) -> None:
        if self.isVisible():
            self.hide()

    # ------------------------------------------------------------------
    # 事件
    # ------------------------------------------------------------------
    def showEvent(self, event) -> None:  # noqa: D401, N802
        super().showEvent(event)
        self._apply_native_styles()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        if not self._style.enabled:
            return
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        try:
            self._paint_neon(painter)
        finally:
            painter.end()

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def _paint_neon(self, painter: QPainter) -> None:
        margin = max(self._style.glow_radius, 8) + max(self._style.border_width, 0)
        rect = QRectF(self.rect().marginsRemoved(QMargins(margin, margin, margin, margin)))
        if rect.width() <= 0 or rect.height() <= 0:
            return

        radius = self._effective_corner_radius()
        base_color = QColor(self._style.color)
        if not base_color.isValid():
            base_color = QColor("#00E5FF")

        breath_alpha = self._current_breath_multiplier()

        # ------------------------------------------------------------------
        # 多层 Glow（外发光），从外到内绘制以实现叠加 alpha
        # ------------------------------------------------------------------
        if self._glow_enabled and self._style.glow_radius > 0:
            for index, factor in enumerate(_GLOW_LAYER_FACTORS):
                expand = self._style.glow_radius * (len(_GLOW_LAYER_FACTORS) - index) / len(
                    _GLOW_LAYER_FACTORS
                )
                glow_rect = rect.adjusted(-expand, -expand, expand, expand)
                glow_radius = radius + expand
                glow_color = QColor(base_color)
                alpha = int(
                    255
                    * factor
                    * self._style.glow_intensity
                    * 0.32  # 单层基础 alpha，避免叠加过曝
                    * breath_alpha
                )
                glow_color.setAlpha(max(0, min(alpha, 255)))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                pen = QPen(glow_color)
                pen.setWidthF(max(1.0, self._style.border_width + expand * 0.55))
                pen.setCosmetic(False)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setPen(pen)
                self._stroke_round_rect(painter, glow_rect, glow_radius)

        # ------------------------------------------------------------------
        # 主描边
        # ------------------------------------------------------------------
        if self._style.border_width > 0:
            border_color = QColor(base_color)
            border_color.setAlpha(int(255 * (0.85 + 0.15 * breath_alpha)))
            pen = QPen(border_color)
            pen.setWidthF(float(self._style.border_width))
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            self._stroke_round_rect(painter, rect, radius)

        # ------------------------------------------------------------------
        # 内侧高光（提升霓虹质感，1px 半透明白）
        # ------------------------------------------------------------------
        if self._style.border_width > 0 and self._glow_enabled:
            highlight = QColor(255, 255, 255, int(60 * breath_alpha))
            pen = QPen(highlight)
            pen.setWidthF(1.0)
            painter.setPen(pen)
            inset = max(1.0, self._style.border_width * 0.5)
            self._stroke_round_rect(
                painter,
                rect.adjusted(inset, inset, -inset, -inset),
                max(0.0, radius - inset),
            )

    @staticmethod
    def _stroke_round_rect(painter: QPainter, rect: QRectF, radius: float) -> None:
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        painter.drawPath(path)

    def _effective_corner_radius(self) -> float:
        if self._style.corner_radius_override >= 0:
            return float(self._style.corner_radius_override)
        return float(self._auto_corner_radius)

    def _current_breath_multiplier(self) -> float:
        if not (self._animations_enabled and self._style.breathing_enabled):
            return 1.0
        lo = max(0.0, min(self._style.breathing_min_alpha, 1.0))
        hi = max(lo, min(self._style.breathing_max_alpha, 1.0))
        return lo + (hi - lo) * self._breath_phase

    def _apply_native_styles(self) -> None:
        try:
            apply_overlay_ex_style(int(self.winId()))
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"Overlay 应用 Win32 样式失败: {exc}")
