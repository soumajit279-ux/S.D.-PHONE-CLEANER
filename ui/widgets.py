"""Custom Blue & White widgets and mandatory PermissionDialog for S.D.PHONE CLEANER."""

from __future__ import annotations

import os
from typing import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.classifier import format_bytes, format_timestamp
from core.models import BackendType, CategoryStats, DuplicateGroup, FileCategory, FileItem

CATEGORY_COLORS = {
    FileCategory.PHOTOS: "#1A73E8",   # Primary Blue
    FileCategory.VIDEOS: "#0EA5E9",   # Sky Blue
    FileCategory.APKS: "#6366F1",     # Indigo Blue
    FileCategory.AUDIO: "#14B8A6",    # Teal
    FileCategory.FILES: "#64748B",    # Slate
}


class StatCard(QFrame):
    """Clean white card with blue accent metric."""

    def __init__(self, title: str, value: str = "0 B", subtitle: str = "0 items", accent: str = "#1A73E8") -> None:
        super().__init__()
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {accent}; font-size: 12px;")
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("color: #475569; font-weight: 600; font-size: 12px;")
        top_row.addWidget(dot)
        top_row.addWidget(lbl_title)
        top_row.addStretch()

        self.lbl_value = QLabel(value)
        self.lbl_value.setStyleSheet("color: #0B57D0; font-size: 20px; font-weight: 800;")
        self.lbl_sub = QLabel(subtitle)
        self.lbl_sub.setObjectName("MutedText")

        layout.addLayout(top_row)
        layout.addWidget(self.lbl_value)
        layout.addWidget(self.lbl_sub)

    def update_values(self, value: str, subtitle: str) -> None:
        self.lbl_value.setText(value)
        self.lbl_sub.setText(subtitle)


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
    """Shows the local Android Phone Web/PWA URL, QR Code, and Windows 11 ZIP download link."""

    def __init__(
        self,
        phone_url: str,
        win_download_url: str,
        qr_png_bytes: bytes,
        on_save_zip: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("S.D.PHONE CLEANER — Android Link & Download")
        self.setMinimumWidth(480)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        title = QLabel("Connect Android Phone & Download Links")
        title.setStyleSheet("color: #0B57D0; font-size: 17px; font-weight: 800;")
        lay.addWidget(title)

        info = QLabel(
            "1. Open Chrome on your Android phone (same Wi-Fi) and scan this QR code or visit:\n"
            f"   {phone_url}\n"
            "   (Runs as a safe Web/PWA app—never blocked by Play Protect or phone security!)\n\n"
            "2. Download Windows 11 Portable Software (.zip):\n"
            f"   {win_download_url}"
        )
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        info.setWordWrap(True)
        info.setStyleSheet(
            "background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 10px; "
            "padding: 12px; color: #1E3A8A; font-size: 13px;"
        )
        lay.addWidget(info)

        qr_label = QLabel()
        qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = QPixmap()
        pix.loadFromData(qr_png_bytes)
        if not pix.isNull():
            qr_label.setPixmap(pix.scaled(200, 200, Qt.AspectRatioMode.KeepAspectRatio))
        lay.addWidget(qr_label)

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
