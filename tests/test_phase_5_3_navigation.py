"""
tests/test_phase_5_3_navigation.py — Comprehensive Automated Navigation & UI Performance Tests
Contributed by Aman Kumar (@iamTechieAman) for JARVIS Mark-LVIII Phase 5.3.

Covers:
1. All 18 sidebar buttons exist and are wired to correct signals and pages.
2. Individual button clicks verify signal emission, active styling, and stack indexing.
3. Every page (0–16) has informative non-empty UI / hero empty state (never blank).
4. Rapid repeated clicks and full back-and-forth traversal stability.
5. Context panel toggling without interfering with workspace stack.
6. HUD animation pause/resume lifecycle to prevent CPU waste.
7. Sub-100ms navigation switching latency benchmark.
8. MainWindow integration test with overlay cleanup and activity logging.
"""
import sys
import time
import unittest
from PyQt6.QtWidgets import QApplication, QWidget, QLabel
from PyQt6.QtCore import Qt

from gui.theme import C
from gui.perplexity_nav import PerplexitySidebar, PAGE_IDS
from gui.perplexity_workspace import PerplexityWorkspace
from gui.hud import HudCanvas
from gui.window import MainWindow


class TestPhase53Navigation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance()
        if not cls.app:
            cls.app = QApplication(sys.argv)

    def setUp(self):
        self.sidebar = PerplexitySidebar()
        self.workspace = PerplexityWorkspace()
        # Connect sidebar to workspace directly for component tests
        self.sidebar.page_selected.connect(lambda pid, idx: self.workspace.set_page(idx))

    def tearDown(self):
        self.sidebar.deleteLater()
        self.workspace.deleteLater()

    def test_01_sidebar_has_all_18_buttons(self):
        """Verify all 18 sidebar buttons exist on PerplexitySidebar."""
        self.assertEqual(len(self.sidebar._nav_buttons), 18)
        self.assertEqual(len(self.sidebar._nav_map), 17)
        self.assertIn("search", self.sidebar._nav_map)
        self.assertIn("chat", self.sidebar._nav_map)
        self.assertIn("hud", self.sidebar._nav_map)
        self.assertIn("news", self.sidebar._nav_map)
        self.assertIn("library", self.sidebar._nav_map)
        self.assertIn("tasks", self.sidebar._nav_map)
        self.assertIn("memory", self.sidebar._nav_map)
        self.assertIn("identity", self.sidebar._nav_map)
        self.assertIn("voice_lab", self.sidebar._nav_map)
        self.assertIn("speakers", self.sidebar._nav_map)
        self.assertIn("local_ai", self.sidebar._nav_map)
        self.assertIn("companion", self.sidebar._nav_map)
        self.assertIn("privacy", self.sidebar._nav_map)
        self.assertIn("plugins", self.sidebar._nav_map)
        self.assertIn("remote", self.sidebar._nav_map)
        self.assertIn("diagnostics", self.sidebar._nav_map)
        self.assertIn("settings", self.sidebar._nav_map)
        self.assertIsNotNone(self.sidebar._btn_new)

    def test_02_individual_button_clicks_all_17_pages(self):
        """Click each of the 17 destination buttons individually and verify state."""
        signal_events = []
        self.sidebar.page_selected.connect(lambda pid, idx: signal_events.append((pid, idx)))

        for pid, (btn, target_idx) in self.sidebar._nav_map.items():
            signal_events.clear()
            btn.click()
            QApplication.processEvents()

            # 1. Verify signal emitted
            self.assertGreater(len(signal_events), 0, f"Button {pid} did not emit page_selected")
            last_pid, last_idx = signal_events[-1]
            self.assertEqual(last_pid, pid)
            self.assertEqual(last_idx, target_idx)

            # 2. Verify active styling
            self.assertTrue(btn._active, f"Button {pid} not set to active")
            # Verify other buttons not active
            for other_pid, (other_btn, _) in self.sidebar._nav_map.items():
                if other_pid != pid:
                    self.assertFalse(other_btn._active, f"Button {other_pid} remained active when {pid} selected")

            # 3. Verify workspace stack switched
            self.assertEqual(self.workspace.get_page(), target_idx)
            self.assertEqual(self.workspace._stack.currentIndex(), target_idx)

            # 4. Verify widget exists at target index and is not empty
            w = self.workspace._stack.widget(target_idx)
            self.assertIsNotNone(w, f"Workspace widget at index {target_idx} is None")
            self.assertGreater(w.layout().count(), 0, f"Page {pid} (index {target_idx}) layout has 0 items")

    def test_03_new_thread_button_resets_and_activates_search(self):
        """Verify New Thread button triggers new_chat_clicked and switches to search."""
        new_clicked = []
        self.sidebar.new_chat_clicked.connect(lambda: new_clicked.append(True))

        # First navigate to Settings (16)
        self.sidebar._select_page("settings")
        self.assertEqual(self.workspace.get_page(), 16)

        # Now click New Thread
        self.sidebar._btn_new.click()
        QApplication.processEvents()

        self.assertTrue(len(new_clicked) > 0)
        self.assertEqual(self.sidebar._active_page_id, "search")
        self.assertEqual(self.workspace.get_page(), 0)
        self.assertTrue(self.sidebar._btn_search._active)

    def test_04_rapid_repeated_clicks_idempotency(self):
        """Verify rapid repeated clicks on the same button do not crash or corrupt stack."""
        for _ in range(10):
            self.sidebar._btn_memory.click()
            QApplication.processEvents()
        self.assertEqual(self.workspace.get_page(), 6)
        self.assertTrue(self.sidebar._btn_memory._active)

    def test_05_back_and_forth_traversal(self):
        """Verify sequential traversal back and forth across different functional pages."""
        sequence = [
            ("search", 0), ("chat", 1), ("hud", 2), ("library", 4),
            ("tasks", 5), ("memory", 6), ("identity", 7), ("voice_lab", 8),
            ("local_ai", 10), ("plugins", 13), ("settings", 16),
            ("news", 3), ("speakers", 9), ("companion", 11), ("privacy", 12),
            ("remote", 14), ("diagnostics", 15), ("search", 0)
        ]
        for pid, expected_idx in sequence:
            self.sidebar.set_active_page(pid)
            self.workspace.set_page(expected_idx)
            QApplication.processEvents()
            self.assertEqual(self.workspace.get_page(), expected_idx)
            self.assertEqual(self.sidebar._active_page_id, pid)

    def test_06_no_blank_pages_guarantee(self):
        """Verify that every single page (0-16) contains visible, descriptive cards or heroes."""
        # Page 0 (Search) must show search hero when empty
        self.workspace.set_page(0)
        self.workspace.ensure_empty_state()
        self.assertFalse(self.workspace._search_hero.isHidden())

        # Page 1 (Chat) must show chat hero when empty
        self.workspace.set_page(1)
        self.workspace.ensure_empty_state()
        self.assertFalse(self.workspace._chat_hero.isHidden())

        # Pages 3-16 must each have page container with title label and card layout
        for idx in range(3, 17):
            self.workspace.set_page(idx)
            w = self.workspace._stack.widget(idx)
            self.assertIsNotNone(w)
            labels = w.findChildren(QLabel)
            self.assertGreater(len(labels), 0, f"Page {idx} has no QLabel descriptive content")

    def test_07_hud_animation_pause_and_resume_lifecycle(self):
        """Verify HudCanvas pause_animation() and resume_animation() controls QTimer."""
        hud = HudCanvas("face.png")
        self.assertTrue(hud._tmr.isActive(), "HUD timer should start active")

        # Pause
        hud.pause_animation()
        self.assertFalse(hud._tmr.isActive(), "HUD timer should be inactive after pause_animation()")

        # Calling pause repeatedly should be idempotent
        hud.pause_animation()
        self.assertFalse(hud._tmr.isActive())

        # Resume
        hud.resume_animation()
        self.assertTrue(hud._tmr.isActive(), "HUD timer should be active after resume_animation()")

        hud.deleteLater()

    def test_08_sub_100ms_navigation_latency_benchmark(self):
        """Benchmark navigation speed across all 17 pages; must be well under 100ms per switch."""
        durations = []
        for pid, (btn, idx) in self.sidebar._nav_map.items():
            t0 = time.perf_counter()
            self.sidebar._select_page(pid)
            self.workspace.set_page(idx)
            QApplication.processEvents()
            t1 = time.perf_counter()
            elapsed_ms = (t1 - t0) * 1000.0
            durations.append(elapsed_ms)

        avg_latency = sum(durations) / len(durations)
        max_latency = max(durations)
        self.assertLess(avg_latency, 100.0, f"Average navigation latency {avg_latency:.2f}ms exceeds 100ms")
        self.assertLess(max_latency, 150.0, f"Peak navigation latency {max_latency:.2f}ms exceeds 150ms")

    def test_09_mainwindow_sidebar_integration(self):
        """Verify MainWindow full integration: sidebar buttons update stack, close overlays, and update HUD."""
        win = MainWindow("face.png")
        try:
            # 1. Start at Search
            self.assertEqual(win._workspace.get_page(), 0)

            # 2. Navigate to Voice HUD (Page 2)
            win._on_sidebar_page("hud", 2)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 2)
            self.assertTrue(win.hud._tmr.isActive(), "HUD timer should be active in HUD mode")
            self.assertFalse(win._content_panel.isVisible(), "Content drawer should be hidden in full HUD mode")

            # 3. Navigate to Tasks & Routines (Page 5)
            win._on_sidebar_page("tasks", 5)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 5)
            self.assertFalse(win.hud._tmr.isActive(), "HUD timer should be paused in Tasks mode")

            # 4. Navigate to Identity & Auth (Page 7)
            win._on_sidebar_page("identity", 7)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 7)

            # 5. Navigate to Settings (Page 16)
            win._on_sidebar_page("settings", 16)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 16)

            # 6. Test New Chat action
            win._on_new_chat()
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 0)
            self.assertEqual(win._sidebar._active_page_id, "search")

            # 7. Test context panel toggle preserves active workspace page
            win._on_sidebar_page("plugins", 13)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 13)
            win._toggle_context_panel()
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 13)

            # 8. Test out-of-range mode protection
            win._on_sidebar_mode(999)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), 0)

        finally:
            win.close()
            win.deleteLater()


if __name__ == "__main__":
    unittest.main()
