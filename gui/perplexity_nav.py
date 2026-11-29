"""gui/perplexity_nav.py — Collapsible Left Sidebar for the Perplexity-inspired UI.

Provides navigation for:
- New Thread / Search
- Mode 1: AI Search (Web research, citations, sources)
- Mode 2: Personal Assistant (Chat, coding, document studio)
- Mode 3: Voice HUD (Animated 3D Siri/Perplexity reactor core & holographic face)
- Discover / News, Library, Tasks & Routines, Memory, Plugins, Remote Control
- Settings (API Keys, Providers, Audio Devices, Customization, Auto-Start, Shortcut)
- Collapsible to compact icon-only mode with tooltips.
"""
from __future__ import annotations

from PyQt6.QtCore import QPointF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPaintEvent, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
    QToolTip, QVBoxLayout, QWidget,
)

from gui.style import DISPLAY_CSS, hud_font, px_font, scroll_css
from gui.theme import C


def _nav_icon(name: str, color: str) -> QIcon:
    """Small monochrome vector glyphs, drawn locally and recoloured by state."""
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 3.0, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "search":
        painter.drawEllipse(7, 7, 23, 23)
        painter.drawLine(25, 25, 40, 40)
    elif name == "assistant":
        painter.drawRoundedRect(6, 8, 36, 27, 7, 7)
        painter.drawLine(14, 35, 10, 41)
        painter.drawLine(10, 41, 23, 35)
        painter.drawLine(14, 17, 34, 17)
        painter.drawLine(14, 24, 29, 24)
    elif name == "hud":
        painter.drawEllipse(5, 5, 38, 38)
        painter.drawEllipse(12, 12, 24, 24)
        painter.drawEllipse(20, 20, 8, 8)
    elif name == "news":
        painter.drawRoundedRect(8, 5, 32, 38, 3, 3)
        painter.drawRect(13, 11, 10, 10)
        painter.drawLine(27, 13, 35, 13)
        painter.drawLine(27, 19, 35, 19)
        painter.drawLine(13, 27, 35, 27)
        painter.drawLine(13, 33, 35, 33)
    elif name == "library":
        painter.drawLine(8, 9, 8, 39)
        painter.drawLine(8, 9, 22, 12)
        painter.drawLine(22, 12, 22, 41)
        painter.drawLine(22, 12, 40, 8)
        painter.drawLine(40, 8, 40, 38)
        painter.drawLine(22, 41, 40, 38)
        painter.drawLine(12, 19, 18, 20)
        painter.drawLine(27, 19, 35, 17)
    elif name == "tasks":
        painter.drawRoundedRect(7, 7, 34, 34, 5, 5)
        painter.drawLine(13, 18, 17, 22)
        painter.drawLine(17, 22, 24, 14)
        painter.drawLine(27, 19, 35, 19)
        painter.drawLine(13, 31, 35, 31)
    elif name == "memory":
        painter.drawEllipse(8, 8, 14, 14)
        painter.drawEllipse(25, 8, 14, 14)
        painter.drawEllipse(16, 25, 16, 15)
        painter.drawLine(20, 20, 22, 25)
        painter.drawLine(28, 21, 26, 25)
    elif name == "identity":
        painter.drawPolygon(QPolygonF([
            QPointF(24, 4), QPointF(39, 10), QPointF(37, 29),
            QPointF(24, 43), QPointF(11, 29), QPointF(9, 10)
        ]))
        painter.drawEllipse(19, 13, 10, 10)
        painter.drawArc(15, 24, 18, 13, 0, 180 * 16)
    elif name == "voice":
        painter.drawRoundedRect(17, 5, 14, 25, 7, 7)
        painter.drawArc(10, 13, 28, 28, 180 * 16, 180 * 16)
        painter.drawLine(24, 40, 24, 44)
        painter.drawLine(16, 44, 32, 44)
    elif name == "speakers":
        painter.drawEllipse(8, 8, 11, 11)
        painter.drawEllipse(28, 8, 11, 11)
        painter.drawArc(3, 22, 22, 20, 0, 180 * 16)
        painter.drawArc(23, 22, 22, 20, 0, 180 * 16)
    elif name == "models":
        painter.drawRoundedRect(12, 12, 24, 24, 4, 4)
        for v in (17, 24, 31):
            painter.drawLine(v, 5, v, 12)
            painter.drawLine(v, 36, v, 43)
            painter.drawLine(5, v, 12, v)
            painter.drawLine(36, v, 43, v)
        painter.drawEllipse(21, 21, 6, 6)
    elif name == "device":
        painter.drawRoundedRect(13, 4, 22, 40, 4, 4)
        painter.drawLine(19, 10, 29, 10)
        painter.drawEllipse(22, 36, 4, 4)
    elif name == "privacy":
        painter.drawRoundedRect(8, 20, 32, 23, 4, 4)
        painter.drawArc(14, 5, 20, 28, 0, 180 * 16)
        painter.drawLine(24, 29, 24, 35)
    elif name == "plugins":
        painter.drawRoundedRect(6, 6, 16, 16, 3, 3)
        painter.drawRoundedRect(26, 6, 16, 16, 3, 3)
        painter.drawRoundedRect(6, 26, 16, 16, 3, 3)
        painter.drawRoundedRect(26, 26, 16, 16, 3, 3)
        painter.drawLine(22, 14, 26, 14)
        painter.drawLine(14, 22, 14, 26)
        painter.drawLine(22, 34, 26, 34)
    elif name == "remote":
        painter.drawRoundedRect(14, 4, 20, 40, 4, 4)
        painter.drawLine(20, 10, 28, 10)
        painter.drawEllipse(22, 36, 4, 4)
        painter.drawArc(1, 12, 12, 22, 270 * 16, 180 * 16)
        painter.drawArc(35, 12, 12, 22, 90 * 16, 180 * 16)
    elif name == "diagnostics":
        painter.drawLine(5, 25, 13, 25)
        painter.drawLine(13, 25, 18, 13)
        painter.drawLine(18, 13, 25, 35)
        painter.drawLine(25, 35, 31, 20)
        painter.drawLine(31, 20, 36, 25)
        painter.drawLine(36, 25, 43, 25)
    elif name == "settings":
        painter.drawEllipse(15, 15, 18, 18)
        painter.drawEllipse(21, 21, 6, 6)
        for angle in range(0, 360, 45):
            painter.save()
            painter.translate(24, 24)
            painter.rotate(angle)
            painter.drawLine(0, -10, 0, -18)
            painter.restore()
    elif name == "plus":
        painter.drawLine(24, 10, 24, 38)
        painter.drawLine(10, 24, 38, 24)

    painter.end()
    return QIcon(pixmap)

