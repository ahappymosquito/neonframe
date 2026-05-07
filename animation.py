"""Overlay 呼吸灯动画控制器。

设计要点
--------
* 使用 ``QPropertyAnimation`` 驱动一个 0~1 的浮点数（``breath_phase``）。
* 在 ``OverlayWindow`` 中将该值映射到 alpha / glow 半径，避免在 Python
  侧手动计算 sin 曲线，从而由 Qt 在 native 层做插值，CPU 占用更低。
* 单次循环固定 1200ms（呼气 600 + 吸气 600），通过 ``setSpeed`` 倍率对
  外暴露调速能力。``OutInQuad`` 曲线接近真实的呼吸节奏。
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QObject,
    QPropertyAnimation,
    QSequentialAnimationGroup,
)


_BASE_HALF_PERIOD_MS = 600


class BreathingAnimation(QObject):
    """驱动一个目标 ``QObject`` 的 ``breath_phase`` 属性在 0~1 之间循环。"""

    def __init__(self, target: QObject, *, parent: Optional[QObject] = None) -> None:
        super().__init__(parent or target)
        self._target = target
        self._speed: float = 1.0
        self._exhale = QPropertyAnimation(target, b"breath_phase", self)
        self._exhale.setStartValue(0.0)
        self._exhale.setEndValue(1.0)
        self._exhale.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._inhale = QPropertyAnimation(target, b"breath_phase", self)
        self._inhale.setStartValue(1.0)
        self._inhale.setEndValue(0.0)
        self._inhale.setEasingCurve(QEasingCurve.Type.InOutSine)

        self._group = QSequentialAnimationGroup(self)
        self._group.addAnimation(self._exhale)
        self._group.addAnimation(self._inhale)
        self._group.setLoopCount(-1)
        self._apply_durations()

    # ------------------------------------------------------------------
    # 控制
    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._group.state() != QAbstractAnimation.State.Running:
            self._group.start()

    def stop(self) -> None:
        if self._group.state() != QAbstractAnimation.State.Stopped:
            self._group.stop()
        # 复位到稳定值，避免停止瞬间画面跳变
        self._target.setProperty("breath_phase", 1.0)

    def is_running(self) -> bool:
        return self._group.state() == QAbstractAnimation.State.Running

    def set_speed(self, speed: float) -> None:
        """``speed`` 为倍率，> 1 加快，< 1 减慢。范围限制在 [0.2, 4.0]。"""

        speed = max(0.2, min(float(speed), 4.0))
        if abs(speed - self._speed) < 1e-3:
            return
        self._speed = speed
        was_running = self.is_running()
        self._apply_durations()
        if was_running:
            # 重新启动以应用新的 duration
            self._group.stop()
            self._group.start()

    # ------------------------------------------------------------------
    # 内部
    # ------------------------------------------------------------------
    def _apply_durations(self) -> None:
        duration = max(120, int(_BASE_HALF_PERIOD_MS / self._speed))
        self._exhale.setDuration(duration)
        self._inhale.setDuration(duration)
