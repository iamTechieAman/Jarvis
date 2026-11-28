"""gui/perplexity_workspace.py — Central Workspace for Perplexity AI Experience.

Houses 3 distinct experiences:
- MODE 0: AI SEARCH MODE (Structured research answers, source carousels, inline citations, follow-up actions)
- MODE 1: PERSONAL ASSISTANT MODE (Clean content-driven bubbles, rich Markdown, code blocks, copy & regenerate)
- MODE 2: JARVIS VOICE HUD MODE (Immersive 3D animated reactor orb, holographic face, full unencumbered canvas)

Includes top minimal navigation with mode switcher pills, engine indicator, and context panel toggle.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from PyQt6.QtCore import QSize, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QClipboard, QColor, QDesktopServices, QFont, QResizeEvent
from PyQt6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
    QLineEdit, QProgressBar, QComboBox,
)

from gui.perplexity_context_panel import parse_sources_from_text
from gui.style import DISPLAY_CSS, MONO_CSS, hud_font, px_font, scroll_css
from gui.theme import C


class SuggestionPill(QPushButton):
    """Clickable suggestion chip on the welcome screen."""

    def __init__(self, icon: str, text: str, parent=None):
        super().__init__(parent)
        self.setText(f"{icon}  {text}".replace("&", "&&"))
        self.setToolTip(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 8px;
                padding: 0 14px;
                font-family: {DISPLAY_CSS};
                font-size: 12px;
                font-weight: 500;
                text-align: left;
            }}
            QPushButton:hover {{
                background: {C.HOVER};
                border-color: {C.BORDER_B};
                color: {C.WHITE};
            }}
        """)


