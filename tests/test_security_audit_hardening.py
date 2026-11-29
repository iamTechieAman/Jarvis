"""
tests/test_security_audit_hardening.py — Regression tests for the 6 confirmed audit findings:
1. Plugin loader fail-closed on permission exception.
2. Local Operator strictly rejects RequestOrigin.UNKNOWN and remote origins.
3. SENSITIVE_OWNER_ONLY_ACTIONS blocked for Local Operator without verified Owner.
4. Model parameters (confirmed=True) cannot bypass human confirmation gate.
5. Multiline auto-expanding ComposerTextEdit (44px min to 160px max).
6. Movie controller range probe rejects 403 Forbidden and formats IINA headers properly.
"""
import os
import unittest
from unittest.mock import patch, MagicMock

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
    set_request_origin,
    set_local_operator_mode,
    origin_scope,
    speaker_scope,
    SENSITIVE_OWNER_ONLY_ACTIONS,
)
from core.owner_session import get_owner_session


class TestSecurityAuditHardening(unittest.TestCase):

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

    def test_01_plugin_loader_fails_closed_on_permission_exception(self):
        """1. When check_permission raises an exception, plugin execution must NEVER run."""
        from core.plugin_loader import PluginRegistry, PluginRecord

        mock_logger = MagicMock()
        mock_notify = MagicMock()
        plugin_run_mock = MagicMock(return_value="Secret Action Executed")
        rec = PluginRecord(
            name="test_secret_plugin",
            description="Testing security fail-closed",
            run=plugin_run_mock,
            valid=True
        )
        registry = PluginRegistry(plugins={"test_secret_plugin": rec}, logger=mock_logger, notify=mock_notify)

        with patch("core.plugin_loader.get_plugin_enabled", return_value=True), \
             patch("core.permissions.check_permission", side_effect=RuntimeError("Auth system database timeout")):
            result = registry.run("test_secret_plugin", {})

        # Execution must have been aborted and error reported
        plugin_run_mock.assert_not_called()
        self.assertIn("Access denied", result)
        self.assertIn("permission verification error", result.lower())

    def test_02_local_operator_strictly_rejects_unknown_and_remote_origins(self):
        """2. Local Operator privileges require strictly local GUI or microphone origin."""
        set_current_speaker(UserRole.LOCAL_OPERATOR)

        # UNKNOWN origin must be denied
        with origin_scope(RequestOrigin.UNKNOWN):
            ok, msg = check_permission(SecurityTier.AUTHORIZED, "code_helper")
            self.assertFalse(ok)
            self.assertIn("not authorized for local operator mode", msg.lower())

        # Remote origins must be denied
        for remote in (RequestOrigin.REMOTE_HTTP, RequestOrigin.ANDROID_GATEWAY, RequestOrigin.TELEGRAM_REMOTE, RequestOrigin.NETWORK_CLIENT):
            with origin_scope(remote):
                ok, msg = check_permission(SecurityTier.AUTHORIZED, "code_helper")
                self.assertFalse(ok, f"Remote origin {remote} was improperly granted access")
                self.assertIn("not authorized for local operator mode", msg.lower())

        # Valid local origins must be permitted
        for local in (RequestOrigin.LOCAL_DESKTOP_GUI, RequestOrigin.LOCAL_MICROPHONE):
            with origin_scope(local):
                ok, msg = check_permission(SecurityTier.AUTHORIZED, "code_helper")
                self.assertTrue(ok, f"Local origin {local} was unexpectedly denied: {msg}")

    def test_03_sensitive_owner_only_actions_blocked_for_local_operator(self):
        """3. Biometric and security root modifications strictly require verified Owner."""
        set_current_speaker(UserRole.LOCAL_OPERATOR)
        set_request_origin(RequestOrigin.LOCAL_DESKTOP_GUI)

        for action in SENSITIVE_OWNER_ONLY_ACTIONS:
            ok, msg = check_permission(SecurityTier.OWNER_ONLY, action)
            self.assertFalse(ok, f"Sensitive action {action} should be blocked for Local Operator")
            self.assertIn("strictly requires owner verification", msg.lower())

        # When Owner authenticates, sensitive action is permitted
        self.osm.authenticate_owner("biometric_test", confidence=1.0)
        set_current_speaker(UserRole.OWNER)
        for action in SENSITIVE_OWNER_ONLY_ACTIONS:
            ok, msg = check_permission(SecurityTier.OWNER_ONLY, action)
            self.assertTrue(ok, f"Owner was denied sensitive action {action}: {msg}")

    def test_04_model_arguments_cannot_bypass_destructive_confirmation(self):
        """4. Model-injected arguments like confirmed=True cannot bypass human confirmation."""
        set_current_speaker(UserRole.LOCAL_OPERATOR)
        set_request_origin(RequestOrigin.LOCAL_DESKTOP_GUI)

        # Injections in parameters must fail
        for spoofed in (
            {"confirmed": True},
            {"confirmed": "yes"},
            {"confirmed": "true"},
            {"__operator_confirmed__": True},
            {"confirmed": "CONFIRMED", "__operator_confirmed__": True}
        ):
            ok, msg = check_permission(SecurityTier.OWNER_ONLY, "delete_file", parameters=spoofed)
            self.assertFalse(ok, f"Spoofed param {spoofed} bypassed confirmation!")
            self.assertIn("on-screen ui banner is required", msg.lower())

    def test_05_multiline_composer_auto_expansion(self):
        """5. ComposerTextEdit auto-expands from 44px up to 160px with multiline text and resets."""
        from gui.perplexity_composer import ComposerTextEdit

        edit = ComposerTextEdit()
        self.assertEqual(edit.height(), 44)

        # Single line remains min height
        edit.setText("Hello JARVIS")
        QApplication.processEvents()
        self.assertEqual(edit.height(), 44)

        # Many lines expand height up to MAX_HEIGHT
        long_multiline = "Line 1\nLine 2\nLine 3\nLine 4\nLine 5\nLine 6\nLine 7\nLine 8"
        edit.setText(long_multiline)
        QApplication.processEvents()
        self.assertGreater(edit.height(), 44)
        self.assertLessEqual(edit.height(), 160)

        # Clear resets back to 44px
        edit.clear()
        QApplication.processEvents()
        self.assertEqual(edit.height(), 44)

    def test_06_movie_controller_range_probe_and_iina_headers(self):
        """6. Movie controller probe_http_range rejects HTTP 403 / 401 and IINA options are formatted correctly."""
        from core.movie_controller import probe_http_range, get_movie_controller

        # The old broken Google bucket returns 403 Forbidden; must return False
        broken_google_url = "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"
        self.assertFalse(probe_http_range(broken_google_url))

        # Valid Archive.org stream returns True
        valid_archive_url = "https://archive.org/download/BigBuckBunny_124/Content/big_buck_bunny_720p_surround.mp4"
        self.assertTrue(probe_http_range(valid_archive_url))

        # Check IINA playback launch arguments format
        engine = get_movie_controller()
        with patch("subprocess.Popen") as mock_popen:
            mock_proc = MagicMock()
            mock_proc.poll.return_value = None
            mock_popen.return_value = mock_proc

            engine.play_movie(
                "Big Buck Bunny",
                player_preference="iina",
                referer="https://netfilm.world/"
            )

            self.assertTrue(mock_popen.called)
            called_args = mock_popen.call_args[0][0]
            # Verify --mpv-referrer is passed before the file and after --
            self.assertTrue(any("--mpv-referrer=https://netfilm.world/" in arg for arg in called_args))
            self.assertTrue(any("--referrer=https://netfilm.world/" in arg for arg in called_args))
            self.assertTrue(any("--mpv-http-header-fields=Referer: https://netfilm.world/" in arg for arg in called_args))


if __name__ == "__main__":
    unittest.main()
