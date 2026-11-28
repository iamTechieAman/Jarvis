"""
tools/capture_all_pages_screenshots.py — Captures offscreen screenshots of all 17 JARVIS pages.
"""
import os
import sys
import time
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Set offscreen platform
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from gui.window import MainWindow
from gui.perplexity_nav import PAGE_IDS
from gui.theme import apply_ui_accent


def main():
    app = QApplication.instance() or QApplication(sys.argv)
    apply_ui_accent("#00d4ff")

    win = MainWindow("face.png")
    win.resize(1380, 880)
    win.show()

    # Process events to allow initial layout and rendering
    for _ in range(15):
        app.processEvents()

    artifact_dir = Path("/Users/amankumar/.gemini/antigravity/brain/b30fe5ea-8581-4a79-8890-4e1df4480c7c")
    artifact_dir.mkdir(parents=True, exist_ok=True)

    print("Beginning screenshot capture of all 17 JARVIS pages...")
    for idx, page_id in enumerate(PAGE_IDS):
        win._on_sidebar_page(page_id, idx)
        for _ in range(10):
            app.processEvents()
        time.sleep(0.05)

        target_file = artifact_dir / f"local_operator_page_{idx:02d}_{page_id}.png"
        pixmap = win.grab()
        pixmap.save(str(target_file), "PNG")
        print(f"[{idx:02d}/16] Saved {page_id} to {target_file.name} ({pixmap.width()}x{pixmap.height()})")

    win.close()
    win.deleteLater()
    print("All 17 pages successfully captured!")


if __name__ == "__main__":
    main()
