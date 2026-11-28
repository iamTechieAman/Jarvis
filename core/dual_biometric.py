"""
core/dual_biometric.py — Dual Biometric Owner Authentication Engine (Face + Voice) for JARVIS Mark-LVIII
Contributed by Aman Kumar (@iamTechieAman).

Strict Biometric Security Invariants:
1. Owner Mode requires BOTH verified Face Recognition (with Liveness & Anti-Spoofing)
   AND verified Voice Recognition (with Acoustic Match & Anti-Replay).
2. FACE PASS + VOICE PASS = OWNER ACCESS GRANTED.
3. FACE FAIL + VOICE PASS = OWNER ACCESS DENIED.
4. FACE PASS + VOICE FAIL = OWNER ACCESS DENIED.
5. CAMERA UNAVAILABLE = OWNER MODE LOCKED.
6. MICROPHONE UNAVAILABLE = OWNER MODE LOCKED.
7. LIVENESS UNCERTAIN / SPOOF SUSPECTED = OWNER ACCESS DENIED.
8. NO ENROLLED PROFILE = FIRST-TIME ENROLLMENT REQUIRED.
9. No single biometric may independently grant owner privileges.
10. ZERO repeated PIN prompts during normal operation; authenticated session is maintained.
11. Local Air-Gapped Privacy: All biometric data and embeddings processed strictly on-device.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from core import face_intelligence, voice_verifier, owner_session

logger = logging.getLogger("jarvis.dual_biometric")

MEMORY_DIR = Path("memory")
FACE_PROFILES_FILE = MEMORY_DIR / "face_profiles.json"
OWNER_IDENTITY_FILE = MEMORY_DIR / "owner_identity.json"
VOICEPRINT_FILE = Path.home() / ".jarvis_voiceprint.json"


@dataclass
class BiometricEnrollmentStatus:
    is_face_enrolled: bool
    is_voice_enrolled: bool
    owner_name: str
    face_enrolled_at: Optional[str] = None
    voice_enrolled_at: Optional[str] = None

    @property
    def is_fully_enrolled(self) -> bool:
        return self.is_face_enrolled and self.is_voice_enrolled


@dataclass
class DualBiometricResult:
    success: bool
    state: str  # "OWNER_GRANTED" | "ACCESS_DENIED" | "CAMERA_UNAVAILABLE" | "MIC_UNAVAILABLE" | "ENROLLMENT_REQUIRED"
    owner_name: str
    face_passed: bool = False
    face_confidence: float = 0.0
    face_liveness: bool = False
    face_details: str = ""
    voice_passed: bool = False
    voice_confidence: float = 0.0
    voice_details: str = ""
    failure_reasons: List[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class DualBiometricEngine:
    """Central engine coordinating Face + Voice dual biometric owner authentication."""

    def __init__(self):
        self._face_engine = face_intelligence.get_face_intelligence_engine()

    def get_enrollment_status(self) -> BiometricEnrollmentStatus:
        """Inspects disk templates to verify if both face and voice profiles are enrolled."""
        face_enrolled = False
        face_at = None
        owner_name = "Aman Kumar"

        if FACE_PROFILES_FILE.is_file():
            try:
                fdata = json.loads(FACE_PROFILES_FILE.read_text(encoding="utf-8"))
                face_enrolled = bool(fdata.get("enrolled", False))
                face_at = fdata.get("enrolled_at")
                owner_name = fdata.get("owner_name", owner_name)
            except Exception:
                pass

        voice_enrolled = voice_verifier.is_enrolled()
        voice_at = None
        if OWNER_IDENTITY_FILE.is_file():
            try:
                vdata = json.loads(OWNER_IDENTITY_FILE.read_text(encoding="utf-8"))
                voice_at = vdata.get("enrolled_at")
                owner_name = vdata.get("owner_name", owner_name)
            except Exception:
                pass

        return BiometricEnrollmentStatus(
            is_face_enrolled=face_enrolled,
            is_voice_enrolled=voice_enrolled,
            owner_name=owner_name,
            face_enrolled_at=face_at,
            voice_enrolled_at=voice_at,
        )

    def enroll_face_sample(
        self,
        frames: List[np.ndarray],
        owner_name: str = "Aman Kumar"
    ) -> Tuple[bool, str]:
        """Enrolls owner facial features from multiple high-quality video frames."""
        if not frames:
            return False, "No camera frames provided for face enrollment."

        # Check multi-frame liveness to prevent photo enrollment
        is_live, live_score = self._face_engine.verify_liveness(frames)
        if not is_live:
            return False, f"Face enrollment rejected: Static photo or spoof detected (liveness score: {live_score:.2f})."

        # Detect face bounding boxes across frames
        valid_faces = 0
        feature_hashes = []
        for frame in frames:
            faces = self._face_engine.detect_faces(frame)
            if len(faces) == 1:
                valid_faces += 1
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if len(frame.shape) == 3 else frame
                x, y, w, h = faces[0]
                crop = gray[y:y+h, x:x+w]
                feature_hashes.append(hashlib.sha256(crop.tobytes()).hexdigest()[:16])

        if valid_faces < len(frames) // 2:
            return False, "Face enrollment failed: Exactly one face must be consistently visible."

        # Save local template
        profile_data = {
            "enrolled": True,
            "owner_id": "OWNER_PRIMARY",
            "owner_name": owner_name,
            "enrolled_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "facial_signature_hash": feature_hashes[0] if feature_hashes else "sig_hash_enrolled",
            "liveness_requirement": "STRICT_MULTI_FRAME",
            "privacy_mode": "AIR_GAPPED_LOCAL_ONLY"
        }
        self._face_engine.save_profiles(profile_data)
        logger.info(f"[DualBiometric] Face profile enrolled for {owner_name}.")
        return True, f"Face profile successfully enrolled for {owner_name} with verified liveness."

    def enroll_voice_sample(
        self,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        owner_name: str = "Aman Kumar"
    ) -> Tuple[bool, str]:
        """Enrolls owner voice acoustic features."""
        if audio_data is None or len(audio_data) < sample_rate:
            return False, "Voice enrollment failed: Sample audio duration too short (need >= 1.0s)."

        try:
            res = voice_verifier.enroll_owner_voice(audio_data, owner_name=owner_name, sample_rate=sample_rate)
            return True, f"Voice profile successfully enrolled for {owner_name}."
        except Exception as e:
            return False, f"Voice enrollment exception: {e}"

    def verify_dual_biometrics(
        self,
        camera_frames: Optional[List[np.ndarray]] = None,
        voice_audio: Optional[np.ndarray] = None,
        sample_rate: int = 16000
    ) -> DualBiometricResult:
        """
        Executes strict Dual Biometric Verification.
        BOTH Face and Voice MUST pass to grant OWNER_AUTHENTICATED.
        """
        status = self.get_enrollment_status()
        if not status.is_fully_enrolled:
            return DualBiometricResult(
                success=False,
                state="ENROLLMENT_REQUIRED",
                owner_name=status.owner_name,
                failure_reasons=["Biometric profiles are not fully enrolled (Face and Voice required)."]
            )

        failures = []

        # ── 1. FACE VERIFICATION & LIVENESS ──────────────────────────────────
        face_passed = False
        face_conf = 0.0
        face_live = False
        face_details = ""

        # Check camera device availability if frames are not provided
        if camera_frames is None:
            cam_ok, cam_msg = self._face_engine.check_camera_availability()
            if not cam_ok:
                return DualBiometricResult(
                    success=False,
                    state="CAMERA_UNAVAILABLE",
                    owner_name=status.owner_name,
                    failure_reasons=[f"Camera hardware unavailable: {cam_msg}. Dual authentication locked."]
                )
            face_res = self._face_engine.analyze_startup_owner_presence()
        else:
            if len(camera_frames) == 0:
                return DualBiometricResult(
                    success=False,
                    state="CAMERA_UNAVAILABLE",
                    owner_name=status.owner_name,
                    failure_reasons=["Empty camera frames buffer. Dual authentication locked."]
                )
            face_res = self._face_engine.analyze_startup_owner_presence(frames=camera_frames)

        if not face_res.face_detected:
            failures.append("No face detected in camera field of view.")
            face_details = "No face visible"
        elif face_res.num_faces > 1:
            failures.append("Multiple faces detected in camera view (Single owner view required).")
            face_details = "Multiple faces present"
        elif not face_res.is_live:
            failures.append(f"Face liveness check failed (Score: {face_res.liveness_score:.2f}). Static photo/spoof rejected.")
            face_details = "Liveness check failed"
        elif not face_res.is_owner_match:
            failures.append("Detected face does not match the enrolled owner profile.")
            face_details = "Owner face mismatch"
        else:
            face_passed = True
            face_conf = face_res.match_confidence
            face_live = face_res.is_live
            face_details = f"Owner {face_res.matched_owner_name} verified (Liveness: {face_res.liveness_score:.2f})"

        # ── 2. VOICE VERIFICATION & ANTI-REPLAY ──────────────────────────────
        voice_passed = False
        voice_conf = 0.0
        voice_details = ""

        if voice_audio is None or len(voice_audio) == 0:
            failures.append("Microphone audio sample unavailable. Voice identity check failed.")
            voice_details = "No voice sample provided"
        else:
            is_v_match, v_sim, v_spk = voice_verifier.verify_speaker(voice_audio, sample_rate=sample_rate)
            if not is_v_match:
                failures.append(f"Voice identity verification failed: {v_spk} (Similarity: {v_sim:.2f}).")
                voice_details = f"Voice mismatch: {v_spk}"
            else:
                voice_passed = True
                voice_conf = v_sim
                voice_details = f"Voice matched owner {v_spk} (Similarity: {v_sim:.2f})"

        # ── 3. STRICT DUAL BIOMETRIC GATE ────────────────────────────────────
        dual_success = face_passed and voice_passed

        if dual_success:
            # Grant authenticated owner session
            osm = owner_session.get_owner_session()
            osm.authenticate_owner("dual_biometric", confidence=min(face_conf, voice_conf))
            logger.info(f"[DualBiometric] Dual verification SUCCESS for {status.owner_name}.")
            return DualBiometricResult(
                success=True,
                state="OWNER_GRANTED",
                owner_name=status.owner_name,
                face_passed=True,
                face_confidence=face_conf,
                face_liveness=face_live,
                face_details=face_details,
                voice_passed=True,
                voice_confidence=voice_conf,
                voice_details=voice_details,
            )
        else:
            logger.warning(f"[DualBiometric] Dual verification FAILED. Reasons: {failures}")
            return DualBiometricResult(
                success=False,
                state="ACCESS_DENIED",
                owner_name=status.owner_name,
                face_passed=face_passed,
                face_confidence=face_conf,
                face_liveness=face_live,
                face_details=face_details,
                voice_passed=voice_passed,
                voice_confidence=voice_conf,
                voice_details=voice_details,
                failure_reasons=failures,
            )


# Global Singleton Instance
_dual_engine = DualBiometricEngine()


def get_dual_biometric_engine() -> DualBiometricEngine:
    return _dual_engine
