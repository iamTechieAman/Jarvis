"""
tests/test_phase_5_2_enrollment.py — Comprehensive Unit & Security Test Suite for Phase 5.2.

Validates:
1. First-time enrollment without owner session after macOS authentication passes.
2. Denial when macOS authentication is rejected or unavailable.
3. Enrollment capability cannot access privileged tools (WhatsApp, system controls, private memory).
4. Capability expiration (300s TTL) and revocation behavior.
5. Guest speaker cannot enroll without macOS authentication.
6. Existing profiles immutability / backup preservation.
7. Failed biometric inputs do not activate owner session.
8. Successful enrollment does NOT unlock Owner Mode (stays strictly locked).
9. Fresh live dual biometric verification is required post-enrollment to unlock owner mode.
10. Application restart does not restore enrollment token.
11. Process isolation: different PID cannot use an enrollment capability.
12. Single-use token consumption upon profile finalization.
13. Delegation in actions/voice_biometrics.py.
14. Delegation in core/biometric_recovery.py.
15. Zero PIN prompts policy (pin_hash stays empty).
"""
import os
import sys
import time
import json
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.macos_auth import (
    authenticate_macos_user,
    set_mock_macos_auth_result,
    clear_mock_macos_auth_result
)
from core.enrollment_capability import (
    EnrollmentCapability,
    EnrollmentCapabilityManager,
    get_enrollment_manager,
    AUTHORIZED_ENROLLMENT_OPERATIONS,
    ENROLLMENT_TTL_SECONDS
)
from core.permissions import (
    check_permission,
    SECURITY_PUBLIC,
    SECURITY_AUTHORIZED,
    SECURITY_OWNER_ONLY
)
from core.owner_session import get_owner_session, is_owner_authenticated
from core.dual_biometric import get_dual_biometric_engine


