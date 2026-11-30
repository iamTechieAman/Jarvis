import unittest
from unittest.mock import patch

import core.permissions as permissions


class _InactiveOwnerSession:
    def is_owner_session_active(self):
        return False


class _ActiveOwnerSession:
    def is_owner_session_active(self):
        return True


class TestLocalOperatorPermissions(unittest.TestCase):
    def setUp(self):
        self._previous_role = permissions.get_current_speaker()

    def tearDown(self):
        permissions.set_current_speaker(self._previous_role)

    def test_local_operator_can_use_authorized_tools(self):
        permissions.set_current_speaker(permissions.UserRole.LOCAL_OPERATOR)
        allowed, _ = permissions.check_permission(
            permissions.SecurityTier.AUTHORIZED, "plugin_document_studio"
        )
        self.assertTrue(allowed)

    def test_local_operator_can_use_scoped_rea_and_coding_tools(self):
        permissions.set_current_speaker(permissions.UserRole.LOCAL_OPERATOR)
        for action in ("rea_tool", "dev_agent", "autonomous_code_agent", "screen_process"):
            with self.subTest(action=action):
                allowed, reason = permissions.check_permission(action)
                self.assertTrue(allowed, reason)

    def test_local_operator_cannot_use_remote_or_high_risk_tools(self):
        permissions.set_current_speaker(permissions.UserRole.LOCAL_OPERATOR)
        blocked = (
            "send_message", "telegram_remote", "browser_control",
            "computer_control", "shutdown_jarvis", "ai_trading",
        )
        for action in blocked:
            with self.subTest(action=action):
                allowed, _ = permissions.check_permission(action)
                self.assertFalse(allowed)

    def test_local_operator_browser_read_actions_are_scoped(self):
        permissions.set_current_speaker(permissions.UserRole.LOCAL_OPERATOR)
        for action in ("go_to", "search", "browse", "deep_scan", "get_text", "get_url"):
            with self.subTest(action=action):
                allowed, _ = permissions.check_permission(
                    "browser_control", parameters={"action": action}
                )
                self.assertTrue(allowed)
        for action in ("click", "smart_click", "type", "smart_type", "fill_form", "press", "close_all", "inspect"):
            with self.subTest(action=action):
                allowed, _ = permissions.check_permission(
                    "browser_control", parameters={"action": action}
                )
                self.assertFalse(allowed)
        for flags in ({"action": "go_to", "inspect": True}, {"action": "search", "check": True}, {"action": "go_to", "autonomous": True}):
            with self.subTest(flags=flags):
                allowed, _ = permissions.check_permission("browser_control", parameters=flags)
                self.assertFalse(allowed)

    def test_unknown_action_fails_closed(self):
        permissions.set_current_speaker(permissions.UserRole.LOCAL_OPERATOR)
        allowed, _ = permissions.check_permission("new_unregistered_tool")
        self.assertFalse(allowed)

    def test_remote_guest_can_use_only_public_capabilities(self):
        permissions.set_current_speaker(permissions.UserRole.TEMPORARY_GUEST)
        public_ok, _ = permissions.check_permission("web_search")
        private_ok, _ = permissions.check_permission("rea_tool")
        authorized_ok, _ = permissions.check_permission("document_studio")
        self.assertTrue(public_ok)
        self.assertFalse(private_ok)
        self.assertFalse(authorized_ok)

    def test_plugin_security_tiers_are_explicit_and_unknown_plugins_fail_closed(self):
        permissions.set_current_speaker(permissions.UserRole.LOCAL_OPERATOR)
        self.assertEqual(
            permissions.PLUGIN_SECURITY_LEVELS["telegram_remote"],
            permissions.SECURITY_OWNER_ONLY,
        )
        self.assertEqual(
            permissions.PLUGIN_SECURITY_LEVELS.get("unreviewed_plugin", permissions.SECURITY_OWNER_ONLY),
            permissions.SECURITY_OWNER_ONLY,
        )
        remote_ok, _ = permissions.check_permission(
            permissions.PLUGIN_SECURITY_LEVELS["telegram_remote"], "plugin_telegram_remote"
        )
        local_ok, _ = permissions.check_permission(
            permissions.PLUGIN_SECURITY_LEVELS["smart_lights"], "plugin_smart_lights"
        )
        self.assertFalse(remote_ok)
        self.assertTrue(local_ok)

    def test_default_local_role_reflects_reversible_mode(self):
        with patch.object(permissions, "LOCAL_OPERATOR_MODE", True):
            self.assertEqual(permissions.get_default_local_role(), permissions.UserRole.LOCAL_OPERATOR)
        with patch.object(permissions, "LOCAL_OPERATOR_MODE", False):
            with patch("core.owner_session.get_owner_session", return_value=_InactiveOwnerSession()):
                self.assertEqual(permissions.get_default_local_role(), permissions.UserRole.UNKNOWN)

    def test_owner_role_without_active_session_is_not_owner(self):
        permissions.set_current_speaker(permissions.UserRole.OWNER)
        with patch("core.owner_session.get_owner_session", return_value=_InactiveOwnerSession()):
            allowed, _ = permissions.check_permission("dev_agent")
        self.assertFalse(allowed)

    def test_owner_role_with_active_session_is_allowed(self):
        permissions.set_current_speaker(permissions.UserRole.OWNER)
        with patch("core.owner_session.get_owner_session", return_value=_ActiveOwnerSession()):
            allowed, _ = permissions.check_permission("dev_agent")
        self.assertTrue(allowed)


if __name__ == "__main__":
    unittest.main()
