"""NeonFrame 主窗口。

布局：左侧 Sidebar 导航 + 右侧 QStackedWidget 内容（窗口管理 / 设置 / 关于）。
所有视觉细节通过 ``theme.GLOBAL_QSS`` 统一管理。
"""

from __future__ import annotations

from typing import Dict, List, Optional

from loguru import logger
from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from ..config import ConfigStore
from ..manager import OverlayManager
from ..win32.window import WindowInfo
from . import theme
from .flow_layout import FlowLayout
from .settings_panel import SettingsPanel
from .window_card import WindowCard


_NAV_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("windows", "窗口管理", "实时枚举所有可见窗口"),
    ("settings", "设置", "默认样式 / 动画 / 全局开关"),
    ("about", "关于", "关于 NeonFrame"),
)


class MainWindow(QMainWindow):
    """NeonFrame 现代化主界面。"""

    closing_to_tray = Signal()

    def __init__(
        self,
        store: ConfigStore,
        manager: OverlayManager,
        *,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._store: ConfigStore = store
        self._manager: OverlayManager = manager
        self._cards: Dict[int, WindowCard] = {}
        self._search_text: str = ""
        self._allow_close: bool = False
        self._latest_windows: List[WindowInfo] = []

        self.setWindowTitle("NeonFrame · Windows Neon Overlay")
        self.setObjectName("NeonRoot")
        self.setMinimumSize(QSize(1080, 680))
        self.resize(QSize(1180, 760))

        self._build_ui()
        self._wire_signals()
        self._populate_initial()

    # ------------------------------------------------------------------
    # 布局
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("NeonRoot")
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ---------- Sidebar ----------
        sidebar = QWidget(central)
        sidebar.setObjectName("NeonSidebar")
        sidebar.setFixedWidth(232)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(18, 22, 18, 18)
        sidebar_layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_dot = QLabel("◆")
        brand_dot.setStyleSheet(
            f"color: {theme.NEON_CYAN}; font-size: 22px; font-weight: 700;"
        )
        brand_row.addWidget(brand_dot)
        brand_label = QLabel("NeonFrame")
        brand_label.setStyleSheet(
            f"color: {theme.TEXT_PRIMARY}; font-size: 18px; font-weight: 700;"
        )
        brand_row.addWidget(brand_label)
        brand_row.addStretch(1)
        sidebar_layout.addLayout(brand_row)

        version = QLabel("Cyber Overlay v1.0")
        version.setProperty("class", "NeonMuted")
        sidebar_layout.addWidget(version)
        sidebar_layout.addSpacing(18)

        self._nav_buttons: Dict[str, QPushButton] = {}
        nav_group = QButtonGroup(self)
        nav_group.setExclusive(True)
        for index, (key, label, tooltip) in enumerate(_NAV_ITEMS):
            btn = QPushButton(label)
            btn.setProperty("class", "NeonNav")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(tooltip)
            btn.clicked.connect(lambda _checked=False, k=key: self._switch_view(k))
            nav_group.addButton(btn, index)
            sidebar_layout.addWidget(btn)
            self._nav_buttons[key] = btn
        self._nav_buttons["windows"].setChecked(True)
        sidebar_layout.addStretch(1)

        # 全局快捷开关
        toggle_card = QFrame(sidebar)
        toggle_card.setProperty("class", "NeonCard")
        toggle_layout = QVBoxLayout(toggle_card)
        toggle_layout.setContentsMargins(14, 14, 14, 14)
        toggle_layout.setSpacing(8)
        toggle_title = QLabel("Overlay 开关")
        toggle_title.setProperty("class", "NeonSectionTitle")
        toggle_layout.addWidget(toggle_title)
        self._toggle_overlay_btn = QPushButton("启用 Overlay")
        self._toggle_overlay_btn.setProperty("class", "NeonPrimary")
        self._toggle_overlay_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_overlay_btn.clicked.connect(self._toggle_overlay)
        toggle_layout.addWidget(self._toggle_overlay_btn)
        sidebar_layout.addWidget(toggle_card)

        root_layout.addWidget(sidebar)

        # ---------- Content ----------
        content = QWidget(central)
        content.setObjectName("NeonContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 22, 28, 22)
        content_layout.setSpacing(18)

        header = QWidget(content)
        header.setObjectName("NeonHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._title_label = QLabel("窗口管理")
        self._title_label.setProperty("class", "NeonTitle")
        title_col.addWidget(self._title_label)
        self._subtitle_label = QLabel("实时枚举可见窗口，点击卡片即可加入 Overlay。")
        self._subtitle_label.setProperty("class", "NeonSubtitle")
        title_col.addWidget(self._subtitle_label)
        header_layout.addLayout(title_col, 1)

        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索窗口标题或进程…")
        self._search_edit.setFixedWidth(260)
        self._search_edit.textChanged.connect(self._on_search_changed)
        header_layout.addWidget(self._search_edit)

        refresh_btn = QPushButton("刷新")
        refresh_btn.setProperty("class", "NeonGhost")
        refresh_btn.clicked.connect(self._manager.force_refresh)
        header_layout.addWidget(refresh_btn)
        content_layout.addWidget(header)

        # 视图栈
        self._stack = QStackedWidget(content)
        self._stack.addWidget(self._build_windows_view())
        self._stack.addWidget(self._build_settings_view())
        self._stack.addWidget(self._build_about_view())
        content_layout.addWidget(self._stack, 1)

        root_layout.addWidget(content, 1)
        self.setCentralWidget(central)

        # 状态栏
        status = QStatusBar(self)
        status.setSizeGripEnabled(False)
        self._status_label = QLabel("就绪")
        self._status_label.setProperty("class", "NeonMuted")
        status.addWidget(self._status_label, 1)
        self.setStatusBar(status)

    # ------------------------------------------------------------------
    # Views
    # ------------------------------------------------------------------
    def _build_windows_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        scroll = QScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        self._cards_container = container
        self._cards_layout = FlowLayout(container, margin=0, spacing=14)
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

        self._empty_label = QLabel("当前没有可识别的窗口。打开应用后点击右上角刷新。")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setProperty("class", "NeonMuted")
        self._empty_label.setVisible(False)
        layout.addWidget(self._empty_label)
        return page

    def _build_settings_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        scroll = QScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._settings_panel = SettingsPanel(self._store, parent=scroll)
        scroll.setWidget(self._settings_panel)
        layout.addWidget(scroll, 1)
        return page

    def _build_about_view(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        card = QFrame(page)
        card.setProperty("class", "NeonCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        card_layout.setSpacing(10)

        title = QLabel("NeonFrame")
        title.setProperty("class", "NeonTitle")
        card_layout.addWidget(title)

        desc = QLabel(
            "现代化 Windows 桌面 Overlay 系统，专为 AI Agent / RPA / 自动化测试 / "
            "OBS 录屏与桌面效率工具用户设计。"
        )
        desc.setWordWrap(True)
        desc.setProperty("class", "NeonSubtitle")
        card_layout.addWidget(desc)

        feature_lines = (
            "· 多窗口并行 Neon Glow Overlay",
            "· Win11 圆角 + DPI 感知 + 多显示器适配",
            "· 鼠标穿透 / 不抢焦点 / 不打断 Alt+Tab",
            "· 呼吸灯动画 + 平滑 easing + GPU 友好",
            "· 现代化 Fluent / Cyber 风格 GUI",
        )
        for line in feature_lines:
            label = QLabel(line)
            label.setProperty("class", "NeonSubtitle")
            card_layout.addWidget(label)

        card_layout.addStretch(1)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------
    # 信号接线
    # ------------------------------------------------------------------
    def _wire_signals(self) -> None:
        self._manager.windows_snapshot.connect(self._on_windows_snapshot)
        self._manager.state_changed.connect(self._on_manager_state_changed)
        self._store.changed.connect(self._refresh_overlay_button)

    def _populate_initial(self) -> None:
        QTimer.singleShot(0, self._manager.force_refresh)
        self._refresh_overlay_button()

    # ------------------------------------------------------------------
    # 视图切换
    # ------------------------------------------------------------------
    def _switch_view(self, key: str) -> None:
        index = next((i for i, item in enumerate(_NAV_ITEMS) if item[0] == key), 0)
        self._stack.setCurrentIndex(index)
        title, subtitle = {
            "windows": ("窗口管理", "实时枚举可见窗口，点击卡片即可加入 Overlay。"),
            "settings": ("设置", "默认样式 / 动画 / 全局开关，修改即时生效。"),
            "about": ("关于", "项目信息与版本。"),
        }.get(key, ("NeonFrame", ""))
        self._title_label.setText(title)
        self._subtitle_label.setText(subtitle)
        self._search_edit.setVisible(key == "windows")
        for nav_key, btn in self._nav_buttons.items():
            btn.setChecked(nav_key == key)

    # ------------------------------------------------------------------
    # 搜索 / 列表
    # ------------------------------------------------------------------
    def _on_search_changed(self, text: str) -> None:
        self._search_text = text.strip().lower()
        self._render_cards(self._latest_windows)

    def _on_windows_snapshot(self, windows: List[WindowInfo]) -> None:
        self._latest_windows = list(windows)
        self._render_cards(self._latest_windows)

    def _on_manager_state_changed(self) -> None:
        self._render_cards(self._latest_windows)
        self._refresh_overlay_button()

    def _render_cards(self, windows: List[WindowInfo]) -> None:
        # 过滤
        filtered: List[WindowInfo] = []
        keyword = self._search_text
        for info in windows:
            if not keyword:
                filtered.append(info)
                continue
            haystack = f"{info.title} {info.process_name}".lower()
            if keyword in haystack:
                filtered.append(info)

        active_set = set(self._manager.active_overlay_hwnds())
        seen_hwnds: set[int] = set()

        for info in filtered:
            seen_hwnds.add(info.hwnd)
            color = self._color_for_window(info)
            is_active = info.hwnd in active_set
            card = self._cards.get(info.hwnd)
            if card is None:
                card = WindowCard(
                    info,
                    is_active=is_active,
                    accent_color=color,
                    parent=self._cards_container,
                )
                card.highlight_toggled.connect(self._on_card_toggle)
                card.configure_requested.connect(self._on_card_configure)
                self._cards[info.hwnd] = card
                self._cards_layout.addWidget(card)
                card.start_thumbnail()
            else:
                card.refresh_status(info, is_active=is_active, accent_color=color)

        # 移除消失或不匹配的卡片
        for hwnd in list(self._cards.keys()):
            if hwnd not in seen_hwnds:
                card = self._cards.pop(hwnd)
                card.stop_thumbnail()
                self._cards_layout.removeWidget(card)
                card.deleteLater()

        self._empty_label.setVisible(not filtered)
        self._status_label.setText(
            f"已识别 {len(self._latest_windows)} 个窗口 · {len(active_set)} 个 Overlay 活跃"
        )

    def _color_for_window(self, info: WindowInfo) -> str:
        config = self._store.config
        # 与 manager 保持一致的解析逻辑
        for key in (
            (info.process_name or "").lower(),
            info.title or "",
        ):
            if key and key in config.per_window_styles:
                return config.per_window_styles[key].color
        return config.default_style.color

    # ------------------------------------------------------------------
    # 卡片交互
    # ------------------------------------------------------------------
    def _on_card_toggle(self, hwnd: int, enabled: bool) -> None:
        config = self._store.config
        selected = list(config.selected_hwnds)
        if enabled and hwnd not in selected:
            selected.append(hwnd)
        elif not enabled and hwnd in selected:
            selected.remove(hwnd)
        self._store.set_selected_hwnds(selected)
        if enabled and config.highlight_active_only:
            # 关闭仅前台模式，避免用户困惑（点击未生效）
            self._store.update(highlight_active_only=False)
        if enabled:
            self._store.update(overlay_enabled=True)

    def _on_card_configure(self, hwnd: int) -> None:
        info = next((w for w in self._latest_windows if w.hwnd == hwnd), None)
        if info is None:
            return
        # 当前版本：将默认样式作为切入点，未来可扩展为单窗口对话框
        self._switch_view("settings")
        logger.info(f"切换到设置以编辑窗口 {info.display_name}")

    # ------------------------------------------------------------------
    # Overlay 全局开关
    # ------------------------------------------------------------------
    def _toggle_overlay(self) -> None:
        new_state = not self._store.config.overlay_enabled
        self._store.update(overlay_enabled=new_state)

    def _refresh_overlay_button(self) -> None:
        enabled = self._store.config.overlay_enabled
        self._toggle_overlay_btn.setText("Overlay 已启用" if enabled else "启用 Overlay")
        self._toggle_overlay_btn.setProperty(
            "class", "NeonGhost" if enabled else "NeonPrimary"
        )
        self._toggle_overlay_btn.style().unpolish(self._toggle_overlay_btn)
        self._toggle_overlay_btn.style().polish(self._toggle_overlay_btn)

    # ------------------------------------------------------------------
    # 关闭：默认最小化到托盘
    # ------------------------------------------------------------------
    def request_quit(self) -> None:
        self._allow_close = True
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._allow_close:
            event.accept()
            return
        event.ignore()
        self.hide()
        self.closing_to_tray.emit()
