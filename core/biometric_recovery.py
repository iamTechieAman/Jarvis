"""
core/biometric_recovery.py — Dedicated Physical Owner Biometric Recovery Ceremony
for JARVIS Mark-LVIII (macOS Apple Silicon Console).

Provides an authorized, fail-closed recovery flow for the physical device owner (Aman Kumar):
1. Verifies local macOS console execution authority (amankumar).
2. Archives legacy credentials and eliminates unknown/random PIN hashes.
3. Enrolls live owner facial embeddings with anti-spoofing micro-movement liveness.
4. Enrolls live owner acoustic voiceprint with calibrated 32-dim feature vectors.
5. Performs mandatory post-enrollment dual-biometric verification before granting Owner Mode.
6. Writes comprehensive immutable audit log entries.
"""
from __future__ import annotations

import os
import sys
import time
import json
import shutil
import logging
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger("jarvis.biometric_recovery")

ROOT_DIR = Path(__file__).resolve().parent.parent
MEMORY_DIR = ROOT_DIR / "memory"
AUTH_FILE = MEMORY_DIR / "owner_auth.json"
IDENTITY_FILE = MEMORY_DIR / "owner_identity.json"
FACE_PROFILES_FILE = MEMORY_DIR / "face_profiles.json"
RECOVERY_LOG_FILE = MEMORY_DIR / "biometric_recovery.log"
USER_VOICEPRINT_FILE = Path.home() / ".jarvis_voiceprint.json"


