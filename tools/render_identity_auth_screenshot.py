import os
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Set offscreen platform
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget
from PyQt6.QtCore import Qt
from gui.overlays import IdentityAuthOverlay
from gui.theme import apply_ui_accent

def main():
    app = QApplication.instance() or QApplication(sys.argv)
    apply_ui_accent("#00d4ff")

    win = QMainWindow()
    win.resize(1200, 850)
    cw = QWidget(win)
    cw.setStyleSheet("background: #050608;")
    win.setCentralWidget(cw)
    win.show()

    ov = IdentityAuthOverlay(parent=cw)
    ov.adjustSize()
    ov.setGeometry(
        (1200 - ov.width()) // 2,
        (850 - ov.height()) // 2,
        ov.width(),
        ov.height()
    )
    ov.show()

    app.processEvents()

    target_path = Path("/Users/amankumar/.gemini/antigravity/brain/b30fe5ea-8581-4a79-8890-4e1df4480c7c/identity_auth_phase_5_2.png")
    target_path.parent.mkdir(parents=True, exist_ok=True)

    pixmap = win.grab()
    pixmap.save(str(target_path), "PNG")
    print(f"Rendered screenshot to {target_path} ({pixmap.width()}x{pixmap.height()})")

if __name__ == "__main__":
    main()
