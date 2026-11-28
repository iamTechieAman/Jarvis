"""
Unit & Regression Tests for JARVIS Mark LVIII Security Hardening & Fail-Closed Gates.
"""

import json
import os
import unittest
from pathlib import Path
import numpy as np

from core.permissions import (
    UserRole,
    SecurityTier,
    get_current_speaker,
    get_current_speaker_role,
    set_current_speaker,
    check_permission,
)
from core.owner_session import get_owner_session, SESSION_FILE
from core import voice_verifier
from core.action_loader import ActionRegistry, ActionRecord


class TestMarkLVIIIOSecurity(unittest.TestCase):

    def setUp(self):
        self.mgr = get_owner_session()
        self.mgr.revoke_session()
        set_current_speaker(UserRole.UNKNOWN)

    def tearDown(self):
        self.mgr.revoke_session()
        set_current_speaker(UserRole.UNKNOWN)

    def test_01_default_speaker_is_unknown(self):
        set_current_speaker(UserRole.UNKNOWN)
        self.assertEqual(get_current_speaker(), "UNKNOWN")
        self.assertEqual(get_current_speaker_role(), UserRole.UNKNOWN)

    def test_02_unauthenticated_speaker_denied_owner_action(self):
        set_current_speaker(UserRole.UNKNOWN)
        allowed, reason = check_permission(SecurityTier.OWNER_ONLY, "terminal_exec")
        self.assertFalse(allowed)
        self.assertTrue(any(w in reason.lower() for w in ["denied", "authorization", "required"]))

    def test_03_voice_verifier_fail_closed_on_corrupt_vector(self):
        dummy_audio = np.zeros(16000, dtype=np.int16)
        corrupt_profile = {
            "owner": "Test Owner",
            "vector": [float("nan"), float("inf"), 0.0],
            "enabled": True,
            "calibrated_real": True,
        }
        orig_file = voice_verifier.VOICEPRINT_FILE
        test_vp = Path("/tmp/test_corrupt_vp.json")
        voice_verifier.VOICEPRINT_FILE = test_vp
        try:
            test_vp.write_text(json.dumps(corrupt_profile), encoding="utf-8")
            # Mock identity_engine fallback to test voice_verifier direct vector check
            import core.identity_engine
            orig_auth = core.identity_engine.authenticate_speaker_turn
            try:
                def raise_fallback(*args, **kwargs):
                    raise RuntimeError("Layered identity offline")
                core.identity_engine.authenticate_speaker_turn = raise_fallback

                is_match, score, speaker = voice_verifier.verify_speaker(dummy_audio)
                self.assertFalse(is_match)
                self.assertEqual(score, 0.0)
                self.assertIn("Corrupted Biometric Profile", speaker)
            finally:
                core.identity_engine.authenticate_speaker_turn = orig_auth
        finally:
            voice_verifier.VOICEPRINT_FILE = orig_file
            if test_vp.is_file():
                test_vp.unlink()

    def test_04_action_registry_fails_closed_on_permission_exception(self):
        reg = ActionRegistry(actions={}, logger=lambda msg: None)
        called = []

        def dummy_handler(parameters, **kwargs):
            called.append(True)
            return "SUCCESS"

        rec = ActionRecord(name="sensitive_tool", file="test.py", handler=dummy_handler, valid=True)
        reg._actions["sensitive_tool"] = rec

        # Monkey-patch check_permission to raise an exception
        import core.permissions
        orig_check = core.permissions.check_permission
        try:
            def boom(*args, **kwargs):
                raise RuntimeError("Security database offline")

            core.permissions.check_permission = boom

            result = reg.run("sensitive_tool", {})
            self.assertIn("denied", result.lower())
            self.assertEqual(len(called), 0, "Handler must NOT be called when permission check fails!")
        finally:
            core.permissions.check_permission = orig_check

    def test_05_session_tampering_rejected_by_hmac(self):
        self.mgr.authenticate_owner("TEST_METHOD")
        self.assertTrue(self.mgr.is_owner_session_active())
        self.assertTrue(SESSION_FILE.is_file())

        # Modify session payload directly on disk (tampering attempt)
        raw = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        raw["owner_name"] = "Attacker"
        # Write back without valid HMAC
        SESSION_FILE.write_text(json.dumps(raw), encoding="utf-8")

        # Create new manager to trigger _restore_session
        from core.owner_session import OwnerSessionManager
        tampered_mgr = OwnerSessionManager()
        self.assertFalse(tampered_mgr.is_owner_session_active(), "Tampered session without valid HMAC must be rejected!")


if __name__ == "__main__":
    unittest.main()
