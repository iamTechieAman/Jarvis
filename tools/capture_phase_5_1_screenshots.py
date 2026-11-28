#!/usr/bin/env python3
"""tools/capture_phase_5_1_screenshots.py — Capture live screenshots for Phase 5.1 verification."""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication

ARTIFACT_DIR = "/Users/amankumar/.gemini/antigravity/brain/b30fe5ea-8581-4a79-8890-4e1df4480c7c"
SCREENSHOT_DIR = "screenshots"


def capture_all():
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    os.makedirs(ARTIFACT_DIR, exist_ok=True)

    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)

    from gui.window import MainWindow
    win = MainWindow("")
    win.resize(1340, 840)
    win.show()
    app.processEvents()
    time.sleep(0.3)

    screens = {}

    # 1. Initial Startup State (AI Search Mode 0)
    win._on_sidebar_mode(0)
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_startup.png"] = win.grab()

    # 2. Assistant Screen (Mode 1: Assistant & Chat)
    win._on_sidebar_mode(1)
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_assistant.png"] = win.grab()

    # 3. Voice HUD Screen (Mode 2: Voice HUD, Live Audio Reactive, Mic Live)
    win._on_sidebar_mode(2)
    win.hud.set_audio_level(0.68)
    win._set_muted(False)
    win._apply_state("LISTENING")
    win.hud._step()
    win.hud.update()
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_voice_hud.png"] = win.grab()

    # 4. Voice Lab Overlay
    win._open_voice_lab_panel()
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_voice_lab.png"] = win.grab()
    if hasattr(win, "_voice_lab_overlay") and win._voice_lab_overlay:
        win._voice_lab_overlay.hide()
        win._voice_lab_overlay = None
        app.processEvents()

    # 5. Identity & Auth Overlay (Dual Biometrics & Calibrated TTL)
    win._open_identity_panel()
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_identity_auth.png"] = win.grab()
    if hasattr(win, "_identity_overlay") and win._identity_overlay:
        win._identity_overlay.hide()
        win._identity_overlay = None
        app.processEvents()

    # 6. Tasks and Routines
    win._on_sidebar_mode(0)
    if hasattr(win, "_context_panel"):
        win._context_panel.show()
        win._context_panel.set_current_tab(3)
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_tasks_routines.png"] = win.grab()

    # 7. Settings Drawer / Providers Panel
    win._open_providers()
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_settings.png"] = win.grab()
    if hasattr(win, "_providers_overlay") and win._providers_overlay:
        win._providers_overlay.hide()
        win._providers_overlay = None
        app.processEvents()

    # 8. Error and Recovery State
    win._apply_state("DISCONNECTED")
    win._log.append_log("ERR: Neural socket disconnected. Auto-reconnecting in 3s...")
    app.processEvents()
    time.sleep(0.1)
    screens["phase_5_1_error_recovery.png"] = win.grab()

    # Save all screenshots to local repository and artifact directory
    for fname, pixmap in screens.items():
        local_path = os.path.join(SCREENSHOT_DIR, fname)
        pixmap.save(local_path)
        art_path = os.path.join(ARTIFACT_DIR, fname)
        pixmap.save(art_path)
        print(f"Saved: {local_path} ({pixmap.width()}x{pixmap.height()}) -> {art_path}")

    win.close()
    app.quit()
    print("All 8 screenshots successfully captured and staged.")


if __name__ == "__main__":
    capture_all()