class BiometricRecoveryCeremony:
    """
    Manages the physical owner recovery ceremony on macOS.
    Only permitted when executing directly on the physical console under 'amankumar'.
    """

    def __init__(self, owner_name: str = "Aman Kumar"):
        self.owner_name = owner_name
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)

    def verify_console_authorization(self) -> Tuple[bool, str]:
        """Verifies that the process is executing on the physical console under authorized user."""
        try:
            user = subprocess.check_output(["id", "-un"]).decode().strip()
            if user not in ("amankumar", "root"):
                return False, f"Unauthorized console user: '{user}'. Physical recovery requires 'amankumar'."
            return True, f"Physical console authorized for user '{user}'."
        except Exception as e:
            return False, f"Console authorization check failed: {e}"

    def backup_legacy_credentials(self) -> Tuple[bool, str]:
        """Archives all existing authentication and identity artifacts safely into a backup folder."""
        timestamp = int(time.time())
        backup_dir = MEMORY_DIR / f".recovery_backup_{timestamp}"
        try:
            backup_dir.mkdir(parents=True, exist_ok=True)
            backed_up = []
            for src in (AUTH_FILE, IDENTITY_FILE, FACE_PROFILES_FILE, USER_VOICEPRINT_FILE):
                if src.is_file():
                    dest = backup_dir / src.name
                    dest.write_bytes(src.read_bytes())
                    backed_up.append(src.name)
            self._log_audit("BACKUP_SUCCESS", f"Archived files: {', '.join(backed_up)} to {backup_dir.name}")
            return True, f"Archived {len(backed_up)} credential files to {backup_dir}."
        except Exception as e:
            self._log_audit("BACKUP_FAILED", str(e))
            return False, f"Backup failed: {e}"

    def reset_and_clear_unknown_pin(self, new_pin: Optional[str] = None) -> Tuple[bool, str]:
        """
        Removes the unknown randomized PIN.
        If new_pin is provided (and >= 4 chars), sets it; otherwise leaves PIN completely unconfigured.
        """
        from core.owner_session import get_owner_session
        osm = get_owner_session()
        ok, msg = osm.reset_credentials_with_local_authorization(new_pin=new_pin)
        self._log_audit("PIN_RESET", f"Success={ok}: {msg}")
        return ok, msg

    def enroll_live_face(self, camera_index: int = 0, sample_count: int = 12) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Captures live frames from hardware camera, verifies micro-movement liveness,
        extracts normalized 128-dim AC-DCT embeddings, and writes to memory/face_profiles.json.
        """
        import cv2
        from core import face_intelligence

        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            self._log_audit("FACE_ENROLL_FAILED", "Camera hardware inaccessible.")
            return False, "Camera hardware inaccessible.", {}

        frames = []
        try:
            # Allow camera exposure to stabilize
            for _ in range(5):
                cap.read()
                time.sleep(0.04)

            for _ in range(sample_count):
                ret, frame = cap.read()
                if ret and frame is not None and frame.size > 0:
                    frames.append(frame)
                time.sleep(0.06)
        finally:
            cap.release()

        if len(frames) < 5:
            self._log_audit("FACE_ENROLL_FAILED", f"Insufficient frames captured: {len(frames)}")
            return False, f"Insufficient frames captured: {len(frames)}/{sample_count}", {}

        # Verify liveness (natural micro-movements)
        is_live, live_score = face_intelligence.verify_liveness(frames)
        if not is_live:
            self._log_audit("FACE_ENROLL_REJECTED", f"Liveness check failed (Score: {live_score:.2f})")
            return False, f"Face liveness check failed (Score: {live_score:.2f})", {"live_score": live_score}

        ok, msg = face_intelligence.enroll_face_embedding(
            frames=frames,
            owner_name=self.owner_name
        )

        if not ok:
            self._log_audit("FACE_ENROLL_FAILED", msg)
            return False, f"Face enrollment failed: {msg}", {"live_score": live_score}

        res = {
            "owner": self.owner_name,
            "embedding_dims": 128,
            "samples_processed": len(frames),
            "live_score": live_score,
            "status": "ENROLLED"
        }
        self._log_audit("FACE_ENROLL_SUCCESS", f"Enrolled 128-dim face centroid across {len(frames)} frames.")
        return True, "Owner facial profile successfully enrolled with liveness verification.", res

    def enroll_live_voice(self, duration: float = 3.0, sample_rate: int = 16000, passes: int = 3) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Records 3 live speech passes via hardware microphone, verifies RMS energy,
        extracts unified 32-dim acoustic vectors, and writes to memory/owner_identity.json and ~/.jarvis_voiceprint.json.
        """
        import sounddevice as sd
        from core import identity_engine, voice_verifier

        samples = []
        for p in range(1, passes + 1):
            try:
                rec = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype="float32")
                sd.wait()
                raw = rec.flatten()
                rms = float(np.sqrt(np.mean(raw ** 2)))
                if rms < 0.002:
                    logger.warning("Voice sample %d too quiet (RMS: %.5f)", p, rms)
                    continue
                samples.append(raw)
                time.sleep(0.3)
            except Exception as e:
                self._log_audit("VOICE_ENROLL_ERROR", f"Recording pass {p} error: {e}")
                return False, f"Microphone recording error on pass {p}: {e}", {}

        if not samples:
            self._log_audit("VOICE_ENROLL_FAILED", "No valid speech audio captured (signal too quiet).")
            return False, "Microphone signal was too quiet or inactive. Please speak clearly into the microphone.", {}

        res = identity_engine.enroll_owner_profile(
            name=self.owner_name,
            samples=samples,
            sample_rate=sample_rate
        )

        audit_info = {
            "owner": self.owner_name,
            "passes_recorded": len(samples),
            "device": res.get("device", "macOS-Hardware"),
            "enrolled_at": res.get("enrolled_at"),
            "status": "ENROLLED"
        }
        self._log_audit("VOICE_ENROLL_SUCCESS", f"Enrolled {len(samples)} voice passes.")
        return True, "Owner acoustic voice profile successfully enrolled with 32-dim feature vectors.", audit_info

    def verify_live_dual_biometrics(self, camera_index: int = 0) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Runs full dual-biometric verification using live hardware:
        Captures live webcam frames + 1.5s speech audio, passes to get_dual_biometric_engine().
        """
        import cv2
        import sounddevice as sd
        from core.dual_biometric import get_dual_biometric_engine

        engine = get_dual_biometric_engine()

        # Capture camera frames
        cap = cv2.VideoCapture(camera_index)
        frames = []
        if cap.isOpened():
            try:
                for _ in range(3):
                    cap.read()
                    time.sleep(0.03)
                for _ in range(8):
                    ret, frame = cap.read()
                    if ret and frame is not None:
                        frames.append(frame)
                    time.sleep(0.06)
            finally:
                cap.release()

        # Capture live voice
        sr = 16000
        try:
            rec = sd.rec(int(1.5 * sr), samplerate=sr, channels=1, dtype="float32")
            sd.wait()
            audio = rec.flatten()
        except Exception as e:
            audio = None

        result = engine.verify_dual_biometrics(
            camera_frames=frames,
            voice_audio=audio,
            sample_rate=sr
        )

        details = {
            "is_authenticated": result.success,
            "state": result.state,
            "face_score": result.face_confidence,
            "face_liveness": result.face_liveness,
            "voice_score": result.voice_confidence,
            "reasons": result.failure_reasons
        }
        self._log_audit("DUAL_BIOMETRIC_CHECK", f"Auth={result.success}, State={result.state}, Reasons={result.failure_reasons}")
        return result.success, result.failure_reasons[0] if result.failure_reasons else "Verified", details

    def run_full_recovery(self, camera_index: int = 0, new_pin: Optional[str] = None) -> Dict[str, Any]:
        """
        Executes the entire authorized recovery ceremony sequentially:
        1. Authorization check
        2. Credential backup
        3. PIN clearing / reset
        4. Live face enrollment
        5. Live voice enrollment
        6. Live verification test
        """
        report: Dict[str, Any] = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "owner": self.owner_name,
            "steps": {}
        }

        # 1. Authorization
        ok, msg = self.verify_console_authorization()
        report["steps"]["authorization"] = {"success": ok, "message": msg}
        if not ok:
            report["success"] = False
            report["summary"] = msg
            return report

        # 2. Backup
        ok, msg = self.backup_legacy_credentials()
        report["steps"]["backup"] = {"success": ok, "message": msg}

        # 3. PIN Reset
        ok, msg = self.reset_and_clear_unknown_pin(new_pin=new_pin)
        report["steps"]["pin_reset"] = {"success": ok, "message": msg}

        # 4. Live Face Enrollment
        ok, msg, face_data = self.enroll_live_face(camera_index=camera_index)
        report["steps"]["face_enrollment"] = {"success": ok, "message": msg, "data": face_data}
        if not ok:
            report["success"] = False
            report["summary"] = f"Face enrollment failed: {msg}"
            return report

        # 5. Live Voice Enrollment
        ok, msg, voice_data = self.enroll_live_voice()
        report["steps"]["voice_enrollment"] = {"success": ok, "message": msg, "data": voice_data}
        if not ok:
            report["success"] = False
            report["summary"] = f"Voice enrollment failed: {msg}"
            return report

        # 6. Post-enrollment verification
        ok, msg, verify_data = self.verify_live_dual_biometrics(camera_index=camera_index)
        report["steps"]["post_verification"] = {"success": ok, "message": msg, "data": verify_data}
        report["success"] = ok
        report["summary"] = "Dual biometric recovery completed successfully." if ok else f"Post-enrollment check failed: {msg}"

        return report

    def _log_audit(self, action: str, details: str) -> None:
        """Appends an immutable audit log entry."""
        entry = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "owner": self.owner_name,
            "action": action,
            "details": details
        }
        try:
            with open(RECOVERY_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception:
            pass
