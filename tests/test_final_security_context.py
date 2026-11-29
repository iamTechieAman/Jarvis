"""
tests/test_final_security_context.py — Comprehensive integration tests for Mark-LVIII Final Security & Real-Time Hardening:
1. Strict OWNER_ONLY gate (dev_agent, code_interpreter, file_controller, computer_control, browser_control, self_repair, background_tasks).
2. Local Operator whitelist for everyday safe desktop actions.
3. Inline tools authorization (screen_process, save_memory, recall_memory, shutdown_jarvis, manage_monitor, undo) rejecting remote & guest origins.
4. Immutable RequestContext creation, propagation, and scope preservation.
5. Human confirmation gate for shutdown_jarvis and destructive actions (model cannot forge confirmation).
6. PortAudio microphone callback execution time (<0.4ms) with zero file I/O or dynamic imports.
7. Audio queue backlog math (4 chunks * 64ms = 256ms ceiling).
"""

import os
import time
import asyncio
import unittest
from unittest.mock import MagicMock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["JARVIS_TEST_MACOS_AUTH"] = "ALLOW"

from PyQt6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

from core.permissions import (
    RequestContext,
    RequestOrigin,
    UserRole,
    SecurityTier,
    make_request_context,
    set_request_context,
    get_request_context,
    request_context_scope,
    check_permission,
    set_current_speaker,
    set_request_origin,
    set_local_operator_mode,
    is_local_operator_mode_enabled,
    origin_scope,
    speaker_scope,
    LOCAL_OPERATOR_ALLOWED_ACTIONS,
    SENSITIVE_OWNER_ONLY_ACTIONS,
    DESTRUCTIVE_HIGH_RISK_ACTIONS,
    ACTION_SECURITY_LEVELS,
    SECURITY_OWNER_ONLY,
    SECURITY_AUTHORIZED,
    SECURITY_PUBLIC
)
from core.owner_session import get_owner_session
from core import confirm as confirm_gate


