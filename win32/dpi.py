"""DPI 与多显示器辅助工具。

NeonFrame 需要在高 DPI、混合 DPI、多显示器环境下精确叠加。
本模块封装 Per-Monitor V2 DPI 感知设置以及 hwnd -> 缩放比例的查询逻辑。
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Final

from loguru import logger

# Per-Monitor V2: -4，可让窗口在不同显示器之间自动响应 DPI 变化
_DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2: Final[int] = -4

_user32 = ctypes.windll.user32
_shcore = ctypes.windll.shcore

try:  # Windows 10 1607+
    _user32.GetDpiForWindow.argtypes = [wintypes.HWND]
    _user32.GetDpiForWindow.restype = wintypes.UINT
    _HAS_GET_DPI_FOR_WINDOW = True
except AttributeError:  # pragma: no cover - 旧系统不支持
    _HAS_GET_DPI_FOR_WINDOW = False


def enable_per_monitor_dpi_awareness() -> None:
    """启用 Per-Monitor V2 DPI 感知。

    必须在 ``QApplication`` 创建之前调用，避免 Qt 内部以错误的缩放
    比例缓存几何信息。
    """

    try:
        if hasattr(_user32, "SetProcessDpiAwarenessContext"):
            _user32.SetProcessDpiAwarenessContext(
                ctypes.c_void_p(_DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
            )
            logger.debug("已启用 Per-Monitor V2 DPI 感知")
            return
        if hasattr(_shcore, "SetProcessDpiAwareness"):
            # 2 = PROCESS_PER_MONITOR_DPI_AWARE
            _shcore.SetProcessDpiAwareness(2)
            logger.debug("已启用 Per-Monitor DPI 感知 (legacy)")
            return
        _user32.SetProcessDPIAware()
        logger.debug("已启用系统 DPI 感知 (legacy)")
    except OSError as exc:  # pragma: no cover
        logger.warning(f"启用 DPI 感知失败: {exc}")


def get_dpi_for_hwnd(hwnd: int) -> int:
    """查询指定窗口当前所在显示器的 DPI 值。

    回退顺序：``GetDpiForWindow`` -> 系统 DPI。
    """

    if _HAS_GET_DPI_FOR_WINDOW and hwnd:
        try:
            value = int(_user32.GetDpiForWindow(wintypes.HWND(hwnd)))
            if value > 0:
                return value
        except OSError:
            pass
    try:
        hdc = _user32.GetDC(0)
        if hdc:
            try:
                # LOGPIXELSX = 88
                value = int(ctypes.windll.gdi32.GetDeviceCaps(hdc, 88))
                if value > 0:
                    return value
            finally:
                _user32.ReleaseDC(0, hdc)
    except OSError:
        pass
    return 96


def scale_for_hwnd(hwnd: int) -> float:
    """返回 ``hwnd`` 所在显示器的缩放系数 (1.0 == 100%)。"""

    return get_dpi_for_hwnd(hwnd) / 96.0