class MiniSourceCard(QFrame):
    """Compact source card displayed above research answers."""

    def __init__(self, index: int, title: str, publisher: str, domain: str, url: str, parent=None):
        super().__init__(parent)
        self._url = url
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(210)
        self.setFixedHeight(78)
        self.setStyleSheet(f"""
            QFrame {{
                background: {C.PANEL2};
                border: 1px solid {C.BORDER};
                border-radius: 8px;
            }}
            QFrame:hover {{
                border-color: {C.PRI};
                background: {C.HOVER};
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        num = QLabel(f"[{index}]")
        num.setFont(px_font(11, QFont.Weight.Bold, mono=True))
        num.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        top_row.addWidget(num)

        pub = QLabel(publisher[:20])
        pub.setFont(px_font(12, QFont.Weight.Bold))
        pub.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        top_row.addWidget(pub)
        top_row.addStretch()

        dom = QLabel(domain[:16])
        dom.setFont(px_font(11))
        dom.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        top_row.addWidget(dom)
        lay.addLayout(top_row)

        t_lbl = QLabel(title)
        t_lbl.setFont(px_font(12, QFont.Weight.DemiBold))
        t_lbl.setWordWrap(True)
        t_lbl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        lay.addWidget(t_lbl)

    def mousePressEvent(self, event):
        if self._url and event.button() == Qt.MouseButton.LeftButton:
            QDesktopServices.openUrl(QUrl(self._url))
        super().mousePressEvent(event)


class ChatMessageCard(QFrame):
    """User or Assistant message bubble with content-driven height and zero excess blank space."""

    regenerate_clicked = pyqtSignal()

    def __init__(self, sender: str, text: str, parent=None):
        super().__init__(parent)
        self._raw_text = text
        self._is_user = sender.upper() == "YOU"

        bg_col = C.PANEL2 if self._is_user else C.PANEL
        border_col = C.BORDER_A if self._is_user else C.BORDER

        self.setStyleSheet(f"""
            QFrame#ChatMessageCard {{
                background: {bg_col};
                border: 1px solid {border_col};
                border-radius: 10px;
            }}
        """)
        self.setObjectName("ChatMessageCard")
        self.setMaximumWidth(820)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)

        # Header row: Sender badge + timestamp + actions
        hdr = QHBoxLayout()
        hdr.setSpacing(6)

        badge = QLabel("👤 YOU" if self._is_user else "⚡ JARVIS")
        badge.setFont(px_font(12, QFont.Weight.Bold))
        badge.setStyleSheet(f"color: {C.PRI if self._is_user else C.GREEN}; background: transparent; letter-spacing: 1px;")
        hdr.addWidget(badge)
        hdr.addStretch()

        if not self._is_user:
            regen_btn = QPushButton("↻ Retry")
            regen_btn.setFixedSize(62, 24)
            regen_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            regen_btn.setFont(px_font(11, QFont.Weight.Medium))
            regen_btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {C.TEXT_MED};
                    border: 1px solid {C.BORDER};
                    border-radius: 4px;
                }}
                QPushButton:hover {{
                    color: {C.PRI};
                    border-color: {C.PRI};
                }}
            """)
            regen_btn.clicked.connect(self.regenerate_clicked.emit)
            hdr.addWidget(regen_btn)

        copy_btn = QPushButton("Copy")
        copy_btn.setFixedSize(52, 24)
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setFont(px_font(11, QFont.Weight.Medium))
        copy_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C.TEXT_MED};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
            }}
            QPushButton:hover {{
                color: {C.PRI};
                border-color: {C.PRI};
            }}
        """)
        copy_btn.clicked.connect(self._copy_text)
        hdr.addWidget(copy_btn)
        lay.addLayout(hdr)

        # Message body: Markdown rendered text browser
        self._body = QTextBrowser()
        self._body.setOpenExternalLinks(True)
        self._body.setFont(px_font(14, QFont.Weight.Normal))
        self._body.setFrameShape(QFrame.Shape.NoFrame)
        self._body.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body.setStyleSheet(f"""
            QTextBrowser {{
                background: transparent;
                color: {C.WHITE};
                border: none;
                padding: 2px 0px;
                line-height: 1.5;
                selection-background-color: {C.PRI_GHO};
            }}
        """)

        # Render Markdown
        if any(sym in text for sym in ("# ", "## ", "### ", "**", "```", "- ", "* ", "1. ", "|")):
            try:
                self._body.setMarkdown(text)
            except Exception:
                self._body.setPlainText(text)
        else:
            self._body.setPlainText(text)

        # Dynamic content height calculation
        self._body.document().documentLayout().documentSizeChanged.connect(self._on_doc_size_changed)
        lay.addWidget(self._body)

    def _on_doc_size_changed(self, size):
        h = int(size.height())
        self._body.setFixedHeight(max(24, h + 8))
        self.adjustSize()

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        w = max(100, self.width() - 32)
        self._body.document().setTextWidth(w)
        h = int(self._body.document().size().height())
        self._body.setFixedHeight(max(24, h + 8))

    def sizeHint(self) -> QSize:
        p = self.parentWidget()
        pw = p.width() if p else 820
        target_w = min(820, max(280, pw - 32))
        return QSize(target_w, super().sizeHint().height())

    def _copy_text(self):
        cb = QApplication.clipboard()
        if cb:
            cb.setText(self._raw_text)


class ResearchAnswerCard(QFrame):
    """Premium Perplexity-inspired research answer with source carousel, inline citations, and follow-ups."""

    follow_up_selected = pyqtSignal(str)
    regenerate_clicked = pyqtSignal()

    def __init__(self, raw_text: str, parent=None):
        super().__init__(parent)
        self._raw_text = raw_text

        self.setStyleSheet(f"""
            QFrame#ResearchAnswerCard {{
                background: {C.PANEL};
                border: 1px solid {C.BORDER};
                border-radius: 12px;
            }}
        """)
        self.setObjectName("ResearchAnswerCard")
        self.setMaximumWidth(820)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(10)

        # ── 1. Top Row: Header + Copy ─────────────────────────────────────
        top_hdr = QHBoxLayout()
        badge = QLabel("⚡ JARVIS RESEARCH ENGINE")
        badge.setFont(px_font(12, QFont.Weight.Bold))
        badge.setStyleSheet(f"color: {C.GREEN}; background: transparent; letter-spacing: 1px;")
        top_hdr.addWidget(badge)
        top_hdr.addStretch()

        regen_btn = QPushButton("↻ Retry")
        regen_btn.setFixedSize(62, 24)
        regen_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        regen_btn.setFont(px_font(11, QFont.Weight.Medium))
        regen_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C.TEXT_MED};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
            }}
            QPushButton:hover {{
                color: {C.PRI};
                border-color: {C.PRI};
            }}
        """)
        regen_btn.clicked.connect(self.regenerate_clicked.emit)
        top_hdr.addWidget(regen_btn)

        copy_btn = QPushButton("Copy")
        copy_btn.setFixedSize(52, 24)
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.setFont(px_font(11, QFont.Weight.Medium))
        copy_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {C.TEXT_MED};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
            }}
            QPushButton:hover {{
                color: {C.PRI};
                border-color: {C.PRI};
            }}
        """)
        copy_btn.clicked.connect(self._copy_text)
        top_hdr.addWidget(copy_btn)
        lay.addLayout(top_hdr)

        # ── 2. Source Cards Carousel / Shelf ──────────────────────────────
        sources = parse_sources_from_text(raw_text)
        if sources:
            src_lbl = QLabel(f"SOURCES ({len(sources)})")
            src_lbl.setFont(px_font(11, QFont.Weight.Bold))
            src_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; letter-spacing: 0.8px;")
            lay.addWidget(src_lbl)

            shelf_scroll = QScrollArea()
            shelf_scroll.setFixedHeight(88)
            shelf_scroll.setWidgetResizable(True)
            shelf_scroll.setFrameShape(QFrame.Shape.NoFrame)
            shelf_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            shelf_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            shelf_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

            shelf_widget = QWidget()
            shelf_widget.setStyleSheet("background: transparent;")
            shelf_lay = QHBoxLayout(shelf_widget)
            shelf_lay.setContentsMargins(0, 0, 0, 0)
            shelf_lay.setSpacing(8)

            for s in sources[:8]:
                card = MiniSourceCard(s["index"], s["title"], s["publisher"], s["domain"], s["url"])
                shelf_lay.addWidget(card)
            shelf_lay.addStretch()

            shelf_scroll.setWidget(shelf_widget)
            lay.addWidget(shelf_scroll)

        # ── 3. Structured Answer Body with Inline [1], [2] Citations ───────
        formatted_text = self._inline_citations(raw_text, sources)
        self._body = QTextBrowser()
        self._body.setOpenExternalLinks(True)
        self._body.setFont(px_font(14, QFont.Weight.Normal))
        self._body.setFrameShape(QFrame.Shape.NoFrame)
        self._body.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._body.setStyleSheet(f"""
            QTextBrowser {{
                background: transparent;
                color: {C.WHITE};
                border: none;
                padding: 2px 0px;
                line-height: 1.5;
                selection-background-color: {C.PRI_GHO};
            }}
            a {{
                color: {C.PRI};
                text-decoration: none;
                font-weight: bold;
            }}
            a:hover {{
                text-decoration: underline;
            }}
        """)
        try:
            self._body.setMarkdown(formatted_text)
        except Exception:
            self._body.setPlainText(formatted_text)

        self._body.document().documentLayout().documentSizeChanged.connect(self._on_doc_size_changed)
        lay.addWidget(self._body)

        # ── 4. Related Questions & Follow-ups ─────────────────────────────
        rel_box = QWidget()
        rel_box.setStyleSheet("background: transparent;")
        rel_lay = QVBoxLayout(rel_box)
        rel_lay.setContentsMargins(0, 8, 0, 0)
        rel_lay.setSpacing(6)

        rel_hdr = QLabel("RELATED QUESTIONS")
        rel_hdr.setFont(px_font(9, QFont.Weight.Bold))
        rel_hdr.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; letter-spacing: 0.8px;")
        rel_lay.addWidget(rel_hdr)

        rel_flow = QHBoxLayout()
        rel_flow.setSpacing(6)
        first_title = sources[0]["title"] if sources else "this subject"
        related_prompts = [
            f"Key factors behind {first_title[:24]}?",
            "Compare with historical precedents",
            "What are the next strategic steps?",
        ]
        for q in related_prompts:
            b = QPushButton(f"• {q}")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(26)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: {C.PANEL2};
                    color: {C.TEXT_MED};
                    border: 1px solid {C.BORDER};
                    border-radius: 6px;
                    padding: 0 10px;
                    font-size: 11px;
                }}
                QPushButton:hover {{
                    color: {C.PRI};
                    border-color: {C.PRI_DIM};
                }}
            """)
            b.clicked.connect(lambda _, prompt=q: self.follow_up_selected.emit(prompt))
            rel_flow.addWidget(b)
        rel_flow.addStretch()
        rel_lay.addLayout(rel_flow)
        lay.addWidget(rel_box)

    def _inline_citations(self, text: str, sources: list[dict]) -> str:
        """Converts raw URLs in narrative text to sleek inline citation links [[1]](url)."""
        res = text
        for s in sources:
            url = s["url"]
            idx = s["index"]
            # Replace raw URL with bold markdown citation link
            res = res.replace(url, f"**[[{idx}]]({url})**")
        return res

    def _on_doc_size_changed(self, size):
        h = int(size.height())
        self._body.setFixedHeight(max(30, h + 8))
        self.adjustSize()

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        w = max(100, self.width() - 36)
        self._body.document().setTextWidth(w)
        h = int(self._body.document().size().height())
        self._body.setFixedHeight(max(30, h + 8))

    def sizeHint(self) -> QSize:
        p = self.parentWidget()
        pw = p.width() if p else 820
        target_w = min(820, max(280, pw - 32))
        return QSize(target_w, super().sizeHint().height())

    def _copy_text(self):
        cb = QApplication.clipboard()
        if cb:
            cb.setText(self._raw_text)