class NavItemButton(QPushButton):
    """Sidebar navigation item with active indicator, icon, and optional badge."""

    def __init__(self, icon_str: str, label_str: str, parent=None, is_action: bool = False):
        super().__init__(parent)
        self._icon_str = icon_str
        self._label_str = label_str
        self._is_action = is_action
        self._active = False
        self._collapsed = False
        self._badge_text = ""
        self.setIconSize(QSize(18, 18))

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._update_text()
        self.setAccessibleName(self._label_str)
        self._apply_style()

    def set_collapsed(self, collapsed: bool):
        self._collapsed = collapsed
        self._update_text()
        if collapsed:
            self.setToolTip(self._label_str)
        else:
            self.setToolTip("")
        self._apply_style()

    def set_active(self, active: bool):
        self._active = active
        self._apply_style()

    def set_badge(self, text: str):
        self._badge_text = text
        self._update_text()

    def _update_text(self):
        if self._collapsed:
            self.setText("")
        else:
            badge = f"  [{self._badge_text}]" if self._badge_text else ""
            self.setText(f"  {self._label_str}{badge}".replace("&", "&&"))

    def _apply_style(self):
        align = "center" if self._collapsed else "left"
        self.setIcon(_nav_icon(
            self._icon_str,
            C.PRI if (self._active or self._is_action) else C.ICON_SEC
        ))
        pad = "padding: 0;" if self._collapsed else "padding: 0 12px;"

        if self._is_action:
            # Prominent action button (like New Thread)
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {C.PANEL};
                    color: {C.PRI};
                    border: 1px solid {C.BORDER};
                    border-radius: 8px;
                    font-family: {DISPLAY_CSS};
                    font-size: 13px;
                    font-weight: 600;
                    text-align: {align};
                    {pad}
                }}
                QPushButton:hover {{
                    background: {C.HOVER};
                    border-color: {C.BORDER_B};
                    color: {C.WHITE};
                }}
                QPushButton:focus {{ border: 1px solid {C.PRI}; }}
            """)
        elif self._active:
            # Active navigation tab
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {C.ACTIVE};
                    color: {C.TEXT};
                    border: 1px solid {C.BORDER};
                    border-left: 3px solid {C.PRI};
                    border-radius: 6px;
                    font-family: {DISPLAY_CSS};
                    font-size: 13px;
                    font-weight: 600;
                    text-align: {align};
                    {pad}
                }}
                QPushButton:hover {{
                    color: {C.WHITE};
                    background: {C.HOVER};
                }}
                QPushButton:focus {{ border: 1px solid {C.PRI}; }}
            """)
        else:
            # Regular inactive tab
            self.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {C.TEXT_MED};
                    border: 1px solid transparent;
                    border-radius: 6px;
                    font-family: {DISPLAY_CSS};
                    font-size: 13px;
                    font-weight: 500;
                    text-align: {align};
                    {pad}
                }}
                QPushButton:hover {{
                    background: {C.HOVER};
                    color: {C.TEXT};
                    border: 1px solid {C.BORDER};
                }}
                QPushButton:focus {{ border: 1px solid {C.PRI}; }}
            """)


class PerplexitySidebar(QWidget):
    """Collapsible navigation sidebar."""

    mode_selected    = pyqtSignal(int)   # 0: Search, 1: Assistant, 2: Voice HUD
    new_chat_clicked = pyqtSignal()
    settings_action  = pyqtSignal(str)   # action identifier
    collapsed_changed = pyqtSignal(bool)

    EXPANDED_WIDTH  = 210
    COLLAPSED_WIDTH = 56

    def __init__(self, parent=None):
        super().__init__(parent)
        self._collapsed = False
        self._active_mode = 0

        self.setFixedWidth(self.EXPANDED_WIDTH)
        self.setStyleSheet(f"""
            QWidget#PerplexitySidebar {{
                background: {C.SIDEBAR};
                border-right: 1px solid {C.BORDER};
            }}
        """)
        self.setObjectName("PerplexitySidebar")

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 12, 8, 12)
        root.setSpacing(6)

        # ── Header: Logo + Collapse/Expand Toggle ─────────────────────────
        hdr = QHBoxLayout()
        hdr.setContentsMargins(4, 0, 4, 8)
        hdr.setSpacing(6)

        self._logo_label = QLabel("JARVIS")
        self._logo_label.setFont(hud_font(12, QFont.Weight.Bold))
        self._logo_label.setStyleSheet(f"color: {C.WHITE}; background: transparent; letter-spacing: 2px;")
        hdr.addWidget(self._logo_label, stretch=1)

        self._collapse_btn = QPushButton("◀")
        self._collapse_btn.setFixedSize(26, 26)
        self._collapse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._collapse_btn.setToolTip("Collapse sidebar")
        self._collapse_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C.TEXT_DIM};
                border: 1px solid transparent;
                border-radius: 4px;
                font-size: 11px;
            }}
            QPushButton:hover {{
                background: {C.PANEL};
                color: {C.PRI};
                border: 1px solid {C.BORDER};
            }}
        """)
        self._collapse_btn.clicked.connect(self.toggle_collapse)
        hdr.addWidget(self._collapse_btn)
        root.addLayout(hdr)

        # ── Primary Action: New Thread / Search ───────────────────────────
        self._btn_new = NavItemButton("plus", "New Thread", is_action=True)
        self._btn_new.setToolTip("Start a new search or conversation  [Cmd+K]")
        self._btn_new.clicked.connect(self.new_chat_clicked.emit)
        root.addWidget(self._btn_new)

        # ── Primary Modes Section ─────────────────────────────────────────
        self._btn_search = NavItemButton("search", "AI Search")
        self._btn_search.clicked.connect(lambda: self._select_mode(0))
        root.addWidget(self._btn_search)

        self._btn_chat = NavItemButton("assistant", "Assistant")
        self._btn_chat.clicked.connect(lambda: self._select_mode(1))
        root.addWidget(self._btn_chat)

        self._btn_hud = NavItemButton("hud", "Voice HUD")
        self._btn_hud.clicked.connect(lambda: self._select_mode(2))
        root.addWidget(self._btn_hud)

        # Subtle separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.NoFrame)
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {C.BORDER}; border: none; margin: 4px 0;")
        root.addWidget(sep)

        # ── Scrollable Secondary Navigation ───────────────────────────────
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_widget = QWidget()
        scroll_widget.setStyleSheet("background: transparent;")
        scroll_lay = QVBoxLayout(scroll_widget)
        scroll_lay.setContentsMargins(0, 0, 0, 0)
        scroll_lay.setSpacing(4)

        self._btn_news = NavItemButton("news", "Discover / News")
        self._btn_news.clicked.connect(lambda: self.settings_action.emit("news"))
        scroll_lay.addWidget(self._btn_news)

        self._btn_library = NavItemButton("library", "Library")
        self._btn_library.clicked.connect(lambda: self.settings_action.emit("library"))
        scroll_lay.addWidget(self._btn_library)

        self._btn_tasks = NavItemButton("tasks", "Tasks & Routines")
        self._btn_tasks.clicked.connect(lambda: self.settings_action.emit("tasks"))
        scroll_lay.addWidget(self._btn_tasks)

        self._btn_memory = NavItemButton("memory", "Memory")
        self._btn_memory.clicked.connect(lambda: self.settings_action.emit("memory"))
        scroll_lay.addWidget(self._btn_memory)

        self._btn_identity = NavItemButton("identity", "Identity & Auth")
        self._btn_identity.clicked.connect(lambda: self.settings_action.emit("identity"))
        scroll_lay.addWidget(self._btn_identity)

        self._btn_voice_lab = NavItemButton("voice", "Voice Lab")
        self._btn_voice_lab.clicked.connect(lambda: self.settings_action.emit("voice_lab"))
        scroll_lay.addWidget(self._btn_voice_lab)

        self._btn_speakers = NavItemButton("speakers", "Multi-Speaker")
        self._btn_speakers.clicked.connect(lambda: self.settings_action.emit("speakers"))
        scroll_lay.addWidget(self._btn_speakers)

        self._btn_local_ai = NavItemButton("models", "Local AI Models")
        self._btn_local_ai.clicked.connect(lambda: self.settings_action.emit("local_ai"))
        scroll_lay.addWidget(self._btn_local_ai)

        self._btn_companion = NavItemButton("device", "Android Gateway")
        self._btn_companion.clicked.connect(lambda: self.settings_action.emit("companion"))
        scroll_lay.addWidget(self._btn_companion)

        self._btn_privacy = NavItemButton("privacy", "Privacy Center")
        self._btn_privacy.clicked.connect(lambda: self.settings_action.emit("privacy"))
        scroll_lay.addWidget(self._btn_privacy)

        self._btn_plugins = NavItemButton("plugins", "Plugins")
        self._btn_plugins.clicked.connect(lambda: self.settings_action.emit("plugins"))
        scroll_lay.addWidget(self._btn_plugins)

        self._btn_remote = NavItemButton("remote", "Remote Control")
        self._btn_remote.clicked.connect(lambda: self.settings_action.emit("remote"))
        scroll_lay.addWidget(self._btn_remote)

        scroll_lay.addStretch()
        scroll_area.setWidget(scroll_widget)
        root.addWidget(scroll_area, stretch=1)

        # ── Bottom Settings & Utility ─────────────────────────────────────
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.NoFrame)
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background: {C.BORDER}; border: none; margin: 4px 0;")
        root.addWidget(sep2)

        self._btn_diagnostics = NavItemButton("diagnostics", "System Diagnostics")
        self._btn_diagnostics.clicked.connect(lambda: self.settings_action.emit("diagnostics"))
        root.addWidget(self._btn_diagnostics)

        self._btn_settings = NavItemButton("settings", "Settings")
        self._btn_settings.clicked.connect(lambda: self.settings_action.emit("settings"))
        root.addWidget(self._btn_settings)

        self._mode_buttons = [self._btn_search, self._btn_chat, self._btn_hud]
        self._nav_buttons = [
            self._btn_new, self._btn_search, self._btn_chat, self._btn_hud,
            self._btn_news, self._btn_library, self._btn_tasks,
            self._btn_memory, self._btn_identity, self._btn_voice_lab,
            self._btn_speakers, self._btn_local_ai, self._btn_companion, self._btn_privacy,
            self._btn_plugins, self._btn_remote, self._btn_diagnostics, self._btn_settings
        ]
        self._select_mode(0)

    def _select_mode(self, idx: int):
        self._active_mode = idx
        for i, btn in enumerate(self._mode_buttons):
            btn.set_active(i == idx)
        self.mode_selected.emit(idx)

    def set_active_mode(self, idx: int):
        if 0 <= idx < len(self._mode_buttons):
            self._active_mode = idx
            for i, btn in enumerate(self._mode_buttons):
                btn.set_active(i == idx)

    def toggle_collapse(self):
        self.set_collapsed(not self._collapsed)

    def set_collapsed(self, collapsed: bool):
        self._collapsed = collapsed
        w = self.COLLAPSED_WIDTH if collapsed else self.EXPANDED_WIDTH
        self.setFixedWidth(w)
        self._logo_label.setVisible(not collapsed)
        self._collapse_btn.setText("▶" if collapsed else "◀")
        self._collapse_btn.setToolTip("Expand sidebar" if collapsed else "Collapse sidebar")
        for btn in self._nav_buttons:
            btn.set_collapsed(collapsed)
        self.collapsed_changed.emit(collapsed)
