"""现代化颜色选择器。

* 顶部色板：常用霓虹色系 + 最近使用色
* 中部 HEX / RGB 输入，实时同步
* 底部 ``QColorDialog`` 启动按钮
"""

from __future__ import annotations

from typing import Iterable, List, Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from . import theme


_PALETTE: tuple[str, ...] = (
    "#00E5FF",
    "#7C5CFF",
    "#FF3DAA",
    "#39FF14",
    "#FFB800",
    "#FF5252",
    "#1E90FF",
    "#FFFFFF",
    "#A0FFEC",
    "#F76E11",
    "#5BD0FF",
    "#FFE45E",
)


class _Swatch(QPushButton):
    """单个色板按钮。"""

    def __init__(self, color: str, *, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._color: QColor = QColor(color)
        self.setFixedSize(QSize(28, 28))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(False)
        self._refresh_style()

    def color(self) -> QColor:
        return QColor(self._color)

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self._refresh_style()

    def _refresh_style(self) -> None:
        self.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {self._color.name()};
                border: 2px solid rgba(255, 255, 255, 0.08);
                border-radius: 14px;
            }}
            QPushButton:hover {{
                border: 2px solid {theme.ACCENT};
            }}
            """
        )


class ColorPicker(QFrame):
    """颜色选择器组合控件。"""

    color_changed = Signal(QColor)

    def __init__(self, *, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("NeonColorPicker")
        self._color = QColor("#00E5FF")
        self._recent_colors: List[str] = []
        self._build_ui()
        self._apply_color_to_inputs()

    # ------------------------------------------------------------------
    # 公共 API
    # ------------------------------------------------------------------
    def color(self) -> QColor:
        return QColor(self._color)

    def set_color(self, color: QColor | str, *, emit: bool = True) -> None:
        new_color = QColor(color)
        if not new_color.isValid():
            return
        if new_color.rgb() == self._color.rgb():
            return
        self._color = new_color
        self._apply_color_to_inputs()
        if emit:
            self.color_changed.emit(QColor(self._color))

    def set_recent_colors(self, colors: Iterable[str]) -> None:
        self._recent_colors = [c for c in colors if QColor(c).isValid()][:8]
        self._refresh_recent_swatches()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # 当前颜色预览
        preview_row = QHBoxLayout()
        preview_row.setSpacing(12)
        self._preview = QFrame(self)
        self._preview.setFixedSize(QSize(56, 56))
        self._preview.setStyleSheet(
            f"background-color: {self._color.name()};"
            f"border: 1px solid {theme.BORDER_STRONG};"
            "border-radius: 14px;"
        )
        preview_row.addWidget(self._preview)

        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(2)
        title = QLabel("高亮颜色")
        title.setProperty("class", "NeonSectionTitle")
        info_col.addWidget(title)
        subtitle = QLabel("HEX / RGB 实时预览")
        subtitle.setProperty("class", "NeonSubtitle")
        info_col.addWidget(subtitle)
        info_col.addStretch(1)
        preview_row.addLayout(info_col, 1)
        root.addLayout(preview_row)

        # HEX + RGB 输入
        inputs_row = QHBoxLayout()
        inputs_row.setSpacing(8)
        hex_label = QLabel("HEX")
        hex_label.setProperty("class", "NeonMuted")
        inputs_row.addWidget(hex_label)
        self._hex_edit = QLineEdit(self)
        self._hex_edit.setMaxLength(9)
        self._hex_edit.setFixedWidth(110)
        self._hex_edit.editingFinished.connect(self._on_hex_changed)
        inputs_row.addWidget(self._hex_edit)

        for letter, attr in (("R", "_r"), ("G", "_g"), ("B", "_b")):
            lbl = QLabel(letter)
            lbl.setProperty("class", "NeonMuted")
            inputs_row.addWidget(lbl)
            spin = QSpinBox(self)
            spin.setRange(0, 255)
            spin.setFixedWidth(64)
            spin.valueChanged.connect(self._on_rgb_changed)
            setattr(self, attr, spin)
            inputs_row.addWidget(spin)
        inputs_row.addStretch(1)
        root.addLayout(inputs_row)

        # 调色板
        palette_label = QLabel("调色板")
        palette_label.setProperty("class", "NeonMuted")
        root.addWidget(palette_label)
        self._palette_grid = QGridLayout()
        self._palette_grid.setSpacing(8)
        for index, color in enumerate(_PALETTE):
            swatch = _Swatch(color, parent=self)
            swatch.clicked.connect(lambda _checked=False, c=color: self.set_color(QColor(c)))
            row, col = divmod(index, 6)
            self._palette_grid.addWidget(swatch, row, col)
        root.addLayout(self._palette_grid)

        # 最近使用
        recent_label = QLabel("最近使用")
        recent_label.setProperty("class", "NeonMuted")
        root.addWidget(recent_label)
        self._recent_layout = QHBoxLayout()
        self._recent_layout.setSpacing(8)
        self._recent_layout.addStretch(1)
        root.addLayout(self._recent_layout)

        # 高级
        advanced_row = QHBoxLayout()
        advanced_row.setSpacing(8)
        self._dialog_btn = QPushButton("打开系统调色盘")
        self._dialog_btn.setProperty("class", "NeonGhost")
        self._dialog_btn.clicked.connect(self._open_dialog)
        advanced_row.addWidget(self._dialog_btn)
        advanced_row.addStretch(1)
        root.addLayout(advanced_row)

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    # ------------------------------------------------------------------
    # 信号处理
    # ------------------------------------------------------------------
    def _apply_color_to_inputs(self) -> None:
        self._preview.setStyleSheet(
            f"background-color: {self._color.name()};"
            f"border: 1px solid {theme.BORDER_STRONG};"
            "border-radius: 14px;"
        )
        self._hex_edit.blockSignals(True)
        self._hex_edit.setText(self._color.name().upper())
        self._hex_edit.blockSignals(False)
        for spin, value in (
            (self._r, self._color.red()),
            (self._g, self._color.green()),
            (self._b, self._color.blue()),
        ):
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)

    def _on_hex_changed(self) -> None:
        text = self._hex_edit.text().strip()
        if not text.startswith("#"):
            text = f"#{text}"
        candidate = QColor(text)
        if candidate.isValid():
            self.set_color(candidate)
        else:
            self._apply_color_to_inputs()

    def _on_rgb_changed(self) -> None:
        candidate = QColor(self._r.value(), self._g.value(), self._b.value())
        self.set_color(candidate)

    def _open_dialog(self) -> None:
        dialog = QColorDialog(self._color, self)
        dialog.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
        if dialog.exec() == QColorDialog.DialogCode.Accepted:
            chosen = dialog.currentColor()
            if chosen.isValid():
                self.set_color(chosen)

    def _refresh_recent_swatches(self) -> None:
        # 清理旧的（除最后的 stretch）
        while self._recent_layout.count() > 1:
            item = self._recent_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for color in self._recent_colors:
            swatch = _Swatch(color, parent=self)
            swatch.clicked.connect(
                lambda _checked=False, c=color: self.set_color(QColor(c))
            )
            self._recent_layout.insertWidget(self._recent_layout.count() - 1, swatch)
