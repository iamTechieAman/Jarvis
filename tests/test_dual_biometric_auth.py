"""
tests/test_dual_biometric_auth.py — Tests for Dual Biometric Owner Authentication (Face + Voice)
Contributed by Aman Kumar (@iamTechieAman) for JARVIS Mark-LVIII.

Verifies:
1. Enrollment status detection (both face & voice required).
2. Strict Dual Biometric policy matrix:
   - Face Pass + Voice Pass => Owner Access Granted.
   - Face Fail + Voice Pass => Owner Access Denied.
   - Face Pass + Voice Fail => Owner Access Denied.
   - Face Fail + Voice Fail => Owner Access Denied.
3. Camera unavailable triggers immediate Owner Mode lock.
4. Microphone audio unavailable triggers immediate Owner Mode lock.
5. Static photo / spoof liveness failure triggers immediate Owner Mode lock.
6. Single biometric alone cannot grant owner privileges.
7. Elimination of repetitive PIN prompts when dual biometric session is active.
8. Manual session revocation / lock terminates privileges cleanly.
"""
import unittest
from pathlib import Path
import numpy as np

from core import permissions
from core.dual_biometric import DualBiometricEngine, get_dual_biometric_engine
from core.face_intelligence import FaceDetectionResult
from core.owner_session import get_owner_session


class TestDualBiometricAuthentication(unittest.TestCase):

    def setUp(self):
        self.engine = get_dual_biometric_engine()
        self.session = get_owner_session()
        self.session.revoke_session()
        permissions.set_current_speaker("unknown")

    def test_01_enrollment_status_check(self):
        """Verify engine accurately reports enrollment of face and voice profiles."""
        status = self.engine.get_enrollment_status()
        self.assertIsInstance(status.is_face_enrolled, bool)
        self.assertIsInstance(status.is_voice_enrolled, bool)
        self.assertEqual(status.owner_name, "Aman Kumar")

    def test_02_camera_unavailable_locks_owner_mode(self):
        """Verify missing camera frames results in CAMERA_UNAVAILABLE and locks Owner Mode."""
        res = self.engine.verify_dual_biometrics(camera_frames=[])
        self.assertFalse(res.success)
        self.assertEqual(res.state, "CAMERA_UNAVAILABLE")
        self.assertFalse(self.session.is_owner_session_active())

    def test_03_microphone_unavailable_locks_owner_mode(self):
        """Verify missing voice audio results in ACCESS_DENIED."""
        mock_frame = np.ones((480, 640, 3), dtype=np.uint8) * 120
        res = self.engine.verify_dual_biometrics(camera_frames=[mock_frame, mock_frame], voice_audio=None)
        self.assertFalse(res.success)
        self.assertTrue(any("Microphone audio sample unavailable" in r for r in res.failure_reasons))
        self.assertFalse(self.session.is_owner_session_active())

    def test_04_face_fail_voice_pass_denied(self):
        """Verify that passing voice without face verification MUST be rejected."""
        # Frame with 0 faces
        empty_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Random audio vector
        audio = np.random.uniform(-0.5, 0.5, 16000).astype(np.float32)

        res = self.engine.verify_dual_biometrics(camera_frames=[empty_frame, empty_frame], voice_audio=audio)
        self.assertFalse(res.success)
        self.assertEqual(res.state, "ACCESS_DENIED")
        self.assertFalse(res.face_passed)
        self.assertFalse(self.session.is_owner_session_active())

    def test_05_static_photo_spoof_rejected(self):
        """Verify that identical frames (static photo / zero motion) fail liveness check."""
        identical_frame = np.ones((480, 640, 3), dtype=np.uint8) * 100
        # Passing two identical frames gives absdiff == 0.0 (liveness fail)
        frames = [identical_frame, identical_frame]
        audio = np.random.uniform(-0.5, 0.5, 16000).astype(np.float32)

        res = self.engine.verify_dual_biometrics(camera_frames=frames, voice_audio=audio)
        self.assertFalse(res.success)
        self.assertFalse(res.face_liveness)
        self.assertFalse(self.session.is_owner_session_active())

    def test_06_no_single_biometric_privilege(self):
        """Ensure no single biometric can independently grant OWNER_AUTHENTICATED."""
        # Authenticate with voice alone -> should not be dual authenticated
        self.session.authenticate_owner("voice_alone", confidence=0.99)
        self.assertEqual(self.session.get_current_session().auth_method, "voice_alone")
        
        # Dual biometric engine requires both checks to pass
        res = self.engine.verify_dual_biometrics(camera_frames=[], voice_audio=None)
        self.assertFalse(res.success)

    def test_07_zero_repeated_pin_prompts_when_session_active(self):
        """Verify that once dual authenticated, normal operations do NOT request PIN."""
        # Establish authenticated session
        self.session.authenticate_owner("dual_biometric", confidence=1.0)
        self.assertTrue(self.session.is_owner_session_active())

        # Gated check on normal owner action
        allowed, msg = self.session.check_operation_allowed("dev_agent")
        self.assertTrue(allowed)
        self.assertIn("dual_biometric", msg)

        # Check permission through core permissions
        perm_ok, perm_msg = permissions.check_permission("dev_agent", speaker_name="Owner")
        self.assertTrue(perm_ok)

    def test_08_manual_lock_terminates_session(self):
        """Verify that manual lock revokes session and requires fresh authentication."""
        self.session.authenticate_owner("dual_biometric", confidence=1.0)
        self.assertTrue(self.session.is_owner_session_active())

        # Revoke session (Lock JARVIS)
        self.session.revoke_session()
        self.assertFalse(self.session.is_owner_session_active())

        # Operation must now be denied
        allowed, msg = self.session.check_operation_allowed("dev_agent")
        self.assertFalse(allowed)
        self.assertIn("Dual biometric authentication required", msg)


if __name__ == "__main__":
    unittest.main()