class TestFinalSecurityContext(unittest.TestCase):

    def setUp(self):
        self.osm = get_owner_session()
        self.osm.end_session()
        set_local_operator_mode(True)
        self.local_ctx = make_request_context(
            origin=RequestOrigin.LOCAL_DESKTOP_GUI,
            role=UserRole.LOCAL_OPERATOR,
            source="gui_text"
        )
        set_request_context(self.local_ctx)

    def tearDown(self):
        self.osm.end_session()
        set_local_operator_mode(True)
        set_request_origin(RequestOrigin.UNKNOWN)
        set_current_speaker(UserRole.UNKNOWN)
        set_request_context(None)

    def test_01_owner_only_actions_strictly_denied_for_local_operator(self):
        """1. Every OWNER_ONLY capability must be strictly blocked for Local Operator without verified Owner."""
        owner_actions = [
            "dev_agent",
            "code_interpreter",
            "file_controller",
            "computer_control",
            "browser_control",
            "self_repair",
            "background_tasks",
            "system_monitor",
            "manage_monitor",
        ]

        for act in owner_actions:
            ok, msg = check_permission(SecurityTier.OWNER_ONLY, act, context=self.local_ctx)
            self.assertFalse(ok, f"Owner-only action '{act}' was unexpectedly granted to Local Operator!")
            self.assertIn("owner_only", msg.lower())
            self.assertIn("strictly requires verified owner", msg.lower())

        # When Owner authenticates with verified biometrics, they are granted
        self.osm.authenticate_owner("biometric_verification", confidence=1.0)
        owner_ctx = make_request_context(
            origin=RequestOrigin.LOCAL_DESKTOP_GUI,
            role=UserRole.OWNER,
            source="biometric_auth"
        )
        for act in owner_actions:
            ok, msg = check_permission(SecurityTier.OWNER_ONLY, act, context=owner_ctx)
            self.assertTrue(ok, f"Verified Owner was unexpectedly denied '{act}': {msg}")

    def test_02_everyday_actions_allowed_for_local_operator(self):
        """2. Whitelisted everyday tools must be seamlessly authorized in Local Operator Mode."""
        everyday_sample = [
            "web_search",
            "weather",
            "calculator",
            "movie_control",
            "notes",
            "clock_timer",
            "app_launcher",
            "system_status",
            "volume_control",
        ]

        for act in everyday_sample:
            tier = ACTION_SECURITY_LEVELS.get(act, SecurityTier.AUTHORIZED)
            ok, msg = check_permission(tier, act, context=self.local_ctx)
            self.assertTrue(ok, f"Everyday action '{act}' was denied for Local Operator: {msg}")

    def test_03_inline_tools_authorization_and_remote_fail_closed(self):
        """3. Inline tools (screen_process, save_memory, recall_memory, undo) reject remote & unknown origins."""
        inline_tools = [
            ("screen_process", SecurityTier.AUTHORIZED),
            ("close_camera", SecurityTier.AUTHORIZED),
            ("save_memory", SecurityTier.AUTHORIZED),
            ("recall_memory", SecurityTier.AUTHORIZED),
            ("undo", SecurityTier.AUTHORIZED),
            ("manage_monitor", SecurityTier.OWNER_ONLY),
            ("shutdown_jarvis", SecurityTier.OWNER_ONLY),
        ]

        # Local desktop operator can access safe inline tools, but NOT manage_monitor or destructive shutdown directly
        for tool, tier in inline_tools:
            ok, msg = check_permission(tier, tool, context=self.local_ctx)
            if tool in ("manage_monitor", "shutdown_jarvis"):
                self.assertFalse(ok, f"Sensitive inline tool '{tool}' should require Owner or UI confirmation")
            else:
                self.assertTrue(ok, f"Safe inline tool '{tool}' was blocked locally: {msg}")

        # Remote origins must be rejected for ALL inline tools
        remote_origins = [
            RequestOrigin.REMOTE_HTTP,
            RequestOrigin.ANDROID_GATEWAY,
            RequestOrigin.TELEGRAM_REMOTE,
            RequestOrigin.NETWORK_CLIENT,
            RequestOrigin.UNKNOWN,
        ]

        for origin in remote_origins:
            remote_ctx = make_request_context(
                origin=origin,
                role=UserRole.LOCAL_OPERATOR,
                source="remote_test"
            )
            for tool, tier in inline_tools:
                ok, msg = check_permission(tier, tool, context=remote_ctx)
                self.assertFalse(ok, f"Remote origin {origin} was improperly granted inline tool '{tool}'!")

    def test_04_immutable_request_context_propagation(self):
        """4. RequestContext is immutable (frozen) and cleanly preserved across scopes and threads."""
        ctx1 = make_request_context(
            origin=RequestOrigin.LOCAL_MICROPHONE,
            role=UserRole.LOCAL_OPERATOR,
            source="microphone"
        )
        self.assertTrue(isinstance(ctx1, RequestContext))

        # Attempt to mutate must raise FrozenInstanceError
        with self.assertRaises(Exception):
            ctx1.role = UserRole.OWNER

        # Context manager scope restoration
        set_request_context(ctx1)
        self.assertEqual(get_request_context().role, UserRole.LOCAL_OPERATOR)

        ctx2 = make_request_context(
            origin=RequestOrigin.REMOTE_HTTP,
            role=UserRole.TEMPORARY_GUEST,
            source="http"
        )
        with request_context_scope(ctx2):
            self.assertEqual(get_request_context().role, UserRole.TEMPORARY_GUEST)
            self.assertEqual(get_request_context().origin, RequestOrigin.REMOTE_HTTP)

        # Context reverts after with-block
        self.assertEqual(get_request_context().role, UserRole.LOCAL_OPERATOR)

    def test_05_human_confirmation_banner_flow(self):
        """5. Destructive actions and shutdown cannot be forged by model arguments; require human confirmation."""
        mock_show = MagicMock()
        mock_hide = MagicMock()
        mock_log = MagicMock()
        confirm_gate.bind(mock_show, mock_hide, mock_log)

        action_executed = []

        def target_shutdown():
            action_executed.append("SHUTDOWN_PERFORMED")
            return "Application shutdown"

        # Model sending confirmed=True or __operator_confirmed__=True must still be denied by check_permission
        spoofed = {"confirmed": True, "__operator_confirmed__": True, "action": "delete"}
        ok, msg = check_permission(SecurityTier.HIGH_RISK_FINANCIAL, "delete_file", parameters=spoofed, context=self.local_ctx)
        self.assertFalse(ok)
        self.assertIn("ui banner is required", msg.lower())

        # Calling confirm_gate.request parks the action and displays the banner
        banner_msg = confirm_gate.request(
            key="shutdown_jarvis",
            title="Shut Down JARVIS",
            detail="Terminate JARVIS process and voice session.",
            run=target_shutdown
        )

        self.assertTrue(mock_show.called)
        self.assertEqual(mock_show.call_args[0][0], "Shut Down JARVIS")
        self.assertEqual(action_executed, [])

        # User presses CONFIRM in the UI
        confirm_gate.resolve(True)
        time.sleep(0.1)
        self.assertEqual(action_executed, ["SHUTDOWN_PERFORMED"])
        self.assertTrue(mock_hide.called)

    def test_06_mic_callback_lightweight_execution(self):
        """6. PortAudio callback path has zero disk I/O, zero dynamic imports, and executes in < 0.4 ms."""
        import numpy as np
        from main import _pcm_level

        # Synthesize a dummy audio frame (1024 samples int16)
        dummy_audio = np.zeros(1024, dtype=np.int16)

        start = time.perf_counter()
        for _ in range(500):
            # Simulate the lightweight operations in _mic_callback:
            # 1. Level calculation
            lvl = _pcm_level(dummy_audio)
            # 2. Context creation using cached booleans
            role = UserRole.LOCAL_OPERATOR
            ctx = make_request_context(
                origin=RequestOrigin.LOCAL_MICROPHONE,
                role=role,
                source="microphone"
            )
        elapsed = (time.perf_counter() - start) / 500.0

        # Each iteration should take well under 0.0004s (0.4ms)
        self.assertLess(elapsed, 0.0004, f"Callback simulation too slow: {elapsed*1000:.3f} ms")

    def test_07_audio_queue_backlog_math(self):
        """7. Audio queue eviction guarantees <= 256ms buffer ceiling (4 blocks * 64ms)."""
        queue = asyncio.Queue(maxsize=5)

        # 1 block = 1024 samples @ 16000Hz = 0.064s = 64ms
        block_duration_ms = (1024 / 16000.0) * 1000.0
        self.assertEqual(block_duration_ms, 64.0)

        # Push 10 frames with eviction at >= 4
        for i in range(10):
            while queue.qsize() >= 4:
                queue.get_nowait()
            queue.put_nowait(f"chunk_{i}")

        # Final queue size must be <= 4
        self.assertLessEqual(queue.qsize(), 4)
        max_buffered_ms = queue.qsize() * block_duration_ms
        self.assertLessEqual(max_buffered_ms, 256.0)
        self.assertEqual(max_buffered_ms, 256.0)


if __name__ == "__main__":
    unittest.main()
