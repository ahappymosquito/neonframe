"""NeonFrame 配置系统。

核心设计：
* ``HighlightStyle`` —— 单个 Overlay 的视觉/动画参数
* ``AppConfig`` —— 全局开关 + 默认样式 + per-hwnd 样式覆盖 + 最近颜色
* ``ConfigStore`` —— 负责持久化到 JSON（``%APPDATA%/NeonFrame/config.json``）
  并通过 Qt 信号广播变更，便于 UI 与 OverlayManager 同步。

所有可调参数均使用 ``dataclass`` 与类型注解，便于序列化和 IDE 提示。
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger
from PySide6.QtCore import QObject, Signal


# ---------------------------------------------------------------------------
# 数据类定义
# ---------------------------------------------------------------------------


_DEFAULT_RECENT_COLORS: List[str] = [
    "#00E5FF",  # cyan
    "#7C5CFF",  # violet
    "#FF3DAA",  # magenta
    "#39FF14",  # neon green
    "#FFB800",  # amber
    "#FF5252",  # red
]


@dataclass
class HighlightStyle:
    """单个 Overlay 的可视化参数。"""

    color: str = "#00E5FF"
    border_width: int = 3
    glow_radius: int = 32
    glow_intensity: float = 0.85  # 0~1，整体 Glow 透明度倍数
    corner_radius_override: int = -1  # -1 表示使用 Win11 自动检测值
    breathing_enabled: bool = True
    breathing_speed: float = 1.0  # 倍率：1.0 ≈ 2.4s 一个完整周期
    breathing_min_alpha: float = 0.45
    breathing_max_alpha: float = 1.0
    enabled: bool = True

    def clone(self) -> "HighlightStyle":
        return replace(self)

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "HighlightStyle":
        defaults = cls()
        merged = {**asdict(defaults), **(payload or {})}
        # 过滤未知字段，保证向前兼容
        return cls(
            **{k: merged[k] for k in asdict(defaults).keys() if k in merged}
        )


@dataclass
class AppConfig:
    """全局配置。"""

    overlay_enabled: bool = True
    highlight_active_only: bool = False
    target_fps: int = 90
    animations_enabled: bool = True
    glow_enabled: bool = True
    start_minimized: bool = False
    default_style: HighlightStyle = field(default_factory=HighlightStyle)
    per_window_styles: Dict[str, HighlightStyle] = field(default_factory=dict)
    selected_hwnds: List[int] = field(default_factory=list)
    recent_colors: List[str] = field(default_factory=lambda: list(_DEFAULT_RECENT_COLORS))

    # ------------------------------------------------------------------
    # 序列化
    # ------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "overlay_enabled": self.overlay_enabled,
            "highlight_active_only": self.highlight_active_only,
            "target_fps": self.target_fps,
            "animations_enabled": self.animations_enabled,
            "glow_enabled": self.glow_enabled,
            "start_minimized": self.start_minimized,
            "default_style": asdict(self.default_style),
            "per_window_styles": {
                key: asdict(style) for key, style in self.per_window_styles.items()
            },
            "selected_hwnds": list(self.selected_hwnds),
            "recent_colors": list(self.recent_colors),
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "AppConfig":
        defaults = cls()
        if not isinstance(payload, dict):
            return defaults
        config = cls(
            overlay_enabled=bool(payload.get("overlay_enabled", defaults.overlay_enabled)),
            highlight_active_only=bool(
                payload.get("highlight_active_only", defaults.highlight_active_only)
            ),
            target_fps=int(payload.get("target_fps", defaults.target_fps)),
            animations_enabled=bool(
                payload.get("animations_enabled", defaults.animations_enabled)
            ),
            glow_enabled=bool(payload.get("glow_enabled", defaults.glow_enabled)),
            start_minimized=bool(payload.get("start_minimized", defaults.start_minimized)),
            default_style=HighlightStyle.from_dict(payload.get("default_style", {})),
            per_window_styles={
                key: HighlightStyle.from_dict(value)
                for key, value in (payload.get("per_window_styles") or {}).items()
            },
            selected_hwnds=[int(h) for h in payload.get("selected_hwnds", []) if isinstance(h, int)],
            recent_colors=list(payload.get("recent_colors", []) or _DEFAULT_RECENT_COLORS),
        )
        config.target_fps = max(30, min(config.target_fps, 144))
        return config

    # ------------------------------------------------------------------
    # 便捷访问器
    # ------------------------------------------------------------------
    def style_for_window_key(self, key: str) -> HighlightStyle:
        """根据持久化键（process_name 或自定义键）返回样式。"""

        return self.per_window_styles.get(key, self.default_style).clone()

    def set_style_for_window_key(self, key: str, style: HighlightStyle) -> None:
        self.per_window_styles[key] = style.clone()

    def push_recent_color(self, color: str, *, max_size: int = 10) -> None:
        color = color.upper()
        if color in self.recent_colors:
            self.recent_colors.remove(color)
        self.recent_colors.insert(0, color)
        del self.recent_colors[max_size:]


# ---------------------------------------------------------------------------
# 持久化层
# ---------------------------------------------------------------------------


def default_config_path() -> Path:
    """``%APPDATA%/NeonFrame/config.json``。"""

    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "NeonFrame" / "config.json"
    # Linux/Mac 测试环境兜底（项目主体仅支持 Windows，但单测仍可运行）
    return Path.home() / ".config" / "NeonFrame" / "config.json"


class ConfigStore(QObject):
    """配置存储 + 变更广播。"""

    changed = Signal()

    def __init__(self, path: Optional[Path] = None) -> None:
        super().__init__()
        self._path: Path = path or default_config_path()
        self._config: AppConfig = AppConfig()
        self.load()

    # ------------------------------------------------------------------
    # 属性
    # ------------------------------------------------------------------
    @property
    def config(self) -> AppConfig:
        return self._config

    @property
    def path(self) -> Path:
        return self._path

    # ------------------------------------------------------------------
    # 加载 / 保存
    # ------------------------------------------------------------------
    def load(self) -> None:
        if not self._path.exists():
            logger.info(f"配置文件不存在，使用默认配置: {self._path}")
            self._config = AppConfig()
            return
        try:
            text = self._path.read_text(encoding="utf-8")
            payload = json.loads(text) if text.strip() else {}
            self._config = AppConfig.from_dict(payload)
            logger.info(f"已加载配置: {self._path}")
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning(f"读取配置失败，已回退默认值: {exc}")
            self._config = AppConfig()

    def save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(
                json.dumps(self._config.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            logger.debug(f"配置已保存: {self._path}")
        except OSError as exc:
            logger.error(f"保存配置失败: {exc}")

    # ------------------------------------------------------------------
    # 修改入口（自动保存 + 广播）
    # ------------------------------------------------------------------
    def update(self, **kwargs: Any) -> None:
        """更新顶层布尔/数值开关。"""

        changed = False
        for key, value in kwargs.items():
            if not hasattr(self._config, key):
                continue
            current = getattr(self._config, key)
            if current != value:
                setattr(self._config, key, value)
                changed = True
        if changed:
            self.save()
            self.changed.emit()

    def set_default_style(self, style: HighlightStyle) -> None:
        self._config.default_style = style.clone()
        self.save()
        self.changed.emit()

    def set_window_style(self, key: str, style: HighlightStyle) -> None:
        self._config.set_style_for_window_key(key, style)
        self.save()
        self.changed.emit()

    def remove_window_style(self, key: str) -> None:
        if key in self._config.per_window_styles:
            del self._config.per_window_styles[key]
            self.save()
            self.changed.emit()

    def set_selected_hwnds(self, hwnds: List[int]) -> None:
        new_value = [int(h) for h in hwnds]
        if new_value != self._config.selected_hwnds:
            self._config.selected_hwnds = new_value
            self.save()
            self.changed.emit()

    def push_recent_color(self, color: str) -> None:
        self._config.push_recent_color(color)
        self.save()
        self.changed.emit()

    # ------------------------------------------------------------------
    # 导入 / 导出 / 重置
    # ------------------------------------------------------------------
    def export_to(self, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(self._config.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def import_from(self, source: Path) -> None:
        text = source.read_text(encoding="utf-8")
        payload = json.loads(text) if text.strip() else {}
        self._config = AppConfig.from_dict(payload)
        self.save()
        self.changed.emit()

    def reset(self) -> None:
        self._config = AppConfig()
        self.save()
        self.changed.emit()
