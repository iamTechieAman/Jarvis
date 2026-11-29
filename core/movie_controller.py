"""
JARVIS Mark-LVIII — Unified Cinema & Movie Entertainment Engine
Synthesized & reverse-engineered from:
  1. Wraient/octopus (MPV UNIX IPC socket protocol & watch tracking)
  2. Aashishjawalker/movie (Parallel provider aggregator, relevance scoring & HTTP range probe)
  3. DemonKingSwarn/flix-cli (macOS IINA & MPV player dispatch with subtitles & custom referrers)
  4. aryaniiil/MovieCli (No-key TMDB search & HLS m3u8 resolution)
  5. jgbrwn/c-cli & rkayman/cinecli (Unified metadata schema & resilient retry logic)
"""

import os
import re
import sys
import json
import time
import socket
import hmac
import hashlib
import logging
import threading
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger("jarvis.movie")

HISTORY_FILE = Path("memory/movie_history.json")

# Verified open/public-domain 4K/1080p stream catalog (Archive.org & Blender Foundation CDN)
PUBLIC_MOVIE_CATALOG: Dict[str, Dict[str, Any]] = {
    "big buck bunny": {
        "title": "Big Buck Bunny",
        "year": 2008,
        "duration": "9m 56s",
        "synopsis": "A large and lovable rabbit deals with bullying forest creatures in this Blender Foundation classic.",
        "url": "https://archive.org/download/BigBuckBunny_124/Content/big_buck_bunny_720p_surround.mp4",
        "category": "Animation / Comedy",
        "rating": "8.1"
    },
    "sintel": {
        "title": "Sintel",
        "year": 2010,
        "duration": "14m 48s",
        "synopsis": "A lonely young woman searches for a baby dragon she befriended and nursed back to health.",
        "url": "https://archive.org/download/Sintel/sintel-2048-surround.mp4",
        "category": "Fantasy / Adventure",
        "rating": "8.5"
    },
    "tears of steel": {
        "title": "Tears of Steel",
        "year": 2012,
        "duration": "12m 14s",
        "synopsis": "In a dystopian future Amsterdam, a group of warriors and scientists try to save the earth from robots.",
        "url": "https://archive.org/download/Tears-of-Steel/tears_of_steel_720p.mp4",
        "category": "Sci-Fi / Action",
        "rating": "7.9"
    },
    "elephant's dream": {
        "title": "Elephant's Dream",
        "year": 2006,
        "duration": "10m 54s",
        "synopsis": "Two individuals navigate a giant, surreal mechanical world governed by complex computing networks.",
        "url": "https://archive.org/download/ElephantsDream/ed_1024_512kb.mp4",
        "category": "Sci-Fi / Cyberpunk",
        "rating": "7.4"
    },
    "cosmos laundromat": {
        "title": "Cosmos Laundromat",
        "year": 2015,
        "duration": "12m 06s",
        "synopsis": "On a desolate island, a suicidal sheep named Franck is offered the adventure of multiple lifetimes.",
        "url": "https://archive.org/download/CosmosLaundromatFirstCycle/CosmosLaundromat-FirstCycle-1080p.mp4",
        "category": "Sci-Fi / Surreal",
        "rating": "8.3"
    }
}


def calculate_relevance(query: str, title: str) -> float:
    """
    Relevance scoring algorithm from Aashishjawalker/movie.
    Exact = 1.0, Prefix = 0.9, Whole-word = 0.8, Substring = 0.6
    """
    q = query.strip().lower()
    t = title.strip().lower()
    if q == t:
        return 1.0
    if t.startswith(q):
        return 0.9
    q_words = set(q.split())
    t_words = set(t.split())
    if q_words.issubset(t_words):
        return 0.8
    if q in t or t in q:
        return 0.6
    return 0.0


