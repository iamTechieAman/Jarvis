"""
JARVIS Mark-LVIII — Movie Control Action
Integrates Octopus-style movie entertainment and MPV IPC control
into the core action registry. Thread-safe for PyQt UI via player.
"""

from typing import Dict, Any, Optional
from core.movie_controller import get_movie_controller


def movie_control_handler(parameters: Dict[str, Any], player=None, speak=None) -> str:
    """
    Executes movie and cinema entertainment commands.
    """
    controller = get_movie_controller()
    raw_query = parameters.get("query", "").strip()
    action = parameters.get("action")
    target_title = parameters.get("title", "")
    player_pref = parameters.get("player")
    referer = parameters.get("referer")
    subtitles = parameters.get("subtitles")

    # If action is not explicitly passed, infer it from voice command query
    if not action:
        parsed = controller.parse_voice_command(raw_query)
        action = parsed.get("action", "play")
        if not target_title:
            target_title = parsed.get("title", raw_query)
        if not player_pref and parsed.get("player"):
            player_pref = parsed.get("player")

    if not target_title:
        target_title = raw_query or "Big Buck Bunny"

    if action == "play":
        res = controller.play_movie(
            target=target_title,
            player_preference=player_pref,
            referer=referer,
            subtitles=subtitles
        )
        title = res.get("title", target_title)
        active_player = res.get("player", "IINA").upper()
        msg = res.get("message", f"Playing movie '{title}' in {active_player} cinema mode.")
        if player:
            player.write_log(f"🎬 Movie Cinema Play: {title} via {active_player}")
            player.show_content(
                f"Cinema: {title}",
                f"Title: {title}\nPlayer: {active_player} (IPC Active)\nStatus: Streaming..."
            )
            if hasattr(player, "show_video") and callable(player.show_video) and res.get("url"):
                player.show_video(res["url"], title)
        return msg

    elif action in ("continue", "resume_history"):
        res = controller.continue_watching()
        msg = res.get("message", "Resuming movie playback.")
        if player:
            player.write_log(f"🎬 Movie Resumed: {msg}")
            player.show_content("Cinema Resumed", msg)
        return msg

    elif action == "pause":
        success = controller.pause()
        msg = "Movie playback paused." if success else "No active movie playback to pause."
        if player:
            player.write_log("🎬 Movie: Paused")
        return msg

    elif action == "resume":
        success = controller.resume()
        msg = "Movie playback resumed." if success else "No active movie playback to resume."
        if player:
            player.write_log("🎬 Movie: Resumed")
        return msg

    elif action == "stop":
        controller.stop()
        msg = "Movie playback stopped and player closed."
        if player:
            player.write_log("🎬 Movie: Stopped")
        return msg

    elif action == "status":
        status = controller.get_playback_status()
        if status.get("active"):
            title = status.get("title", "Active Movie")
            pos = status.get("time_pos", 0)
            dur = status.get("duration", 0)
            pct = status.get("percentage", 0)
            paused = status.get("paused", False)
            state_str = "Paused" if paused else "Playing"
            msg = f"{title} is currently {state_str}: {int(pos)}s of {int(dur)}s ({pct}% watched)."
            if player:
                player.show_content("Playback Status", f"Title: {title}\nState: {state_str}\nPosition: {int(pos)}s / {int(dur)}s\nProgress: {pct}%")
            return msg
        return "No movie is currently playing."

    elif action == "history":
        history = controller.get_history()
        if not history:
            return "Your movie watch history is currently empty."
        lines = ["**Recent Movie Watch History:**"]
        for idx, item in enumerate(history[:5], start=1):
            title = item.get("title", "Unknown")
            ts = item.get("timestamp", "Recent")
            pos = item.get("playback_time", 0)
            pct = item.get("percentage", 0)
            lines.append(f"{idx}. {title} — {int(pos)}s watched ({pct}%) [{ts}]")
        content = "\n".join(lines)
        if player:
            player.write_log("🎬 Movie History retrieved")
            player.show_content("Movie Watch History", content)
        return f"You recently watched {history[0].get('title', 'a movie')}."

    elif action == "search":
        matches = controller.search(target_title)
        if not matches:
            return f"No movies found matching '{target_title}'."
        lines = [f"**Movie Search Results for '{target_title}':**"]
        for idx, m in enumerate(matches[:4], start=1):
            title = m.get("title", target_title)
            src = m.get("source", "catalog")
            desc = m.get("synopsis", "")
            lines.append(f"• **{title}** ({src})")
            if desc:
                lines.append(f"  _{desc[:90]}..._")
        lines.append("\nSay 'Play movie <title>' to begin streaming.")
        content = "\n".join(lines)
        if player:
            player.write_log(f"🎬 Movie Search: {target_title} ({len(matches)} found)")
            player.show_content(f"Movies: {target_title}", content)
        return f"Found {len(matches)} movies matching '{target_title}'. Say 'Play {matches[0].get('title')}' to start."

    else:
        # Default fallback: attempt search
        matches = controller.search(target_title)
        return f"Movie options found for '{target_title}'. Say 'Play movie {target_title}' to watch."


TOOL = {
    "name": "movie_control",
    "description": "Searches, streams, and controls movie and video playback via MPV with IPC socket management, watch history, and progress tracking.",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "query": {"type": "STRING", "description": "Movie title, query or voice command to execute."},
            "action": {"type": "STRING", "description": "Action to perform: play, search, pause, resume, stop, continue, history, status."},
            "title": {"type": "STRING", "description": "Target movie title to play or search."}
        }
    },
    "handler": movie_control_handler
}
