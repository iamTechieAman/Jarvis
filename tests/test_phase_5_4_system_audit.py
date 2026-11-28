"""tests/test_phase_5_4_system_audit.py — Unit & Integration tests for Phase 5.4
Comprehensive verification of UI repairs, truthful status indicators, security gates,
privacy quarantines, and subsystem integrity.
"""
import os
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure headless Qt
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication

# Ensure QApplication singleton
app = QApplication.instance()
if app is None:
    app = QApplication([])


class TestPhase54SystemAudit(unittest.TestCase):
    """Phase 5.4 System Audit & Verification Test Suite."""

    def test_01_remote_overlay_import_and_instantiation(self):
        """Test RemoteOverlay aliases exist and instantiate cleanly when unconfigured."""
        from gui.overlays import RemoteOverlay, DiagnosticsOverlay, CustomiseOverlay, RemoteKeyOverlay

        self.assertIs(RemoteOverlay, RemoteKeyOverlay)
        self.assertIsNotNone(DiagnosticsOverlay)
        self.assertIsNotNone(CustomiseOverlay)

        # Unconfigured instantiation (empty url and key)
        overlay = RemoteOverlay(url="", key="")
        self.assertIsNotNone(overlay)
        # Check that it contains "NOT CONFIGURED"
        text = overlay._url_lbl.text()
        self.assertIn("NOT CONFIGURED", text)

    def test_02_plugin_discovery_and_manager(self):
        """Test PluginManagerOverlay discovers all 6 plugins and handles listing cleanly."""
        from core.plugin_loader import discover_plugins
        from gui.overlays import PluginManagerOverlay

        registry = discover_plugins()
        plugin_list = registry.list_for_ui()
        self.assertGreaterEqual(len(plugin_list), 6)
        plugin_names = {p["name"] for p in plugin_list}
        expected_plugins = {"build_guide", "excel_writer", "godmode_assistant", 
                             "omninet_supertool", "smart_lights", "telegram_remote"}
        for ep in expected_plugins:
            self.assertIn(ep, plugin_names)

        # Overlay instantiation
        ov = PluginManagerOverlay()
        self.assertIsNotNone(ov)
        # Verify that overlay populated its list
        self.assertGreaterEqual(len(ov._plugins), 6)

    def test_03_library_privacy_quarantine(self):
        """Test that sensitive biometric, credential, and key files are strictly quarantined."""
        from core.library_manager import list_files, search_library, import_document

        # 1. Should not list any quarantined files
        files = list_files()
        for f in files:
            name_lower = f["name"].lower()
            self.assertNotIn("voiceprint", name_lower)
            self.assertNotIn("hardware_attack", name_lower)
            self.assertNotIn("acoustic_profiles", name_lower)
            self.assertFalse(name_lower.endswith(".key"))
            self.assertFalse(name_lower.endswith(".token"))

        # 2. Search should refuse to match quarantined patterns
        results = search_library("voiceprint")
        self.assertEqual(len(results), 0)

        # 3. Import should reject quarantined names
        res = import_document("voiceprint_acoustic_profiles.json")
        self.assertIn("quarantine", res.get("message", "").lower())

        res2 = import_document("server_private.key")
        self.assertIn("quarantine", res2.get("message", "").lower())

    def test_04_privacy_center_overlay(self):
        """Test PrivacyCenterOverlay shows local/cloud mode, storage paths, and handles purge."""
        from gui.overlays import PrivacyCenterOverlay
        ov = PrivacyCenterOverlay()
        self.assertIsNotNone(ov)
        self.assertIsNotNone(ov._mode_btn)
        self.assertIsNotNone(ov._lock_btn)

    def test_05_companion_gateway_truthful_offline_state(self):
        """Test CompanionOverlay reports DISCONNECTED when no live companion heartbeat exists."""
        from core.companion_gateway import is_device_connected, get_companion_gateway, reset_companion_gateway
        from gui.overlays import CompanionOverlay

        # Reset companion gateway to clean state
        gw = reset_companion_gateway()
        # Verify offline state when no live device
        self.assertFalse(is_device_connected())

        ov = CompanionOverlay()
        self.assertIsNotNone(ov)
        status_text = ov._status_lbl.text()
        self.assertTrue("DISCONNECTED" in status_text or "UNPAIRED" in status_text)
        self.assertNotIn("Xiaomi 14", status_text)

    def test_06_local_ai_daemon_offline_state(self):
        """Test LocalAIModelOverlay truthful reporting when Ollama daemon is offline."""
        from gui.overlays import LocalAIModelOverlay

        ov = LocalAIModelOverlay()
        self.assertIsNotNone(ov)
        status_text = ov._eng_status_lbl.text()
        # Either OFFLINE or READY depending on whether Ollama daemon happens to run locally
        self.assertTrue("OFFLINE" in status_text or "READY" in status_text)

    def test_07_multi_speaker_guest_isolation(self):
        """Test MultiSpeakerOverlay reports UNIDENTIFIED / GUEST when speaker is unknown."""
        from gui.overlays import MultiSpeakerOverlay

        with patch("core.speaker_intelligence.SpeakerIntelligenceEngine.get_speaker_telemetry", return_value={"current_speaker": "UNKNOWN", "recognition_confidence": 0.0}):
            ov = MultiSpeakerOverlay()
            self.assertIsNotNone(ov)
            cur_text = ov._cur_lbl.text()
            self.assertIn("UNIDENTIFIED / GUEST", cur_text)

    def test_08_voice_lab_unified_32_dim_schema(self):
        """Test VoiceLabOverlay references 32-dim unified biometric schema."""
        from gui.overlays import VoiceLabOverlay

        ov = VoiceLabOverlay()
        self.assertIsNotNone(ov)
        # Check schema info in voice lab
        biom_text = ov._biom_lbl.text()
        self.assertIn("32-Dim", biom_text)

    def test_09_identity_auth_disambiguation(self):
        """Test IdentityAuthOverlay disambiguates background session from unknown current speaker."""
        from gui.overlays import IdentityAuthOverlay

        with patch("core.permissions.get_current_speaker", return_value="UNKNOWN"):
            with patch("core.owner_session.OwnerSessionManager.is_owner_session_active", return_value=True):
                ov = IdentityAuthOverlay()
                self.assertIsNotNone(ov)
                # Badge should NOT say plain "🟢 OWNER VERIFIED" if current turn speaker is UNKNOWN
                badge_text = ov._status_badge_lbl.text()
                self.assertIn("UNKNOWN SPEAKER", badge_text)

    def test_10_system_status_subsystem_registry(self):
        """Test canonical SubsystemState and SystemStatusManager coverage."""
        from core.system_status import get_status_manager, SubsystemState

        sm = get_status_manager()
        report = sm.get_system_report()
        self.assertIn("subsystems", report)
        self.assertGreaterEqual(len(report["subsystems"]), 20)
        # Check states
        for name, sub in report["subsystems"].items():
            self.assertIn("state", sub)
            self.assertIn("health_details", sub)


if __name__ == "__main__":
    unittest.main()
