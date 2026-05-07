"""Windows 顶层窗口枚举与几何/状态查询。

本模块对 PyWin32 / ctypes 进行薄封装，向上层提供 ``WindowInfo``
数据类。它专注于以下职责：

* 枚举可见的、有标题的顶层窗口（过滤掉 IME / 工具窗口 / Cloaked 窗口）
* 查询窗口客户区在屏幕上的真实矩形（DwmGetWindowAttribute，避免 Aero 阴影偏移）
* 查询最小化 / 最大化 / 前台 / 圆角属性
"""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, List, Optional

import psutil
import win32con
import win32gui
import win32process
from loguru import logger

# ---------------------------------------------------------------------------
# DWM 常量与结构体
# ---------------------------------------------------------------------------

_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_DWMWA_CLOAKED = 14
_DWMWA_WINDOW_CORNER_PREFERENCE = 33  # Windows 11

_dwmapi = ctypes.windll.dwmapi
_user32 = ctypes.windll.user32


class _RECT(ctypes.Structure):
    _fields_ = (
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    )


@dataclass(frozen=True)
class WindowRect:
    """窗口矩形，单位为物理像素，原点为虚拟桌面左上角。"""

    x: int
    y: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    def is_valid(self) -> bool:
        return self.width > 0 and self.height > 0


@dataclass
class WindowInfo:
    """枚举结果中的单个窗口快照。"""

    hwnd: int
    title: str
    process_name: str
    pid: int
    rect: WindowRect
    is_minimized: bool
    is_maximized: bool
    is_foreground: bool

    @property
    def display_name(self) -> str:
        title = self.title.strip()
        if title:
            return title
        return self.process_name or f"hwnd-{self.hwnd}"


# ---------------------------------------------------------------------------
# 基础查询
# ---------------------------------------------------------------------------


def get_extended_frame_bounds(hwnd: int) -> Optional[WindowRect]:
    """通过 DWM 取得不含阴影的客户区矩形。"""

    rect = _RECT()
    try:
        hr = _dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            ctypes.c_uint(_DWMWA_EXTENDED_FRAME_BOUNDS),
            ctypes.byref(rect),
            ctypes.sizeof(rect),
        )
        if hr != 0:
            return None
    except OSError:
        return None
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width <= 0 or height <= 0:
        return None
    return WindowRect(rect.left, rect.top, width, height)


def get_window_rect_safe(hwnd: int) -> Optional[WindowRect]:
    """优先使用 DWM 矩形，否则回退到 GetWindowRect。"""

    bounds = get_extended_frame_bounds(hwnd)
    if bounds is not None:
        return bounds
    try:
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    except Exception:  # noqa: BLE001 - win32 抛出多种异常类型
        return None
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        return None
    return WindowRect(left, top, width, height)


def is_window_cloaked(hwnd: int) -> bool:
    """检测 UWP / Win11 后台 cloaked 窗口（避免显示在 Alt+Tab 之外的虚假窗口）。"""

    cloaked = ctypes.c_int(0)
    try:
        hr = _dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            ctypes.c_uint(_DWMWA_CLOAKED),
            ctypes.byref(cloaked),
            ctypes.sizeof(cloaked),
        )
        if hr != 0:
            return False
    except OSError:
        return False
    return cloaked.value != 0


def get_window_corner_preference(hwnd: int) -> int:
    """查询 Windows 11 圆角偏好，0=Default 1=DoNotRound 2=Round 3=RoundSmall。"""

    value = ctypes.c_int(0)
    try:
        hr = _dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd),
            ctypes.c_uint(_DWMWA_WINDOW_CORNER_PREFERENCE),
            ctypes.byref(value),
            ctypes.sizeof(value),
        )
        if hr != 0:
            return 0
    except OSError:
        return 0
    return value.value


def estimate_corner_radius(hwnd: int, is_maximized: bool) -> int:
    """根据 Windows 版本与最大化状态估算视觉圆角半径。

    * Win11 普通窗口 ≈ 8px
    * Win11 小圆角（菜单类）≈ 4px
    * 最大化窗口 0px
    * Win10 / 旧系统 0px（DwmGetWindowAttribute 失败回退）
    """

    if is_maximized:
        return 0
    pref = get_window_corner_preference(hwnd)
    if pref == 1:  # DWMWCP_DONOTROUND
        return 0
    if pref == 3:  # DWMWCP_ROUNDSMALL
        return 4
    # Win11 默认值。Win10 调用失败时返回 0，符合预期
    return 8 if _is_windows_11() else 0


# ---------------------------------------------------------------------------
# 窗口枚举
# ---------------------------------------------------------------------------


def _process_name_for_pid(pid: int) -> str:
    if pid <= 0:
        return ""
    try:
        return psutil.Process(pid).name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return ""
    except Exception:  # noqa: BLE001
        return ""


def _build_window_info(hwnd: int, foreground_hwnd: int) -> Optional[WindowInfo]:
    if not win32gui.IsWindow(hwnd) or not win32gui.IsWindowVisible(hwnd):
        return None
    if is_window_cloaked(hwnd):
        return None
    title = win32gui.GetWindowText(hwnd) or ""
    if not title.strip():
        # 无标题窗口大多是 IME / 隐藏宿主，过滤掉
        return None
    rect = get_window_rect_safe(hwnd)
    if rect is None or not rect.is_valid():
        return None
    placement = win32gui.GetWindowPlacement(hwnd)
    show_cmd = placement[1]
    is_minimized = show_cmd == win32con.SW_SHOWMINIMIZED
    is_maximized = show_cmd == win32con.SW_SHOWMAXIMIZED
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
    except Exception:  # noqa: BLE001
        pid = 0
    return WindowInfo(
        hwnd=hwnd,
        title=title,
        process_name=_process_name_for_pid(pid),
        pid=pid,
        rect=rect,
        is_minimized=is_minimized,
        is_maximized=is_maximized,
        is_foreground=hwnd == foreground_hwnd,
    )


def enumerate_top_level_windows(
    *, predicate: Optional[Callable[[WindowInfo], bool]] = None
) -> List[WindowInfo]:
    """枚举所有可见的顶层窗口。

    Parameters
    ----------
    predicate:
        可选过滤器。返回 ``False`` 的窗口会被剔除。
    """

    results: List[WindowInfo] = []
    foreground = 0
    try:
        foreground = win32gui.GetForegroundWindow()
    except Exception:  # noqa: BLE001
        foreground = 0

    def _callback(hwnd: int, _: object) -> bool:
        info = _build_window_info(hwnd, foreground)
        if info is None:
            return True
        if predicate is not None and not predicate(info):
            return True
        results.append(info)
        return True

    try:
        win32gui.EnumWindows(_callback, None)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"EnumWindows 失败: {exc}")
    return results


def get_window_info(hwnd: int) -> Optional[WindowInfo]:
    """获取指定 hwnd 的最新快照。"""

    try:
        foreground = win32gui.GetForegroundWindow()
    except Exception:  # noqa: BLE001
        foreground = 0
    return _build_window_info(hwnd, foreground)


def get_foreground_hwnd() -> int:
    try:
        return int(win32gui.GetForegroundWindow())
    except Exception:  # noqa: BLE001
        return 0


# ---------------------------------------------------------------------------
# Windows 版本检测
# ---------------------------------------------------------------------------


def _is_windows_11() -> bool:
    """简单检测：Windows 11 的 build 号 >= 22000。"""

    try:
        version = os.sys.getwindowsversion()  # type: ignore[attr-defined]
    except AttributeError:
        return False
    return version.major >= 10 and version.build >= 22000
