"""设置面板。

* 顶部：默认样式（颜色 / 描边 / Glow / 圆角）
* 中部：动画（呼吸开关 / 速度 / Alpha 范围）
* 底部：全局开关 + FPS + 配置导入/导出/重置
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from loguru import logger
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig, ConfigStore, HighlightStyle
from . import theme
from .color_picker import ColorPicker


class SettingsPanel(QWidget):
    """全局/默认样式设置面板。"""

    request_close = Signal()

    def __init__(self, store: ConfigStore, *, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._store: ConfigStore = store
        self._suppress_change: bool = False
        self._build_ui()
        self._load_from_store()
        self._store.changed.connect(self._load_from_store)

    # ------------------------------------------------------------------
    # 布局
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(18)

        # ---- 头部
        header = QVBoxLayout()
        header.setSpacing(2)
        title = QLabel("设置")
        title.setProperty("class", "NeonTitle")
        header.addWidget(title)
        subtitle = QLabel("默认样式、动画与全局行为。修改即时生效。")
        subtitle.setProperty("class", "NeonSubtitle")
        header.addWidget(subtitle)
        root.addLayout(header)

        # ---- 默认样式卡片
        style_card = self._make_card("默认样式", "应用于未单独配置的窗口")
        style_layout: QVBoxLayout = style_card.layout()  # type: ignore[assignment]
        self._color_picker = ColorPicker(parent=style_card)
        self._color_picker.color_changed.connect(self._on_color_changed)
        style_layout.addWidget(self._color_picker)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)

        self._border_slider = self._make_slider(0, 12, 1)
        self._border_value = QLabel("3 px")
        self._border_slider.valueChanged.connect(self._on_border_changed)
        grid.addWidget(QLabel("描边宽度"), 0, 0)
        grid.addWidget(self._border_slider, 0, 1)
        grid.addWidget(self._border_value, 0, 2)

        self._glow_slider = self._make_slider(0, 80, 1)
        self._glow_value = QLabel("32 px")
        self._glow_slider.valueChanged.connect(self._on_glow_changed)
        grid.addWidget(QLabel("Glow 半径"), 1, 0)
        grid.addWidget(self._glow_slider, 1, 1)
        grid.addWidget(self._glow_value, 1, 2)

        self._intensity_slider = self._make_slider(10, 100, 1)
        self._intensity_value = QLabel("85%")
        self._intensity_slider.valueChanged.connect(self._on_intensity_changed)
        grid.addWidget(QLabel("Glow 强度"), 2, 0)
        grid.addWidget(self._intensity_slider, 2, 1)
        grid.addWidget(self._intensity_value, 2, 2)

        self._corner_combo = QComboBox()
        self._corner_combo.addItem("自动 (跟随 Win11)", -1)
        for radius in (0, 4, 8, 12, 16):
            self._corner_combo.addItem(f"{radius} px", radius)
        self._corner_combo.currentIndexChanged.connect(self._on_corner_changed)
        grid.addWidget(QLabel("圆角半径"), 3, 0)
        grid.addWidget(self._corner_combo, 3, 1, 1, 2)

        style_layout.addLayout(grid)
        root.addWidget(style_card)

        # ---- 动画卡片
        anim_card = self._make_card("动画", "呼吸灯与缓动控制")
        anim_layout: QVBoxLayout = anim_card.layout()  # type: ignore[assignment]

        anim_grid = QGridLayout()
        anim_grid.setHorizontalSpacing(16)
        anim_grid.setVerticalSpacing(10)

        self._breath_check = QCheckBox("启用呼吸灯")
        self._breath_check.toggled.connect(self._on_breathing_toggled)
        anim_grid.addWidget(self._breath_check, 0, 0, 1, 3)

        self._breath_speed = QDoubleSpinBox()
        self._breath_speed.setRange(0.2, 4.0)
        self._breath_speed.setSingleStep(0.1)
        self._breath_speed.setDecimals(1)
        self._breath_speed.setSuffix("×")
        self._breath_speed.valueChanged.connect(self._on_breath_speed_changed)
        anim_grid.addWidget(QLabel("呼吸速度"), 1, 0)
        anim_grid.addWidget(self._breath_speed, 1, 1, 1, 2)

        self._min_alpha = QDoubleSpinBox()
        self._min_alpha.setRange(0.0, 1.0)
        self._min_alpha.setSingleStep(0.05)
        self._min_alpha.setDecimals(2)
        self._min_alpha.valueChanged.connect(self._on_alpha_range_changed)
        anim_grid.addWidget(QLabel("最低 Alpha"), 2, 0)
        anim_grid.addWidget(self._min_alpha, 2, 1, 1, 2)

        self._max_alpha = QDoubleSpinBox()
        self._max_alpha.setRange(0.0, 1.0)
        self._max_alpha.setSingleStep(0.05)
        self._max_alpha.setDecimals(2)
        self._max_alpha.valueChanged.connect(self._on_alpha_range_changed)
        anim_grid.addWidget(QLabel("最高 Alpha"), 3, 0)
        anim_grid.addWidget(self._max_alpha, 3, 1, 1, 2)

        anim_layout.addLayout(anim_grid)
        root.addWidget(anim_card)

        # ---- 全局开关
        global_card = self._make_card("全局", "性能与运行时行为")
        global_layout: QVBoxLayout = global_card.layout()  # type: ignore[assignment]

        self._overlay_check = QCheckBox("启用 Overlay")
        self._overlay_check.toggled.connect(
            lambda v: self._update_store(overlay_enabled=bool(v))
        )
        global_layout.addWidget(self._overlay_check)

        self._active_only_check = QCheckBox("仅高亮当前前台窗口")
        self._active_only_check.toggled.connect(
            lambda v: self._update_store(highlight_active_only=bool(v))
        )
        global_layout.addWidget(self._active_only_check)

        self._anim_check = QCheckBox("启用动画")
        self._anim_check.toggled.connect(
            lambda v: self._update_store(animations_enabled=bool(v))
        )
        global_layout.addWidget(self._anim_check)

        self._glow_check = QCheckBox("启用 Glow")
        self._glow_check.toggled.connect(lambda v: self._update_store(glow_enabled=bool(v)))
        global_layout.addWidget(self._glow_check)

        self._start_minimized_check = QCheckBox("启动时最小化到托盘")
        self._start_minimized_check.toggled.connect(
            lambda v: self._update_store(start_minimized=bool(v))
        )
        global_layout.addWidget(self._start_minimized_check)

        fps_row = QHBoxLayout()
        fps_row.setSpacing(8)
        fps_row.addWidget(QLabel("目标 FPS"))
        self._fps_spin = QSpinBox()
        self._fps_spin.setRange(30, 144)
        self._fps_spin.setSuffix(" fps")
        self._fps_spin.valueChanged.connect(lambda v: self._update_store(target_fps=int(v)))
        fps_row.addWidget(self._fps_spin)
        fps_row.addStretch(1)
        global_layout.addLayout(fps_row)
        root.addWidget(global_card)

        # ---- 配置 IO
        io_card = self._make_card("配置文件", str(self._store.path))
        io_layout: QVBoxLayout = io_card.layout()  # type: ignore[assignment]
        actions = QHBoxLayout()
        actions.setSpacing(8)
        export_btn = QPushButton("导出…")
        export_btn.setProperty("class", "NeonGhost")
        export_btn.clicked.connect(self._export_config)
        actions.addWidget(export_btn)
        import_btn = QPushButton("导入…")
        import_btn.setProperty("class", "NeonGhost")
        import_btn.clicked.connect(self._import_config)
        actions.addWidget(import_btn)
        reset_btn = QPushButton("恢复默认")
        reset_btn.setProperty("class", "NeonGhost")
        reset_btn.clicked.connect(self._reset_config)
        actions.addWidget(reset_btn)
        actions.addStretch(1)
        io_layout.addLayout(actions)
        root.addWidget(io_card)

        root.addStretch(1)

    # ------------------------------------------------------------------
    # 通用
    # ------------------------------------------------------------------
    def _make_card(self, title: str, subtitle: str) -> QFrame:
        card = QFrame(self)
        card.setProperty("class", "NeonCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(12)

        header = QVBoxLayout()
        header.setSpacing(2)
        title_label = QLabel(title)
        title_label.setProperty("class", "NeonSectionTitle")
        header.addWidget(title_label)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setProperty("class", "NeonSubtitle")
            sub.setWordWrap(True)
            header.addWidget(sub)
        layout.addLayout(header)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        return card

    @staticmethod
    def _make_slider(minimum: int, maximum: int, step: int) -> QSlider:
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setSingleStep(step)
        slider.setPageStep(max(step * 2, 1))
        return slider

    # ------------------------------------------------------------------
    # 同步：Store -> UI
    # ------------------------------------------------------------------
    def _load_from_store(self) -> None:
        config: AppConfig = self._store.config
        style: HighlightStyle = config.default_style
        self._suppress_change = True
        try:
            self._color_picker.set_color(QColor(style.color), emit=False)
            self._color_picker.set_recent_colors(config.recent_colors)
            self._border_slider.setValue(int(style.border_width))
            self._border_value.setText(f"{style.border_width} px")
            self._glow_slider.setValue(int(style.glow_radius))
            self._glow_value.setText(f"{style.glow_radius} px")
            self._intensity_slider.setValue(int(round(style.glow_intensity * 100)))
            self._intensity_value.setText(f"{int(round(style.glow_intensity * 100))}%")

            corner_index = self._corner_combo.findData(style.corner_radius_override)
            if corner_index < 0:
                corner_index = 0
            self._corner_combo.setCurrentIndex(corner_index)

            self._breath_check.setChecked(style.breathing_enabled)
            self._breath_speed.setValue(float(style.breathing_speed))
            self._min_alpha.setValue(float(style.breathing_min_alpha))
            self._max_alpha.setValue(float(style.breathing_max_alpha))

            self._overlay_check.setChecked(config.overlay_enabled)
            self._active_only_check.setChecked(config.highlight_active_only)
            self._anim_check.setChecked(config.animations_enabled)
            self._glow_check.setChecked(config.glow_enabled)
            self._start_minimized_check.setChecked(config.start_minimized)
            self._fps_spin.setValue(int(config.target_fps))
        finally:
            self._suppress_change = False

    # ------------------------------------------------------------------
    # 同步：UI -> Store
    # ------------------------------------------------------------------
    def _current_style(self) -> HighlightStyle:
        return self._store.config.default_style.clone()

    def _commit_style(self, style: HighlightStyle) -> None:
        if self._suppress_change:
            return
        self._store.set_default_style(style)

    def _on_color_changed(self, color: QColor) -> None:
        if self._suppress_change:
            return
        style = self._current_style()
        style.color = color.name().upper()
        self._store.push_recent_color(style.color)
        self._commit_style(style)

    def _on_border_changed(self, value: int) -> None:
        self._border_value.setText(f"{value} px")
        if self._suppress_change:
            return
        style = self._current_style()
        style.border_width = int(value)
        self._commit_style(style)

    def _on_glow_changed(self, value: int) -> None:
        self._glow_value.setText(f"{value} px")
        if self._suppress_change:
            return
        style = self._current_style()
        style.glow_radius = int(value)
        self._commit_style(style)

    def _on_intensity_changed(self, value: int) -> None:
        self._intensity_value.setText(f"{value}%")
        if self._suppress_change:
            return
        style = self._current_style()
        style.glow_intensity = value / 100.0
        self._commit_style(style)

    def _on_corner_changed(self, index: int) -> None:
        if self._suppress_change:
            return
        style = self._current_style()
        style.corner_radius_override = int(self._corner_combo.itemData(index))
        self._commit_style(style)

    def _on_breathing_toggled(self, checked: bool) -> None:
        if self._suppress_change:
            return
        style = self._current_style()
        style.breathing_enabled = bool(checked)
        self._commit_style(style)

    def _on_breath_speed_changed(self, value: float) -> None:
        if self._suppress_change:
            return
        style = self._current_style()
        style.breathing_speed = float(value)
        self._commit_style(style)

    def _on_alpha_range_changed(self, _value: float) -> None:
        if self._suppress_change:
            return
        style = self._current_style()
        style.breathing_min_alpha = float(self._min_alpha.value())
        style.breathing_max_alpha = max(
            style.breathing_min_alpha, float(self._max_alpha.value())
        )
        self._commit_style(style)

    def _update_store(self, **kwargs: object) -> None:
        if self._suppress_change:
            return
        self._store.update(**kwargs)

    # ------------------------------------------------------------------
    # 配置 IO
    # ------------------------------------------------------------------
    def _export_config(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出配置", "neonframe-config.json", "JSON (*.json)"
        )
        if not path:
            return
        try:
            self._store.export_to(Path(path))
        except OSError as exc:
            logger.error(f"导出配置失败: {exc}")
            QMessageBox.warning(self, "导出失败", str(exc))
        else:
            QMessageBox.information(self, "导出完成", f"配置已导出至:\n{path}")

    def _import_config(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入配置", "", "JSON (*.json)"
        )
        if not path:
            return
        try:
            self._store.import_from(Path(path))
        except (OSError, ValueError) as exc:
            logger.error(f"导入配置失败: {exc}")
            QMessageBox.warning(self, "导入失败", str(exc))
        else:
            QMessageBox.information(self, "导入完成", "配置已加载并应用。")

    def _reset_config(self) -> None:
        result = QMessageBox.question(
            self,
            "恢复默认",
            "确定要恢复默认配置吗？所有自定义将丢失。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if result == QMessageBox.StandardButton.Yes:
            self._store.reset()
