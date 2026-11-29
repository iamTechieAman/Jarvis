"""
tests/test_rea_tool.py — Unit & Integration tests for JARVIS REA (Reverse Engineer Anything) Tool.
Tests:
1. API reverse engineering & client code generation (Python & Node.js).
2. JWT header & claims payload decoding.
3. APK framework detection (Flutter/React Native) and embedded secrets scanner.
4. Native binary format detection (Mach-O, ELF, PE) and Shannon entropy analysis.
5. REA environment diagnostics (doctor).
6. Thread-safe UI integration (player.show_content & player.write_log).
7. Local Operator permission verification (allowed without biometrics).
"""

import io
import os
import zipfile
import unittest
from unittest.mock import MagicMock

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["JARVIS_TEST_MACOS_AUTH"] = "ALLOW"

from actions.rea_tool import (
    rea_tool,
    reverse_api,
    reverse_apk,
    reverse_binary,
    rea_doctor,
    _decode_jwt,
    _calc_entropy,
    _extract_strings,
)
from core.permissions import (
    check_permission,
    SecurityTier,
    RequestOrigin,
    UserRole,
    make_request_context,
    set_request_context,
    set_local_operator_mode,
)


class TestReaTool(unittest.TestCase):

    def setUp(self):
        set_local_operator_mode(True)
        self.ctx = make_request_context(
            origin=RequestOrigin.LOCAL_DESKTOP_GUI,
            role=UserRole.LOCAL_OPERATOR,
            source="gui_text"
        )
        set_request_context(self.ctx)

    def tearDown(self):
        set_request_context(None)

    def test_01_api_reverse_engineering_and_client_generation(self):
        """1. API reverse engineering extracts headers, query params, and synthesizes Python & Node.js code."""
        curl_cmd = (
            "curl -X POST 'https://api.example.com/v1/auth/login?client=web' "
            "-H 'Authorization: Bearer test_token' "
            "-H 'Content-Type: application/json' "
            "-d '{\"username\": \"admin\", \"password\": \"secret\"}'"
        )
        report, summary = reverse_api(curl_cmd)
        
        self.assertIn("POST", report)
        self.assertIn("https://api.example.com/v1/auth/login", report)
        self.assertIn("requests.post", report)
        self.assertIn("fetch(url, options)", report)
        self.assertIn("client=web", report)
        self.assertIn("Analyzed POST", summary)

    def test_02_jwt_token_decoding(self):
        """2. JWT decoder parses header and claims without signature validation."""
        # Standard unencrypted JWT: {"alg":"HS256","typ":"JWT"}.{"sub":"1234567890","name":"Jarvis User","admin":true}
        token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkphcnZpcyBVc2VyIiwiYWRtaW4iOnRydWV9.signature"
        decoded = _decode_jwt(token)
        
        self.assertIn("header", decoded)
        self.assertIn("payload", decoded)
        self.assertEqual(decoded["payload"].get("name"), "Jarvis User")
        self.assertTrue(decoded["payload"].get("admin"))

    def test_03_apk_analysis_and_framework_detection(self):
        """3. APK analyzer inspects ZIP contents, detects Flutter framework, and finds embedded endpoints."""
        apk_path = "/tmp/test_sample_flutter.apk"
        # Create a mock APK zip file
        with zipfile.ZipFile(apk_path, "w") as z:
            z.writestr("classes.dex", b"DEX\n035\x00SomeEmbeddedString https://api.sample.com/v2 firebase_key_12345")
            z.writestr("lib/arm64-v8a/libflutter.so", b"\x7fELFfakeflutterlib")
            z.writestr("AndroidManifest.xml", b"<manifest package='com.example.app'/>")

        try:
            report, summary = reverse_apk(apk_path)
            self.assertIn("Flutter", report)
            self.assertIn("https://api.sample.com/v2", report)
            self.assertIn("firebase_key_12345", report)
            self.assertIn("Detected Flutter APK", summary)
        finally:
            if os.path.exists(apk_path):
                os.remove(apk_path)

    def test_04_binary_format_identification_and_entropy(self):
        """4. Binary analyzer detects Mach-O / ELF headers and calculates Shannon entropy."""
        bin_path = "/tmp/test_macho_sample.dylib"
        # Mach-O 64-bit magic header: 0xfeedfacf
        macho_bytes = b"\xcf\xfa\xed\xfe" + b"\x00" * 1020 + b"InterestingDebugString_error_key"
        with open(bin_path, "wb") as f:
            f.write(macho_bytes)

        try:
            report, summary = reverse_binary(bin_path)
            self.assertIn("Mach-O 64-bit", report)
            self.assertIn("Shannon Entropy", report)
            self.assertIn("InterestingDebugString_error_key", report)
        finally:
            if os.path.exists(bin_path):
                os.remove(bin_path)

        # High entropy verification (random bytes)
        random_bytes = os.urandom(2048)
        entropy = _calc_entropy(random_bytes)
        self.assertGreater(entropy, 7.5)

    def test_05_doctor_diagnostics(self):
        """5. Doctor diagnostics checks Node.js runtime and disassemblers."""
        report, summary = rea_doctor()
        self.assertIn("Node.js Runtime", report)
        self.assertIn("Built-in Python REA", report)
        self.assertIn("REA diagnostics complete", summary)

    def test_06_player_ui_integration(self):
        """6. When player is provided, show_content and write_log are invoked, returning short spoken speech."""
        mock_player = MagicMock()
        res = rea_tool(
            {"target": "https://api.github.com/repos/morluto/rea"},
            player=mock_player
        )
        self.assertTrue(mock_player.write_log.called)
        self.assertTrue(mock_player.show_content.called)
        content_title, content_body = mock_player.show_content.call_args[0]
        self.assertIn("REA:", content_title)
        self.assertIn("https://api.github.com", content_body)
        self.assertIn("Reverse engineering complete", res)
        self.assertIn("workspace panel", res)

    def test_07_local_operator_permission_granted(self):
        """7. rea_tool is in LOCAL_OPERATOR_ALLOWED_ACTIONS and authorized without biometrics."""
        ok, msg = check_permission(SecurityTier.AUTHORIZED, "rea_tool", context=self.ctx)
        self.assertTrue(ok, f"rea_tool should be authorized in Local Operator Mode: {msg}")


if __name__ == "__main__":
    unittest.main()
