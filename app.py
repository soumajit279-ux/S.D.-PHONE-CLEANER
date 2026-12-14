"""Entry point for S.D.PHONE CLEANER (Windows 11 Desktop Software)."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

from assets.generate_icon import generate_app_icons
from core.cleaner_engine import CleanerEngine
from ui.main_window import MainWindow
from ui.theme import BLUE_WHITE_QSS


def _set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SD.PhoneCleaner.Windows11.1.0")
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
    app = QApplication(sys.argv)
    app.setApplicationName("S.D.PHONE CLEANER")
    app.setStyle("Fusion")
    app.setPalette(_build_light_palette())
    app.setStyleSheet(BLUE_WHITE_QSS)

    assets_dir = Path(__file__).resolve().parent / "assets"
    _, ico_path = generate_app_icons(assets_dir)

    engine = CleanerEngine()
    window = MainWindow(engine=engine, icon_path=ico_path)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
