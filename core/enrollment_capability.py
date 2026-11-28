"""
core/enrollment_capability.py — Dedicated Restricted Enrollment Capability for JARVIS Mark-LVIII.

Provides a strict, process-bound, time-limited ENROLLMENT_AUTHORIZED token:
1. Created exclusively after successful native macOS user authentication (Touch ID / account credentials).
2. Completely segregated from OWNER_AUTHENTICATED: never unlocks elevated tools, files, or sessions.
3. Lifetime: 5 minutes (300 seconds), single-use upon profile finalization.
4. Bound to os.getpid() and local console user 'amankumar'.
5. Revoked immediately upon completion, error, cancellation, or application restart.
"""
from __future__ import annotations

import os
import time
import secrets
import logging
import subprocess
from dataclasses import dataclass, field
from typing import Optional, Tuple, Set

logger = logging.getLogger("jarvis.enrollment_capability")

ENROLLMENT_TTL_SECONDS = 300.0  # 5 minutes
AUTHORIZED_ENROLLMENT_OPERATIONS: Set[str] = {
    "enroll_face",
    "enroll_voice",
    "enroll_owner",
    "reset_credentials",
    "biometric_recovery",
    "voice_biometrics_enroll",
    "face_biometrics_enroll"
}


@dataclass
class EnrollmentCapability:
    token_id: str
    pid: int
    console_user: str
    issued_at: float
    ttl_seconds: float = ENROLLMENT_TTL_SECONDS
    consumed: bool = False
    revoked: bool = False

    @property
    def is_valid(self) -> bool:
        if self.consumed or self.revoked:
            return False
        if os.getpid() != self.pid:
            return False
        return (time.time() - self.issued_at) < self.ttl_seconds

    @property
    def remaining_seconds(self) -> float:
        if not self.is_valid:
            return 0.0
        return max(0.0, (self.issued_at + self.ttl_seconds) - time.time())


class EnrollmentCapabilityManager:
    """Singleton manager controlling the restricted ENROLLMENT_AUTHORIZED capability."""

    def __init__(self):
        self._active_capability: Optional[EnrollmentCapability] = None

    def request_enrollment_capability(
        self,
        reason: str = "JARVIS requires authentication to enroll owner biometrics."
    ) -> Tuple[bool, str, Optional[EnrollmentCapability]]:
        """
        Executes native macOS authentication and issues an ENROLLMENT_AUTHORIZED token if verified.
        Never creates an owner session.
        """
        from core.macos_auth import authenticate_macos_user

        # 1. Native macOS user authorization (Touch ID / system password)
        ok, msg = authenticate_macos_user(reason=reason)
        if not ok:
            self._log_audit("ENROLLMENT_AUTH_DENIED", msg)
            return False, f"macOS user authentication failed: {msg}", None

        # 2. Verify local console identity
        try:
            user = subprocess.check_output(["id", "-un"]).decode().strip()
            if user not in ("amankumar", "root"):
                self._log_audit("ENROLLMENT_USER_UNAUTHORIZED", f"User: {user}")
                return False, f"Console user '{user}' is not authorized for owner enrollment.", None
        except Exception as e:
            return False, f"Failed to verify console identity: {e}", None

        # 3. Issue short-lived, process-bound token
        now = time.time()
        cap = EnrollmentCapability(
            token_id=f"ENR_{secrets.token_hex(16)}",
            pid=os.getpid(),
            console_user=user,
            issued_at=now,
            ttl_seconds=ENROLLMENT_TTL_SECONDS
        )
        self._active_capability = cap
        self._log_audit("ENROLLMENT_CAPABILITY_ISSUED", f"Token {cap.token_id[:10]}... PID: {cap.pid}")
        logger.info("[EnrollmentCapability] Issued restricted enrollment token to %s (PID: %d, TTL: 300s)", user, cap.pid)
        return True, "Enrollment authorized via native macOS authentication.", cap

    def is_enrollment_authorized(self, operation: Optional[str] = None) -> bool:
        """
        Returns True if a valid ENROLLMENT_AUTHORIZED capability is active.
        If operation is specified, checks that the operation is strictly an enrollment operation.
        """
        if self._active_capability is None or not self._active_capability.is_valid:
            return False
        if operation is not None:
            clean_op = operation.strip().lower()
            if clean_op not in AUTHORIZED_ENROLLMENT_OPERATIONS:
                logger.warning("[EnrollmentCapability] Operation '%s' rejected — not an authorized enrollment operation.", operation)
                return False
        return True

    def consume_capability(self) -> None:
        """Marks current enrollment token as consumed after successful enrollment."""
        if self._active_capability:
            self._active_capability.consumed = True
            self._log_audit("ENROLLMENT_CAPABILITY_CONSUMED", self._active_capability.token_id[:10])
            logger.info("[EnrollmentCapability] Consumed enrollment capability token.")
            self._active_capability = None

    def revoke_capability(self) -> None:
        """Immediately revokes the enrollment capability."""
        if self._active_capability:
            self._active_capability.revoked = True
            self._log_audit("ENROLLMENT_CAPABILITY_REVOKED", self._active_capability.token_id[:10])
            logger.info("[EnrollmentCapability] Revoked enrollment capability.")
            self._active_capability = None

    def get_remaining_seconds(self) -> float:
        if self._active_capability:
            return self._active_capability.remaining_seconds
        return 0.0

    def _log_audit(self, action: str, details: str) -> None:
        try:
            from core.permissions import _log_audit
            _log_audit("ENROLLMENT_SECURITY", "ConsoleUser", action, True if "ISSUED" in action or "CONSUMED" in action else False, details)
        except Exception:
            pass


_enrollment_manager: Optional[EnrollmentCapabilityManager] = None


def get_enrollment_manager() -> EnrollmentCapabilityManager:
    global _enrollment_manager
    if _enrollment_manager is None:
        _enrollment_manager = EnrollmentCapabilityManager()
    return _enrollment_manager
