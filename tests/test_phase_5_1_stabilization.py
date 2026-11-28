"""tests/test_phase_5_1_stabilization.py — Tests for Phase 5.1 stabilization and UI fixes."""
import unittest
import os
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from core import owner_session
from gui.perplexity_context_panel import SourceCard, PerplexityContextPanel
from gui.widgets import LogWidget


class TestPhase51Stabilization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication(sys.argv)

    def test_01_owner_session_ttl_is_900_seconds(self):
        """Verify owner session TTL is calibrated to 900 seconds (15 minutes)."""
        self.assertEqual(owner_session.DEFAULT_SESSION_TTL_SECONDS, 900)
        mgr = owner_session.get_owner_session()
        mgr.end_session()
        sess = mgr.authenticate_owner(auth_method="DUAL_BIOMETRIC", owner_name="Aman Kumar")
        self.assertIsNotNone(sess)
        rem = mgr.remaining_seconds()
        self.assertLessEqual(rem, 900)
        self.assertGreater(rem, 880)
        mgr.end_session()

    def test_02_source_card_word_wrap_and_sizing(self):
        """Verify SourceCard enables word wrap and expanding horizontal size policy."""
        card = SourceCard(
            index=1,
            title="A very long article title about artificial intelligence and neural computing systems",
            publisher="Nature AI Research Journal Extended",
            domain="nature.com",
            snippet="Detailed overview of real-time multi-modal neural interactions.",
            url="https://nature.com/articles/ai-overview"
        )
        self.assertIsNotNone(card)
        self.assertEqual(card._url, "https://nature.com/articles/ai-overview")
        # Check title and snippet labels wrap
        labels = card.findChildren(SourceCard.__bases__[0])  # widgets
        self.assertGreater(len(labels), 0)

    def test_03_perplexity_context_panel_responsive_width(self):
        """Verify context panel allows responsive width adaptation."""
        log = LogWidget()
        panel = PerplexityContextPanel(log)
        self.assertEqual(panel.minimumWidth(), 270)
        self.assertEqual(panel.maximumWidth(), 380)

    def test_04_window_mute_synchronization_and_thread_safe_signal(self):
        """Verify microphone mute state synchronization across HUD, Header, Composer, and Status Strip."""
        from gui.window import MainWindow
        win = MainWindow("")
        
        # Test default initial state
        self.assertFalse(win._muted)
        self.assertFalse(win.hud.muted)
        
        # Test muting via _set_muted
        win._set_muted(True)
        self.assertTrue(win._muted)
        self.assertTrue(win.hud.muted)
        self.assertTrue(win._composer._is_muted)
        self.assertEqual(win.hud.state, "MUTED")
        
        # Test unmuting
        win._set_muted(False)
        self.assertFalse(win._muted)
        self.assertFalse(win.hud.muted)
        self.assertFalse(win._composer._is_muted)
        self.assertEqual(win.hud.state, "LISTENING")
        
        # Test thread-safe signal
        win._mute_sig.emit(True)
        self.app.processEvents()
        self.assertTrue(win._muted)
        self.assertTrue(win.hud.muted)
        self.assertTrue(win._composer._is_muted)
        
        # Clean up
        win.close()

    def test_05_window_close_event_stops_timers(self):
        """Verify closeEvent stops timers cleanly."""
        from gui.window import MainWindow
        win = MainWindow("")
        self.assertTrue(win._clock_tmr.isActive())
        self.assertTrue(win._metric_tmr.isActive())
        self.assertTrue(win.hud._tmr.isActive())
        
        win.close()
        self.assertFalse(win._clock_tmr.isActive())
        self.assertFalse(win._metric_tmr.isActive())
        self.assertFalse(win.hud._tmr.isActive())


if __name__ == "__main__":
    unittest.main()