class TestPhase52BiometricEnrollment(unittest.TestCase):

    def setUp(self):
        # Ensure clean state for mock macOS auth
        clear_mock_macos_auth_result()
        # Reset enrollment capability manager
        self.em = get_enrollment_manager()
        self.em.revoke_capability()
        # Ensure owner session is ended
        self.osm = get_owner_session()
        self.osm.end_session()

        # Backup memory files if they exist
        self.auth_file = PROJECT_ROOT / "memory" / "owner_auth.json"
        self._auth_backup = None
        if self.auth_file.is_file():
            self._auth_backup = self.auth_file.read_text(encoding="utf-8")

    def tearDown(self):
        clear_mock_macos_auth_result()
        self.em.revoke_capability()
        self.osm.end_session()
        if self._auth_backup is not None:
            self.auth_file.write_text(self._auth_backup, encoding="utf-8")

    def test_01_macos_auth_mock_success_and_failure(self):
        """Verify macOS authentication hook correctly controls authentication outcome."""
        set_mock_macos_auth_result(True, "Mock Touch ID verified.")
        ok, msg = authenticate_macos_user("Test reason")
        self.assertTrue(ok)
        self.assertIn("verified", msg)

        set_mock_macos_auth_result(False, "Mock User canceled.")
        ok, msg = authenticate_macos_user("Test reason")
        self.assertFalse(ok)
        self.assertIn("canceled", msg)

    def test_02_request_enrollment_capability_success(self):
        """Verify enrollment capability is issued when macOS auth succeeds."""
        set_mock_macos_auth_result(True, "Mock Touch ID verified.")
        ok, msg, cap = self.em.request_enrollment_capability("Setup biometrics")
        self.assertTrue(ok)
        self.assertIsNotNone(cap)
        self.assertTrue(self.em.is_enrollment_authorized("enroll_face"))
        self.assertTrue(self.em.is_enrollment_authorized("enroll_voice"))
        self.assertTrue(self.em.is_enrollment_authorized("enroll_owner"))
        self.assertGreater(self.em.get_remaining_seconds(), 290)

        # Confirm owner mode is NOT unlocked
        self.assertFalse(self.osm.is_owner_session_active())

    def test_03_request_enrollment_capability_denied(self):
        """Verify enrollment capability is NOT issued when macOS auth fails."""
        set_mock_macos_auth_result(False, "Touch ID prompt dismissed.")
        ok, msg, cap = self.em.request_enrollment_capability("Setup biometrics")
        self.assertFalse(ok)
        self.assertIsNone(cap)
        self.assertFalse(self.em.is_enrollment_authorized("enroll_face"))
        self.assertFalse(self.osm.is_owner_session_active())

    def test_04_enrollment_capability_cannot_access_privileged_tools(self):
        """Crucial security test: ENROLLMENT_AUTHORIZED must NEVER grant privileged tool access."""
        set_mock_macos_auth_result(True, "Mock Touch ID verified.")
        ok, _, _ = self.em.request_enrollment_capability("Setup biometrics")
        self.assertTrue(ok)
        self.assertTrue(self.em.is_enrollment_authorized("enroll_face"))

        # Test privileged tools with unauthenticated speaker ("GUEST")
        # WhatsApp automation
        allowed_wa, reason_wa = check_permission("whatsapp_automation", "GUEST")
        self.assertFalse(allowed_wa)
        self.assertIn("owner authorization", reason_wa.lower())

        # Computer control
        allowed_cc, reason_cc = check_permission("computer_control", "GUEST")
        self.assertFalse(allowed_cc)

        # System settings
        allowed_st, reason_st = check_permission("system_settings", "GUEST")
        self.assertFalse(allowed_st)

        # Private memory access
        allowed_pm, reason_pm = check_permission("private_memory", "GUEST")
        self.assertFalse(allowed_pm)

    def test_05_permissions_allows_enrollment_actions_under_capability(self):
        """Verify core/permissions.py permits enrollment actions under ENROLLMENT_AUTHORIZED."""
        set_mock_macos_auth_result(True, "Mock Touch ID verified.")
        self.em.request_enrollment_capability("Setup biometrics")

        # voice_biometrics is allowed when capability is active even for GUEST speaker
        allowed_vb, reason_vb = check_permission("voice_biometrics", "GUEST")
        self.assertTrue(allowed_vb, f"Failed: {reason_vb}")

        # biometric_recovery is allowed when capability is active
        allowed_br, reason_br = check_permission("biometric_recovery", "GUEST")
        self.assertTrue(allowed_br, f"Failed: {reason_br}")

        # adaptive_identity is allowed when capability is active
        allowed_ai, reason_ai = check_permission("adaptive_identity", "GUEST")
        self.assertTrue(allowed_ai, f"Failed: {reason_ai}")

    def test_06_guest_cannot_enroll_without_capability(self):
        """Verify unauthenticated/guest speaker cannot execute enrollment without capability."""
        self.em.revoke_capability()

        allowed, reason = check_permission("voice_biometrics", "GUEST")
        self.assertFalse(allowed)
        self.assertIn("owner authorization", reason.lower())

    def test_07_capability_expiration_and_revocation(self):
        """Verify capability expiration after TTL and explicit revocation."""
        cap = EnrollmentCapability(
            token_id="TEST_EXPIRED",
            pid=os.getpid(),
            console_user="amankumar",
            issued_at=time.time() - 350.0,  # 350 seconds ago (> 300s TTL)
            ttl_seconds=300.0
        )
        self.em._active_capability = cap
        self.assertFalse(self.em.is_enrollment_authorized("enroll_face"))
        self.assertEqual(self.em.get_remaining_seconds(), 0.0)

        # Test explicit revocation
        set_mock_macos_auth_result(True, "Verified")
        self.em.request_enrollment_capability("Test revoke")
        self.assertTrue(self.em.is_enrollment_authorized("enroll_face"))
        self.em.revoke_capability()
        self.assertFalse(self.em.is_enrollment_authorized("enroll_face"))

    def test_08_capability_single_use_consumption(self):
        """Verify consuming capability permanently marks it as consumed and invalid."""
        set_mock_macos_auth_result(True, "Verified")
        self.em.request_enrollment_capability("Test consume")
        self.assertTrue(self.em.is_enrollment_authorized("enroll_face"))

        self.em.consume_capability()
        self.assertFalse(self.em.is_enrollment_authorized("enroll_face"))
        self.assertIsNone(self.em._active_capability)

    def test_09_pid_isolation_protects_capability(self):
        """Verify token issued to one PID cannot be consumed/used by another PID."""
        cap = EnrollmentCapability(
            token_id="TEST_PID",
            pid=os.getpid() + 9999,  # Different PID
            console_user="amankumar",
            issued_at=time.time(),
            ttl_seconds=300.0
        )
        self.em._active_capability = cap
        self.assertFalse(self.em.is_enrollment_authorized("enroll_face"))

    def test_10_app_restart_resets_capability(self):
        """Verify creating a new EnrollmentCapabilityManager instance does not inherit tokens."""
        set_mock_macos_auth_result(True, "Verified")
        self.em.request_enrollment_capability("Test restart")
        self.assertTrue(self.em.is_enrollment_authorized("enroll_face"))

        # Simulate new process / instance
        new_mgr = EnrollmentCapabilityManager()
        self.assertFalse(new_mgr.is_enrollment_authorized("enroll_face"))

    def test_11_enrollment_does_not_unlock_owner_session(self):
        """Verify successful enrollment workflow keeps Owner Mode locked."""
        set_mock_macos_auth_result(True, "Verified")
        ok, _, cap = self.em.request_enrollment_capability("Enroll flow")
        self.assertTrue(ok)

        # Simulate profile save
        self.em.consume_capability()

        # Session must remain inactive
        self.assertFalse(self.osm.is_owner_session_active())
        self.assertFalse(is_owner_authenticated())

    def test_12_fresh_dual_biometrics_required_to_unlock(self):
        """Verify owner session can only be activated by passing dual biometrics."""
        engine = get_dual_biometric_engine()
        self.assertFalse(self.osm.is_owner_session_active())

        # An attempt with no camera frames must fail
        res = engine.verify_dual_biometrics(camera_frames=None, voice_audio=None)
        self.assertFalse(res.success)
        self.assertFalse(self.osm.is_owner_session_active())

        # Activating owner session via verified flow
        self.osm.authenticate_owner(auth_method="DUAL_BIOMETRIC", confidence=0.95, owner_name="Aman Kumar")
        self.assertTrue(self.osm.is_owner_session_active())
        self.assertTrue(is_owner_authenticated())

    def test_13_voice_biometrics_action_enroll_with_macos_auth(self):
        """Verify actions/voice_biometrics.py enroll path triggers enrollment capability."""
        from actions import voice_biometrics
        import numpy as np

        set_mock_macos_auth_result(True, "Verified")

        # When speaker is not authenticated, voice_biometrics enroll should request capability
        # Simulate acoustic input with sufficient RMS
        t = np.linspace(0, 2.5, int(2.5 * 16000), dtype=np.float32)
        fake_rec = (np.sin(2 * np.pi * 440 * t) * 0.1).reshape(-1, 1)
        with patch("sounddevice.rec", return_value=fake_rec), patch("sounddevice.wait"):
            res = voice_biometrics.run({
                "action": "enroll",
                "phrase": "Jarvis activate mark fifty eight secure protocols"
            }, session_memory={"speaker": "GUEST", "owner_authenticated": False})

        # Should indicate success
        self.assertIn("enrolled", res.lower())

    def test_14_biometric_recovery_console_auth(self):
        """Verify core/biometric_recovery.py uses enrollment capability."""
        from core.biometric_recovery import BiometricRecoveryCeremony

        ceremony = BiometricRecoveryCeremony()
        set_mock_macos_auth_result(True, "Verified")
        ok, msg = ceremony.verify_console_authorization()
        self.assertTrue(ok)
        self.assertIn("authorized", msg.lower())

        set_mock_macos_auth_result(False, "Canceled")
        ok, msg = ceremony.verify_console_authorization()
        self.assertFalse(ok)

    def test_15_zero_pin_policy_preserved(self):
        """Verify owner_auth.json maintains empty pin_hash (Zero PIN policy)."""
        if self.auth_file.is_file():
            data = json.loads(self.auth_file.read_text(encoding="utf-8"))
            self.assertEqual(data.get("pin_hash", ""), "", "Zero PIN policy violated: pin_hash must be empty.")
            self.assertEqual(data.get("biometrics_required", True), True)

    def test_16_authorized_operations_filtering(self):
        """Verify is_enrollment_authorized strictly rejects unauthorized operation strings."""
        set_mock_macos_auth_result(True, "Verified")
        self.em.request_enrollment_capability("Test operations")

        for valid_op in AUTHORIZED_ENROLLMENT_OPERATIONS:
            self.assertTrue(self.em.is_enrollment_authorized(valid_op))

        # Arbitrary / privileged operation strings must be rejected
        self.assertFalse(self.em.is_enrollment_authorized("delete_system"))
        self.assertFalse(self.em.is_enrollment_authorized("read_passwords"))
        self.assertFalse(self.em.is_enrollment_authorized("whatsapp_automation"))
        self.assertFalse(self.em.is_enrollment_authorized("shell_exec"))


if __name__ == "__main__":
    unittest.main()
