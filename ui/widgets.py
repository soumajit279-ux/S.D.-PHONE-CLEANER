"""Custom Blue & White widgets and mandatory PermissionDialog for S.D.PHONE CLEANER."""

from __future__ import annotations

import math
import os
from typing import Callable

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.classifier import format_bytes, format_timestamp
from core.models import BackendType, CategoryStats, DuplicateGroup, FileCategory, FileItem
from core.voice_assistant import (
    SUPPORTED_LANGUAGES,
    VOICE_PERSONAS,
    AIBrainMemory,
    WindowsVoiceGuide,
    clean_spoken_name,
    list_windows_input_devices,
    test_windows_microphone,
)

CATEGORY_COLORS = {
    FileCategory.PHOTOS: "#1A73E8",   # Primary Blue
    FileCategory.VIDEOS: "#0EA5E9",   # Sky Blue
    FileCategory.APKS: "#6366F1",     # Indigo Blue
    FileCategory.AUDIO: "#14B8A6",    # Teal
    FileCategory.FILES: "#64748B",    # Slate
}


class StatCard(QFrame):
    """Elevated Blue & White card with pastel icon tile, micro badge & metric (clickable)."""

    clicked = pyqtSignal()

    def __init__(
        self,
        title: str,
        value: str = "0 B",
        subtitle: str = "0 items",
        accent: str = "#1A73E8",
        badge: str = "",
        icon_char: str = "",
    ) -> None:
        super().__init__()
        self.setObjectName("Card")
        self.setMinimumHeight(94)
        self._clickable = False
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(12)

        # Split emoji icon if present cleanly
        parts = title.split("  ", 1)
        tile_glyph = icon_char or (parts[0] if len(parts) == 2 else "●")
        clean_title = parts[1] if len(parts) == 2 else title

        tile = QLabel(tile_glyph)
        tile.setFixedSize(46, 46)
        tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile.setStyleSheet(
            f"background: {accent}1F; color: {accent}; border-radius: 13px; "
            f"font-size: 20px; border: 1px solid {accent}33;"
        )
        outer.addWidget(tile)

        layout = QVBoxLayout()
        layout.setSpacing(3)

        top_row = QHBoxLayout()
        lbl_title = QLabel(clean_title)
        lbl_title.setStyleSheet("color: #0F172A; font-weight: 700; font-size: 13px;")
        top_row.addWidget(lbl_title)
        top_row.addStretch()
        if badge:
            lbl_badge = QLabel(badge)
            lbl_badge.setStyleSheet(
                f"background: {accent}1A; color: {accent}; border-radius: 9px; "
                "padding: 2px 8px; font-size: 10px; font-weight: 700;"
            )
            top_row.addWidget(lbl_badge)

        self.lbl_value = QLabel(value)
        self.lbl_value.setStyleSheet("color: #0B57D0; font-size: 19px; font-weight: 800;")
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setObjectName("MutedText")

        layout.addLayout(top_row)
        layout.addWidget(self.lbl_value)
        layout.addWidget(self.lbl_sub)
        outer.addLayout(layout, 1)

    def update_values(self, value: str, subtitle: str) -> None:
        self.lbl_value.setText(value)
        self.lbl_sub.setText(subtitle)

    def set_clickable(self, enabled: bool = True) -> None:
        self._clickable = enabled
        if enabled:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event) -> None:
        if self._clickable and event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class LiveAuroraHero(QFrame):
    """Animated Live-Wallpaper cyber-aurora banner with orbital score meter."""

    def __init__(self, on_scan: Callable[[], None] | None = None) -> None:
        super().__init__()
        self.setMinimumHeight(112)
        self.setMaximumHeight(118)
        self._phase = 0.0
        self._score = 92
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self._timer.start(45)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 14, 20, 14)
        lay.setSpacing(16)

        self.lbl_ring_spacer = QLabel("")
        self.lbl_ring_spacer.setFixedSize(84, 84)
        lay.addWidget(self.lbl_ring_spacer)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        self.lbl_hero_title = QLabel("S.D.PHONE CLEANER — Live System Shield Active")
        self.lbl_hero_title.setStyleSheet("color: #FFFFFF; font-size: 16px; font-weight: 800; background: transparent;")
        self.lbl_hero_sub = QLabel("Animated Live Engine • Smart Duplicate & Social Media Cleanup • Explicit Permission Gate")
        self.lbl_hero_sub.setStyleSheet("color: #DBEAFE; font-size: 12px; font-weight: 600; background: transparent;")
        text_col.addStretch()
        text_col.addWidget(self.lbl_hero_title)
        text_col.addWidget(self.lbl_hero_sub)
        text_col.addStretch()
        lay.addLayout(text_col, 1)

        if on_scan is not None:
            btn = QPushButton("⚡ Smart Optimise")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: #FFFFFF; color: #0B57D0; border: none; border-radius: 18px; "
                "padding: 9px 18px; font-weight: 800; font-size: 13px; }"
                "QPushButton:hover { background: #EFF6FF; }"
            )
            btn.clicked.connect(on_scan)
            lay.addWidget(btn)

    def _tick(self) -> None:
        self._phase = (self._phase + 0.09) % (2.0 * math.pi)
        self.update()

    def set_score_info(self, score: int, title: str, sub: str) -> None:
        self._score = max(10, min(100, score))
        self.lbl_hero_title.setText(title)
        self.lbl_hero_sub.setText(sub)
        self.update()

    def stop_animation(self) -> None:
        if self._timer.isActive():
            self._timer.stop()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()

        clip_path = QPainterPath()
        clip_path.addRoundedRect(1, 1, r.width() - 2, r.height() - 2, 18, 18)
        p.setClipPath(clip_path)

        grad = QLinearGradient(0, 0, r.width(), r.height())
        grad.setColorAt(0.0, QColor("#041533"))
        grad.setColorAt(0.48, QColor("#0B4AB8"))
        grad.setColorAt(1.0, QColor("#0EA5E9"))
        p.fillRect(r, grad)

        # Flowing aurora waves
        for idx, (amp, base_y, alpha) in enumerate([(14, r.height() * 0.65, 38), (10, r.height() * 0.42, 26)]):
            wave = QPainterPath()
            wave.moveTo(0, base_y)
            for x in range(0, r.width() + 24, 24):
                y = base_y + amp * math.sin((x / max(1, r.width())) * 5.0 + self._phase * (1 if idx == 0 else -1))
                wave.lineTo(x, y)
            wave.lineTo(r.width(), r.height())
            wave.lineTo(0, r.height())
            wave.closeSubpath()
            p.fillPath(wave, QColor(255, 255, 255, alpha))

        # Floating 3D-shaded Tech Bubble Badges
        badges = [
            ("🛡️", 0.58, 0.25),
            ("⚡", 0.66, 0.68),
            ("🚀", 0.74, 0.28),
            ("🔋", 0.81, 0.70),
            ("✨", 0.88, 0.26),
        ]
        for idx, (glyph, fx, fy) in enumerate(badges):
            bx = int(r.width() * fx + 12 * math.cos(self._phase + idx * 1.1))
            by = int(r.height() * fy + 10 * math.sin(self._phase * 1.3 + idx * 0.9))
            p.setBrush(QColor(255, 255, 255, 42))
            p.setPen(QPen(QColor(125, 211, 252, 130), 1.4))
            p.drawEllipse(bx - 16, by - 16, 32, 32)
            p.setPen(QColor("#FFFFFF"))
            bf = p.font()
            bf.setPointSize(11)
            p.setFont(bf)
            p.drawText(bx - 16, by - 15, 32, 30, Qt.AlignmentFlag.AlignCenter, glyph)

        # Glowing neon cyan HUD border
        p.setClipping(False)
        p.setPen(QPen(QColor(56, 189, 248, 175), 1.6))
        p.drawRoundedRect(1, 1, r.width() - 2, r.height() - 2, 18, 18)

        # Orbital Health Ring on left spacer
        cx = 20 + 42
        cy = r.height() // 2
        radius = 32
        p.setPen(QPen(QColor(255, 255, 255, 65), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)

        span = int((self._score / 100.0) * 360 * 16)
        p.setPen(QPen(QColor("#FFFFFF"), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(cx - radius, cy - radius, radius * 2, radius * 2, 90 * 16, -span)

        sweep_start = int(((-self._phase * 180.0 / math.pi) % 360) * 16)
        p.setPen(QPen(QColor("#7DD3FC"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawArc(cx - radius - 6, cy - radius - 6, (radius + 6) * 2, (radius + 6) * 2, sweep_start, 75 * 16)

        p.setPen(QColor("#FFFFFF"))
        f = p.font()
        f.setPointSize(14)
        f.setBold(True)
        p.setFont(f)
        p.drawText(cx - 28, cy - 12, 56, 24, Qt.AlignmentFlag.AlignCenter, f"{self._score}")
        f.setPointSize(8)
        f.setBold(False)
        p.setFont(f)
        p.drawText(cx - 28, cy + 7, 56, 16, Qt.AlignmentFlag.AlignCenter, "PTS")


class JarvisHudPanel(QFrame):
    """Iron Man JARVIS inspired holographic cyber-blue HUD with rotating orbital rings."""

    def __init__(self, compact: bool = False) -> None:
        super().__init__()
        self.compact = compact
        self._angle = 0.0
        self._status = "AI CORE ONLINE • READY"
        self.setMinimumHeight(145 if compact else 210)
        self.setMaximumHeight(160 if compact else 230)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self._timer.start(40)

    def _tick(self) -> None:
        self._angle = (self._angle + 2.2) % 360.0
        self.update()

    def set_status(self, txt: str) -> None:
        self._status = txt
        self.update()

    def stop_animation(self) -> None:
        if self._timer.isActive():
            self._timer.stop()


    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()

        clip = QPainterPath()
        clip.addRoundedRect(1, 1, r.width() - 2, r.height() - 2, 16, 16)
        p.setClipPath(clip)

        bg = QLinearGradient(0, 0, r.width(), r.height())
        bg.setColorAt(0.0, QColor("#041533"))
        bg.setColorAt(0.5, QColor("#0A2D6E"))
        bg.setColorAt(1.0, QColor("#07204D"))
        p.fillRect(r, bg)

        # Animated subtle cyber grid
        p.setPen(QPen(QColor(56, 189, 248, 22), 1))
        step = 22
        for x in range(0, r.width(), step):
            p.drawLine(x, 0, x, r.height())
        for y in range(0, r.height(), step):
            p.drawLine(0, y, r.width(), y)

        # Animated pulsing neon HUD border
        glow_alpha = int(160 + 80 * math.sin(math.radians(self._angle * 2)))
        p.setClipping(False)
        p.setPen(QPen(QColor(56, 189, 248, glow_alpha), 2.0))
        p.drawRoundedRect(2, 2, r.width() - 4, r.height() - 4, 16, 16)

        # Corner HUD tech brackets
        b = 14
        p.setPen(QPen(QColor("#7DD3FC"), 3.0))
        for (cx0, cy0, dx, dy) in [
            (8, 8, 1, 1),
            (r.width() - 8, 8, -1, 1),
            (8, r.height() - 8, 1, -1),
            (r.width() - 8, r.height() - 8, -1, -1),
        ]:
            p.drawLine(cx0, cy0, cx0 + b * dx, cy0)
            p.drawLine(cx0, cy0, cx0, cy0 + b * dy)

        # Central JARVIS concentric orbital rings
        cx = r.width() // 2 if self.compact else int(r.width() * 0.24)
        cy = r.height() // 2 - (8 if self.compact else 0)
        outer_r = 46 if self.compact else 72

        # Degree ticks
        p.setPen(QPen(QColor(125, 211, 252, 110), 1.5))
        for deg in range(0, 360, 15):
            rad = math.radians(deg + self._angle * 0.4)
            r1 = outer_r + 4
            r2 = outer_r + (9 if deg % 45 == 0 else 6)
            p.drawLine(
                int(cx + r1 * math.cos(rad)),
                int(cy + r1 * math.sin(rad)),
                int(cx + r2 * math.cos(rad)),
                int(cy + r2 * math.sin(rad)),
            )

        # Outer segmented rotating ring (clockwise)
        p.setPen(QPen(QColor("#38BDF8"), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(3):
            start = int(((self._angle + k * 120) % 360) * 16)
            p.drawArc(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2, -start, 75 * 16)

        # Middle counter-rotating ring
        mid_r = int(outer_r * 0.74)
        p.setPen(QPen(QColor("#FFFFFF"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(2):
            start = int(((-self._angle * 1.5 + k * 180) % 360) * 16)
            p.drawArc(cx - mid_r, cy - mid_r, mid_r * 2, mid_r * 2, -start, 110 * 16)

        # Inner reactor glow ring
        in_r = int(outer_r * 0.48)
        p.setBrush(QColor(14, 165, 233, 55))
        p.setPen(QPen(QColor("#BAE6FD"), 2))
        p.drawEllipse(cx - in_r, cy - in_r, in_r * 2, in_r * 2)

        f = p.font()
        f.setBold(True)
        f.setPointSize(9 if self.compact else 11)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(cx - in_r, cy - 10, in_r * 2, 20, Qt.AlignmentFlag.AlignCenter, "HUD")

        if self.compact:
            f.setPointSize(8)
            p.setFont(f)
            p.setPen(QColor("#7DD3FC"))
            p.drawText(10, r.height() - 24, r.width() - 20, 18, Qt.AlignmentFlag.AlignCenter, self._status)
        else:
            tx = cx + outer_r + 28
            tw = r.width() - tx - 18
            f.setPointSize(13)
            p.setFont(f)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(tx, 34, tw, 24, Qt.AlignmentFlag.AlignLeft, "S.D. AI CYBER-HUD DIAGNOSTICS")
            f.setPointSize(10)
            f.setBold(False)
            p.setFont(f)
            p.setPen(QColor("#BAE6FD"))
            p.drawText(tx, 62, tw, 22, Qt.AlignmentFlag.AlignLeft, self._status)

            # Animated horizontal scanner waveform bars
            bars = [
                ("STORAGE MATRIX", 0.88, "#38BDF8"),
                ("SECURITY SHIELD", 0.96, "#34D399"),
                ("AUTO-UPDATE LINK", 0.92, "#60A5FA"),
            ]
            for bi, (label, ratio, col) in enumerate(bars):
                by = 96 + bi * 32
                p.setPen(QColor("#E0F2FE"))
                f.setPointSize(9)
                f.setBold(True)
                p.setFont(f)
                p.drawText(tx, by, 140, 18, Qt.AlignmentFlag.AlignLeft, label)
                bx = tx + 145
                bw = max(60, tw - 155)
                p.setBrush(QColor(255, 255, 255, 28))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(bx, by + 4, bw, 9, 4, 4)
                pulse = 0.04 * math.sin(math.radians(self._angle * 2 + bi * 50))
                fill_w = int(bw * min(1.0, max(0.2, ratio + pulse)))
                p.setBrush(QColor(col))
                p.drawRoundedRect(bx, by + 4, fill_w, 9, 4, 4)



class FullCyberCanvasWidget(QWidget):
    """Full-window animated Blue & White Cyber-HUD canvas behind all cards and tables."""

    def __init__(self) -> None:
        super().__init__()
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self._timer.start(50)

    def _tick(self) -> None:
        self._phase = (self._phase + 0.07) % (2.0 * math.pi)
        self.update()

    def stop_animation(self) -> None:
        if self._timer.isActive():
            self._timer.stop()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()

        grad = QLinearGradient(0, 0, r.width(), r.height())
        grad.setColorAt(0.0, QColor("#061A40"))
        grad.setColorAt(0.45, QColor("#0B57D0"))
        grad.setColorAt(1.0, QColor("#0284C7"))
        p.fillRect(r, grad)

        # Full-canvas glowing coordinate grid
        p.setPen(QPen(QColor(56, 189, 248, 28), 1))
        for x in range(0, r.width(), 40):
            p.drawLine(x, 0, x, r.height())
        for y in range(0, r.height(), 40):
            p.drawLine(0, y, r.width(), y)

        # Full-height Cyber-Aurora waves top, mid, bottom
        for idx, (base_frac, amp, col) in enumerate([
            (0.20, 28, QColor(56, 189, 248, 34)),
            (0.55, 32, QColor(125, 211, 252, 28)),
            (0.80, 26, QColor(14, 165, 233, 36)),
        ]):
            wave = QPainterPath()
            base_y = r.height() * base_frac
            wave.moveTo(0, base_y)
            for x in range(0, r.width() + 28, 28):
                y = base_y + amp * math.sin((x / max(1, r.width())) * 4.5 + self._phase * (1 if idx % 2 == 0 else -1) + idx)
                wave.lineTo(x, y)
            wave.lineTo(r.width(), r.height())
            wave.lineTo(0, r.height())
            wave.closeSubpath()
            p.fillPath(wave, col)

        # Subtle JARVIS orbital watermark rings bottom-right & center-left
        for (cx, cy, rad) in [
            (int(r.width() * 0.88), int(r.height() * 0.78), 115),
            (int(r.width() * 0.34), int(r.height() * 0.86), 85),
        ]:
            p.setPen(QPen(QColor(125, 211, 252, 48), 2.5, Qt.PenStyle.DashLine))
            p.drawEllipse(cx - rad, cy - rad, rad * 2, rad * 2)
            p.setPen(QPen(QColor(56, 189, 248, 62), 2.0))
            p.drawEllipse(cx - int(rad * 0.7), cy - int(rad * 0.7), int(rad * 1.4), int(rad * 1.4))

        # Floating 3D tech capsules across the whole window canvas
        floaters = [
            ("🛡️", 0.28, 0.24),
            ("⚡", 0.94, 0.32),
            ("🚀", 0.52, 0.62),
            ("🔋", 0.92, 0.76),
            ("📦", 0.36, 0.91),
            ("✨", 0.72, 0.92),
        ]
        for idx, (glyph, fx, fy) in enumerate(floaters):
            bx = int(r.width() * fx + 14 * math.cos(self._phase + idx))
            by = int(r.height() * fy + 12 * math.sin(self._phase * 1.2 + idx))
            p.setBrush(QColor(255, 255, 255, 165))
            p.setPen(QPen(QColor(56, 189, 248, 170), 1.5))
            p.drawEllipse(bx - 18, by - 18, 36, 36)
            p.setPen(QColor("#0B57D0"))
            f = p.font()
            f.setPointSize(12)
            p.setFont(f)
            p.drawText(bx - 18, by - 16, 36, 34, Qt.AlignmentFlag.AlignCenter, glyph)


class StorageBreakdownBar(QWidget):
    """Visual horizontal segmented bar showing storage used by each file category."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(22)
        self.setMaximumHeight(22)
        self._segments: list[tuple[str, int]] = []

    def set_stats(self, stats: dict[FileCategory, CategoryStats]) -> None:
        self._segments = [
            (CATEGORY_COLORS[cat], stats[cat].total_bytes)
            for cat in FileCategory
            if cat in stats and stats[cat].total_bytes > 0
        ]
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        painter.setBrush(QColor("#E2E8F0"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 8, 8)

        total = sum(val for _, val in self._segments)
        if total <= 0:
            return

        x = 0
        width = rect.width()
        for idx, (color_hex, val) in enumerate(self._segments):
            seg_w = int((val / total) * width)
            if idx == len(self._segments) - 1:
                seg_w = max(seg_w, width - x)
            if seg_w <= 0:
                continue
            painter.setBrush(QColor(color_hex))
            painter.drawRect(x, 0, seg_w, rect.height())
            x += seg_w


class PermissionDialog(QDialog):
    """Mandatory user-permission confirmation dialog before deleting ANY file."""

    def __init__(self, items: list[FileItem], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.items = items
        self.setWindowTitle("S.D.PHONE CLEANER — Permission Required")
        self.setMinimumWidth(560)
        self.setMinimumHeight(460)
        self.setModal(True)

        total_bytes = sum(i.size_bytes for i in items)
        has_non_local = any(i.backend_type != BackendType.LOCAL for i in items)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        banner = QFrame()
        banner.setObjectName("BlueBanner")
        b_lay = QVBoxLayout(banner)
        b_lay.setContentsMargins(14, 12, 14, 12)
        title = QLabel("Permission Required Before Deleting Files")
        title.setStyleSheet("color: #0B57D0; font-size: 16px; font-weight: 800;")
        desc = QLabel(
            f"S.D.PHONE CLEANER never deletes files automatically.\n"
            f"Review the {len(items)} selected item(s) totaling {format_bytes(total_bytes)} below:"
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #1E3A8A; font-size: 13px;")
        b_lay.addWidget(title)
        b_lay.addWidget(desc)
        layout.addWidget(banner)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(
            "QListWidget { background: #FFFFFF; color: #1E293B; border: 1px solid #DCE6F5; border-radius: 10px; padding: 6px; }"
            "QListWidget::item { color: #1E293B; padding: 6px; }"
        )
        for item in items[:500]:
            row = QListWidgetItem(
                f"[{item.category.value}] {item.name}  •  {format_bytes(item.size_bytes)}\n    {item.path}"
            )
            self.list_widget.addItem(row)
        if len(items) > 500:
            self.list_widget.addItem(f"... and {len(items) - 500} more selected files.")
        layout.addWidget(self.list_widget, 1)

        self.chk_recycle = QCheckBox("Move to Windows Recycle Bin instead of permanent delete (Safer)")
        if has_non_local:
            self.chk_recycle.setChecked(False)
            self.chk_recycle.setEnabled(False)
            self.chk_recycle.setText("Phone USB/ADB storage deletes directly on phone (Recycle Bin not available on phone)")
        else:
            self.chk_recycle.setChecked(True)
        layout.addWidget(self.chk_recycle)

        self.chk_permission = QCheckBox(
            f"I grant explicit permission to delete these {len(items)} selected file(s)."
        )
        self.chk_permission.setStyleSheet("font-weight: 700; color: #0F172A;")
        layout.addWidget(self.chk_permission)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("Cancel (Keep All Files)")
        btn_cancel.setObjectName("SecondaryBtn")
        btn_cancel.clicked.connect(self.reject)

        self.btn_confirm = QPushButton("Grant Permission && Delete")
        self.btn_confirm.setObjectName("DangerBtn")
        self.btn_confirm.setEnabled(False)
        self.btn_confirm.clicked.connect(self.accept)

        self.chk_permission.toggled.connect(self.btn_confirm.setEnabled)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(self.btn_confirm)
        layout.addLayout(btn_row)

    @property
    def use_recycle_bin(self) -> bool:
        return self.chk_recycle.isChecked() and self.chk_recycle.isEnabled()

    @property
    def permission_granted(self) -> bool:
        return self.result() == QDialog.DialogCode.Accepted and self.chk_permission.isChecked()


class DuplicateGroupCard(QFrame):
    """Displays one Duplicate Group (photos with thumbnails or files) with per-item checkboxes."""

    def __init__(
        self,
        group: DuplicateGroup,
        resolve_preview: Callable[[FileItem], str | None] | None = None,
        on_selection_changed: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self.group = group
        self.checkboxes: list[tuple[QCheckBox, FileItem]] = []
        self.setObjectName("Card")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        header = QHBoxLayout()
        badge = QLabel(f"{group.match_type} • {group.similarity_pct}%")
        badge.setStyleSheet(
            "background: #E8F0FE; color: #0B57D0; padding: 4px 10px; "
            "border-radius: 10px; font-weight: 700; font-size: 11px;"
        )
        title = QLabel(
            f"{len(group.files)} copies  •  Can free {format_bytes(group.reclaimable_bytes)}"
        )
        title.setStyleSheet("font-weight: 700; color: #0F172A; font-size: 13px;")
        header.addWidget(badge)
        header.addWidget(title)
        header.addStretch()

        btn_select_dups = QPushButton("Select Extra Copies")
        btn_select_dups.setObjectName("SecondaryBtn")
        btn_select_dups.clicked.connect(self.select_all_except_best)
        header.addWidget(btn_select_dups)
        outer.addLayout(header)

        for idx, item in enumerate(group.files):
            row_frame = QFrame()
            row_frame.setStyleSheet(
                "QFrame { background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; }"
            )
            row_lay = QHBoxLayout(row_frame)
            row_lay.setContentsMargins(10, 8, 10, 8)
            row_lay.setSpacing(10)

            chk = QCheckBox()
            chk.setChecked(idx > 0)  # Default: keep best/first copy unchecked, suggest extra copies
            if on_selection_changed:
                chk.toggled.connect(lambda _: on_selection_changed())
            self.checkboxes.append((chk, item))
            row_lay.addWidget(chk)

            if group.category == FileCategory.PHOTOS:
                thumb = QLabel()
                thumb.setFixedSize(64, 64)
                thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
                thumb.setStyleSheet("background: #E2E8F0; border-radius: 8px;")
                preview_path = item.preview_path
                if not preview_path and resolve_preview:
                    preview_path = resolve_preview(item) or ""
                if preview_path and os.path.exists(preview_path):
                    pix = QPixmap(preview_path)
                    if not pix.isNull():
                        thumb.setPixmap(
                            pix.scaled(
                                64,
                                64,
                                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                        )
                else:
                    thumb.setText("IMG")
                row_lay.addWidget(thumb)

            info_col = QVBoxLayout()
            info_col.setSpacing(2)
            keep_tag = "  (Recommended Keep)" if idx == 0 else "  (Duplicate Copy)"
            name_lbl = QLabel(f"{item.name}{keep_tag}")
            name_lbl.setStyleSheet(
                "font-weight: 700; color: #0F9D58; border: none;"
                if idx == 0
                else "font-weight: 700; color: #1E293B; border: none;"
            )
            path_lbl = QLabel(item.path)
            path_lbl.setStyleSheet("color: #64748B; font-size: 11px; border: none;")
            path_lbl.setWordWrap(True)
            info_col.addWidget(name_lbl)
            info_col.addWidget(path_lbl)
            row_lay.addLayout(info_col, 1)

            meta_lbl = QLabel(f"{format_bytes(item.size_bytes)}\n{format_timestamp(item.modified_ts)}")
            meta_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            meta_lbl.setStyleSheet("color: #334155; font-size: 12px; font-weight: 600; border: none;")
            row_lay.addWidget(meta_lbl)

            outer.addWidget(row_frame)

    def select_all_except_best(self) -> None:
        for idx, (chk, _) in enumerate(self.checkboxes):
            chk.setChecked(idx > 0)

    def get_checked_items(self) -> list[FileItem]:
        return [item for chk, item in self.checkboxes if chk.isChecked()]


class PhonePortalDialog(QDialog):
    """Shows BOTH the Direct Android APK QR Code (scan anywhere) and Local Wi-Fi QR Code."""

    def __init__(
        self,
        phone_url: str,
        win_download_url: str,
        qr_png_bytes: bytes,
        on_save_zip: Callable[[], None],
        apk_qr_bytes: bytes = b"",
        apk_url: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("S.D.PHONE CLEANER — Phone QR Download & Portal")
        self.setMinimumWidth(620)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        title = QLabel("Scan QR Code to Install on Any Android Phone")
        title.setStyleSheet("color: #0B57D0; font-size: 17px; font-weight: 800;")
        lay.addWidget(title)

        qr_row = QHBoxLayout()
        qr_row.setSpacing(14)

        if apk_qr_bytes:
            c1 = QFrame()
            c1.setObjectName("Card")
            c1_lay = QVBoxLayout(c1)
            c1_lay.setContentsMargins(12, 12, 12, 12)
            c1_lay.setSpacing(6)
            h1 = QLabel("1. Direct Android APK (Scan Anywhere)")
            h1.setStyleSheet("color: #0B57D0; font-weight: 800; font-size: 13px;")
            h1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            q1 = QLabel()
            q1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            p1 = QPixmap()
            p1.loadFromData(apk_qr_bytes)
            if not p1.isNull():
                q1.setPixmap(p1.scaled(190, 190, Qt.AspectRatioMode.KeepAspectRatio))
            s1 = QLabel("Point any phone camera here to download\nSD_PHONE_CLEANER.apk directly.")
            s1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            s1.setStyleSheet("color: #475569; font-size: 11px;")
            c1_lay.addWidget(h1)
            c1_lay.addWidget(q1)
            c1_lay.addWidget(s1)
            qr_row.addWidget(c1, 1)

        c2 = QFrame()
        c2.setObjectName("Card")
        c2_lay = QVBoxLayout(c2)
        c2_lay.setContentsMargins(12, 12, 12, 12)
        c2_lay.setSpacing(6)
        h2 = QLabel("2. Local Wi-Fi Live Companion" if apk_qr_bytes else "1. Local Wi-Fi Companion")
        h2.setStyleSheet("color: #0B57D0; font-weight: 800; font-size: 13px;")
        h2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_label = QLabel()
        qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = QPixmap()
        pix.loadFromData(qr_png_bytes)
        if not pix.isNull():
            qr_label.setPixmap(pix.scaled(190, 190, Qt.AspectRatioMode.KeepAspectRatio))
        s2 = QLabel(f"Same Wi-Fi browser access:\n{phone_url}")
        s2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s2.setStyleSheet("color: #475569; font-size: 11px;")
        c2_lay.addWidget(h2)
        c2_lay.addWidget(qr_label)
        c2_lay.addWidget(s2)
        qr_row.addWidget(c2, 1)

        lay.addLayout(qr_row)

        info_txt = f"APK Direct URL: {apk_url}\n" if apk_url else ""
        info_txt += f"Windows 11 Package URL: {win_download_url}"
        info = QLabel(info_txt)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info.setWordWrap(True)
        info.setStyleSheet(
            "background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 10px; "
            "padding: 10px; color: #1E3A8A; font-size: 12px;"
        )
        lay.addWidget(info)

        btns = QHBoxLayout()
        btn_zip = QPushButton("Save Windows 11 .zip Package")
        btn_zip.setObjectName("PrimaryBtn")
        btn_zip.clicked.connect(on_save_zip)
        btn_close = QPushButton("Close")
        btn_close.setObjectName("SecondaryBtn")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_zip)
        btns.addWidget(btn_close)
        lay.addLayout(btns)


class AISetupDialog(QDialog):
    """Google Sign-In / Profile, Language, Male/Female Voice Persona, and AI Brain Memory."""

    def __init__(
        self,
        memory: AIBrainMemory,
        voice: WindowsVoiceGuide,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.memory = memory
        self.voice = voice
        self.setWindowTitle("S.D. AI Voice Copilot — Sign In, Language & Voices")
        self.setMinimumWidth(520)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        hdr = QFrame()
        hdr.setObjectName("BlueBanner")
        h_lay = QVBoxLayout(hdr)
        h_lay.setContentsMargins(14, 12, 14, 12)
        t = QLabel("🤖 S.D. AI Voice Guide & Brain Memory")
        t.setStyleSheet("color: #0B57D0; font-size: 16px; font-weight: 800;")
        d = QLabel(
            "Sign in with Google or set your profile, pick any language & Male/Female voice, "
            "and let S.D. AI guide you based ONLY on screens inside this app."
        )
        d.setWordWrap(True)
        d.setStyleSheet("color: #1E3A8A; font-size: 12px;")
        h_lay.addWidget(t)
        h_lay.addWidget(d)
        lay.addWidget(hdr)

        # Google Sign-In / Account Row
        acct_row = QHBoxLayout()
        self.inp_name = QLineEdit(memory.user_name or "")
        self.inp_name.setPlaceholderText("Your Name (e.g. Soumajit)")
        self.inp_email = QLineEdit(memory.user_email or "")
        self.inp_email.setPlaceholderText("Google Email (e.g. name@gmail.com)")
        self.btn_google = QPushButton("✓ Google Connected" if memory.signed_in else "G Quick Sign-In")
        self.btn_google.setObjectName("PrimaryBtn" if memory.signed_in else "SecondaryBtn")
        self.btn_google.clicked.connect(self._open_google_signin)
        acct_row.addWidget(self.inp_name, 1)
        acct_row.addWidget(self.inp_email, 1)
        acct_row.addWidget(self.btn_google)
        lay.addLayout(acct_row)

        self.lbl_acct_status = QLabel(
            f"✓ Signed in locally as {memory.user_name or memory.user_email}"
            if memory.signed_in
            else "Enter your Name & Gmail (or click G Quick Sign-In to link your Windows profile)."
        )
        self.lbl_acct_status.setStyleSheet("color: #059669; font-size: 11px; font-weight: 700;" if memory.signed_in else "color: #475569; font-size: 11px;")
        lay.addWidget(self.lbl_acct_status)

        # Language Selector
        lang_row = QHBoxLayout()
        lbl_l = QLabel("AI Language:")
        lbl_l.setStyleSheet("color: #0F172A; font-weight: 700;")
        lang_row.addWidget(lbl_l)
        self.combo_lang = QComboBox()
        for code, lbl in SUPPORTED_LANGUAGES:
            self.combo_lang.addItem(lbl, code)
        idx_l = max(0, self.combo_lang.findData(memory.language))
        self.combo_lang.setCurrentIndex(idx_l)
        lang_row.addWidget(self.combo_lang, 1)
        lay.addLayout(lang_row)

        # Male / Female Voice Selector
        v_row = QHBoxLayout()
        lbl_v = QLabel("Voice Persona (Male / Female):")
        lbl_v.setStyleSheet("color: #0F172A; font-weight: 700;")
        v_row.addWidget(lbl_v)
        self.combo_voice = QComboBox()
        for vid, lbl, _g, _r in VOICE_PERSONAS:
            self.combo_voice.addItem(lbl, vid)
        idx_v = max(0, self.combo_voice.findData(memory.voice_persona))
        self.combo_voice.setCurrentIndex(idx_v)
        btn_test_v = QPushButton("🔊 Test Voice")
        btn_test_v.setObjectName("SecondaryBtn")
        btn_test_v.clicked.connect(self._test_voice)
        v_row.addWidget(self.combo_voice, 1)
        v_row.addWidget(btn_test_v)
        lay.addLayout(v_row)

        # Explicit Windows Microphone Selector & Signal Test
        m_row = QHBoxLayout()
        lbl_m = QLabel("Microphone:")
        lbl_m.setStyleSheet("color: #0F172A; font-weight: 700;")
        m_row.addWidget(lbl_m)
        self.combo_mic = QComboBox()
        for dev_idx, dev_name in list_windows_input_devices():
            self.combo_mic.addItem(dev_name, dev_idx)
        idx_m = max(0, self.combo_mic.findData(getattr(memory, "mic_device_index", -1)))
        self.combo_mic.setCurrentIndex(idx_m)
        btn_test_m = QPushButton("🎙️ Test Mic")
        btn_test_m.setObjectName("SecondaryBtn")
        btn_test_m.clicked.connect(self._test_mic)
        m_row.addWidget(self.combo_mic, 1)
        m_row.addWidget(btn_test_m)
        lay.addLayout(m_row)

        self.lbl_mic_status = QLabel("Select your PC/Headset mic above and click Test Mic to verify audio input.")
        self.lbl_mic_status.setStyleSheet("color: #475569; font-size: 11px;")
        lay.addWidget(self.lbl_mic_status)

        self.chk_ai = QCheckBox("Enable In-App Screen-Aware AI Voice Guidance && Brain Memory")
        self.chk_ai.setChecked(memory.ai_enabled)
        self.chk_ai.setStyleSheet("font-weight: 700; color: #0F172A;")
        lay.addWidget(self.chk_ai)

        mem_lbl = QLabel(
            f"Brain Memory: {memory.cleanup_sessions} past cleanup(s) remembered • "
            f"{format_bytes(memory.total_freed_lifetime)} freed lifetime • Sees in-app screens only."
        )
        mem_lbl.setStyleSheet("color: #334155; font-size: 11px;")
        lay.addWidget(mem_lbl)

        btns = QHBoxLayout()
        btn_mic_perm = QPushButton("🎙️ Windows Mic Settings")
        btn_mic_perm.setObjectName("SecondaryBtn")
        btn_mic_perm.clicked.connect(self._open_mic_settings)
        btns.addWidget(btn_mic_perm)
        btns.addStretch()
        btn_skip = QPushButton("Continue as Guest")
        btn_skip.setObjectName("SecondaryBtn")
        btn_skip.clicked.connect(self.reject)
        btn_save = QPushButton("Save && Activate AI Guide")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_skip)
        btns.addWidget(btn_save)
        lay.addLayout(btns)

    def _open_mic_settings(self) -> None:
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl("ms-settings:privacy-microphone"))

    def _open_google_signin(self) -> None:
        win_user = os.environ.get("USERNAME", "").strip() or "User"
        if not self.inp_name.text().strip():
            self.inp_name.setText(win_user.title())
        if not self.inp_email.text().strip():
            clean = "".join(ch for ch in self.inp_name.text().lower() if ch.isalnum()) or "user"
            self.inp_email.setText(f"{clean}@gmail.com")
        self.memory.user_name = self.inp_name.text().strip()
        self.memory.user_email = self.inp_email.text().strip()
        self.memory.signed_in = True
        self.memory.save()
        self.btn_google.setText("✓ Google Connected")
        self.lbl_acct_status.setStyleSheet("color: #059669; font-size: 11px; font-weight: 700;")
        self.lbl_acct_status.setText(
            f"✓ Connected locally: {self.memory.user_name} ({self.memory.user_email}). Edit if needed & click Save."
        )

    def _test_voice(self) -> None:
        self.memory.language = str(self.combo_lang.currentData() or "en")
        self.memory.voice_persona = str(self.combo_voice.currentData() or "female_warm")
        self.voice.set_enabled(True)
        clean = clean_spoken_name(self.inp_name.text(), self.inp_email.text())
        who = f" {clean}" if clean else ""
        samples = {
            "bn": (f"হ্যালো{who}! আমি এস ডি এআই অ্যাসিস্ট্যান্ট। এখন আমি পরিষ্কার বাংলায় কথা বলছি।", f"Hello{who}! Testing Bengali assistant."),
            "hi": (f"नमस्ते{who}! मैं एस डी एआई असिस्टेंट हूँ।", f"Hello{who}! Testing Hindi assistant."),
            "ta": (f"வணக்கம்{who}! நான் S.D. AI உதவியாளர்.", f"Hello{who}!"),
            "te": (f"నమస్కారం{who}! నేను S.D. AI సహాయకుడిని.", f"Hello{who}!"),
            "mr": (f"नमस्कार{who}! मी S.D. AI मदतनीस आहे.", f"Hello{who}!"),
        }
        msg, fb = samples.get(
            self.memory.language,
            (f"Hello{who}! I am your S.D. Phone Cleaner AI assistant.", f"Hello{who}! I am your S.D. Phone Cleaner AI assistant."),
        )
        self.voice.speak(msg, english_fallback=fb)

    def _test_mic(self) -> None:
        dev_idx = int(self.combo_mic.currentData() if self.combo_mic.currentData() is not None else -1)
        self.lbl_mic_status.setText("🎙️ Testing microphone for 1 second... Speak now!")
        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()
        ok, _rms, msg = test_windows_microphone(device_index=dev_idx, duration_sec=0.8)
        self.lbl_mic_status.setStyleSheet("color: #059669; font-size: 11px; font-weight: 700;" if ok else "color: #DC2626; font-size: 11px; font-weight: 700;")
        self.lbl_mic_status.setText(msg)

    def _save(self) -> None:
        self.memory.user_name = self.inp_name.text().strip()
        self.memory.user_email = self.inp_email.text().strip()
        self.memory.signed_in = True
        self.memory.language = str(self.combo_lang.currentData() or "en")
        self.memory.voice_persona = str(self.combo_voice.currentData() or "female_warm")
        if hasattr(self, "combo_mic") and self.combo_mic.currentData() is not None:
            self.memory.mic_device_index = int(self.combo_mic.currentData())
        self.voice.set_enabled(self.chk_ai.isChecked())
        self.memory.save()
        self.accept()
