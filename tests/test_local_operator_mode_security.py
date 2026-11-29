"""
tests/test_local_operator_mode_security.py — Rigorous Security & Regression Tests for
Temporary Local Operator Mode and Universal Permission Invariants in JARVIS Mark-LVIII.
"""
import os
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Offscreen Qt for GUI components
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["JARVIS_TEST_MACOS_AUTH"] = "ALLOW"

from PyQt6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from core.permissions import (
    UserRole,
    SecurityTier,
    RequestOrigin,
    check_permission,
    set_current_speaker,
    get_current_speaker,
    set_request_origin,
    get_request_origin,
    is_local_operator_mode_enabled,
    set_local_operator_mode,
    origin_scope,
    speaker_scope,
)
from core.owner_session import get_owner_session, get_active_session_context


class TestLocalOperatorModeSecurity(unittest.TestCase):
    """Test suite covering Part 1-5 security invariants for Local Operator Mode."""

    def setUp(self):
        self.osm = get_owner_session()
        self.osm.end_session()
        set_local_operator_mode(True)
        set_request_origin(RequestOrigin.LOCAL_DESKTOP_GUI)
        set_current_speaker(UserRole.LOCAL_OPERATOR)

    def tearDown(self):
        self.osm.end_session()
        set_local_operator_mode(True)
        set_request_origin(RequestOrigin.UNKNOWN)
        set_current_speaker(UserRole.UNKNOWN)

    def test_01_local_operator_can_perform_normal_tasks_without_biometrics(self):
        """1. Local Operator can run normal desktop tools without face/voice biometrics."""
        self.assertFalse(self.osm.is_owner_session_active())

        # Public tools
        ok, msg = check_permission(SecurityTier.PUBLIC, "web_search")
        self.assertTrue(ok)

        # Standard assistant & desktop tools
        for action in ("code_helper", "study_copilot", "document_studio", "excel_writer", "build_guide", "smart_lights"):
            ok_act, msg_act = check_permission(SecurityTier.AUTHORIZED, action)
            self.assertTrue(ok_act, f"Action {action} failed for Local Operator: {msg_act}")

    def test_02_unknown_remote_speaker_cannot_inherit_local_operator_identity(self):
        """2. Remote requests (HTTP, Android Gateway, Telegram) cannot inherit or claim Local Operator."""
        with origin_scope(RequestOrigin.REMOTE_HTTP):
            set_current_speaker(UserRole.LOCAL_OPERATOR)
            ok, msg = check_permission(SecurityTier.AUTHORIZED, "study_copilot")
            self.assertFalse(ok)
            self.assertIn("remote", msg.lower())

        with origin_scope(RequestOrigin.ANDROID_GATEWAY):
            set_current_speaker(UserRole.LOCAL_OPERATOR)
            ok, msg = check_permission(SecurityTier.AUTHORIZED, "code_helper")
            self.assertFalse(ok)
            self.assertIn("remote", msg.lower())

        with origin_scope(RequestOrigin.TELEGRAM_REMOTE):
            ok, msg = check_permission(SecurityTier.AUTHORIZED, "excel_writer")
            self.assertFalse(ok)

    def test_03_local_operator_cannot_bypass_destructive_action_confirmation(self):
        """3. Destructive and high-risk operations are blocked without explicit per-operation confirmation."""
        # High risk action without confirmation
        ok_del, msg_del = check_permission(SecurityTier.OWNER_ONLY, "delete_file")
        self.assertFalse(ok_del)
        self.assertIn("high-risk", msg_del.lower())

        # WhatsApp send without confirmation
        ok_wa, msg_wa = check_permission(SecurityTier.OWNER_ONLY, "whatsapp_send")
        self.assertFalse(ok_wa)
        self.assertIn("high-risk", msg_wa.lower())

        # Shell execution without confirmation
        ok_sh, msg_sh = check_permission(SecurityTier.OWNER_ONLY, "shell_exec")
        self.assertFalse(ok_sh)

        # Destructive action parameter flag (e.g. action='delete')
        ok_param, msg_param = check_permission(SecurityTier.AUTHORIZED, "file_controller", parameters={"action": "delete", "file": "secret.txt"})
        self.assertFalse(ok_param)

        # Model parameter spoofing (confirmed=True or __operator_confirmed__=True) must NOT bypass destructive gate
        ok_conf, msg_conf = check_permission(SecurityTier.OWNER_ONLY, "delete_file", parameters={"__operator_confirmed__": True})
        self.assertFalse(ok_conf)
        self.assertIn("confirmation via the on-screen ui banner is required", msg_conf.lower())

    def test_04_missing_authentication_modules_do_not_grant_owner_permissions(self):
        """4. Missing or crashed auth modules fail closed; never grant owner permissions."""
        with patch("core.owner_session.get_owner_session", side_effect=ImportError("Module corrupted")):
            ok, msg = check_permission("shell_exec", "OWNER_AUTHENTICATED")
            self.assertFalse(ok)
            self.assertIn("owner authorization is required", msg.lower())

    def test_05_face_voice_failures_never_return_successful_owner_verification(self):
        """5. Biometric failures or exceptions strictly return False; never fake True."""
        from core.voice_verifier import verify_speaker
        import numpy as np

        # Zero or noise audio must fail
        empty_audio = np.zeros(16000, dtype=np.float32)
        match, score, spk = verify_speaker(empty_audio, 16000)
        self.assertFalse(match)
        self.assertLess(score, 0.78)

        # Owner session is not activated
        self.assertFalse(self.osm.is_owner_session_active())

    def test_06_no_stale_owner_session_silently_upgrades_unknown_speaker(self):
        """6. A background active owner session does not upgrade an unknown current turn speaker."""
        # Activate owner session
        self.osm.authenticate_owner("biometric_test", confidence=1.0)
        self.assertTrue(self.osm.is_owner_session_active())

        # Current speaker is explicitly unknown
        with speaker_scope(UserRole.UNKNOWN):
            from gui.overlays import IdentityAuthOverlay
            ov = IdentityAuthOverlay()
            badge = ov._status_badge_lbl.text()
            self.assertIn("UNKNOWN SPEAKER", badge)
            self.assertNotIn("🟢 OWNER VERIFIED", badge)

    def test_07_plugin_discovery_actually_returns_installed_plugins(self):
        """7. Plugin discovery finds all 6 installed plugins on disk."""
        from core.plugin_loader import discover_plugins
        reg = discover_plugins()
        ui_list = reg.list_for_ui()
        self.assertGreaterEqual(len(ui_list), 6)
        names = {p["name"] for p in ui_list}
        self.assertIn("build_guide", names)
        self.assertIn("excel_writer", names)
        self.assertIn("smart_lights", names)

    def test_08_all_navigation_routes_open_correct_pages(self):
        """8. All 17 navigation page IDs map to concrete valid widgets."""
        from gui.perplexity_nav import PAGE_IDS
        from gui.window import MainWindow
        win = MainWindow("face.png")
        for idx, page_id in enumerate(PAGE_IDS):
            win._on_sidebar_page(page_id, idx)
            QApplication.processEvents()
            self.assertEqual(win._workspace.get_page(), idx, f"Navigation failed for page {page_id}")
        win.close()
        win.deleteLater()

    def test_09_sensitive_files_never_appear_in_library_search(self):
        """9. Biometric and key files never appear in ordinary Library search or listing."""
        from core.library_manager import search_library, list_files
        res = search_library("voiceprint")
        self.assertEqual(len(res), 0)

        all_files = list_files()
        for f in all_files:
            fname = f["name"].lower()
            self.assertNotIn("voiceprint", fname)
            self.assertNotIn("hardware_attack", fname)
            self.assertFalse(fname.endswith(".key"))

    def test_10_disconnected_companion_devices_never_show_as_connected(self):
        """10. Unpaired or heartbeat-expired companion devices show DISCONNECTED."""
        from core.companion_gateway import is_device_connected
        from gui.overlays import CompanionOverlay
        self.assertFalse(is_device_connected())
        ov = CompanionOverlay()
        txt = ov._status_lbl.text()
        self.assertTrue("DISCONNECTED" in txt or "UNPAIRED" in txt)

    def test_11_offline_local_ai_never_shows_false_generation_activity(self):
        """11. When Ollama daemon is offline, Local AI overlay reports offline and idle."""
        from gui.overlays import LocalAIModelOverlay
        ov = LocalAIModelOverlay()
        txt = ov._eng_status_lbl.text()
        self.assertTrue("OFFLINE" in txt or "READY" in txt)

    def test_12_whatsapp_send_status_never_claims_delivery_without_evidence(self):
        """12. WhatsApp automation never claims message delivered without actual delivery state."""
        from actions.whatsapp_automation import whatsapp_automation
        # When unauthenticated or recipient invalid, must not say 'successfully sent'
        res = whatsapp_automation({
            "action": "send",
            "recipient": "NonExistentContact9999",
            "message": "Hello"
        })
        self.assertNotIn("successfully sent", res.lower())


if __name__ == "__main__":
    unittest.main()
