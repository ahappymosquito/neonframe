"""NeonFrame 主题与全局 QSS。

风格灵感：Windows 11 Fluent Design + Linear/Raycast 半透明磨砂 +
Cyberpunk Neon Glow。所有颜色采用集中常量管理，便于后期主题切换。
"""

from __future__ import annotations

from PySide6.QtGui import QColor


# ---------------------------------------------------------------------------
# 调色板
# ---------------------------------------------------------------------------

ACCENT = "#7C5CFF"  # 主强调（紫）
ACCENT_HOVER = "#8E72FF"
ACCENT_PRESSED = "#6A4DE6"
NEON_CYAN = "#00E5FF"
NEON_PINK = "#FF3DAA"

BG_BASE = "#0B0D14"
BG_RAISED = "#11141C"
BG_CARD = "#161A26"
BG_CARD_HOVER = "#1B2030"
BG_CHIP = "#1F2434"

BORDER_SOFT = "#222838"
BORDER_STRONG = "#2C3346"
BORDER_FOCUS = "#6F5BFF"

TEXT_PRIMARY = "#F4F6FB"
TEXT_SECONDARY = "#A9B0C2"
TEXT_MUTED = "#6F7891"
TEXT_INVERSE = "#0B0D14"

SUCCESS = "#39FF14"
WARNING = "#FFB800"
DANGER = "#FF5252"


def accent_color() -> QColor:
    return QColor(ACCENT)


def text_secondary() -> QColor:
    return QColor(TEXT_SECONDARY)


# ---------------------------------------------------------------------------
# 全局 QSS
# ---------------------------------------------------------------------------

GLOBAL_QSS = f"""
* {{
    font-family: 'Segoe UI Variable', 'Segoe UI', 'PingFang SC',
                 'Microsoft YaHei UI', 'Microsoft YaHei', sans-serif;
    color: {TEXT_PRIMARY};
}}

QWidget#NeonRoot {{
    background-color: {BG_BASE};
}}

QWidget#NeonSidebar {{
    background-color: {BG_RAISED};
    border-right: 1px solid {BORDER_SOFT};
}}

QWidget#NeonContent {{
    background-color: {BG_BASE};
}}

QWidget#NeonHeader {{
    background-color: transparent;
}}

QLabel.NeonTitle {{
    font-size: 22px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}

QLabel.NeonSubtitle {{
    font-size: 12px;
    color: {TEXT_SECONDARY};
}}

QLabel.NeonSectionTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}

QLabel.NeonMuted {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}

QFrame.NeonCard {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SOFT};
    border-radius: 14px;
}}

QFrame.NeonCard:hover {{
    background-color: {BG_CARD_HOVER};
    border-color: {BORDER_STRONG};
}}

QPushButton {{
    background-color: {BG_CHIP};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SOFT};
    border-radius: 10px;
    padding: 8px 16px;
    font-size: 13px;
}}

QPushButton:hover {{
    background-color: {BG_CARD_HOVER};
    border-color: {BORDER_STRONG};
}}

QPushButton:pressed {{
    background-color: {BG_BASE};
}}

QPushButton:disabled {{
    color: {TEXT_MUTED};
    background-color: {BG_RAISED};
    border-color: {BORDER_SOFT};
}}

QPushButton.NeonPrimary {{
    background-color: {ACCENT};
    color: white;
    border: 1px solid {ACCENT};
}}

QPushButton.NeonPrimary:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}

QPushButton.NeonPrimary:pressed {{
    background-color: {ACCENT_PRESSED};
}}

QPushButton.NeonGhost {{
    background-color: transparent;
    border: 1px solid {BORDER_SOFT};
}}

QPushButton.NeonGhost:hover {{
    background-color: {BG_CARD};
    border-color: {BORDER_STRONG};
}}

QPushButton.NeonNav {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    text-align: left;
    padding: 10px 14px;
    color: {TEXT_SECONDARY};
    font-weight: 500;
}}

QPushButton.NeonNav:hover {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
}}

QPushButton.NeonNav:checked {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border-color: {BORDER_STRONG};
}}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {BG_CHIP};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SOFT};
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {ACCENT};
    selection-color: white;
}}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {BORDER_FOCUS};
}}

QComboBox::drop-down {{
    border: none;
    width: 22px;
}}

QComboBox QAbstractItemView {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_STRONG};
    selection-background-color: {ACCENT};
    selection-color: white;
    padding: 4px;
}}

QCheckBox {{
    color: {TEXT_PRIMARY};
    spacing: 10px;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid {BORDER_STRONG};
    background-color: {BG_CHIP};
}}

QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}

QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    image: none;
}}

QSlider::groove:horizontal {{
    height: 4px;
    background: {BORDER_SOFT};
    border-radius: 2px;
}}

QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    background: {TEXT_PRIMARY};
    width: 16px;
    height: 16px;
    margin: -7px 0;
    border-radius: 8px;
    border: 2px solid {ACCENT};
}}

QSlider::handle:horizontal:hover {{
    border-color: {ACCENT_HOVER};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px;
}}

QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    min-height: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background: {ACCENT};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 4px;
}}

QScrollBar::handle:horizontal {{
    background: {BORDER_STRONG};
    min-width: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {ACCENT};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

QScrollArea {{
    background: transparent;
    border: none;
}}

QToolTip {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_STRONG};
    padding: 6px 10px;
    border-radius: 6px;
}}

QMenu {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_STRONG};
    border-radius: 10px;
    padding: 6px;
}}

QMenu::item {{
    background-color: transparent;
    padding: 8px 16px;
    border-radius: 6px;
}}

QMenu::item:selected {{
    background-color: {ACCENT};
    color: white;
}}

QMenu::separator {{
    height: 1px;
    background: {BORDER_SOFT};
    margin: 6px 8px;
}}

QFrame#NeonHairline {{
    background-color: {BORDER_SOFT};
    max-height: 1px;
    min-height: 1px;
}}

QLabel.NeonChip {{
    background-color: {BG_CHIP};
    border: 1px solid {BORDER_SOFT};
    color: {TEXT_SECONDARY};
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 11px;
}}

QLabel.NeonChipAccent {{
    background-color: rgba(124, 92, 255, 0.18);
    border: 1px solid {ACCENT};
    color: {TEXT_PRIMARY};
    padding: 2px 10px;
    border-radius: 10px;
    font-size: 11px;
}}
"""