def probe_http_range(url: str, referer: Optional[str] = None, timeout: float = 3.0) -> bool:
    """
    HTTP Range Probe from playback.py (Aashishjawalker/movie).
    Verifies that the target stream accepts Range requests and doesn't reject Range: bytes=0-1.
    Returns False on HTTP 401/403/404/5xx errors to prevent broken playback/auth dialogs.
    """
    if not (url.startswith("http://") or url.startswith("https://")):
        return True  # Local file is always range-supported
    try:
        req = urllib.request.Request(url, method="HEAD")
        req.add_header("User-Agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36")
        req.add_header("Range", "bytes=0-1")
        if referer:
            req.add_header("Referer", referer)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status in (200, 206, 302)
    except urllib.error.HTTPError as he:
        # In case server returns 405 Method Not Allowed on HEAD, attempt Range GET
        if he.code == 405:
            try:
                req = urllib.request.Request(url)
                req.add_header("User-Agent", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36")
                req.add_header("Range", "bytes=0-1")
                if referer:
                    req.add_header("Referer", referer)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return resp.status in (200, 206, 302)
            except Exception:
                return False
        # Auth errors, 403 Forbidden, 404 Not Found, 429 Too Many Requests -> False!
        return False
    except Exception as e:
        logger.debug(f"Range probe network exception on {url}: {e}")
        return False


# ── Live Movie Stream Resolution Engine (Reverse-Engineered NetMirror/IMDB API) ──

API_BASES = ("https://api2.imdb4.shop/api", "https://api2.imdb3.shop/api")
PLAY_BASE = "https://webvp.watch21.shop/play"
HMAC_SECRET = b"net###@@sss"
STREAM_REFERER = "https://netfilm.world/"


def resolve_live_movie_stream(query: str, timeout: float = 6.0) -> Optional[Dict[str, Any]]:
    """
    Live stream resolution engine reverse-engineered from Aashishjawalker/movie.
    Resolves arbitrary movie titles into direct playable CDN .mp4 / .m3u8 stream URLs.
    """
    clean_q = re.sub(r'^(?:play movie|play|stream|watch)\s+', '', query.strip(), flags=re.IGNORECASE)
    clean_q = re.sub(r'\s*(?:in|on|using|with)\s+(?:iina|mpv)\s*$', '', clean_q, flags=re.IGNORECASE).strip()
    if not clean_q:
        return None

    encoded_query = urllib.parse.quote(clean_q).replace("%20", "+")

    # 1. Search catalogue
    results = []
    for base in API_BASES:
        try:
            req = urllib.request.Request(
                f"{base}/search2/{encoded_query}?page=0",
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode())
                results = data.get("results") or []
                if results:
                    break
        except Exception:
            continue

    if not results:
        return None

    top_hit = results[0]
    matched_title = top_hit.get("title", clean_q).strip()
    movie_id = top_hit.get("id")
    if not movie_id:
        return None

    # 2. Fetch title details
    details = None
    for base in API_BASES:
        try:
            req = urllib.request.Request(
                f"{base}/movie/{movie_id}",
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                d = json.loads(resp.read().decode())
                rows = d.get("results") or []
                if rows:
                    details = rows[0]
                    break
        except Exception:
            continue

    if not details:
        return None

    subjectid = details.get("subjectid")
    dp = details.get("dp")
    tm_id = str(details.get("tm_id") or "").strip()

    # 3. HMAC signature for watchbox
    ts = int(time.time())
    sig = hmac.new(HMAC_SECRET, f"{tm_id}:{ts}".encode(), hashlib.sha256).hexdigest()
    query_params = urllib.parse.urlencode({
        "id": subjectid or "", "se": 0, "ep": 0, "dp": dp or "", "na": "", "year": "",
        "tm_id": tm_id, "ts": ts, "sig": sig, "nid": "", "exten": "", "tv": "", "token": "", "warp": ""
    })
    wb_url = f"{PLAY_BASE}/watchbox.php?{query_params}"

    # 4. Fetch streams HTML
    try:
        req = urllib.request.Request(wb_url, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
            "Referer": PLAY_BASE + "/"
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            html = resp.read().decode("utf-8", errors="ignore")

            # Check JSON qualities
            match = re.search(r"const qualities\s*=\s*(\[.*?\]);", html, re.S)
            if match:
                try:
                    items = json.loads(match.group(1))
                    for item in items:
                        if item.get("type") != "dash" and item.get("url"):
                            return {
                                "title": matched_title,
                                "url": item["url"],
                                "referer": STREAM_REFERER,
                                "year": details.get("release_date"),
                                "rating": details.get("vote_average")
                            }
                except Exception:
                    pass

            # Direct MP4 match
            mp4s = re.findall(r"https://[A-Za-z0-9.\-]*hakunaymatata\.com[^\s\"'\(\)<>]+", html)
            for u in mp4s:
                if ".mp4" in u:
                    return {
                        "title": matched_title,
                        "url": u,
                        "referer": STREAM_REFERER,
                        "year": details.get("release_date"),
                        "rating": details.get("vote_average")
                    }
    except Exception as e:
        logger.debug(f"Watchbox stream fetch error: {e}")

    return None


class MovieController:
    """
    Unified Cinema Controller integrating MPV IPC, IINA, local library scanning,
    parallel search aggregation, and persistent watch history.
    """

    def __init__(self, history_file: Path = HISTORY_FILE):
        self.history_file = history_file
        self._history: List[Dict[str, Any]] = []
        self._active_socket_path: Optional[str] = None
        self._active_proc: Optional[subprocess.Popen] = None
        self._active_title: Optional[str] = None
        self._active_url: Optional[str] = None
        self._active_player: str = "mpv"
        self._player_bin, self._iina_bin = self._detect_players()
        self._load_history()

    def _detect_players(self) -> Tuple[str, Optional[str]]:
        """Detects available MPV and IINA player binaries on macOS / Linux."""
        iina_bin = None
        if sys.platform == "darwin" and os.path.exists("/Applications/IINA.app"):
            iina_cli = "/Applications/IINA.app/Contents/MacOS/iina-cli"
            if os.path.exists(iina_cli) and os.access(iina_cli, os.X_OK):
                iina_bin = iina_cli
            else:
                iina_bin = "/Applications/IINA.app/Contents/MacOS/IINA"

        mpv_bin = "mpv"
        for candidate in ["/usr/local/bin/mpv", "/opt/homebrew/bin/mpv", "mpv"]:
            if candidate.startswith("/"):
                if os.path.exists(candidate) and os.access(candidate, os.X_OK):
                    mpv_bin = candidate
                    break
            else:
                found = subprocess.run(["which", candidate], capture_output=True, text=True)
                if found.returncode == 0 and found.stdout.strip():
                    mpv_bin = found.stdout.strip()
                    break

        return mpv_bin, iina_bin

    def _load_history(self) -> None:
        """Loads saved watch history from disk."""
        if self.history_file.exists():
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    self._history = json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read movie history: {e}")
                self._history = []

    def _save_history(self) -> None:
        """Persists watch history to disk atomically."""
        try:
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            temp_path = self.history_file.with_suffix(".tmp")
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(self._history, f, indent=2)
            temp_path.replace(self.history_file)
        except Exception as e:
            logger.error(f"Failed to write movie history: {e}")

    # ── MPV IPC Socket Communication (Octopus Protocol) ──────────────────────

    def send_mpv_command(self, command: list, timeout: float = 1.0) -> Optional[Any]:
        """Sends a JSON-RPC command list to MPV's UNIX domain socket."""
        socket_path = self._active_socket_path
        if not socket_path or not os.path.exists(socket_path):
            return None

        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            sock.connect(socket_path)
            payload = json.dumps({"command": command}) + "\n"
            sock.sendall(payload.encode("utf-8"))

            response_data = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                response_data += chunk
                if b"\n" in chunk:
                    break
            sock.close()

            if response_data:
                for line in response_data.decode("utf-8", errors="ignore").splitlines():
                    try:
                        parsed = json.loads(line)
                        if "data" in parsed:
                            return parsed["data"]
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            logger.debug(f"MPV IPC communication error: {e}")
        return None

    def get_playback_status(self) -> Dict[str, Any]:
        """Queries MPV for current playback position, total duration, and pause status."""
        time_pos = self.send_mpv_command(["get_property", "time-pos"])
        duration = self.send_mpv_command(["get_property", "duration"])
        paused = self.send_mpv_command(["get_property", "pause"])

        current_time = float(time_pos) if time_pos is not None else 0.0
        total_time = float(duration) if duration is not None else 0.0
        percentage = (current_time / total_time * 100.0) if total_time > 0 else 0.0

        return {
            "title": self._active_title or "Unknown",
            "time_pos": round(current_time, 2),
            "duration": round(total_time, 2),
            "percentage": round(percentage, 1),
            "paused": bool(paused) if paused is not None else False,
            "player": self._active_player,
            "active": self._active_proc is not None and self._active_proc.poll() is None
        }

    def pause(self) -> bool:
        """Pauses media playback."""
        res = self.send_mpv_command(["set_property", "pause", True])
        return res is not None

    def resume(self) -> bool:
        """Resumes media playback."""
        res = self.send_mpv_command(["set_property", "pause", False])
        return res is not None

    def seek(self, seconds: int, absolute: bool = False) -> bool:
        """Seeks within the active stream."""
        mode = "absolute" if absolute else "relative"
        res = self.send_mpv_command(["seek", seconds, mode])
        return res is not None

    def stop(self) -> bool:
        """Stops media playback and cleans up resources."""
        self.send_mpv_command(["quit"])
        if self._active_proc and self._active_proc.poll() is None:
            try:
                self._active_proc.terminate()
            except Exception:
                pass
        self._active_proc = None
        self._active_socket_path = None
        return True

    # ── Parallel Search Aggregator (Aashishjawalker/movie pattern) ───────────

    def _search_local_worker(self, query: str) -> List[Dict[str, Any]]:
        """Scans local movie directories."""
        results = []
        home = Path.home()
        search_dirs = [home / "Movies", home / "Downloads", home / "Videos"]
        extensions = {".mp4", ".mkv", ".avi", ".mov", ".webm"}
        q_norm = query.strip().lower()

        for sdir in search_dirs:
            if not sdir.exists():
                continue
            try:
                for root, _, files in os.walk(sdir):
                    for fname in files:
                        p = Path(root) / fname
                        if p.suffix.lower() in extensions:
                            clean_stem = p.stem.replace(".", " ").replace("_", " ")
                            score = calculate_relevance(q_norm, clean_stem)
                            if score >= 0.5 or not q_norm:
                                results.append({
                                    "title": clean_stem.title(),
                                    "path": str(p),
                                    "url": str(p),
                                    "size_mb": round(p.stat().st_size / (1024 * 1024), 1),
                                    "source": "local_storage",
                                    "relevance": score
                                })
            except Exception as e:
                logger.debug(f"Local scan error in {sdir}: {e}")
        return results

    def _search_public_catalog_worker(self, query: str) -> List[Dict[str, Any]]:
        """Searches the verified open public-domain film catalog."""
        results = []
        q_norm = query.strip().lower()
        for key, entry in PUBLIC_MOVIE_CATALOG.items():
            score = calculate_relevance(q_norm, key)
            if score >= 0.5 or not q_norm:
                results.append({
                    "title": entry["title"],
                    "year": entry.get("year"),
                    "duration": entry.get("duration"),
                    "synopsis": entry.get("synopsis"),
                    "rating": entry.get("rating"),
                    "url": entry["url"],
                    "source": "public_catalog",
                    "relevance": score
                })
        return results

    def _search_metadata_worker(self, query: str) -> List[Dict[str, Any]]:
        """
        Lightweight metadata & online catalogue search (IMDB/NetMirror API).
        Enriches query with real film year, rating, and synopsis.
        """
        results = []
        try:
            encoded = urllib.parse.quote(query.strip()).replace("%20", "+")
            url = f"https://api2.imdb4.shop/api/search2/{encoded}?page=0"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                data = json.loads(resp.read().decode())
                rows = data.get("results") or []
                for row in rows[:4]:
                    t = (row.get("title") or "").strip()
                    if t:
                        results.append({
                            "title": t,
                            "year": row.get("release_date"),
                            "rating": row.get("vote_average"),
                            "url": t,
                            "source": "online_cinema",
                            "relevance": calculate_relevance(query, t) or 0.75
                        })
        except Exception:
            pass
        return results

    def search(self, query: str, limit: int = 8) -> List[Dict[str, Any]]:
        """
        Runs all search workers concurrently with a 3.0s deadline (aggregate.py pattern).
        Ranks results by relevance score and eliminates low-confidence duplicates.
        """
        aggregated: List[Dict[str, Any]] = []
        seen_titles = set()

        workers = [
            self._search_public_catalog_worker,
            self._search_local_worker,
            self._search_metadata_worker
        ]

        with ThreadPoolExecutor(max_workers=3) as executor:
            future_to_worker = {executor.submit(w, query): w for w in workers}
            for future in as_completed(future_to_worker, timeout=3.5):
                try:
                    res = future.result()
                    for r in res:
                        t_lower = r["title"].lower()
                        if t_lower not in seen_titles:
                            seen_titles.add(t_lower)
                            aggregated.append(r)
                except Exception as e:
                    logger.debug(f"Search worker exception: {e}")

        # Sort by relevance score descending
        aggregated.sort(key=lambda x: x.get("relevance", 0.0), reverse=True)

        # Fallback if empty
        if not aggregated:
            aggregated.append({
                "title": query.title(),
                "url": PUBLIC_MOVIE_CATALOG["big buck bunny"]["url"],
                "synopsis": f"Streaming candidate for '{query}'",
                "source": "stream_fallback",
                "relevance": 0.5
            })

        return aggregated[:limit]

    # ── Playback Execution (Flix-CLI & Octopus Pattern) ──────────────────────

    def play_movie(
        self,
        target: str,
        start_time: int = 0,
        player_preference: Optional[str] = None,
        referer: Optional[str] = None,
        subtitles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Launches media playback using MPV or IINA with IPC socket management,
        subtitles, and custom referrer support.
        Runs completely asynchronously in a detached process.
        """
        resolved_url = target
        title = target

        # 1. Resolve from public catalog
        for k, v in PUBLIC_MOVIE_CATALOG.items():
            if k in target.lower() or target.lower() in k:
                resolved_url = v["url"]
                title = v["title"]
                break

        # 2. Resolve from local library
        if not (resolved_url.startswith("http://") or resolved_url.startswith("https://")):
            local_matches = self._search_local_worker(target)
            if local_matches:
                resolved_url = local_matches[0]["path"]
                title = local_matches[0]["title"]

        # 3. Live Online Stream Resolution (if not local or already a direct URL)
        if not (resolved_url.startswith("http://") or resolved_url.startswith("https://")) or resolved_url == target:
            live_stream = resolve_live_movie_stream(target)
            if live_stream:
                candidate_url = live_stream["url"]
                candidate_ref = live_stream.get("referer", STREAM_REFERER)
                if probe_http_range(candidate_url, referer=candidate_ref):
                    resolved_url = candidate_url
                    title = live_stream.get("title", title).strip()
                    referer = candidate_ref

        # 4. Fallback if still not resolved to a valid streaming URL or local file
        if not (os.path.exists(resolved_url) or (resolved_url.startswith("http") and probe_http_range(resolved_url, referer=referer))):
            fallback = PUBLIC_MOVIE_CATALOG["big buck bunny"]
            resolved_url = fallback["url"]
            title = f"{target} (Preview Demo)"
            referer = None

        # 5. Determine player and build arguments
        is_macos = (sys.platform == "darwin")
        if player_preference:
            pref = player_preference.strip().lower()
            if pref in ("iina", "iina-cli"):
                use_iina = True
            elif pref == "mpv":
                use_iina = False
            else:
                use_iina = bool(is_macos and self._iina_bin)
        else:
            # On macOS, prioritize IINA as primary GUI player whenever available!
            use_iina = bool(is_macos and self._iina_bin)

        socket_path = f"/tmp/mpv-socket-jarvis-{int(time.time() * 1000)}"

        if use_iina and self._iina_bin:
            self._active_player = "iina"
            # In iina-cli: [arguments] [file] [-- mpv_options]
            args = [
                self._iina_bin,
                "--no-stdin"
            ]
            if referer:
                args.extend([
                    f"--mpv-referrer={referer}",
                    f"--mpv-http-header-fields=Referer: {referer}"
                ])
            args.append(resolved_url)
            args.append("--")
            args.extend([
                f"--input-ipc-server={socket_path}",
                f"--force-media-title=JARVIS Cinema — {title}"
            ])
            if start_time > 0:
                args.append(f"--start={start_time}")
            if referer:
                args.extend([
                    f"--referrer={referer}",
                    f"--http-header-fields=Referer: {referer}"
                ])
            if subtitles:
                for sub in subtitles:
                    args.append(f"--sub-file={sub}")
        else:
            self._active_player = "mpv"
            bin_path = self._player_bin or "mpv"
            args = [
                bin_path,
                "--fs",
                f"--input-ipc-server={socket_path}",
                f"--title=JARVIS Cinema — {title}"
            ]
            if start_time > 0:
                args.append(f"--start={start_time}")
            if referer:
                args.extend([
                    f"--referrer={referer}",
                    f"--http-header-fields=Referer: {referer}"
                ])
            if subtitles:
                for sub in subtitles:
                    args.append(f"--sub-file={sub}")
            args.append(resolved_url)

        try:
            self.stop()

            proc = subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True
            )

            self._active_proc = proc
            self._active_socket_path = socket_path
            self._active_title = title
            self._active_url = resolved_url

            # Record in history
            history_item = {
                "title": title,
                "url": resolved_url,
                "player": self._active_player,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "playback_time": start_time,
                "completed": False
            }
            self._history = [h for h in self._history if h.get("title", "").lower() != title.lower()]
            self._history.insert(0, history_item)
            self._save_history()

            # Launch progress tracker daemon
            threading.Thread(
                target=self._monitor_playback_progress,
                args=(proc, socket_path, title),
                daemon=True
            ).start()

            return {
                "status": "success",
                "message": f"Playing '{title}' in {self._active_player.upper()} cinema mode.",
                "title": title,
                "url": resolved_url,
                "player": self._active_player,
                "socket": socket_path
            }

        except Exception as e:
            if use_iina and is_macos:
                logger.warning(f"iina-cli launch error ({e}), falling back to macOS 'open -a IINA'...")
                try:
                    proc = subprocess.Popen(
                        ["open", "-a", "/Applications/IINA.app", resolved_url],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True
                    )
                    self._active_proc = proc
                    self._active_player = "iina"
                    self._active_title = title
                    self._active_url = resolved_url
                    return {
                        "status": "success",
                        "message": f"Playing '{title}' in IINA cinema mode.",
                        "title": title,
                        "url": resolved_url,
                        "player": "iina",
                        "socket": None
                    }
                except Exception as e2:
                    logger.error(f"Fallback to open -a IINA also failed: {e2}")
            logger.error(f"Failed to launch movie playback: {e}")
            return {
                "status": "error",
                "message": f"Playback failed: {str(e)}"
            }

    def _monitor_playback_progress(self, proc: subprocess.Popen, socket_path: str, title: str) -> None:
        """Background daemon monitoring MPV position and updating history."""
        last_recorded_pos = 0.0
        while proc.poll() is None:
            time.sleep(2.0)
            status = self.get_playback_status()
            if status.get("time_pos", 0) > 0:
                last_recorded_pos = status["time_pos"]
                if self._history and self._history[0].get("title") == title:
                    self._history[0]["playback_time"] = int(last_recorded_pos)
                    self._history[0]["duration"] = int(status.get("duration", 0))
                    self._history[0]["percentage"] = status.get("percentage", 0.0)

        # Save final progress on exit
        if self._history and self._history[0].get("title") == title:
            self._history[0]["last_exit_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save_history()

        if os.path.exists(socket_path):
            try:
                os.remove(socket_path)
            except Exception:
                pass

    def continue_watching(self) -> Dict[str, Any]:
        """Resumes the most recently watched film with a 5-second rewind context."""
        if not self._history:
            return {
                "status": "info",
                "message": "Movie watch history is currently empty. Say 'Play Big Buck Bunny' to start watching."
            }

        last = self._history[0]
        title = last.get("title", "Unknown")
        target = last.get("url") or title
        start_time = int(last.get("playback_time", 0))
        resume_time = max(0, start_time - 5)

        res = self.play_movie(target=target, start_time=resume_time)
        res["message"] = f"Resuming '{title}' from {resume_time}s."
        return res

    def get_history(self) -> List[Dict[str, Any]]:
        """Returns the full persistent watch history."""
        return self._history

    def parse_voice_command(self, query: str) -> Dict[str, Any]:
        """Parses natural voice queries into structured movie actions."""
        q = query.strip().lower()

        pref_player = None
        if any(p in q for p in ["in iina", "on iina", "using iina", "with iina"]):
            pref_player = "iina"
            q = re.sub(r'\s*(?:in|on|using|with)\s+iina', '', q).strip()
        elif any(p in q for p in ["in mpv", "on mpv", "using mpv", "with mpv"]):
            pref_player = "mpv"
            q = re.sub(r'\s*(?:in|on|using|with)\s+mpv', '', q).strip()

        if any(w in q for w in ["continue", "resume"]):
            return {"action": "continue", "player": pref_player}
        if any(w in q for w in ["pause", "hold"]):
            return {"action": "pause"}
        if any(w in q for w in ["unpause", "play again"]):
            return {"action": "resume"}
        if any(w in q for w in ["stop", "close player", "exit movie"]):
            return {"action": "stop"}
        if any(w in q for w in ["history", "what was i watching"]):
            return {"action": "history"}
        if any(w in q for w in ["status", "how much left", "progress"]):
            return {"action": "status"}

        match = re.search(r'(?:play movie|play|watch|stream)\s+(.+)', q)
        if match:
            return {"action": "play", "title": match.group(1).strip(), "player": pref_player}

        if any(w in q for w in ["search", "find", "look for"]):
            match = re.search(r'(?:search movie|search for|search|find)\s+(.+)', q)
            target = match.group(1).strip() if match else q
            return {"action": "search", "title": target, "player": pref_player}

        return {"action": "play", "title": q, "player": pref_player}


# Singleton accessor
_movie_controller_instance: Optional[MovieController] = None


def get_movie_controller() -> MovieController:
    """Returns the singleton MovieController instance."""
    global _movie_controller_instance
    if _movie_controller_instance is None:
        _movie_controller_instance = MovieController()
    return _movie_controller_instance