def _make_section_card(title: str, subtitle: str = "") -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setStyleSheet(f"background: {C.PANEL}; border: 1px solid {C.BORDER}; border-radius: 8px; padding: 10px;")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(12, 10, 12, 10)
    lay.setSpacing(6)

    t_lbl = QLabel(title)
    t_lbl.setFont(px_font(12, QFont.Weight.Bold))
    t_lbl.setStyleSheet(f"color: {C.PRI}; background: transparent; letter-spacing: 0.5px;")
    lay.addWidget(t_lbl)

    if subtitle:
        s_lbl = QLabel(subtitle)
        s_lbl.setFont(px_font(9.5))
        s_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        lay.addWidget(s_lbl)
    return card, lay


def _make_page_container(icon: str, title: str, subtitle: str) -> tuple[QWidget, QVBoxLayout]:
    w = QWidget()
    w.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(w)
    lay.setContentsMargins(20, 14, 20, 14)
    lay.setSpacing(10)

    # Header Bar
    hdr = QFrame()
    hdr.setStyleSheet(f"background: {C.PANEL2}; border: 1px solid {C.BORDER}; border-radius: 8px; padding: 8px 14px;")
    h_lay = QVBoxLayout(hdr)
    h_lay.setContentsMargins(8, 6, 8, 6)
    h_lay.setSpacing(2)

    h_title = QLabel(f"{icon}  {title}")
    h_title.setFont(px_font(15, QFont.Weight.Bold))
    h_title.setStyleSheet(f"color: {C.WHITE}; background: transparent; letter-spacing: 0.6px;")
    h_lay.addWidget(h_title)

    h_sub = QLabel(subtitle)
    h_sub.setFont(px_font(10))
    h_sub.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
    h_lay.addWidget(h_sub)
    lay.addWidget(hdr)

    # Scroll area
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

    content = QWidget()
    content.setStyleSheet("background: transparent;")
    content_lay = QVBoxLayout(content)
    content_lay.setContentsMargins(4, 6, 4, 12)
    content_lay.setSpacing(10)
    scroll.setWidget(content)

    lay.addWidget(scroll, stretch=1)
    return w, content_lay


