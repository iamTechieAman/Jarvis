"""
core/macos_auth.py — Native macOS User Authentication Interface for JARVIS Mark-LVIII.

Provides fail-closed authentication using native macOS security dialogs:
1. LocalAuthentication framework (Touch ID / Apple Watch / System Account Dialog) via PyObjC.
2. Native AppleScript SecurityAgent authorization dialog fallback.
3. Strict adherence to Zero-Password-Storage: JARVIS never sees, prompts for, logs, or handles Mac passwords.
4. Support for deterministic automated test environments via controlled mocking hooks.
"""
from __future__ import annotations

import os
import sys
import time
import logging
import platform
import subprocess
from typing import Tuple, Optional

logger = logging.getLogger("jarvis.macos_auth")

_MOCK_AUTH_RESULT: Optional[Tuple[bool, str]] = None


def set_mock_macos_auth_result(ok_or_tuple, msg: str = "") -> None:
    """Testing hook to simulate macOS user authorization outcomes deterministically in unit tests."""
    global _MOCK_AUTH_RESULT
    if ok_or_tuple is None:
        _MOCK_AUTH_RESULT = None
    elif isinstance(ok_or_tuple, tuple):
        _MOCK_AUTH_RESULT = ok_or_tuple
    else:
        _MOCK_AUTH_RESULT = (bool(ok_or_tuple), str(msg))


def clear_mock_macos_auth_result() -> None:
    """Clears any active mock authorization result."""
    global _MOCK_AUTH_RESULT
    _MOCK_AUTH_RESULT = None


def authenticate_macos_user(reason: str = "JARVIS requires authorization to configure biometric enrollment.") -> Tuple[bool, str]:
    """
    Prompts the physical device user for native macOS authentication using Touch ID or system credentials.
    Returns (True, "Authorized") on success, or (False, reason) on cancellation/failure.
    """
    global _MOCK_AUTH_RESULT
    if _MOCK_AUTH_RESULT is not None:
        logger.info("[macOSAuth] Returning mocked test authorization: %s", _MOCK_AUTH_RESULT)
        return _MOCK_AUTH_RESULT

    # Check environment variable mock for CI/automated testing
    env_mock = os.environ.get("JARVIS_TEST_MACOS_AUTH")
    if env_mock == "ALLOW":
        return True, "Authorized via test environment mock"
    elif env_mock == "DENY":
        return False, "User canceled authentication (mocked)"
    elif env_mock == "UNAVAILABLE":
        return False, "macOS LocalAuthentication service unavailable (mocked)"

    # Must be running on macOS (Darwin)
    if platform.system() != "Darwin":
        return False, "Native macOS authentication is only supported on Darwin / macOS."

    # Validate console user identity
    try:
        console_user = subprocess.check_output(["id", "-un"]).decode().strip()
        if console_user not in ("amankumar", "root"):
            return False, f"Unauthorized console user: '{console_user}'. Physical recovery requires 'amankumar'."
    except Exception as e:
        return False, f"Console user check failed: {e}"

    # 1. Attempt LocalAuthentication framework via PyObjC
    try:
        import objc
        from Foundation import NSBundle, NSRunLoop, NSDate

        bundle = NSBundle.bundleWithPath_("/System/Library/Frameworks/LocalAuthentication.framework")
        if bundle and bundle.load():
            LAContext = objc.lookUpClass("LAContext")
            context = LAContext.new()
            # Policy 2: LAPolicyDeviceOwnerAuthentication (Touch ID or system passcode)
            if context.canEvaluatePolicy_error_(2, None):
                import threading
                done_event = threading.Event()
                auth_outcome = [False, "Authentication in progress"]

                def la_reply(success: bool, error):
                    auth_outcome[0] = bool(success)
                    if not success and error:
                        auth_outcome[1] = f"Authentication rejected: {error.localizedDescription()}"
                    elif success:
                        auth_outcome[1] = "Authorized via LocalAuthentication"
                    else:
                        auth_outcome[1] = "Authentication failed"
                    done_event.set()

                context.evaluatePolicy_localizedReason_reply_(2, reason, la_reply)

                # Pump NSRunLoop on current thread until reply arrives or timeout (45s)
                start_t = time.time()
                run_loop = NSRunLoop.currentRunLoop()
                while not done_event.is_set() and (time.time() - start_t < 45.0):
                    run_loop.runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(0.1))

                if done_event.is_set():
                    return auth_outcome[0], auth_outcome[1]
                else:
                    return False, "Authentication timed out waiting for user response."
    except Exception as e:
        logger.debug("[macOSAuth] LocalAuthentication via PyObjC not available or threw: %s", e)

    # 2. Native AppleScript SecurityAgent Fallback
    # Prompts native macOS SecurityAgent dialog completely out-of-process in WindowServer
    try:
        escaped_prompt = reason.replace('"', '\\"')
        apple_script = (
            f'do shell script "echo authorized" with prompt "{escaped_prompt}" with administrator privileges'
        )
        proc = subprocess.run(
            ["osascript", "-e", apple_script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60
        )
        if proc.returncode == 0 and "authorized" in proc.stdout:
            return True, "Authorized via native macOS SecurityAgent dialog"
        else:
            err = proc.stderr.strip()
            if "User canceled" in err or "-128" in err:
                return False, "User canceled authentication dialog."
            return False, f"macOS authorization failed: {err}"
    except subprocess.TimeoutExpired:
        return False, "macOS authorization dialog timed out."
    except Exception as e:
        return False, f"macOS system authentication error: {e}"
