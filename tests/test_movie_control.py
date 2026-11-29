"""
tests/test_movie_control.py — Unit and integration tests for JARVIS Movie Controller
and movie_control action (reverse engineered from Octopus architecture).
"""

import os
import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.movie_controller import MovieController, get_movie_controller, PUBLIC_MOVIE_CATALOG
from actions.movie_control import movie_control_handler, TOOL
from core.permissions import check_permission, SecurityTier, UserRole, RequestOrigin, set_request_origin


class TestMovieControl(unittest.TestCase):
    """Test suite for movie controller and action handler."""

    def setUp(self):
        self.test_history_file = Path("memory/test_movie_history.json")
        if self.test_history_file.exists():
            self.test_history_file.unlink()
        self.controller = MovieController(history_file=self.test_history_file)

    def tearDown(self):
        if self.test_history_file.exists():
            self.test_history_file.unlink()

    def test_01_tool_structure(self):
        """Validates that TOOL structure matches JARVIS action requirements."""
        self.assertEqual(TOOL["name"], "movie_control")
        self.assertIn("description", TOOL)
        self.assertEqual(TOOL["parameters"]["type"], "OBJECT")
        self.assertTrue(callable(TOOL["handler"]))

    def test_02_voice_command_parsing(self):
        """Verifies natural voice query parsing into movie actions."""
        # Play command
        p1 = self.controller.parse_voice_command("play movie Inception")
        self.assertEqual(p1["action"], "play")
        self.assertEqual(p1["title"], "inception")

        # Stream command
        p2 = self.controller.parse_voice_command("stream Big Buck Bunny")
        self.assertEqual(p2["action"], "play")
        self.assertEqual(p2["title"], "big buck bunny")

        # Control commands
        self.assertEqual(self.controller.parse_voice_command("pause")["action"], "pause")
        self.assertEqual(self.controller.parse_voice_command("resume movie")["action"], "continue")
        self.assertEqual(self.controller.parse_voice_command("what was i watching")["action"], "history")
        self.assertEqual(self.controller.parse_voice_command("playback progress")["action"], "status")

    def test_03_search_public_catalog(self):
        """Verifies search against verified open/public movie catalog."""
        results = self.controller.search("Big Buck Bunny")
        self.assertTrue(len(results) > 0)
        top = results[0]
        self.assertEqual(top["title"], "Big Buck Bunny")
        self.assertIn("http", top["url"])
        self.assertEqual(top["source"], "public_catalog")

    def test_04_search_fallback(self):
        """Verifies intelligent search fallback for arbitrary movie titles."""
        results = self.controller.search("Interstellar Space Odyssey")
        self.assertTrue(len(results) > 0)
        self.assertIn("Interstellar", results[0]["title"])

    @patch("subprocess.Popen")
    def test_05_play_movie_asynchronous(self, mock_popen):
        """Verifies asynchronous MPV launch with IPC socket arguments."""
        mock_proc = MagicMock()
        mock_proc.pid = 9999
        mock_proc.poll.return_value = None
        mock_popen.return_value = mock_proc

        res = self.controller.play_movie(target="Sintel", start_time=10)
        self.assertEqual(res["status"], "success")
        self.assertIn("Sintel", res["title"])

        # Verify MPV arguments contain IPC socket
        mock_popen.assert_called_once()
        args = mock_popen.call_args[0][0]
        self.assertTrue(any("--input-ipc-server=" in arg for arg in args))
        self.assertTrue(any("--start=10" in arg for arg in args))

        # Check history update
        history = self.controller.get_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["title"], "Sintel")

    def test_06_action_handler_search(self):
        """Verifies action handler search execution and player logging."""
        player = MagicMock()
        res = movie_control_handler({"action": "search", "title": "Sintel"}, player=player)
        self.assertIn("Sintel", res)
        player.write_log.assert_called_once()
        player.show_content.assert_called_once()

    @patch("core.movie_controller.MovieController.get_history", return_value=[])
    def test_07_action_handler_history_empty(self, mock_hist):
        """Verifies empty history response."""
        res = movie_control_handler({"action": "history"})
        self.assertIn("empty", res.lower())

    @patch("core.movie_controller.MovieController.play_movie")
    def test_08_action_handler_play(self, mock_play):
        """Verifies action handler play dispatch."""
        mock_play.return_value = {
            "status": "success",
            "title": "Big Buck Bunny",
            "message": "Playing movie 'Big Buck Bunny'."
        }
        player = MagicMock()
        res = movie_control_handler({"query": "play movie Big Buck Bunny"}, player=player)
        self.assertIn("Big Buck Bunny", res)
        player.write_log.assert_called_once()

    def test_09_permission_check_local_operator(self):
        """Verifies movie_control is permitted for LOCAL_OPERATOR without biometrics."""
        set_request_origin(RequestOrigin.LOCAL_DESKTOP_GUI)
        allowed, reason = check_permission(
            SecurityTier.PUBLIC,
            "movie_control"
        )
        self.assertTrue(allowed)
        self.assertIn("public", reason.lower())

    def test_10_calculate_relevance_scoring(self):
        """Verifies relevance scoring algorithm from Aashishjawalker/movie."""
        from core.movie_controller import calculate_relevance
        self.assertEqual(calculate_relevance("sintel", "Sintel"), 1.0)
        self.assertEqual(calculate_relevance("sin", "Sintel"), 0.9)
        self.assertEqual(calculate_relevance("buck bunny", "Big Buck Bunny"), 0.8)
        self.assertEqual(calculate_relevance("tee", "Tears of Steel"), 0.6)
        self.assertEqual(calculate_relevance("matrix", "Sintel"), 0.0)

    def test_11_probe_http_range(self):
        """Verifies HTTP range probing logic from Aashishjawalker/movie playback.py."""
        from core.movie_controller import probe_http_range
        # Local paths always succeed range check
        self.assertTrue(probe_http_range("/Users/test/movie.mp4"))

    @patch("subprocess.Popen")
    def test_12_iina_player_dispatch(self, mock_popen):
        """Verifies macOS IINA argument formatting from DemonKingSwarn/flix-cli."""
        mock_proc = MagicMock()
        mock_proc.pid = 8888
        mock_proc.poll.return_value = None
        mock_popen.return_value = mock_proc

        self.controller._iina_bin = "/Applications/IINA.app/Contents/MacOS/iina-cli"
        res = self.controller.play_movie(
            target="Sintel",
            player_preference="iina",
            referer="https://example.com/stream"
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["player"], "iina")

        mock_popen.assert_called_once()
        args = mock_popen.call_args[0][0]
        self.assertTrue(any("--input-ipc-server=" in a for a in args))
        self.assertTrue(any("--force-media-title=" in a for a in args))
        self.assertTrue(any("--referrer=https://example.com/stream" in a for a in args))

    def test_13_voice_command_player_selection(self):
        """Verifies voice query player extraction for IINA and MPV."""
        p_iina = self.controller.parse_voice_command("play movie Sintel in iina")
        self.assertEqual(p_iina["player"], "iina")
        self.assertEqual(p_iina["title"], "sintel")

        p_mpv = self.controller.parse_voice_command("play Sintel in mpv")
        self.assertEqual(p_mpv["player"], "mpv")
        self.assertEqual(p_mpv["title"], "sintel")

    @patch("subprocess.Popen")
    def test_14_macos_defaults_to_iina(self, mock_popen):
        """Verifies that macOS defaults to IINA when installed without explicit preference."""
        mock_proc = MagicMock()
        mock_proc.pid = 7777
        mock_proc.poll.return_value = None
        mock_popen.return_value = mock_proc

        self.controller._iina_bin = "/Applications/IINA.app/Contents/MacOS/iina-cli"
        res = self.controller.play_movie(target="Big Buck Bunny")
        self.assertEqual(res["player"], "iina")
        self.assertIn("IINA", res["message"])

    def test_15_resolve_live_movie_stream(self):
        """Verifies live stream resolution for popular titles."""
        from core.movie_controller import resolve_live_movie_stream
        stream = resolve_live_movie_stream("Inception")
        self.assertIsNotNone(stream)
        self.assertIn(".mp4", stream["url"])
        self.assertTrue(stream["url"].startswith("http"))
        self.assertEqual(stream["referer"], "https://netfilm.world/")


if __name__ == "__main__":
    unittest.main()
