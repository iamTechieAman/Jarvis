"""
tests/test_biometric_recovery.py — Comprehensive Unit & Regression Tests for
Dual Biometric Recovery & Master PIN Removal (JARVIS Mark-LVIII).
"""
import os
import sys
import json
import time
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from core.biometric_recovery import BiometricRecoveryCeremony
from core.dual_biometric import DualBiometricEngine, get_dual_biometric_engine
from core.owner_session import get_owner_session
from core.face_intelligence import get_face_engine
from core import voice_verifier, identity_engine


class TestBiometricRecovery(unittest.TestCase):

    def setUp(self):
        os.environ["JARVIS_TEST_MACOS_AUTH"] = "ALLOW"
        self._auth_file = Path(__file__).resolve().parent.parent / "memory" / "owner_auth.json"
        self._auth_backup = self._auth_file.read_bytes() if self._auth_file.is_file() else None
        self.ceremony = BiometricRecoveryCeremony(owner_name="Aman Kumar")
        self.osm = get_owner_session()
        self.osm.end_session()

    def tearDown(self):
        os.environ.pop("JARVIS_TEST_MACOS_AUTH", None)
        if self._auth_backup is not None and self._auth_file is not None:
            self._auth_file.write_bytes(self._auth_backup)
            self.osm._load_credentials()
        self.osm.end_session()

    def test_01_console_authorization(self):
        """Physical recovery must verify console user is amankumar or root."""
        with patch("subprocess.check_output", return_value=b"amankumar\n"):
            ok, msg = self.ceremony.verify_console_authorization()
            self.assertTrue(ok)
            self.assertIn("authorized", msg.lower())

        with patch("subprocess.check_output", return_value=b"unauthorized_intruder\n"):
            ok, msg = self.ceremony.verify_console_authorization()
            self.assertFalse(ok)
            self.assertIn("unauthorized", msg.lower())

    def test_02_legacy_pin_archive_and_removal(self):
        """Unknown random PIN must be eliminated and legacy data backed up."""
        # Setup fake legacy PIN
        self.osm.set_pin("999999")
        self.assertTrue(self.osm.has_pin_configured())

        with patch("subprocess.check_output", return_value=b"amankumar\n"):
            ok_bak, msg_bak = self.ceremony.backup_legacy_credentials()
            self.assertTrue(ok_bak)

            ok_reset, msg_reset = self.ceremony.reset_and_clear_unknown_pin(new_pin=None)
            self.assertTrue(ok_reset)
            self.assertFalse(self.osm.has_pin_configured())
            self.assertFalse(self.osm.verify_pin("999999"))
            self.assertFalse(self.osm.verify_pin("123456"))

    def test_03_face_embedding_dimensions_and_norm(self):
        """Face embedding must be 128-dimensional unit normalized vector."""
        fe = get_face_engine()
        dummy_crop = np.random.randint(50, 200, (120, 120, 3), dtype=np.uint8)
        emb = fe.extract_face_embedding(dummy_crop)
        self.assertEqual(len(emb), 128)
        norm = float(np.linalg.norm(emb))
        self.assertAlmostEqual(norm, 1.0, places=4)

    def test_04_face_liveness_detection_anti_spoofing(self):
        """Static photos (identical frames) must fail liveness with score 0.0."""
        fe = get_face_engine()
        frame = np.ones((100, 100, 3), dtype=np.uint8) * 128
        identical_frames = [frame.copy() for _ in range(6)]
        is_live, score = fe.verify_liveness(identical_frames)
        self.assertFalse(is_live)
        self.assertEqual(score, 0.0)

        # Micro-moving frames must pass liveness
        moving_frames = []
        for i in range(6):
            f = frame.copy()
            f[:, :] = int(120 + i * 2)
            moving_frames.append(f)
        is_live_m, score_m = fe.verify_liveness(moving_frames)
        self.assertTrue(is_live_m)
        self.assertGreater(score_m, 0.0)

    def test_05_voice_embedding_dimensions_and_norm(self):
        """Unified voice feature extractor must output 32-dim unit vector."""
        sr = 16000
        t = np.linspace(0, 1.0, sr, endpoint=False)
        audio = (np.sin(2 * np.pi * 300 * t) * 0.2).astype(np.float32)
        vec = voice_verifier.extract_voice_features(audio, sr)
        self.assertIsNotNone(vec)
        self.assertEqual(len(vec), 32)
        norm = float(np.linalg.norm(vec))
        self.assertAlmostEqual(norm, 1.0, places=4)

    def test_06_camera_unavailable_locks_owner_mode(self):
        """Empty or unavailable camera frames must strictly lock system in CAMERA_UNAVAILABLE."""
        engine = get_dual_biometric_engine()
        res = engine.verify_dual_biometrics(camera_frames=[])
        self.assertFalse(res.success)
        self.assertEqual(res.state, "CAMERA_UNAVAILABLE")
        self.assertFalse(self.osm.is_owner_session_active())

    def test_07_voice_unavailable_locks_owner_mode(self):
        """Missing microphone audio must strictly lock system in ACCESS_DENIED."""
        engine = get_dual_biometric_engine()
        dummy_frame = np.random.randint(50, 200, (100, 100, 3), dtype=np.uint8)
        res = engine.verify_dual_biometrics(camera_frames=[dummy_frame, dummy_frame], voice_audio=None)
        self.assertFalse(res.success)
        self.assertTrue(any("Microphone audio sample unavailable" in r for r in res.failure_reasons))
        self.assertFalse(self.osm.is_owner_session_active())

    def test_08_both_biometrics_required_for_owner_grant(self):
        """Both face and voice must succeed; one factor alone is strictly denied."""
        engine = get_dual_biometric_engine()
        # Mock face pass, voice fail
        with patch.object(engine._face_engine, "analyze_startup_owner_presence") as mock_face, \
             patch.object(voice_verifier, "verify_speaker", return_value=(False, 0.40, "Uncertain Speaker")):
            mock_face.return_value = MagicMock(
                face_detected=True, num_faces=1, is_live=True, liveness_score=0.9,
                is_owner_match=True, match_confidence=0.92, matched_owner_name="Aman Kumar"
            )
            dummy_frames = [np.zeros((50, 50, 3), dtype=np.uint8) for _ in range(3)]
            dummy_audio = np.zeros(1000, dtype=np.float32)
            res = engine.verify_dual_biometrics(camera_frames=dummy_frames, voice_audio=dummy_audio)
            self.assertFalse(res.success)
            self.assertEqual(res.state, "ACCESS_DENIED")
            self.assertFalse(self.osm.is_owner_session_active())

        # Mock both pass -> OWNER_GRANTED
        with patch.object(engine._face_engine, "analyze_startup_owner_presence") as mock_face, \
             patch.object(voice_verifier, "verify_speaker", return_value=(True, 0.95, "Aman Kumar")):
            mock_face.return_value = MagicMock(
                face_detected=True, num_faces=1, is_live=True, liveness_score=0.9,
                is_owner_match=True, match_confidence=0.92, matched_owner_name="Aman Kumar"
            )
            res = engine.verify_dual_biometrics(camera_frames=dummy_frames, voice_audio=dummy_audio)
            self.assertTrue(res.success)
            self.assertEqual(res.state, "OWNER_GRANTED")
            self.assertTrue(self.osm.is_owner_session_active())

    def test_09_no_pin_prompt_or_challenge_emitted(self):
        """Uncertain speaker turn must not demand PIN challenge."""
        sr = 16000
        noise = (np.random.randn(sr) * 0.05).astype(np.float32)
        res = identity_engine.authenticate_speaker_turn(noise, sr)
        self.assertFalse(getattr(res, "requires_challenge", False))
        self.assertNotIn("pin", getattr(res, "details", "").lower())


if __name__ == "__main__":
    unittest.main()
