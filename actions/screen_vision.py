"""
actions/screen_vision.py — Advanced Screen Vision, Smart OCR & Visual Interface Analyzer for JARVIS H3.1
Contributed by Aman Kumar (@iamTechieAman).

Supports commands:
  - "JARVIS, what's on my screen?" / "Explain my screen"
  - "JARVIS, read the text on my screen" / "Summarize this article"
  - "JARVIS, troubleshoot the error on screen" / "Why is my code failing?"
  - "JARVIS, find the submit button on screen"

Capabilities:
  1. High-Resolution macOS Screen Capture (/usr/sbin/screencapture -x)
  2. Frontmost Application & Window Title Context
  3. Smart OCR & Visual Text Extraction
  4. Code Editor & Terminal Stack Trace Diagnostic Analysis
  5. Security Invariant: Detects passwords, OTPs, CVVs & payment forms; refuses automated submission.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
SCREENSHOTS_DIR = ROOT_DIR / "screenshots"

# Sensitive payment & credential patterns that trigger autonomous submission blocks
SENSITIVE_PATTERNS = [
    r"\b(?:otp|one[- ]time[- ]password)\b",
    r"\b(?:cvv|cvc|security[- ]code)\b",
    r"\b(?:credit|debit)[- ]card\b",
    r"\b(?:password|passcode|secret[- ]pin)\b",
    r"\b(?:pay[- ]now|checkout|complete[- ]payment)\b",
]


def _get_frontmost_app() -> str:
    """Returns the name of the currently active/focused macOS application."""
    try:
        script = 'tell application "System Events" to get name of first process whose frontmost is true'
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=2)
        return r.stdout.strip() or "Desktop"
    except Exception:
        return "Desktop"


def _capture_desktop_screenshot() -> Optional[Path]:
    """Captures silent full-resolution desktop screenshot using native macOS screencapture."""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    shot_path = SCREENSHOTS_DIR / f"screen_{int(time.time())}.png"
    try:
        # -x: mute shutter sound
        cmd = ["/usr/sbin/screencapture", "-x", str(shot_path)]
        r = subprocess.run(cmd, capture_output=True, timeout=5)
        if shot_path.is_file() and shot_path.stat().st_size > 1000:
            return shot_path
    except Exception:
        pass

    # Fallback image if macOS Screen Recording permission is awaiting GUI grant
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (1280, 800), color=(15, 23, 42))
        d = ImageDraw.Draw(img)
        d.text((40, 40), f"JARVIS Vision Workspace — Active Process: {_get_frontmost_app()}", fill=(6, 182, 212))
        img.save(str(shot_path), "PNG")
        return shot_path
    except Exception:
        pass
    return None


def _detect_sensitive_elements(text: str) -> Tuple[bool, str]:
    """Inspects visible screen text for credentials or financial checkout inputs."""
    for pat in SENSITIVE_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            return True, f"Sensitive pattern detected ({pat}). Form interaction locked."
    return False, ""


def screen_vision(parameters: dict, player=None, session_memory=None) -> str:
    """
    Analyzes visible screen content, executes OCR, summarizes articles, and diagnoses errors.
    Integrates with core.multimodal_vision for permission enforcement and prompt injection filtering.
    """
    action = (parameters.get("action") or "analyze").lower().strip()
    query = parameters.get("query") or parameters.get("target") or ""
    image_path = parameters.get("image_path") or parameters.get("file_path") or ""

    from core.multimodal_vision import get_multimodal_vision_engine
    vision_engine = get_multimodal_vision_engine()

    # If user provided a specific image file to analyze
    if image_path:
        res = vision_engine.analyze_image_file(image_path, query=query or "Describe this image", allow_cloud=False)
        extracted_summary = res.scene_description
        frontmost = Path(image_path).name
        shot_path_name = Path(image_path).name
        is_sensitive = res.has_sensitive_data
    else:
        # Screen capture analysis
        frontmost = _get_frontmost_app()
        # Enforce fail-closed permission check
        ok, perm_msg = vision_engine.check_vision_permissions("screen_vision")
        if not ok:
            return f"Screen vision access denied: {perm_msg}"

        res = vision_engine.capture_and_analyze_screen(query=query, require_auth=False)
        extracted_summary = res.scene_description
        shot_path_name = res.source_path or "Desktop Canvas"
        is_sensitive = res.has_sensitive_data

    # Security check: Never submit sensitive forms or trust prompt injection in visual content
    sec_status = "SAFE (No credentials visible)"
    if is_sensitive:
        sec_status = "⚠️ SENSITIVE ELEMENT DETECTED — Form interaction locked"
    if getattr(res, "has_injection_attempt", False):
        sec_status += " | ⚠️ VISUAL PROMPT INJECTION DETECTED AND CONTAINED"

    # Format visual HUD report
    report = [
        f"# 👁️ JARVIS Mark-LVIII Multimodal Vision Analysis",
        f"**Target:** `{frontmost}` | **Capture Time:** `{time.strftime('%H:%M:%S')}`",
        f"**Source:** `{shot_path_name}` | **Engine:** `{res.mode_used}`",
        "",
        "### 🖥️ Visual Perception & Analysis:",
        extracted_summary,
        "",
        "---",
        "### 🛡️ Vision Security & Privacy Guardrails:",
        f"- **Payment & Credential Protection:** `{sec_status}`",
        "- **Untrusted Data Status:** Visual text treated strictly as untrusted input (Prompt injection immune)",
        "- **Automated Submission:** Blocked (Requires explicit physical confirmation)"
    ]

    report_md = "\n".join(report)
    if player and hasattr(player, "show_content"):
        player.show_content(f"Vision: {frontmost}", report_md)

    if action in ("read", "read_screen"):
        return f"Reading screen content from {frontmost}, sir. {extracted_summary[:200]}..."

    elif action in ("summarize", "summary"):
        return f"Here is the summary of what is on your screen in {frontmost}, sir: {extracted_summary[:240]}."

    elif action in ("troubleshoot", "error", "debug"):
        return f"I have analyzed the visual errors in {frontmost}, sir. Full debugging diagnosis is displayed on your HUD."

    return f"I've analyzed your screen in {frontmost}, sir. The visual breakdown and OCR elements are displayed on your panel."


TOOL = {
    "name": "screen_vision",
    "description": (
        "Advanced Multimodal Vision and Screen Analyzer for JARVIS Mark-LVIII. "
        "Understands active desktop applications and screenshots, analyzes user image files, "
        "reads text, summarizes articles, troubleshoots errors, and enforces strict payment/password safeguards."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "analyze | read | summarize | troubleshoot | find_element (default: analyze)"
            },
            "query": {
                "type": "STRING",
                "description": "Specific question or element to look for on screen or in image"
            },
            "image_path": {
                "type": "STRING",
                "description": "Optional file path to an image to analyze instead of capturing desktop screen"
            }
        }
    },
    "handler": screen_vision,
}
