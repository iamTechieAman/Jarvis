import os
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Set offscreen platform
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt, QTimer
from gui.window import MainWindow
from gui.theme import apply_ui_accent

def main():
    app = QApplication.instance() or QApplication(sys.argv)
    apply_ui_accent("#00d4ff")

    win = MainWindow("face.png")
    win.resize(1380, 880)
    win.show()

    # Process events to let layout settle
    for _ in range(10):
        app.processEvents()

    target_path = Path("/Users/amankumar/.gemini/antigravity/brain/b30fe5ea-8581-4a79-8890-4e1df4480c7c/window_startup_diagnostic.png")
    target_path.parent.mkdir(parents=True, exist_ok=True)

    pixmap = win.grab()
    pixmap.save(str(target_path), "PNG")
    print(f"Rendered MainWindow screenshot to {target_path} ({pixmap.width()}x{pixmap.height()})")

    # Also print dimensions and visibility of central components
    print(f"Sidebar visible: {win._sidebar.isVisible()}, geometry: {win._sidebar.geometry()}")
    print(f"Workspace visible: {win._workspace.isVisible()}, geometry: {win._workspace.geometry()}")
    print(f"Workspace mode: {win._workspace.get_mode()}")
    print(f"Search view visible: {win._workspace._search_view.isVisible()}, geometry: {win._workspace._search_view.geometry()}")
    print(f"Search scroll visible: {win._workspace._search_scroll.isVisible()}, geometry: {win._workspace._search_scroll.geometry()}")
    print(f"Search content visible: {win._workspace._search_content.isVisible()}, geometry: {win._workspace._search_content.geometry()}")
    print(f"Search hero visible: {win._workspace._search_hero.isVisible()}, geometry: {win._workspace._search_hero.geometry()}")
    print(f"Right panel visible: {win._right_panel.isVisible()}, geometry: {win._right_panel.geometry()}")
    if hasattr(win, "_context_panel"):
        print(f"Context panel visible: {win._context_panel.isVisible()}, geometry: {win._context_panel.geometry()}")

if __name__ == "__main__":
    main()