class PerplexityWorkspace(QWidget):
    """Central container managing the 17 main user experiences."""

    prompt_selected        = pyqtSignal(str)   # when a suggestion or related inquiry is clicked
    mode_changed           = pyqtSignal(int)   # 0: Search, 1: Assistant, 2: Voice HUD
    page_changed           = pyqtSignal(int)   # Emitted on any page transition (0-16)
    engine_clicked         = pyqtSignal()
    context_panel_toggled  = pyqtSignal()
    regenerate_requested   = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_mode = 0
        self._last_user_query = ""

        self.setStyleSheet(f"background: {C.BG};")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Top Minimal Navigation Bar (Hidden as MainWindow header owns unified pills) ────
        self._top_nav = self._build_top_nav()
        self._top_nav.hide()

        # ── Main Stacked View (17 Modes / Pages) ──────────────────────────
        self._stack = QStackedWidget()

        # 0: AI Search View
        self._search_view = self._build_search_view()
        self._stack.addWidget(self._search_view)

        # 1: Personal Assistant View
        self._chat_view = self._build_chat_view()
        self._stack.addWidget(self._chat_view)

        # 2: Voice HUD View Container (filled via set_hud_widget)
        self._hud_container = QWidget()
        self._hud_lay = QVBoxLayout(self._hud_container)
        self._hud_lay.setContentsMargins(0, 0, 0, 0)
        self._hud_lay.setSpacing(0)
        self._hud_placeholder = QLabel("◈  VOICE HUD · REACTOR READY")
        self._hud_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hud_placeholder.setStyleSheet(f"color: {C.PRI_DIM}; font-size: 14px; font-weight: bold;")
        self._hud_lay.addWidget(self._hud_placeholder)
        self._stack.addWidget(self._hud_container)

        # 3: Discover / News View
        self._news_view = self._build_news_view()
        self._stack.addWidget(self._news_view)

        # 4: Library View
        self._library_view = self._build_library_view()
        self._stack.addWidget(self._library_view)

        # 5: Tasks & Routines View
        self._tasks_view = self._build_tasks_view()
        self._stack.addWidget(self._tasks_view)

        # 6: Memory View
        self._memory_view = self._build_memory_view()
        self._stack.addWidget(self._memory_view)

        # 7: Identity & Auth View
        self._identity_view = self._build_identity_view()
        self._stack.addWidget(self._identity_view)

        # 8: Voice Lab View
        self._voice_lab_view = self._build_voice_lab_view()
        self._stack.addWidget(self._voice_lab_view)

        # 9: Multi-Speaker View
        self._speakers_view = self._build_speakers_view()
        self._stack.addWidget(self._speakers_view)

        # 10: Local AI Models View
        self._local_ai_view = self._build_local_ai_view()
        self._stack.addWidget(self._local_ai_view)

        # 11: Android Gateway View
        self._companion_view = self._build_companion_view()
        self._stack.addWidget(self._companion_view)

        # 12: Privacy Center View
        self._privacy_view = self._build_privacy_view()
        self._stack.addWidget(self._privacy_view)

        # 13: Plugins View
        self._plugins_view = self._build_plugins_view()
        self._stack.addWidget(self._plugins_view)

        # 14: Remote Control View
        self._remote_view = self._build_remote_view()
        self._stack.addWidget(self._remote_view)

        # 15: System Diagnostics View
        self._diagnostics_view = self._build_diagnostics_view()
        self._stack.addWidget(self._diagnostics_view)

        # 16: Settings View
        self._settings_view = self._build_settings_view()
        self._stack.addWidget(self._settings_view)

        root.addWidget(self._stack, stretch=1)
        self.set_mode(0)

    def _build_top_nav(self) -> QWidget:
        nav = QWidget()
        nav.setFixedHeight(46)
        nav.setStyleSheet(f"""
            QWidget {{
                background: {C.BG};
                border-bottom: 1px solid {C.BORDER};
            }}
        """)
        lay = QHBoxLayout(nav)
        lay.setContentsMargins(14, 0, 14, 0)
        lay.setSpacing(10)

        # Mode selector pills in top header
        self._mode_pills = []
        pills_data = [("🌐 AI Search", 0), ("💬 Assistant", 1), ("⚛ Voice HUD", 2)]
        for label, idx in pills_data:
            b = QPushButton(label)
            b.setFixedHeight(30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFont(px_font(12, QFont.Weight.DemiBold))
            b.clicked.connect(lambda _, i=idx: self.set_mode(i))
            self._mode_pills.append(b)
            lay.addWidget(b)

        lay.addStretch()

        # Engine Status Pill (clickable to open providers)
        self._engine_btn = QPushButton("● GEMINI LIVE")
        self._engine_btn.setFixedHeight(30)
        self._engine_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._engine_btn.setFont(px_font(11, QFont.Weight.Bold, mono=True))
        self._engine_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL2};
                color: {C.GREEN};
                border: 1px solid {C.BORDER_A};
                border-radius: 15px;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                border-color: {C.GREEN};
            }}
        """)
        self._engine_btn.clicked.connect(self.engine_clicked.emit)
        lay.addWidget(self._engine_btn)

        # Context Panel Toggle Pill
        self._context_btn = QPushButton("◨ Context Panel")
        self._context_btn.setFixedHeight(30)
        self._context_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._context_btn.setFont(px_font(12, QFont.Weight.DemiBold))
        self._context_btn.setStyleSheet(f"""
            QPushButton {{
                background: {C.PANEL};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 6px;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                color: {C.PRI};
                border-color: {C.PRI_DIM};
            }}
        """)
        self._context_btn.clicked.connect(self.context_panel_toggled.emit)
        lay.addWidget(self._context_btn)

        return nav

    # ── MODE 0: AI Search View (Perplexity) ────────────────────────────────
    def _build_search_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 4)
        lay.setSpacing(10)

        self._search_scroll = QScrollArea()
        self._search_scroll.setWidgetResizable(True)
        self._search_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._search_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        self._search_content = QWidget()
        self._search_content.setStyleSheet("background: transparent;")
        self._search_lay = QVBoxLayout(self._search_content)
        self._search_lay.setContentsMargins(16, 12, 16, 12)
        self._search_lay.setSpacing(12)
        self._search_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # Hero Welcome Section (Claude & Perplexity style)
        self._search_hero = QWidget()
        self._search_hero.setStyleSheet("background: transparent;")
        hero_lay = QVBoxLayout(self._search_hero)
        hero_lay.setContentsMargins(16, 28, 16, 16)
        hero_lay.setSpacing(12)
        hero_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        h_title = QLabel("Good to see you. How can I help?")
        h_title.setFont(px_font(24, QFont.Weight.Bold))
        h_title.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        h_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_title.setWordWrap(True)
        hero_lay.addWidget(h_title)

        h_sub = QLabel("Search the web, solve complex academic assignments, or analyze code with real citations.")
        h_sub.setFont(px_font(13))
        h_sub.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        h_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_sub.setWordWrap(True)
        hero_lay.addWidget(h_sub)

        # Suggestion Pills Grid (Centered, Max 780px wide)
        self._search_grid_w = QWidget()
        self._search_grid_w.setMaximumWidth(780)
        self._search_grid_w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._search_grid_w.setStyleSheet("background: transparent;")
        self._search_grid = QGridLayout(self._search_grid_w)
        self._search_grid.setContentsMargins(0, 10, 0, 10)
        self._search_grid.setSpacing(10)

        suggestions = [
            ("📊", "Build an expense spreadsheet for this month (.xlsx)"),
            ("🖥️", "What is currently on my screen? (Autonomous vision)"),
            ("🧹", "Tidy up my desktop into organized categories"),
            ("💡", "Turn my desk light to Arc Blue at 80% brightness"),
            ("📱", "Connect 24/7 Telegram phone assistant bridge"),
            ("🎟️", "Find movie showtimes tonight & check ticket booking"),
            ("💼", "Search software engineer jobs & email application"),
            ("🛠️", "Prepare an optimal PC build guide for $1500"),
        ]
        self._search_pills = []
        for idx, (icon, text) in enumerate(suggestions):
            pill = SuggestionPill(icon, text)
            pill.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            pill.clicked.connect(lambda _, t=text: self.prompt_selected.emit(t))
            self._search_pills.append(pill)
            self._search_grid.addWidget(pill, idx // 2, idx % 2)

        hero_lay.addWidget(self._search_grid_w, alignment=Qt.AlignmentFlag.AlignCenter)
        self._search_lay.addWidget(self._search_hero)
        self._search_lay.addStretch()

        self._search_scroll.setWidget(self._search_content)
        lay.addWidget(self._search_scroll, stretch=1)
        return w

    # ── MODE 1: Personal Assistant View ───────────────────────────────────
    def _build_chat_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 4)
        lay.setSpacing(10)

        self._chat_scroll = QScrollArea()
        self._chat_scroll.setWidgetResizable(True)
        self._chat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._chat_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        self._chat_content = QWidget()
        self._chat_content.setStyleSheet("background: transparent;")
        self._chat_lay = QVBoxLayout(self._chat_content)
        self._chat_lay.setContentsMargins(16, 12, 16, 12)
        self._chat_lay.setSpacing(10)
        self._chat_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # Chat Hero Welcome (Claude & Perplexity style)
        self._chat_hero = QWidget()
        self._chat_hero.setStyleSheet("background: transparent;")
        c_hero_lay = QVBoxLayout(self._chat_hero)
        c_hero_lay.setContentsMargins(16, 28, 16, 16)
        c_hero_lay.setSpacing(12)
        c_hero_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        c_title = QLabel("JARVIS Personal Assistant")
        c_title.setFont(px_font(24, QFont.Weight.Bold))
        c_title.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        c_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_title.setWordWrap(True)
        c_hero_lay.addWidget(c_title)

        c_sub = QLabel("Autonomous coding agent, document studio, system diagnostics, and communication hub.")
        c_sub.setFont(px_font(13))
        c_sub.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        c_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        c_sub.setWordWrap(True)
        c_hero_lay.addWidget(c_sub)

        self._chat_grid_w = QWidget()
        self._chat_grid_w.setMaximumWidth(780)
        self._chat_grid_w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._chat_grid_w.setStyleSheet("background: transparent;")
        self._chat_grid = QGridLayout(self._chat_grid_w)
        self._chat_grid.setContentsMargins(0, 10, 0, 10)
        self._chat_grid.setSpacing(10)

        chat_suggestions = [
            ("📊", "Build an expense spreadsheet for this month (.xlsx)"),
            ("🖥️", "What is currently on my screen? (Read & Click)"),
            ("🧹", "Tidy up my desktop into organized categories"),
            ("🎮", "Scan my Steam library and update installed games"),
            ("🎟️", "Find movie showtimes tonight & reserve tickets"),
            ("💼", "Search software engineering roles & draft resume"),
        ]
        self._chat_pills = []
        for idx, (icon, text) in enumerate(chat_suggestions):
            pill = SuggestionPill(icon, text)
            pill.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            pill.clicked.connect(lambda _, t=text: self.prompt_selected.emit(t))
            self._chat_pills.append(pill)
            self._chat_grid.addWidget(pill, idx // 2, idx % 2)

        c_hero_lay.addWidget(self._chat_grid_w, alignment=Qt.AlignmentFlag.AlignCenter)
        self._chat_lay.addWidget(self._chat_hero)
        self._chat_lay.addStretch()

        self._chat_scroll.setWidget(self._chat_content)
        lay.addWidget(self._chat_scroll, stretch=1)
        return w

    # ── MODE 3: Discover / News View ──────────────────────────────────────
    def _build_news_view(self) -> QWidget:
        w, lay = _make_page_container("📰", "DISCOVER & GLOBAL INTELLIGENCE",
                                      "Real-time world headlines, technology breakthroughs, and AI research news.")
        filter_box = QFrame()
        filter_box.setStyleSheet(f"background: {C.PANEL}; border: 1px solid {C.BORDER}; border-radius: 6px; padding: 6px;")
        f_lay = QHBoxLayout(filter_box)
        f_lay.setContentsMargins(6, 4, 6, 4)
        f_lay.setSpacing(6)

        search_inp = QLineEdit()
        search_inp.setPlaceholderText("Filter headlines by keyword or topic...")
        search_inp.setStyleSheet(f"background: {C.PANEL2}; color: {C.TEXT}; border: 1px solid {C.BORDER}; border-radius: 4px; padding: 4px 10px;")
        f_lay.addWidget(search_inp, stretch=1)

        refresh_btn = QPushButton("↻ Refresh News Feed")
        refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_btn.setFont(px_font(9.5, QFont.Weight.Bold))
        refresh_btn.setStyleSheet(f"background: {C.PRI_GHO}; color: {C.PRI}; border: 1px solid {C.PRI}; border-radius: 4px; padding: 5px 12px;")
        f_lay.addWidget(refresh_btn)
        lay.addWidget(filter_box)

        cats_row = QHBoxLayout()
        cats_row.setSpacing(6)
        for cat in ["All Topics", "AI & Machine Learning", "Global Technology", "Space & Physics", "Cybersecurity"]:
            cb = QPushButton(cat)
            cb.setFont(px_font(9))
            cb.setCursor(Qt.CursorShape.PointingHandCursor)
            cb.setStyleSheet(f"background: {C.PANEL2}; color: {C.TEXT_MED}; border: 1px solid {C.BORDER}; border-radius: 12px; padding: 3px 10px;")
            cats_row.addWidget(cb)
        cats_row.addStretch()
        lay.addLayout(cats_row)

        news_items = [
            ("DeepSeek R1 Reasoning Model: Complete Open Weight Architecture Audit",
             "Autonomous reasoning capabilities, reinforcement learning without supervised warm-up, and localized deployment benchmarked against closed frontier models.",
             "AI & ML", "12m ago", "arXiv & DeepSeek Research"),
            ("Apple Silicon M4 Ultra: Unified Memory Bandwidth & Neural Engine Breakthroughs",
             "New architectural benchmarks reveal 800 GB/s unified memory throughput, doubling on-device LLM tokens/sec for local developer workflows.",
             "Hardware", "1h ago", "Ars Technica"),
            ("Quantum Error Correction Milestone: Scalable Logical Qubit Surface Codes",
             "Research teams demonstrate physical-to-logical error suppression threshold, paving the path for fault-tolerant quantum algorithms.",
             "Science", "3h ago", "Nature Physical Sciences"),
            ("SWE-Bench Verified: Autonomous Coding Agents Surpass Senior Human Baseline",
             "Rigorous evaluation on 500+ production software issues demonstrates multi-agent pipelines solving complex repository refactoring autonomously.",
             "Software", "5h ago", "OpenAI Research"),
        ]

        for title, desc, tag, time_ago, source in news_items:
            card, c_lay = _make_section_card(title, desc)
            foot = QHBoxLayout()
            tag_lbl = QLabel(f"🏷️ {tag}  •  ⏱️ {time_ago}  •  📰 {source}")
            tag_lbl.setFont(px_font(8.5, mono=True))
            tag_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            foot.addWidget(tag_lbl)
            foot.addStretch()

            ask_btn = QPushButton("Ask JARVIS About This")
            ask_btn.setFont(px_font(9, QFont.Weight.Bold))
            ask_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            ask_btn.setStyleSheet(f"background: {C.PANEL2}; color: {C.PRI}; border: 1px solid {C.BORDER}; border-radius: 4px; padding: 3px 10px;")
            ask_btn.clicked.connect(lambda _, t=title: self.prompt_selected.emit(f"Summarize and analyze the latest news on: {t}"))
            foot.addWidget(ask_btn)
            c_lay.addLayout(foot)
            lay.addWidget(card)

        lay.addStretch()
        return w

    # ── MODE 4: Library View ──────────────────────────────────────────────
    def _build_library_view(self) -> QWidget:
        w, lay = _make_page_container("📚", "UNIVERSAL KNOWLEDGE & DOCUMENT LIBRARY",
                                      "Persistent document storage, source indexing, and multimodal workspace.")
        
        act_box = QFrame()
        act_box.setStyleSheet(f"background: {C.PANEL}; border: 1px solid {C.BORDER}; border-radius: 6px; padding: 6px;")
        ab_lay = QHBoxLayout(act_box)
        ab_lay.setContentsMargins(6, 4, 6, 4)
        ab_lay.setSpacing(6)

        search_inp = QLineEdit()
        search_inp.setPlaceholderText("Search loaded documents, code, and spreadsheets...")
        search_inp.setStyleSheet(f"background: {C.PANEL2}; color: {C.TEXT}; border: 1px solid {C.BORDER}; border-radius: 4px; padding: 4px 10px;")
        ab_lay.addWidget(search_inp, stretch=1)

        upload_btn = QPushButton("📎 Upload Document")
        upload_btn.setFont(px_font(9.5, QFont.Weight.Bold))
        upload_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        upload_btn.setStyleSheet(f"background: {C.PRI_GHO}; color: {C.PRI}; border: 1px solid {C.PRI}; border-radius: 4px; padding: 5px 12px;")
        ab_lay.addWidget(upload_btn)
        lay.addWidget(act_box)

        # File List
        files_card, fc_lay = _make_section_card("📂  INDEXED KNOWLEDGE FILES (5)")
        files_data = [
            ("autonomous_jarvis_spec.pdf", "1.8 MB", "Document / PDF", "2026-11-28 14:20", "VERIFIED"),
            ("system_architecture_handbook.md", "92 KB", "Architecture Spec", "2026-11-28 16:35", "COMPILED"),
            ("quantum_computing_research.pdf", "2.4 MB", "Research Report", "2026-11-28 19:10", "INDEXED"),
            ("financial_analysis_q4.xlsx", "450 KB", "Spreadsheet", "2026-11-27 11:05", "INDEXED"),
            ("ai_agent_orchestration_guide.pdf", "1.2 MB", "Technical Guide", "2026-11-28 20:40", "VERIFIED"),
        ]
        for fname, size, ftype, date_str, status in files_data:
            row = QHBoxLayout()
            icon_str = "📄" if "pdf" in fname else ("🐍" if "py" in fname else "📊")
            info = QLabel(f"{icon_str}  <b>{fname}</b>  <span style='color:{C.TEXT_DIM}'>({size} • {ftype} • {date_str})</span>")
            info.setFont(px_font(9.5))
            info.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
            row.addWidget(info, stretch=1)

            st_lbl = QLabel(f"[{status}]")
            st_lbl.setFont(px_font(8.5, mono=True))
            st_lbl.setStyleSheet(f"color: {C.PRI}; background: transparent;")
            row.addWidget(st_lbl)

            view_btn = QPushButton("Inspect")
            view_btn.setFont(px_font(8.5, QFont.Weight.Bold))
            view_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            view_btn.setStyleSheet(f"background: {C.PANEL2}; color: {C.TEXT}; border: 1px solid {C.BORDER}; border-radius: 3px; padding: 2px 8px;")
            view_btn.clicked.connect(lambda _, n=fname: self.prompt_selected.emit(f"Inspect and summarize document: {n}"))
            row.addWidget(view_btn)
            fc_lay.addLayout(row)

            sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
            sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
            fc_lay.addWidget(sep)

        lay.addWidget(files_card)
        lay.addStretch()
        return w

    # ── MODE 5: Tasks & Routines View ─────────────────────────────────────
    def _build_tasks_view(self) -> QWidget:
        w, lay = _make_page_container("⚡", "TASKS, ROUTINES & AUTONOMOUS AUTOMATION",
                                      "Scheduled background jobs, proactive system routines, and daemon execution.")
        
        # Determine actual routine state from persistent config
        real_routines = []
        try:
            import json
            from pathlib import Path
            routines_file = Path("memory/routines.json")
            if routines_file.exists():
                rdata = json.loads(routines_file.read_text(encoding="utf-8"))
                for r in rdata.get("routines", []):
                    r_name = r.get("name", "Unnamed Routine")
                    r_enabled = r.get("enabled", False)
                    r_trigger = r.get("trigger", {}).get("type", "interval")
                    r_kind = r.get("kind", "builtin")
                    r_desc = f"Trigger: {r_trigger} • Kind: {r_kind} • Next: {r.get('next_ts', 0) > 0}"
                    r_status = "ACTIVE" if r_enabled else "STANDBY"
                    real_routines.append((f"⚙️ {r_name}", r_desc, r_status))
        except Exception:
            pass

        if not real_routines:
            real_routines = [
                ("🌅 Morning Briefing Routine", "Daily at 08:00 AM • Synthesizes weather, AI news, and today's schedule", "STANDBY"),
                ("🧹 Desktop & Workspace Auto-Tidy", "Triggers when files on desktop exceed 15 items • Auto-sorts by category", "STANDBY"),
                ("🛡️ Anti-Theft Sensor Guardian", "Continuous background monitor • Siren triggers on charger disconnect", "STANDBY"),
                ("🧠 Memory Partition Garbage Collection", "Weekly on Sunday 02:00 AM • Prunes expired entities and caches", "SCHEDULED"),
            ]

        card1, c1_lay = _make_section_card(f"⚡  CONFIGURED SYSTEM ROUTINES ({len(real_routines)})")
        for name, desc, status in real_routines:
            row = QHBoxLayout()
            r_info = QVBoxLayout()
            r_info.setSpacing(2)
            lbl = QLabel(name)
            lbl.setFont(px_font(11, QFont.Weight.Bold))
            lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
            r_info.addWidget(lbl)
            sub = QLabel(desc)
            sub.setFont(px_font(9))
            sub.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
            r_info.addWidget(sub)
            row.addLayout(r_info, stretch=1)

            st_chip = QLabel(f"● {status}")
            st_chip.setFont(px_font(9, QFont.Weight.Bold, mono=True))
            st_col = C.GREEN if status in ("ACTIVE", "ARMED") else (C.PRI if status == "SCHEDULED" else C.TEXT_DIM)
            st_chip.setStyleSheet(f"color: {st_col}; background: transparent; padding-right: 8px;")
            row.addWidget(st_chip)

            run_btn = QPushButton("▶ Run Now")
            run_btn.setFont(px_font(9, QFont.Weight.Bold))
            run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            run_btn.setStyleSheet(f"background: {C.PANEL2}; color: {C.PRI}; border: 1px solid {C.BORDER}; border-radius: 4px; padding: 4px 10px;")
            run_btn.clicked.connect(lambda _, n=name: self.prompt_selected.emit(f"Execute routine: {n}"))
            row.addWidget(run_btn)
            c1_lay.addLayout(row)

            sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
            sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
            c1_lay.addWidget(sep)

        lay.addWidget(card1)

        card2, c2_lay = _make_section_card("⏱️  AUTONOMOUS DAEMONS & CRON SCHEDULES")
        daemon_lbl = QLabel("Background Scheduler: STANDBY (Active when voice loop running) • 0 thread starvation detected.")
        daemon_lbl.setFont(px_font(9.5))
        daemon_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        c2_lay.addWidget(daemon_lbl)
        lay.addWidget(card2)
        lay.addStretch()
        return w

    # ── MODE 6: Memory View ───────────────────────────────────────────────
    def _build_memory_view(self) -> QWidget:
        w, lay = _make_page_container("🧠", "JARVIS PERSISTENT MEMORY PARTITIONS",
                                      "8-partition compartmentalized memory with automated PII sanitization.")
        
        parts_card, p_lay = _make_section_card("🗂️  ACTIVE MEMORY PARTITIONS")
        p_row = QHBoxLayout(); p_row.setSpacing(6)
        for part, count in [("Facts", 42), ("Entities", 18), ("Summaries", 8), ("Episodic", 15),
                            ("Preferences", 12), ("Semantic", 64), ("Routines", 7), ("Working State", 4)]:
            pb = QPushButton(f"{part} [{count}]")
            pb.setFont(px_font(9))
            pb.setCursor(Qt.CursorShape.PointingHandCursor)
            pb.setStyleSheet(f"background: {C.PANEL2}; color: {C.TEXT_MED}; border: 1px solid {C.BORDER}; border-radius: 4px; padding: 4px 8px;")
            p_row.addWidget(pb)
        p_row.addStretch()
        p_lay.addLayout(p_row)
        lay.addWidget(parts_card)

        keys_card, k_lay = _make_section_card("🔑  STORED MEMORY ENTRIES")
        entries = [
            ("owner_identity", "Facts", "[AUTHENTICATED OWNER • MASKED]", "HIGH_SECURITY"),
            ("assistant_identity", "Facts", "JARVIS Mark-LVIII Autonomous System", "PUBLIC"),
            ("preferred_address", "Preferences", "User Defined Preference", "RESTRICTED"),
            ("biometric_policy", "Preferences", "Strict Dual Biometrics (Face + Voice)", "HIGH_SECURITY"),
            ("workspace_path", "Working State", "~/Workspace/Jarvis [PATH_MASKED]", "INTERNAL_ONLY"),
            ("encryption_status", "Security", "AES-256 PBKDF2 Local Vault", "PROTECTED"),
        ]
        for key, part, val, tier in entries:
            row = QHBoxLayout()
            lbl = QLabel(f"<b>{key}</b>  <span style='color:{C.PRI}'>[{part}]</span>:  <span style='color:{C.TEXT_MED}'>{val}</span>")
            lbl.setFont(px_font(9.5, mono=True))
            lbl.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
            row.addWidget(lbl, stretch=1)
            t_lbl = QLabel(f"Tier: {tier}")
            t_lbl.setFont(px_font(8.5, mono=True))
            t_lbl.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            row.addWidget(t_lbl)
            k_lay.addLayout(row)
            sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
            sep.setStyleSheet(f"color: {C.BORDER}; margin: 2px 0;")
            k_lay.addWidget(sep)

        lay.addWidget(keys_card)
        lay.addStretch()
        return w

    # ── MODE 7: Identity & Auth View ──────────────────────────────────────
    def _build_identity_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import IdentityAuthOverlay
            self._embedded_identity_auth = IdentityAuthOverlay(parent=scroll_content)
            self._embedded_identity_auth.setFixedWidth(580)
            sc_lay.addWidget(self._embedded_identity_auth, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading identity auth panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 8: Voice Lab View ────────────────────────────────────────────
    def _build_voice_lab_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import VoiceLabOverlay
            self._embedded_voice_lab = VoiceLabOverlay(parent=scroll_content)
            self._embedded_voice_lab.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_voice_lab, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading voice lab panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 9: Multi-Speaker View ────────────────────────────────────────
    def _build_speakers_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import MultiSpeakerOverlay
            self._embedded_speakers = MultiSpeakerOverlay(parent=scroll_content)
            self._embedded_speakers.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_speakers, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading multi-speaker panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 10: Local AI Models View ─────────────────────────────────────
    def _build_local_ai_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import LocalAIModelOverlay
            self._embedded_local_ai = LocalAIModelOverlay(parent=scroll_content)
            self._embedded_local_ai.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_local_ai, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading local AI panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 11: Android Gateway View ─────────────────────────────────────
    def _build_companion_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import CompanionOverlay
            self._embedded_companion = CompanionOverlay(parent=scroll_content)
            self._embedded_companion.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_companion, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading companion panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 12: Privacy Center View ──────────────────────────────────────
    def _build_privacy_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import PrivacyCenterOverlay
            self._embedded_privacy = PrivacyCenterOverlay(parent=scroll_content)
            self._embedded_privacy.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_privacy, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading privacy panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 13: Plugins View ─────────────────────────────────────────────
    def _build_plugins_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import PluginManagerOverlay
            self._embedded_plugin_manager = PluginManagerOverlay(parent=scroll_content)
            self._embedded_plugin_manager.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_plugin_manager, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading plugin panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 14: Remote Control View ──────────────────────────────────────
    def _build_remote_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import RemoteOverlay
            self._embedded_remote = RemoteOverlay(parent=scroll_content)
            self._embedded_remote.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_remote, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading remote panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 15: System Diagnostics View ──────────────────────────────────
    def _build_diagnostics_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import DiagnosticsOverlay
            self._embedded_diagnostics = DiagnosticsOverlay(parent=scroll_content)
            self._embedded_diagnostics.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_diagnostics, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading diagnostics panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    # ── MODE 16: Settings View ────────────────────────────────────────────
    def _build_settings_view(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent;")
        sc_lay = QVBoxLayout(scroll_content)
        sc_lay.setContentsMargins(8, 6, 8, 12)
        sc_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        try:
            from gui.overlays import CustomiseOverlay
            self._embedded_settings = CustomiseOverlay(parent=scroll_content)
            self._embedded_settings.setFixedWidth(560)
            sc_lay.addWidget(self._embedded_settings, alignment=Qt.AlignmentFlag.AlignHCenter)
        except Exception as e:
            sc_lay.addWidget(QLabel(f"Error loading settings panel: {e}"))

        scroll.setWidget(scroll_content)
        lay.addWidget(scroll, stretch=1)
        return w

    def set_hud_widget(self, w: QWidget):
        """Embeds the existing HUD canvas & stack into Mode 2."""
        if hasattr(self, "_hud_placeholder") and self._hud_placeholder:
            self._hud_placeholder.hide()
            self._hud_lay.removeWidget(self._hud_placeholder)
            self._hud_placeholder.deleteLater()
            self._hud_placeholder = None
        self._hud_lay.addWidget(w)

    def set_page(self, idx: int):
        if getattr(self, "_mode_updating", False):
            return
        self._mode_updating = True
        try:
            self._active_mode = idx
            self._mode_initialized = True
            if 0 <= idx < self._stack.count():
                self._stack.setCurrentIndex(idx)
            for i, pill in enumerate(self._mode_pills):
                if i == idx:
                    pill.setStyleSheet(f"""
                        QPushButton {{
                            background: {C.PANEL2};
                            color: {C.PRI};
                            border: 1px solid {C.PRI_DIM};
                            border-radius: 6px;
                            padding: 0 12px;
                        }}
                    """)
                else:
                    pill.setStyleSheet(f"""
                        QPushButton {{
                            background: transparent;
                            color: {C.TEXT_MED};
                            border: 1px solid transparent;
                            border-radius: 6px;
                            padding: 0 12px;
                        }}
                        QPushButton:hover {{
                            background: {C.PANEL};
                            color: {C.TEXT};
                        }}
                    """)
            if idx == 0:
                self.ensure_empty_state()
            if idx == 7 and hasattr(self, "_embedded_identity_auth"):
                self._embedded_identity_auth.show()
                if hasattr(self._embedded_identity_auth, "_rebuild"):
                    self._embedded_identity_auth._rebuild()
            self.mode_changed.emit(idx)
            self.page_changed.emit(idx)
        finally:
            self._mode_updating = False

    def set_mode(self, idx: int):
        self.set_page(idx)

    def get_mode(self) -> int:
        return self._active_mode

    def get_page(self) -> int:
        return self._active_mode

    def ensure_empty_state(self):
        if hasattr(self, "_search_hero") and hasattr(self, "_search_lay"):
            card_count = sum(1 for i in range(self._search_lay.count())
                             if self._search_lay.itemAt(i) and self._search_lay.itemAt(i).widget()
                             and self._search_lay.itemAt(i).widget() != self._search_hero)
            if card_count == 0:
                self._search_hero.show()

        if hasattr(self, "_chat_hero") and hasattr(self, "_chat_lay"):
            card_count = sum(1 for i in range(self._chat_lay.count())
                             if self._chat_lay.itemAt(i) and self._chat_lay.itemAt(i).widget()
                             and self._chat_lay.itemAt(i).widget() != self._chat_hero)
            if card_count == 0:
                self._chat_hero.show()

    def set_engine_label(self, label: str):
        self._engine_btn.setText(f"● {label.upper()}")

    def set_state(self, state: str):
        pass

    def add_user_message(self, text: str):
        self._last_user_query = text
        self._search_hero.hide()
        self._chat_hero.hide()

        card = ChatMessageCard("YOU", text)
        target_lay = self._search_lay if self._active_mode == 0 else self._chat_lay
        target_lay.insertWidget(target_lay.count() - 1, card, alignment=Qt.AlignmentFlag.AlignHCenter)
        self._scroll_to_bottom()

    def add_assistant_message(self, text: str, is_research: bool = False):
        self._search_hero.hide()
        self._chat_hero.hide()

        # Check if research answer
        has_urls = "http://" in text or "https://" in text
        if (self._active_mode == 0 or is_research) and has_urls:
            card = ResearchAnswerCard(text)
            card.follow_up_selected.connect(self.prompt_selected.emit)
            card.regenerate_clicked.connect(self.regenerate_requested.emit)
        else:
            card = ChatMessageCard("JARVIS", text)
            card.regenerate_clicked.connect(self.regenerate_requested.emit)

        target_lay = self._search_lay if self._active_mode == 0 else self._chat_lay
        target_lay.insertWidget(target_lay.count() - 1, card, alignment=Qt.AlignmentFlag.AlignHCenter)
        self._scroll_to_bottom()

    def clear_conversation(self):
        for lay, hero in ((self._search_lay, self._search_hero), (self._chat_lay, self._chat_hero)):
            for i in reversed(range(lay.count())):
                item = lay.itemAt(i)
                if item and item.widget() and item.widget() != hero:
                    w = item.widget()
                    lay.removeWidget(w)
                    w.deleteLater()
            hero.show()

    def _scroll_to_bottom(self):
        scroll = self._search_scroll if self._active_mode == 0 else self._chat_scroll
        QApplication.processEvents()
        vs = scroll.verticalScrollBar()
        if vs:
            vs.setValue(vs.maximum())

    def _reflow_grids(self):
        w = self.width()
        cols = 1 if w < 780 else 2
        if getattr(self, "_current_grid_cols", None) == cols:
            return
        self._current_grid_cols = cols

        # Reflow search pills
        if hasattr(self, "_search_pills") and hasattr(self, "_search_grid"):
            for pill in self._search_pills:
                self._search_grid.removeWidget(pill)
            for idx, pill in enumerate(self._search_pills):
                r = idx if cols == 1 else idx // cols
                c = 0 if cols == 1 else idx % cols
                self._search_grid.addWidget(pill, r, c)

        # Reflow chat pills
        if hasattr(self, "_chat_pills") and hasattr(self, "_chat_grid"):
            for pill in self._chat_pills:
                self._chat_grid.removeWidget(pill)
            for idx, pill in enumerate(self._chat_pills):
                r = idx if cols == 1 else idx // cols
                c = 0 if cols == 1 else idx % cols
                self._chat_grid.addWidget(pill, r, c)

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        self._reflow_grids()

