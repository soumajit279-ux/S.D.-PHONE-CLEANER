"""Entry point for S.D.PHONE CLEANER (Windows 11 Desktop Software)."""

from __future__ import annotations

import ctypes
import os
import sys
import tempfile
from pathlib import Path

# Guard pythonw.exe / PyInstaller --windowed builds where stdout/stderr are None
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPalette
from PyQt6.QtWidgets import QApplication

# Ensure HTTPS works cleanly inside frozen PyInstaller .exe builds (for Edge TTS & auto-updates)
try:
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except Exception:
    pass

from assets.generate_icon import generate_app_icons
from core.cleaner_engine import CleanerEngine
from ui.main_window import MainWindow
from ui.theme import BLUE_WHITE_QSS


def _set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SD.PhoneCleaner.Windows11.4.3")
    except Exception:
        pass


def _build_light_palette() -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor("#F4F8FF"))
    pal.setColor(QPalette.ColorRole.WindowText, QColor("#1E293B"))
    pal.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#F8FAFC"))
    pal.setColor(QPalette.ColorRole.Text, QColor("#1E293B"))
    pal.setColor(QPalette.ColorRole.Button, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor("#1E293B"))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#1A73E8"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    return pal


def main() -> int:
    _set_windows_app_id()
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("S.D.PHONE CLEANER")
    app.setFont(QFont("Nirmala UI", 10))
    app.setStyle("Fusion")
    app.setPalette(_build_light_palette())
    app.setStyleSheet(BLUE_WHITE_QSS)

    if getattr(sys, "frozen", False):
        assets_dir = Path(tempfile.gettempdir()) / "sd_phone_cleaner_assets"
    else:
        assets_dir = Path(__file__).resolve().parent / "assets"
    _, ico_path = generate_app_icons(assets_dir)

    engine = CleanerEngine()
    window = MainWindow(engine=engine, icon_path=ico_path)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
