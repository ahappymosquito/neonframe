"""Overlay 所需的 Win32 扩展窗口样式。"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Final

from loguru import logger

GWL_EXSTYLE: Final[int] = -20
WS_EX_LAYERED: Final[int] = 0x00080000
WS_EX_TRANSPARENT: Final[int] = 0x00000020
WS_EX_TOOLWINDOW: Final[int] = 0x00000080
WS_EX_NOACTIVATE: Final[int] = 0x08000000
WS_EX_TOPMOST: Final[int] = 0x00000008

_user32 = ctypes.windll.user32

# SetWindowLongPtrW 在 64 位上是 8 字节指针，必须指定签名以避免 OverflowError
if ctypes.sizeof(ctypes.c_void_p) == 8:
    _SetWindowLongPtrW = _user32.SetWindowLongPtrW
    _GetWindowLongPtrW = _user32.GetWindowLongPtrW
    _SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_longlong]
    _SetWindowLongPtrW.restype = ctypes.c_longlong
    _GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    _GetWindowLongPtrW.restype = ctypes.c_longlong
else:  # pragma: no cover - 32 位 Python
    _SetWindowLongPtrW = _user32.SetWindowLongW
    _GetWindowLongPtrW = _user32.GetWindowLongW
    _SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
    _SetWindowLongPtrW.restype = ctypes.c_long
    _GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    _GetWindowLongPtrW.restype = ctypes.c_long


def apply_overlay_ex_style(hwnd: int) -> None:
    """为 Overlay 窗口添加 Layered/Transparent/Toolwindow/NoActivate 扩展样式。

    这些标志组合可达成：
        * 鼠标穿透 (WS_EX_TRANSPARENT)
        * 不抢焦点、不打断 Alt+Tab (WS_EX_NOACTIVATE + WS_EX_TOOLWINDOW)
        * 启用每像素 alpha (WS_EX_LAYERED)
    """

    if not hwnd:
        return
    try:
        current = _GetWindowLongPtrW(wintypes.HWND(hwnd), GWL_EXSTYLE)
        new_style = (
            current
            | WS_EX_LAYERED
            | WS_EX_TRANSPARENT
            | WS_EX_TOOLWINDOW
            | WS_EX_NOACTIVATE
        )
        if new_style == current:
            return
        _SetWindowLongPtrW(wintypes.HWND(hwnd), GWL_EXSTYLE, new_style)
        logger.debug(f"已应用 Overlay 扩展样式 hwnd={hwnd}")
    except OSError as exc:  # pragma: no cover
        logger.warning(f"应用 Overlay 扩展样式失败 hwnd={hwnd}: {exc}")
