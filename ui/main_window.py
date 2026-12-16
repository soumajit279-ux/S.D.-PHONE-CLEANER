"""Main Windows 11 Blue & White UI for S.D.PHONE CLEANER."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable
import psutil

from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PyQt6.QtMultimediaWidgets import QVideoWidget
    _HAS_MULTIMEDIA = True
except Exception:
    QAudioOutput = None
    QMediaPlayer = None
    QVideoWidget = None
    _HAS_MULTIMEDIA = False

from core.classifier import format_bytes, format_timestamp
from core.cleaner_engine import CleanerEngine
from core.demo_generator import create_demo_phone_storage
from core.models import DeleteResult, DeviceTarget, FileCategory, FileItem, ScanResult
from core.updater import APP_VERSION, WinUpdateInfo, check_windows_update, download_and_apply_update
from core.voice_assistant import (
    AIBrainMemory,
    WindowsVoiceGuide,
    analyze_in_app_screen_pair,
    build_vip_voice_reply,
    build_voice_guidance_reply,
    listen_windows_voice_command,
    time_of_day_greeting_pair,
)
from core.web_portal import PortalServerThread, create_windows_zip_bytes, make_qr_png_bytes
from ui.widgets import (
    AISetupDialog,
    CATEGORY_COLORS,
    DuplicateGroupCard,
    FullCyberCanvasWidget,
    JarvisHudPanel,
    LiveAuroraHero,
    PermissionDialog,
    PhonePortalDialog,
    StatCard,
    StorageBreakdownBar,
)

ANDROID_APK_DOWNLOAD_URL = "https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/download/v1.0/SD_PHONE_CLEANER.apk"


class ScanWorker(QThread):
    progress = pyqtSignal(str, int, int)
    finished_scan = pyqtSignal(object)
    failed_scan = pyqtSignal(str)

    def __init__(self, engine: CleanerEngine, target: DeviceTarget) -> None:
        super().__init__()
        self.engine = engine
        self.target = target
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            result = self.engine.scan_target(
                target=self.target,
                detect_similar_photos=True,
                progress_cb=lambda msg, cur, tot: self.progress.emit(msg, cur, tot),
                cancel_check=lambda: self._cancelled,
            )
            self.finished_scan.emit(result)
        except Exception as exc:
            self.failed_scan.emit(str(exc))


class ClickableImageLabel(QLabel):
    """QLabel that emits clicked when the user clicks the preview photo."""

    clicked = pyqtSignal()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class FullscreenPhotoDialog(QDialog):
    """Edge-to-edge zoomable photo lightbox with gallery navigation."""

    def __init__(
        self,
        pixmap: QPixmap,
        title: str,
        step_cb: Callable[[int], tuple[QPixmap, str] | None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setStyleSheet("QDialog { background-color: #030712; }")
        self._base_pix = pixmap
        self._zoom = 1.0
        self._step_cb = step_cb

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)

        top = QHBoxLayout()
        self.lbl_title = QLabel(title)
        self.lbl_title.setStyleSheet("color: #FFFFFF; font-size: 14px; font-weight: 800;")
        top.addWidget(self.lbl_title, 1)

        btn_prev = QPushButton("◀ Prev")
        btn_next = QPushButton("Next ▶")
        btn_zin = QPushButton("🔍 +")
        btn_zout = QPushButton("🔎 -")
        btn_reset = QPushButton("Fit")
        btn_close = QPushButton("✕ Close")
        for b in (btn_prev, btn_next, btn_zin, btn_zout, btn_reset, btn_close):
            b.setStyleSheet(
                "QPushButton { background: #1E293B; color: #FFFFFF; border: 1px solid #38BDF8; "
                "border-radius: 8px; padding: 6px 12px; font-weight: 700; }"
                "QPushButton:hover { background: #0B57D0; }"
            )
        btn_prev.clicked.connect(lambda: self._navigate(-1))
        btn_next.clicked.connect(lambda: self._navigate(1))
        btn_zin.clicked.connect(lambda: self._set_zoom(self._zoom * 1.35))
        btn_zout.clicked.connect(lambda: self._set_zoom(self._zoom / 1.35))
        btn_reset.clicked.connect(lambda: self._set_zoom(1.0))
        btn_close.clicked.connect(self.accept)
        for b in (btn_prev, btn_next, btn_zin, btn_zout, btn_reset, btn_close):
            top.addWidget(b)
        lay.addLayout(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: #030712; }")
        self.img_label = ClickableImageLabel()
        self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img_label.clicked.connect(lambda: self._set_zoom(2.0 if self._zoom <= 1.15 else 1.0))
        self.scroll.setWidget(self.img_label)
        lay.addWidget(self.scroll, 1)

        self.showMaximized()
        QTimer.singleShot(40, self._render)

    def _navigate(self, delta: int) -> None:
        if not self._step_cb:
            return
        res = self._step_cb(delta)
        if res:
            pix, new_title = res
            self._base_pix = pix
            self.lbl_title.setText(new_title)
            self._zoom = 1.0
            self._render()

    def _set_zoom(self, factor: float) -> None:
        self._zoom = max(0.5, min(4.0, factor))
        self._render()

    def _render(self) -> None:
        if self._base_pix.isNull():
            return
        vp = self.scroll.viewport().size()
        w = max(400, int(vp.width() * 0.96 * self._zoom))
        h = max(300, int(vp.height() * 0.96 * self._zoom))
        scaled = self._base_pix.scaled(
            w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.img_label.setPixmap(scaled)


class DeleteWorker(QThread):
    progress = pyqtSignal(str, int, int)
    finished_delete = pyqtSignal(object)
    failed_delete = pyqtSignal(str)

    def __init__(
        self,
        engine: CleanerEngine,
        items: list[FileItem],
        user_confirmed: bool,
        use_recycle_bin: bool,
    ) -> None:
        super().__init__()
        self.engine = engine
        self.items = items
        self.user_confirmed = user_confirmed
        self.use_recycle_bin = use_recycle_bin

    def run(self) -> None:
        try:
            res = self.engine.delete_files(
                items=self.items,
                user_confirmed=self.user_confirmed,
                use_recycle_bin=self.use_recycle_bin,
                progress_cb=lambda msg, cur, tot: self.progress.emit(msg, cur, tot),
            )
            self.finished_delete.emit(res)
        except Exception as exc:
            self.failed_delete.emit(str(exc))


class UpdateCheckWorker(QThread):
    found_update = pyqtSignal(object)
    up_to_date = pyqtSignal()

    def run(self) -> None:
        info = check_windows_update(APP_VERSION)
        if info is not None:
            self.found_update.emit(info)
        else:
            self.up_to_date.emit()


class VoiceListenWorker(QThread):
    heard = pyqtSignal(bool, str)

    def run(self) -> None:
        ok, txt = listen_windows_voice_command(timeout_sec=7)
        self.heard.emit(ok, txt)


class MainWindow(QMainWindow):
    """Main window for S.D.PHONE CLEANER."""

    def __init__(self, engine: CleanerEngine | None = None, icon_path: str | None = None, auto_check_updates: bool = True) -> None:
        super().__init__()
        self.engine = engine or CleanerEngine()
        self.portal = PortalServerThread()
        self.targets: list[DeviceTarget] = []
        self.current_scan: ScanResult | None = None
        self.scan_worker: ScanWorker | None = None
        self.delete_worker: DeleteWorker | None = None
        self.update_worker: UpdateCheckWorker | None = None
        self.pending_update: WinUpdateInfo | None = None
        self.ai_memory = AIBrainMemory.load()
        self.voice_guide = WindowsVoiceGuide(enabled=auto_check_updates and self.ai_memory.ai_enabled, memory=self.ai_memory)

        self.active_category_filter: FileCategory | None = None
        self.active_social_filter: str | None = None
        self.filtered_table_items: list[FileItem] = []
        self.dup_photo_cards: list[DuplicateGroupCard] = []
        self.dup_file_cards: list[DuplicateGroupCard] = []

        self.setWindowTitle(f"S.D.PHONE CLEANER v{APP_VERSION} — Phone & Windows 11 Storage Cleaner")
        self.resize(1240, 780)
        self.setMinimumSize(980, 650)
        if icon_path and os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self._build_ui(icon_path)
        self.refresh_devices()
        greet, greet_en = time_of_day_greeting_pair(self.ai_memory)
        self.lbl_ai_advice.setText(f"🤖 {greet}")
        if auto_check_updates:
            self.voice_guide.speak(greet, english_fallback=greet_en)
            self.check_for_updates(silent=True)

    def _build_ui(self, icon_path: str | None) -> None:
        self.cyber_bg = FullCyberCanvasWidget()
        self.setCentralWidget(self.cyber_bg)
        root_lay = QHBoxLayout(self.cyber_bg)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # --- LEFT SIDEBAR ---
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(245)
        side_lay = QVBoxLayout(sidebar)
        side_lay.setContentsMargins(16, 20, 16, 16)
        side_lay.setSpacing(8)

        brand_row = QHBoxLayout()
        logo_lbl = QLabel()
        logo_lbl.setFixedSize(40, 40)
        if icon_path and os.path.exists(icon_path):
            pix = QPixmap(icon_path)
            if not pix.isNull():
                logo_lbl.setPixmap(pix.scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        lbl_brand = QLabel("S.D.PHONE CLEANER")
        lbl_brand.setObjectName("BrandTitle")
        lbl_sub = QLabel(f"Windows 11 • Android • v{APP_VERSION}")
        lbl_sub.setObjectName("BrandSub")
        brand_text.addWidget(lbl_brand)
        brand_text.addWidget(lbl_sub)
        brand_row.addWidget(logo_lbl)
        brand_row.addLayout(brand_text)
        side_lay.addLayout(brand_row)
        side_lay.addSpacing(14)

        self.nav_buttons: list[QPushButton] = []
        nav_specs = [
            ("🏠  Dashboard", 0),
            ("📁  Social && Storage Data", 1),
            ("🖼️  Duplicate Photos", 2),
            ("📑  Duplicate Files", 3),
            ("🛡️  Boost, Risk && Updates", 4),
        ]
        for label, page_idx in nav_specs:
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.setProperty("active", page_idx == 0)
            btn.clicked.connect(lambda _, idx=page_idx: self.switch_page(idx))
            side_lay.addWidget(btn)
            self.nav_buttons.append(btn)

        side_lay.addSpacing(8)
        self.jarvis_sidebar = JarvisHudPanel(compact=True)
        side_lay.addWidget(self.jarvis_sidebar)
        side_lay.addStretch()

        trust_box = QFrame()
        trust_box.setObjectName("BlueBanner")
        tb_lay = QVBoxLayout(trust_box)
        tb_lay.setContentsMargins(12, 10, 12, 10)
        tb_title = QLabel("🛡️ Permission-Gated")
        tb_title.setStyleSheet("color: #0B57D0; font-weight: 800; font-size: 12px;")
        tb_desc = QLabel(
            "Connects via native Windows MTP or local folders and always asks permission before deleting."
        )
        tb_desc.setWordWrap(True)
        tb_desc.setStyleSheet("color: #1E3A8A; font-size: 11px;")
        tb_lay.addWidget(tb_title)
        tb_lay.addWidget(tb_desc)
        side_lay.addWidget(trust_box)

        root_lay.addWidget(sidebar)

        # --- RIGHT CONTENT AREA ---
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        # Top Bar
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_lay = QVBoxLayout(top_bar)
        top_lay.setContentsMargins(20, 14, 20, 12)
        top_lay.setSpacing(8)

        controls_row = QHBoxLayout()
        controls_row.setSpacing(8)

        lbl_dev = QLabel("Device:")
        lbl_dev.setStyleSheet("font-weight: 700; color: #334155;")
        self.combo_devices = QComboBox()
        self.combo_devices.setMinimumWidth(180)
        self.combo_devices.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.combo_devices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_devices.setMinimumContentsLength(10)

        self.btn_refresh = QPushButton("↻ Refresh")
        self.btn_refresh.setObjectName("SecondaryBtn")
        self.btn_refresh.clicked.connect(self.refresh_devices)

        self.btn_browse = QPushButton("📂 Pick Folder")
        self.btn_browse.setObjectName("SecondaryBtn")
        self.btn_browse.clicked.connect(self.pick_custom_folder)

        self.btn_demo = QPushButton("📱 Sample Phone")
        self.btn_demo.setObjectName("SecondaryBtn")
        self.btn_demo.clicked.connect(self.load_demo_phone)

        self.btn_scan = QPushButton("🔍 Scan Storage")
        self.btn_scan.setObjectName("PrimaryBtn")
        self.btn_scan.clicked.connect(self.start_scan)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("SecondaryBtn")
        self.btn_stop.setVisible(False)
        self.btn_stop.clicked.connect(self.cancel_scan)

        self.btn_portal = QPushButton("📲 Phone && Download")
        self.btn_portal.setObjectName("SecondaryBtn")
        self.btn_portal.clicked.connect(self.open_portal_dialog)

        self.btn_ai_setup = QPushButton("🤖 AI Voice")
        self.btn_ai_setup.setObjectName("SecondaryBtn")
        self.btn_ai_setup.clicked.connect(self.open_ai_setup_dialog)

        self.btn_top_updates = QPushButton("🔄 Updates")
        self.btn_top_updates.setObjectName("SecondaryBtn")
        self.btn_top_updates.clicked.connect(lambda: self.check_for_updates(silent=False))

        controls_row.addWidget(lbl_dev)
        controls_row.addWidget(self.combo_devices, 1)
        controls_row.addWidget(self.btn_refresh)
        controls_row.addWidget(self.btn_browse)
        controls_row.addWidget(self.btn_demo)
        controls_row.addWidget(self.btn_scan)
        controls_row.addWidget(self.btn_stop)
        controls_row.addWidget(self.btn_portal)
        controls_row.addWidget(self.btn_ai_setup)
        controls_row.addWidget(self.btn_top_updates)
        top_lay.addLayout(controls_row)

        # In-App Screen-Aware AI Copilot Advice Strip + Quick Ask Bar
        ai_strip = QHBoxLayout()
        self.lbl_ai_advice = QLabel("🤖 AI Copilot: Ready — ask about photos, duplicates, or toggle Live Mic.")
        self.lbl_ai_advice.setStyleSheet("color: #0B57D0; font-size: 12px; font-weight: 600;")
        self.inp_ai_ask = QLineEdit()
        self.inp_ai_ask.setPlaceholderText("Ask AI...")
        self.inp_ai_ask.setMinimumWidth(165)
        self.inp_ai_ask.setMaximumWidth(210)
        self.inp_ai_ask.setMaximumHeight(28)
        self.inp_ai_ask.returnPressed.connect(self._on_ask_ai_submitted)
        self.btn_ai_listen = QPushButton("🎙️ Live Mic: OFF")
        self.btn_ai_listen.setObjectName("PrimaryBtn")
        self.btn_ai_listen.setCheckable(True)
        self.btn_ai_listen.setMaximumHeight(28)
        self.btn_ai_listen.setStyleSheet("padding: 4px 12px; border-radius: 9px; font-weight: 700; font-size: 12px;")
        self.btn_ai_listen.setToolTip("Toggle continuous voice command listening on PC microphone")
        self.btn_ai_listen.clicked.connect(self.toggle_voice_command_listen)
        self.btn_ai_mute = QPushButton("🔊 Sound ON" if self.ai_memory.ai_enabled else "🔇 Muted")
        self.btn_ai_mute.setObjectName("SecondaryBtn")
        self.btn_ai_mute.setMaximumHeight(28)
        self.btn_ai_mute.clicked.connect(self.toggle_ai_mute)
        self.btn_ai_speak = QPushButton("🔊 Guide Me")
        self.btn_ai_speak.setObjectName("SecondaryBtn")
        self.btn_ai_speak.setMaximumHeight(28)
        self.btn_ai_speak.clicked.connect(self.speak_current_screen_advice)
        ai_strip.addWidget(self.lbl_ai_advice, 1)
        ai_strip.addWidget(self.inp_ai_ask)
        ai_strip.addWidget(self.btn_ai_listen)
        ai_strip.addWidget(self.btn_ai_mute)
        ai_strip.addWidget(self.btn_ai_speak)
        top_lay.addLayout(ai_strip)

        status_row = QHBoxLayout()
        self.lbl_status = QLabel("Ready — Select a device or folder and click Scan Storage.")
        self.lbl_status.setObjectName("MutedText")
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(260)
        self.progress_bar.setVisible(False)
        status_row.addWidget(self.lbl_status, 1)
        status_row.addWidget(self.progress_bar)
        top_lay.addLayout(status_row)

        # Auto-Update Notification Banner (hidden unless a newer GitHub version is found)
        self.update_banner = QFrame()
        self.update_banner.setObjectName("BlueBanner")
        self.update_banner.setVisible(False)
        ub_lay = QHBoxLayout(self.update_banner)
        ub_lay.setContentsMargins(12, 8, 12, 8)
        self.lbl_update_msg = QLabel("")
        self.lbl_update_msg.setStyleSheet("color: #0B57D0; font-weight: 700; font-size: 12px;")
        self.btn_apply_update = QPushButton("⬇ Update Now")
        self.btn_apply_update.setObjectName("PrimaryBtn")
        self.btn_apply_update.clicked.connect(self.apply_pending_update)
        self.btn_dismiss_update = QPushButton("✕")
        self.btn_dismiss_update.setObjectName("SecondaryBtn")
        self.btn_dismiss_update.clicked.connect(lambda: self.update_banner.setVisible(False))
        ub_lay.addWidget(self.lbl_update_msg, 1)
        ub_lay.addWidget(self.btn_apply_update)
        ub_lay.addWidget(self.btn_dismiss_update)
        top_lay.addWidget(self.update_banner)

        right_col.addWidget(top_bar)

        # Stacked Pages
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget { background: transparent; }")
        for pg in [
            self._build_dashboard_page(),
            self._build_all_data_page(),
            self._build_dup_photos_page(),
            self._build_dup_files_page(),
            self._build_safety_page(),
        ]:
            pg.setObjectName("PageContainer")
            self.stack.addWidget(pg)
        right_col.addWidget(self.stack, 1)

        root_lay.addLayout(right_col, 1)

    # ---------------- PAGE BUILDERS ----------------
    def _build_dashboard_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)

        title = QLabel("Device Storage Overview")
        title.setObjectName("SectionTitle")
        lay.addWidget(title)

        self.aurora_hero = LiveAuroraHero(on_scan=self.start_scan)
        lay.addWidget(self.aurora_hero)

        # Summary card + bar
        summary_card = QFrame()
        summary_card.setObjectName("Card")
        s_lay = QVBoxLayout(summary_card)
        s_lay.setContentsMargins(18, 16, 18, 16)
        s_lay.setSpacing(10)

        top_s = QHBoxLayout()
        self.lbl_dash_device = QLabel("No scan completed yet")
        self.lbl_dash_device.setStyleSheet("font-size: 16px; font-weight: 700; color: #0B57D0;")
        self.lbl_dash_reclaim = QLabel("Reclaimable Duplicates: 0 B")
        self.lbl_dash_reclaim.setStyleSheet(
            "background: #E8F0FE; color: #0B57D0; padding: 6px 12px; border-radius: 10px; font-weight: 700;"
        )
        top_s.addWidget(self.lbl_dash_device)
        top_s.addStretch()
        top_s.addWidget(self.lbl_dash_reclaim)
        s_lay.addLayout(top_s)

        self.breakdown_bar = StorageBreakdownBar()
        s_lay.addWidget(self.breakdown_bar)

        legend_row = QHBoxLayout()
        for cat in FileCategory:
            lbl = QLabel(f"● {cat.value}")
            lbl.setStyleSheet(f"color: {CATEGORY_COLORS[cat]}; font-weight: 600; font-size: 12px;")
            legend_row.addWidget(lbl)
        legend_row.addStretch()
        s_lay.addLayout(legend_row)
        lay.addWidget(summary_card)

        # Category Cards Grid
        grid = QGridLayout()
        grid.setSpacing(12)
        self.cat_cards: dict[FileCategory, StatCard] = {}
        positions = [
            (FileCategory.PHOTOS, "📷  Photos", 0, 0, "Gallery"),
            (FileCategory.VIDEOS, "🎬  Videos", 0, 1, "Media"),
            (FileCategory.APKS, "📦  APKs (App Installers)", 0, 2, "Packages"),
            (FileCategory.AUDIO, "🎵  Audio & Music", 1, 0, "Sound"),
            (FileCategory.FILES, "📄  Files & Documents", 1, 1, "Docs"),
        ]
        for cat, label_txt, r, c, badge_txt in positions:
            card = StatCard(label_txt, "0 B", "0 files", accent=CATEGORY_COLORS[cat], badge=badge_txt)
            self.cat_cards[cat] = card
            grid.addWidget(card, r, c)

        self.card_dups_summary = StatCard("♻️  Duplicates Found", "0 B", "0 duplicate groups", accent="#DC2626", badge="Reclaimable")
        grid.addWidget(self.card_dups_summary, 1, 2)
        lay.addLayout(grid)

        # Quick Action Cards
        action_card = QFrame()
        action_card.setObjectName("Card")
        ac_lay = QHBoxLayout(action_card)
        ac_lay.setContentsMargins(18, 14, 18, 14)
        ac_info = QVBoxLayout()
        ac_t = QLabel("Quick Actions (Always Asks Permission First)")
        ac_t.setStyleSheet("font-weight: 700; font-size: 14px; color: #0F172A;")
        ac_d = QLabel("Inspect Photos, Videos, APKs, Documents or review detected Duplicate Photos & Files before granting permission to clean.")
        ac_d.setWordWrap(True)
        ac_d.setObjectName("MutedText")
        ac_info.addWidget(ac_t)
        ac_info.addWidget(ac_d)
        ac_lay.addLayout(ac_info, 1)

        btn_go_all = QPushButton("Browse All Data")
        btn_go_all.setObjectName("SecondaryBtn")
        btn_go_all.clicked.connect(lambda: self.switch_page(1))
        btn_go_photos = QPushButton("Review Duplicate Photos")
        btn_go_photos.setObjectName("PrimaryBtn")
        btn_go_photos.clicked.connect(lambda: self.switch_page(2))
        btn_go_files = QPushButton("Review Duplicate Files")
        btn_go_files.setObjectName("SecondaryBtn")
        btn_go_files.clicked.connect(lambda: self.switch_page(3))

        ac_lay.addWidget(btn_go_all)
        ac_lay.addWidget(btn_go_photos)
        ac_lay.addWidget(btn_go_files)
        lay.addWidget(action_card)

        # Phone Manager Tools & Protectors Strip (Preview Emoji Parity)
        tools_card = QFrame()
        tools_card.setObjectName("Card")
        tc_lay = QVBoxLayout(tools_card)
        tc_lay.setContentsMargins(16, 12, 16, 12)
        tc_lay.setSpacing(8)
        tc_hdr = QLabel("🛠️ Tools & Protectors (UPI Protector • Recent Deleted Backup • Live Telemetry)")
        tc_hdr.setStyleSheet("font-weight: 800; font-size: 13px; color: #0B57D0;")
        tc_lay.addWidget(tc_hdr)
        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        tool_buttons = [
            ("📊 Data Usage", lambda: self.switch_page(4)),
            ("🔋 Battery mAh", lambda: self.switch_page(4)),
            ("✨ Deep Cleanup", lambda: self.switch_page(2)),
            ("💳 UPI Protector", self.open_upi_protector_dialog),
            ("♻️ Recent Deleted & Backup", self.open_backup_vault_dialog),
            ("🛡️ Viruses & Risks", self.run_risk_file_scan),
        ]
        for lbl, handler in tool_buttons:
            tb = QPushButton(lbl)
            tb.setObjectName("SecondaryBtn")
            tb.clicked.connect(handler)
            tools_row.addWidget(tb)
        tc_lay.addLayout(tools_row)
        lay.addWidget(tools_card)

        lay.addStretch()
        return page

    def _build_all_data_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel("All Device Storage Data")
        title.setObjectName("SectionTitle")
        head.addWidget(title)
        head.addStretch()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search filename, .apk, .mp4, folder...")
        self.search_input.setFixedWidth(280)
        self.search_input.textChanged.connect(self._refresh_all_data_table)
        head.addWidget(self.search_input)
        lay.addLayout(head)

        # Category Filter Chips
        chips_row = QHBoxLayout()
        self.filter_chips: dict[FileCategory | None, QPushButton] = {}
        chip_defs: list[tuple[str, FileCategory | None]] = [
            ("All Data", None),
            ("Photos", FileCategory.PHOTOS),
            ("Videos", FileCategory.VIDEOS),
            ("APKs", FileCategory.APKS),
            ("Audio", FileCategory.AUDIO),
            ("Files && Docs", FileCategory.FILES),
        ]
        for text, cat in chip_defs:
            btn = QPushButton(text)
            btn.setObjectName("FilterChip")
            btn.setProperty("active", cat is None)
            btn.clicked.connect(lambda _, c=cat: self._set_category_filter(c))
            chips_row.addWidget(btn)
            self.filter_chips[cat] = btn
        chips_row.addStretch()

        self.btn_delete_table = QPushButton("🗑️ Delete Selected (0)")
        self.btn_delete_table.setObjectName("DangerBtn")
        self.btn_delete_table.setEnabled(False)
        self.btn_delete_table.clicked.connect(self._delete_from_table)
        chips_row.addWidget(self.btn_delete_table)
        lay.addLayout(chips_row)

        # Social Media Platform Filter Chips
        social_row = QHBoxLayout()
        lbl_soc = QLabel("Social Media:")
        lbl_soc.setStyleSheet("font-weight: 700; color: #0B57D0; font-size: 12px;")
        social_row.addWidget(lbl_soc)
        self.social_chips: dict[str | None, QPushButton] = {}
        for s_text, s_key in [
            ("All Sources", None),
            ("💬 WhatsApp", "WhatsApp"),
            ("💙 Messenger", "Messenger"),
            ("📸 Instagram", "Instagram"),
            ("🌐 Facebook", "Facebook"),
        ]:
            sbtn = QPushButton(s_text)
            sbtn.setObjectName("FilterChip")
            sbtn.setProperty("active", s_key is None)
            sbtn.clicked.connect(lambda _, sk=s_key: self._set_social_filter(sk))
            social_row.addWidget(sbtn)
            self.social_chips[s_key] = sbtn
        social_row.addStretch()
        lay.addLayout(social_row)

        # Split Table + Preview Pane
        split = QHBoxLayout()
        split.setSpacing(14)

        self.table_files = QTableWidget(0, 5)
        self.table_files.setHorizontalHeaderLabels(["Select", "File Name", "Category", "Size", "Modified / Path"])
        self.table_files.verticalHeader().setVisible(False)
        self.table_files.setAlternatingRowColors(True)
        self.table_files.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        header = self.table_files.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table_files.setColumnWidth(1, 240)
        self.table_files.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table_files.currentCellChanged.connect(self._on_table_row_selected)
        split.addWidget(self.table_files, 3)

        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_card.setFixedWidth(300)
        p_lay = QVBoxLayout(preview_card)
        p_lay.setContentsMargins(14, 14, 14, 14)
        p_lay.setSpacing(8)
        p_title = QLabel("File Preview & Player")
        p_title.setStyleSheet("font-weight: 700; font-size: 14px; color: #0B57D0;")
        p_lay.addWidget(p_title)

        self.preview_stack = QStackedWidget()
        self.preview_stack.setFixedHeight(210)

        self.lbl_preview_img = ClickableImageLabel("Select any file, photo, video,\naudio, or document to inspect")
        self.lbl_preview_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview_img.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_preview_img.clicked.connect(self._open_fullscreen_photo)
        self.lbl_preview_img.setStyleSheet(
            "background: #F8FAFC; border: 1px dashed #CBD5E1; border-radius: 10px; color: #64748B;"
        )
        self.preview_stack.addWidget(self.lbl_preview_img)  # index 0: Photo / Icon

        self.txt_preview_doc = QPlainTextEdit()
        self.txt_preview_doc.setReadOnly(True)
        self.txt_preview_doc.setStyleSheet(
            "background: #F8FAFC; border: 1px solid #BFDBFE; border-radius: 10px; font-family: Consolas; font-size: 11px; color: #0F172A;"
        )
        self.preview_stack.addWidget(self.txt_preview_doc)  # index 1: Text / Document reader

        # index 2: Embedded Video / Audio Player
        media_panel = QWidget()
        m_lay = QVBoxLayout(media_panel)
        m_lay.setContentsMargins(0, 0, 0, 0)
        m_lay.setSpacing(6)
        self.media_player = None
        self.audio_output = None
        self.video_widget = None
        self.media_stage = m_lay
        self.lbl_media_fallback = QLabel("▶ Select Video or Audio & Click Play")
        self.lbl_media_fallback.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_media_fallback.setStyleSheet("background: #0F172A; color: #BAE6FD; border-radius: 10px; font-weight: 700;")
        m_lay.addWidget(self.lbl_media_fallback, 1)
        self.media_slider = QSlider(Qt.Orientation.Horizontal)
        self.media_slider.sliderMoved.connect(self._seek_media)
        m_lay.addWidget(self.media_slider)
        m_btns = QHBoxLayout()
        self.btn_media_play = QPushButton("▶ Play / Pause")
        self.btn_media_play.setObjectName("PrimaryBtn")
        self.btn_media_play.clicked.connect(self._toggle_media_play)
        self.btn_media_stop = QPushButton("■ Stop")
        self.btn_media_stop.setObjectName("SecondaryBtn")
        self.btn_media_stop.clicked.connect(self._stop_media)
        m_btns.addWidget(self.btn_media_play)
        m_btns.addWidget(self.btn_media_stop)
        m_lay.addLayout(m_btns)
        self.preview_stack.addWidget(media_panel)  # index 2: Video/Audio

        p_lay.addWidget(self.preview_stack)

        # Gallery Prev / Next arrow bar so user doesn't have to exit/re-click every photo
        nav_preview_row = QHBoxLayout()
        self.btn_prev_preview = QPushButton("◀ Prev")
        self.btn_prev_preview.setObjectName("SecondaryBtn")
        self.btn_prev_preview.clicked.connect(lambda: self._step_preview(-1))
        self.lbl_preview_pos = QLabel("0 / 0")
        self.lbl_preview_pos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview_pos.setStyleSheet("font-size: 11px; font-weight: 700; color: #0B57D0;")
        self.btn_next_preview = QPushButton("Next ▶")
        self.btn_next_preview.setObjectName("SecondaryBtn")
        self.btn_next_preview.clicked.connect(lambda: self._step_preview(1))
        nav_preview_row.addWidget(self.btn_prev_preview)
        nav_preview_row.addWidget(self.lbl_preview_pos, 1)
        nav_preview_row.addWidget(self.btn_next_preview)
        p_lay.addLayout(nav_preview_row)

        self.lbl_preview_meta = QLabel("")
        self.lbl_preview_meta.setWordWrap(True)
        self.lbl_preview_meta.setStyleSheet("font-size: 12px; color: #334155;")
        p_lay.addWidget(self.lbl_preview_meta)

        self.btn_open_external = QPushButton("Open / Launch File")
        self.btn_open_external.setObjectName("SecondaryBtn")
        self.btn_open_external.setEnabled(False)
        self.btn_open_external.clicked.connect(self._open_selected_externally)
        self.btn_fullscreen_photo = QPushButton("🔍 Tap / Click Photo for Fullscreen")
        self.btn_fullscreen_photo.setObjectName("PrimaryBtn")
        self.btn_fullscreen_photo.setVisible(False)
        self.btn_fullscreen_photo.clicked.connect(self._open_fullscreen_photo)
        self.current_preview_item: FileItem | None = None
        p_lay.addWidget(self.btn_fullscreen_photo)
        p_lay.addWidget(self.btn_open_external)
        p_lay.addStretch()

        split.addWidget(preview_card, 1)
        lay.addLayout(split, 1)
        return page

    def _build_dup_photos_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        top = QHBoxLayout()
        t = QLabel("Duplicate & Similar Photos")
        t.setObjectName("SectionTitle")
        top.addWidget(t)
        top.addStretch()

        btn_auto = QPushButton("Select All Extra Copies")
        btn_auto.setObjectName("SecondaryBtn")
        btn_auto.clicked.connect(lambda: self._select_extras_in_cards(self.dup_photo_cards, self._update_dup_photo_btn))
        self.btn_del_dup_photos = QPushButton("🗑️ Delete Selected Photos (0)")
        self.btn_del_dup_photos.setObjectName("DangerBtn")
        self.btn_del_dup_photos.setEnabled(False)
        self.btn_del_dup_photos.clicked.connect(
            lambda: self._delete_from_cards(self.dup_photo_cards)
        )
        top.addWidget(btn_auto)
        top.addWidget(self.btn_del_dup_photos)
        lay.addLayout(top)

        self.lbl_dup_photos_info = QLabel("Run a scan to detect exact duplicate and visually similar photos.")
        self.lbl_dup_photos_info.setObjectName("MutedText")
        lay.addWidget(self.lbl_dup_photos_info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background-color: #F4F8FF; border: none; }")
        scroll.viewport().setStyleSheet("background-color: #F4F8FF;")
        self.dup_photos_container = QWidget()
        self.dup_photos_container.setStyleSheet("background-color: #F4F8FF;")
        self.dup_photos_layout = QVBoxLayout(self.dup_photos_container)
        self.dup_photos_layout.setSpacing(12)
        self.dup_photos_layout.addStretch()
        scroll.setWidget(self.dup_photos_container)
        lay.addWidget(scroll, 1)
        return page

    def _build_dup_files_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        top = QHBoxLayout()
        t = QLabel("Duplicate Files (Videos, APKs, Documents & Audio)")
        t.setObjectName("SectionTitle")
        top.addWidget(t)
        top.addStretch()

        btn_auto = QPushButton("Select All Extra Copies")
        btn_auto.setObjectName("SecondaryBtn")
        btn_auto.clicked.connect(lambda: self._select_extras_in_cards(self.dup_file_cards, self._update_dup_file_btn))
        self.btn_del_dup_files = QPushButton("🗑️ Delete Selected Files (0)")
        self.btn_del_dup_files.setObjectName("DangerBtn")
        self.btn_del_dup_files.setEnabled(False)
        self.btn_del_dup_files.clicked.connect(
            lambda: self._delete_from_cards(self.dup_file_cards)
        )
        top.addWidget(btn_auto)
        top.addWidget(self.btn_del_dup_files)
        lay.addLayout(top)

        self.lbl_dup_files_info = QLabel("Run a scan to detect duplicate APKs, videos, PDFs, and downloads.")
        self.lbl_dup_files_info.setObjectName("MutedText")
        lay.addWidget(self.lbl_dup_files_info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background-color: #F4F8FF; border: none; }")
        scroll.viewport().setStyleSheet("background-color: #F4F8FF;")
        self.dup_files_container = QWidget()
        self.dup_files_container.setStyleSheet("background-color: #F4F8FF;")
        self.dup_files_layout = QVBoxLayout(self.dup_files_container)
        self.dup_files_layout.setSpacing(12)
        self.dup_files_layout.addStretch()
        scroll.setWidget(self.dup_files_container)
        lay.addWidget(scroll, 1)
        return page

    def _build_safety_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        t = QLabel("System Boost, Virus/Risk Scan & Auto-Updates")
        t.setObjectName("SectionTitle")
        lay.addWidget(t)

        # Live PC Telemetry Card (RAM, Battery, Network)
        sys_card = QFrame()
        sys_card.setObjectName("Card")
        sys_lay = QHBoxLayout(sys_card)
        sys_lay.setContentsMargins(16, 14, 16, 14)
        sys_lay.setSpacing(14)

        self.lbl_sys_metrics = QLabel()
        self.lbl_sys_metrics.setStyleSheet("color: #1E293B; font-size: 13px; font-weight: 600;")
        self._refresh_pc_metrics()
        sys_lay.addWidget(self.lbl_sys_metrics, 1)

        btn_risk = QPushButton("🛡️ Scan Risky APKs/EXEs")
        btn_risk.setObjectName("SecondaryBtn")
        btn_risk.clicked.connect(self.run_risk_file_scan)

        btn_upd = QPushButton("🔄 Check Updates")
        btn_upd.setObjectName("PrimaryBtn")
        btn_upd.clicked.connect(lambda: self.check_for_updates(silent=False))

        sys_lay.addWidget(btn_risk)
        sys_lay.addWidget(btn_upd)
        lay.addWidget(sys_card)

        sec_card = QFrame()
        sec_card.setObjectName("Card")
        sc_lay = QVBoxLayout(sec_card)
        sc_lay.setContentsMargins(16, 14, 16, 14)
        sc_lay.setSpacing(8)
        sc_h = QLabel("Phone Connection, Android Portal & Updates")
        sc_h.setStyleSheet("font-weight: 700; font-size: 14px; color: #0B57D0;")
        sc_p = QLabel(
            "• Connect your phone via USB File Transfer (MTP) or ADB to scan Photos, Videos, APKs, and WhatsApp/Social media.\n"
            "• Automatic update notification runs on startup and checks GitHub for new releases.\n"
            "• Every deletion is blocked until you review the file list and grant explicit permission."
        )
        sc_p.setWordWrap(True)
        sc_p.setStyleSheet("color: #334155; font-size: 13px; line-height: 1.45;")
        sc_lay.addWidget(sc_h)
        sc_lay.addWidget(sc_p)

        btn_row = QHBoxLayout()
        btn_srv = QPushButton("📲 Open Android Link && Windows Download Portal")
        btn_srv.setObjectName("PrimaryBtn")
        btn_srv.clicked.connect(self.open_portal_dialog)
        btn_zip = QPushButton("💾 Save Windows 11 Software (.zip)")
        btn_zip.setObjectName("SecondaryBtn")
        btn_zip.clicked.connect(self.save_windows_zip_dialog)
        btn_row.addWidget(btn_srv)
        btn_row.addWidget(btn_zip)
        btn_row.addStretch()
        sc_lay.addLayout(btn_row)
        lay.addWidget(sec_card)

        # JARVIS Cyber-HUD Telemetry + Scannable Direct Android APK QR Code Card
        hud_qr_row = QHBoxLayout()
        hud_qr_row.setSpacing(12)

        self.jarvis_safety = JarvisHudPanel(compact=False)
        hud_qr_row.addWidget(self.jarvis_safety, 2)

        qr_card = QFrame()
        qr_card.setObjectName("Card")
        qr_card.setFixedWidth(250)
        qc_lay = QVBoxLayout(qr_card)
        qc_lay.setContentsMargins(12, 12, 12, 12)
        qc_lay.setSpacing(6)
        qc_title = QLabel("📲 Scan for Android APK")
        qc_title.setStyleSheet("color: #0B57D0; font-weight: 800; font-size: 13px;")
        qc_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qc_img = QLabel()
        qc_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        apk_qr_pix = QPixmap()
        apk_qr_pix.loadFromData(make_qr_png_bytes(ANDROID_APK_DOWNLOAD_URL))
        if not apk_qr_pix.isNull():
            qc_img.setPixmap(apk_qr_pix.scaled(140, 140, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        qc_sub = QLabel(f"Direct v{APP_VERSION} APK Download\n(Works on Wi-Fi or Mobile Data)")
        qc_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qc_sub.setStyleSheet("color: #475569; font-size: 11px;")
        qc_lay.addWidget(qc_title)
        qc_lay.addWidget(qc_img)
        qc_lay.addWidget(qc_sub)
        hud_qr_row.addWidget(qr_card, 1)
        lay.addLayout(hud_qr_row)

        log_title = QLabel("Permission & Deletion Audit Log")
        log_title.setStyleSheet("font-weight: 700; font-size: 14px; color: #FFFFFF;")
        lay.addWidget(log_title)

        self.table_audit = QTableWidget(0, 5)
        self.table_audit.setHorizontalHeaderLabels(["Timestamp", "Requested", "Deleted", "Freed Space", "Mode"])
        self.table_audit.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_audit.setMinimumHeight(110)
        lay.addWidget(self.table_audit, 1)
        return page

    def _refresh_pc_metrics(self) -> None:
        vm = psutil.virtual_memory()
        net = psutil.net_io_counters()
        bat = psutil.sensors_battery()
        bat_txt = f"{bat.percent}% ({'Charging' if bat.power_plugged else 'On Battery'})" if bat else "Desktop AC"
        self.lbl_sys_metrics.setText(
            f"RAM: {format_bytes(vm.used)} / {format_bytes(vm.total)} ({vm.percent}% used)   •   "
            f"Battery: {bat_txt}   •   Network: ↓ {format_bytes(net.bytes_recv)} / ↑ {format_bytes(net.bytes_sent)}"
        )

    def run_risk_file_scan(self) -> None:
        self._refresh_pc_metrics()
        if not self.current_scan:
            QMessageBox.information(self, "Risk Scan", "Please run 'Scan Storage' first so we can check installers and suspicious files.")
            return
        risky_exts = {".apk", ".xapk", ".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".scr"}
        flagged = [f for f in self.current_scan.files if f.extension in risky_exts]
        if not flagged:
            QMessageBox.information(self, "Viruses & Risk Scan", "No unverified APKs, installers, or script executables found in the scanned folder.")
            return
        preview = "\n".join(f"• [{f.extension}] {f.name} ({format_bytes(f.size_bytes)})" for f in flagged[:15])
        more = f"\n...and {len(flagged) - 15} more." if len(flagged) > 15 else ""
        QMessageBox.information(
            self,
            f"Viruses & Risk Scan — {len(flagged)} Installer/Script File(s) Found",
            f"Review these executable/APK files carefully:\n\n{preview}{more}",
        )

    def check_for_updates(self, silent: bool = True) -> None:
        if self.update_worker and self.update_worker.isRunning():
            return
        if not silent:
            self.lbl_update_msg.setText(f"🔄 Checking GitHub releases (Installed: v{APP_VERSION})...")
            self.btn_apply_update.setVisible(False)
            self.update_banner.setVisible(True)
        self.update_worker = UpdateCheckWorker()
        self.update_worker.found_update.connect(lambda info: self._on_update_found(info, silent=silent))
        if not silent:
            self.update_worker.up_to_date.connect(self._on_up_to_date_manual)
        self.update_worker.start()

    def _on_up_to_date_manual(self) -> None:
        self.lbl_update_msg.setText(f"✅ You are already on the latest version (v{APP_VERSION}).")
        self.btn_apply_update.setVisible(False)
        self.update_banner.setVisible(True)
        QTimer.singleShot(3500, lambda: self.update_banner.setVisible(False) if not self.pending_update else None)

    def _on_update_found(self, info: WinUpdateInfo, silent: bool) -> None:
        self.pending_update = info
        self.btn_apply_update.setVisible(True)
        self.lbl_update_msg.setText(f"🔔 You are using an old version (v{APP_VERSION}) — Update to v{info.latest_version} ready!")
        self.update_banner.setVisible(True)
        ans = QMessageBox.question(
            self,
            "You Are Using an Old Version — Update Available",
            f"You are currently on v{APP_VERSION}.\n{info.title} (v{info.latest_version}) is now available!\n\n{info.notes}\n\nUpdate automatically right now?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.apply_pending_update()

    def apply_pending_update(self) -> None:
        if not self.pending_update:
            return
        app_root = Path(__file__).resolve().parents[1]
        self.lbl_status.setText("Downloading & applying update from GitHub...")
        ok, msg = download_and_apply_update(self.pending_update.zip_url, app_root)
        if ok:
            self.update_banner.setVisible(False)
            ans = QMessageBox.question(
                self,
                "Update Complete",
                f"{msg}\n\nRestart S.D.PHONE CLEANER now to open the updated version?",
            )
            if ans == QMessageBox.StandardButton.Yes:
                try:
                    import subprocess

                    subprocess.Popen([sys.executable, *sys.argv], cwd=str(app_root))
                    self.close()
                    QApplication.quit()
                except Exception:
                    os.execl(sys.executable, sys.executable, *sys.argv)
        else:
            QMessageBox.warning(self, "Update Failed", msg)
        self.lbl_status.setText(msg)

    # ---------------- NAVIGATION & DEVICE DISCOVERY ----------------
    def open_ai_setup_dialog(self) -> None:
        dlg = AISetupDialog(self.ai_memory, self.voice_guide, parent=self)
        dlg.exec()
        self._refresh_ai_screen_advice(speak=False)

    def speak_current_screen_advice(self) -> None:
        self._refresh_ai_screen_advice(speak=True)

    def toggle_ai_mute(self) -> None:
        next_on = not self.voice_guide.enabled
        self.voice_guide.set_enabled(next_on)
        self.btn_ai_mute.setText("🔊 Sound ON" if next_on else "🔇 Muted")
        if next_on:
            self.lbl_ai_advice.setText("🔊 AI Voice unmuted.")
            self.speak_current_screen_advice()
        else:
            if self.btn_ai_listen.isChecked():
                self.btn_ai_listen.setChecked(False)
                self.btn_ai_listen.setText("🎙️ Live Mic: OFF")
            self.lbl_ai_advice.setText("🔇 AI Voice muted — click Unmute anytime.")

    def toggle_voice_command_listen(self) -> None:
        if self.btn_ai_listen.isChecked():
            self.btn_ai_listen.setText("🎙️ Live Mic: ON")
            self.start_voice_command_listen()
        else:
            self.btn_ai_listen.setText("🎙️ Live Mic: OFF")
            self.lbl_ai_advice.setText("🤖 Live Mic paused.")

    def start_voice_command_listen(self) -> None:
        if getattr(self, "listen_worker", None) and self.listen_worker.isRunning():
            return
        self.lbl_ai_advice.setText("🎙️ Listening via Windows mic... Say 'Scan', 'Duplicates', 'WhatsApp', or 'Updates'.")
        self.listen_worker = VoiceListenWorker()
        self.listen_worker.heard.connect(self._on_voice_command_heard)
        self.listen_worker.start()

    def _on_ask_ai_submitted(self) -> None:
        txt = self.inp_ai_ask.text().strip()
        if not txt:
            return
        self.inp_ai_ask.clear()
        self._handle_ai_user_query(txt)

    def _handle_ai_user_query(self, txt: str) -> None:
        reply, en_fallback, target_page, new_lang = build_vip_voice_reply(
            txt,
            language=self.ai_memory.language,
            scan=self.current_scan,
            memory=self.ai_memory,
        )
        if new_lang:
            self.ai_memory.language = new_lang
            self.ai_memory.save()
        q = txt.lower()
        if any(k in q for k in ("upi", "pay", "gpay", "phonepe", "পেমেন্ট", "ইউপিআই")):
            self.open_upi_protector_dialog()
        elif any(k in q for k in ("backup", "restore", "recent", "ব্যাকআপ", "রিসেন্ট", "রিস্টোর")):
            self.open_backup_vault_dialog()
        elif any(k in q for k in ("hack", "spy", "virus", "risk", "হ্যাক")):
            self.switch_page(4)
            if self.current_scan:
                self.run_risk_file_scan()
        elif any(k in q for k in ("scan", "optimis", "optimiz", "স্ক্যান", "অপ্টিমাইজ", "অপটিমাইজ")) and "dup" not in q and "photo" not in q:
            self.start_scan()
        elif target_page is not None:
            self.switch_page(target_page)
        if reply:
            self.lbl_ai_advice.setText(f"🤖 \"{txt}\" → {reply}")
            if self.voice_guide.enabled:
                self.voice_guide.speak(reply, english_fallback=en_fallback)

    def _on_voice_command_heard(self, ok: bool, txt: str) -> None:
        if not ok:
            if txt == "__TIMEOUT__" and self.btn_ai_listen.isChecked():
                QTimer.singleShot(350, self.start_voice_command_listen)
                return
            self.btn_ai_listen.setChecked(False)
            self.btn_ai_listen.setText("🎙️ Live Mic: OFF")
            if txt and txt != "__TIMEOUT__":
                self.lbl_ai_advice.setText(f"🤖 {txt}")
            return
        self._handle_ai_user_query(txt)
        if self.btn_ai_listen.isChecked():
            QTimer.singleShot(2600, self.start_voice_command_listen)

    def _refresh_ai_screen_advice(self, speak: bool = False) -> None:
        advice, en_advice = analyze_in_app_screen_pair(self.stack.currentIndex(), self.current_scan, self.ai_memory)
        self.lbl_ai_advice.setText(f"🤖 AI Screen Advisor: {advice}")
        if speak:
            self.voice_guide.speak(advice, english_fallback=en_advice)

    def switch_page(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == idx)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._refresh_ai_screen_advice(speak=False)

    def refresh_devices(self) -> None:
        self.combo_devices.clear()
        self.targets = self.engine.discover_all_targets()
        if not self.targets:
            self.combo_devices.addItem("No drives/phones found — Click Pick Folder or Sample Phone")
        else:
            for t in self.targets:
                self.combo_devices.addItem(f"{t.name}  ({t.subtitle})")
        self.lbl_status.setText(f"Detected {len(self.targets)} storage target(s). Plug phone via USB File Transfer (MTP) and click Refresh.")

    def pick_custom_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Phone Folder, SD Card, or Backup Directory")
        if not folder:
            return
        target = self.engine.create_folder_target(folder)
        self.targets.insert(0, target)
        self.combo_devices.insertItem(0, f"{target.name}  ({target.subtitle})")
        self.combo_devices.setCurrentIndex(0)
        self.lbl_status.setText(f"Selected folder: {folder}. Click 'Scan Storage' to analyze.")

    def load_demo_phone(self) -> None:
        demo_dir = Path(__file__).resolve().parents[1] / "demo_phone_storage"
        created = create_demo_phone_storage(demo_dir)
        target = self.engine.create_folder_target(created, name="Sample Android Phone (Demo)")
        # Replace existing demo target if already added
        self.targets = [t for t in self.targets if t.id != target.id]
        self.targets.insert(0, target)
        self.combo_devices.clear()
        for t in self.targets:
            self.combo_devices.addItem(f"{t.name}  ({t.subtitle})")
        self.combo_devices.setCurrentIndex(0)
        self.start_scan()

    # ---------------- SCANNING ----------------
    def start_scan(self) -> None:
        if not self.targets:
            QMessageBox.information(self, "S.D.PHONE CLEANER", "Please select a folder, connect your phone via USB MTP, or click 'Sample Phone'.")
            return
        if self.scan_worker and self.scan_worker.isRunning():
            return

        idx = self.combo_devices.currentIndex()
        if idx < 0 or idx >= len(self.targets):
            return
        target = self.targets[idx]

        self.btn_scan.setEnabled(False)
        self.btn_stop.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.lbl_status.setText(f"Scanning {target.name}...")

        self.scan_worker = ScanWorker(self.engine, target)
        self.scan_worker.progress.connect(self._on_scan_progress)
        self.scan_worker.finished_scan.connect(self._on_scan_finished)
        self.scan_worker.failed_scan.connect(self._on_scan_failed)
        self.scan_worker.start()

    def cancel_scan(self) -> None:
        if self.scan_worker and self.scan_worker.isRunning():
            self.scan_worker.cancel()
            self.lbl_status.setText("Stopping scan...")

    def _on_scan_progress(self, msg: str, current: int, total: int) -> None:
        self.lbl_status.setText(msg)
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(min(current, total))
        else:
            self.progress_bar.setRange(0, 0)

    def _on_scan_failed(self, err: str) -> None:
        self.btn_scan.setEnabled(True)
        self.btn_stop.setVisible(False)
        self.progress_bar.setVisible(False)
        self.lbl_status.setText(f"Scan error: {err}")
        QMessageBox.warning(self, "Scan Error", err)

    def _on_scan_finished(self, result: ScanResult) -> None:
        self.current_scan = result
        self.btn_scan.setEnabled(True)
        self.btn_stop.setVisible(False)
        self.progress_bar.setVisible(False)

        self._populate_dashboard(result)
        self._refresh_all_data_table()
        self._populate_duplicate_views(result)
        self.ai_memory.last_device_scanned = result.target.name
        self.ai_memory.save()
        self._refresh_ai_screen_advice(speak=self.voice_guide.enabled)

        self.lbl_status.setText(
            f"Scan complete in {result.scan_duration_sec:.1f}s — "
            f"{len(result.files)} files ({format_bytes(result.total_bytes_scanned)}), "
            f"{len(result.duplicate_photos)} duplicate photo group(s), "
            f"{len(result.duplicate_files)} duplicate file group(s)."
        )

    def _populate_dashboard(self, res: ScanResult) -> None:
        self.lbl_dash_device.setText(
            f"{res.target.name}  •  Scanned {format_bytes(res.total_bytes_scanned)} ({len(res.files)} files)"
        )
        self.lbl_dash_reclaim.setText(f"Reclaimable Duplicates: {format_bytes(res.total_reclaimable_bytes)}")
        self.breakdown_bar.set_stats(res.category_stats)

        for cat, card in self.cat_cards.items():
            st = res.category_stats.get(cat)
            if st:
                card.update_values(format_bytes(st.total_bytes), f"{st.count} file(s)")

        total_groups = len(res.duplicate_photos) + len(res.duplicate_files)
        self.card_dups_summary.update_values(
            format_bytes(res.total_reclaimable_bytes),
            f"{total_groups} group(s) • Safe review",
        )
        reclaim_ratio = (res.total_reclaimable_bytes / max(1, res.total_bytes_scanned))
        health_score = max(55, min(98, int(96 - reclaim_ratio * 35)))
        self.aurora_hero.set_score_info(
            health_score,
            f"{res.target.name} • {format_bytes(res.total_bytes_scanned)} Analyzed",
            f"{len(res.files)} files scanned • {format_bytes(res.total_reclaimable_bytes)} duplicates ready for safe permission review",
        )

    # ---------------- ALL DATA TABLE ----------------
    def _set_category_filter(self, cat: FileCategory | None) -> None:
        self.active_category_filter = cat
        for c, btn in self.filter_chips.items():
            btn.setProperty("active", c == cat)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._refresh_all_data_table()

    def _set_social_filter(self, social: str | None) -> None:
        self.active_social_filter = social
        for s, btn in self.social_chips.items():
            btn.setProperty("active", s == social)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._refresh_all_data_table()

    def _refresh_all_data_table(self) -> None:
        self.table_files.setRowCount(0)
        self.filtered_table_items = []
        if not self.current_scan:
            self._update_table_delete_btn()
            return

        query = self.search_input.text().strip().lower()
        items = self.current_scan.files
        if self.active_category_filter is not None:
            items = [i for i in items if i.category == self.active_category_filter]
        if self.active_social_filter is not None:
            items = [i for i in items if i.social_source == self.active_social_filter]
        if query:
            items = [i for i in items if query in i.name.lower() or query in i.path.lower()]

        items = sorted(items, key=lambda x: x.size_bytes, reverse=True)[:1000]
        self.filtered_table_items = items
        self.table_files.setRowCount(len(items))

        for row, item in enumerate(items):
            chk_widget = QWidget()
            chk_lay = QHBoxLayout(chk_widget)
            chk_lay.setContentsMargins(0, 0, 0, 0)
            chk_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            chk = QCheckBox()
            chk.toggled.connect(self._update_table_delete_btn)
            chk_lay.addWidget(chk)
            self.table_files.setCellWidget(row, 0, chk_widget)

            self.table_files.setItem(row, 1, QTableWidgetItem(item.name))
            self.table_files.setItem(row, 2, QTableWidgetItem(item.category.value))
            self.table_files.setItem(row, 3, QTableWidgetItem(format_bytes(item.size_bytes)))
            self.table_files.setItem(row, 4, QTableWidgetItem(f"{format_timestamp(item.modified_ts)}  |  {item.path}"))

        self._update_table_delete_btn()
        if items:
            self.table_files.selectRow(0)
            self._on_table_row_selected(0, 1, -1, -1)

    def _get_checked_table_items(self) -> list[FileItem]:
        selected: list[FileItem] = []
        for row, item in enumerate(self.filtered_table_items):
            w = self.table_files.cellWidget(row, 0)
            if w:
                chk = w.findChild(QCheckBox)
                if chk and chk.isChecked():
                    selected.append(item)
        return selected

    def _update_table_delete_btn(self) -> None:
        cnt = len(self._get_checked_table_items())
        self.btn_delete_table.setText(f"🗑️ Delete Selected ({cnt})")
        self.btn_delete_table.setEnabled(cnt > 0)

    def _step_preview(self, delta: int) -> None:
        total = len(self.filtered_table_items)
        if total == 0:
            return
        cur = self.table_files.currentRow()
        if cur < 0:
            nxt = 0
        else:
            nxt = (cur + delta) % total
        self.table_files.selectRow(nxt)

    def _on_table_row_selected(self, row: int, _col: int, _prev_r: int, _prev_c: int) -> None:
        self._stop_media()
        if hasattr(self, "lbl_preview_pos"):
            tot = len(self.filtered_table_items)
            self.lbl_preview_pos.setText(f"{row + 1} / {tot}" if 0 <= row < tot else f"0 / {tot}")
        if row < 0 or row >= len(self.filtered_table_items):
            self.current_preview_item = None
            self.btn_open_external.setEnabled(False)
            self.btn_fullscreen_photo.setVisible(False)
            return
        item = self.filtered_table_items[row]
        self.current_preview_item = item
        self.btn_open_external.setEnabled(True)
        self.btn_fullscreen_photo.setVisible(item.category == FileCategory.PHOTOS)
        social_tag = f" ({item.social_source})" if item.social_source else ""
        self.lbl_preview_meta.setText(
            f"Name: {item.name}\nCategory: {item.category.value}{social_tag}\n"
            f"Size: {format_bytes(item.size_bytes)}\nModified: {format_timestamp(item.modified_ts)}\n"
            f"Path: {item.path}"
        )

        if item.category == FileCategory.PHOTOS:
            self.preview_stack.setCurrentIndex(0)
            local = self.engine.ensure_preview_file(item)
            if local and os.path.exists(local):
                pix = QPixmap(local)
                if not pix.isNull():
                    self.lbl_preview_img.setPixmap(
                        pix.scaled(260, 200, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    )
                    return

        if item.category in (FileCategory.VIDEOS, FileCategory.AUDIO):
            local = self.engine.ensure_preview_file(item)
            if local and os.path.exists(local):
                self.preview_stack.setCurrentIndex(2)
                if hasattr(self, "lbl_media_fallback"):
                    self.lbl_media_fallback.setText(f"[{item.category.value}]\nClick ▶ Play / Pause to play")
                return

        text_exts = {".txt", ".md", ".json", ".csv", ".log", ".xml", ".html", ".py", ".ini", ".yml", ".yaml"}
        if item.category == FileCategory.FILES and item.extension.lower() in text_exts:
            local = self.engine.ensure_preview_file(item)
            if local and os.path.exists(local):
                try:
                    raw = Path(local).read_text(encoding="utf-8", errors="replace")[:16000]
                    self.txt_preview_doc.setPlainText(raw or "(Empty document)")
                    self.preview_stack.setCurrentIndex(1)
                    return
                except Exception:
                    pass

        self.preview_stack.setCurrentIndex(0)
        self.lbl_preview_img.setPixmap(QPixmap())
        self.lbl_preview_img.setText(f"[{item.category.value}]\n{item.extension or 'File'}\nTap Open below to view")

    def _ensure_media_player(self) -> bool:
        if self.media_player is not None:
            return True
        if not _HAS_MULTIMEDIA or os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return False
        try:
            self.video_widget = QVideoWidget()
            self.video_widget.setStyleSheet("background: #0F172A; border-radius: 8px;")
            self.lbl_media_fallback.hide()
            self.media_stage.insertWidget(0, self.video_widget, 1)
            self.audio_output = QAudioOutput()
            self.audio_output.setVolume(0.85)
            self.media_player = QMediaPlayer()
            self.media_player.setAudioOutput(self.audio_output)
            self.media_player.setVideoOutput(self.video_widget)
            self.media_player.positionChanged.connect(self._on_media_pos)
            self.media_player.durationChanged.connect(self._on_media_dur)
            return True
        except Exception:
            self.media_player = None
            return False

    def _toggle_media_play(self) -> None:
        if not self._ensure_media_player():
            self._open_selected_externally()
            return
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            item = self.current_preview_item
            if item:
                local = self.engine.ensure_preview_file(item)
                if local and os.path.exists(local):
                    self.media_player.setSource(QUrl.fromLocalFile(local))
            self.media_player.play()

    def _stop_media(self) -> None:
        if self.media_player:
            try:
                self.media_player.stop()
            except Exception:
                pass
        if hasattr(self, "media_slider"):
            self.media_slider.setValue(0)

    def _on_media_pos(self, pos: int) -> None:
        self.media_slider.setValue(pos)

    def _on_media_dur(self, dur: int) -> None:
        self.media_slider.setRange(0, max(1, dur))

    def _seek_media(self, pos: int) -> None:
        if self.media_player:
            self.media_player.setPosition(pos)

    def _open_fullscreen_photo(self) -> None:
        item = self.current_preview_item
        if not item or item.category != FileCategory.PHOTOS:
            return
        local = self.engine.ensure_preview_file(item)
        if not local or not os.path.exists(local):
            return
        pix = QPixmap(local)
        if pix.isNull():
            return

        def step_photo(delta: int) -> tuple[QPixmap, str] | None:
            self._step_preview(delta)
            nxt = self.current_preview_item
            if not nxt or nxt.category != FileCategory.PHOTOS:
                return None
            p2 = self.engine.ensure_preview_file(nxt)
            if p2 and os.path.exists(p2):
                px2 = QPixmap(p2)
                if not px2.isNull():
                    return px2, nxt.name
            return None

        dlg = FullscreenPhotoDialog(pix, item.name, step_cb=step_photo, parent=self)
        dlg.exec()

    def open_upi_protector_dialog(self) -> None:
        suspicious_count = 0
        if self.current_scan:
            suspicious_count = sum(
                1 for f in self.current_scan.files
                if f.category == FileCategory.APKS or f.extension.lower() in {".exe", ".bat", ".vbs"}
            )
        QMessageBox.information(
            self,
            "💳 UPI Protector — Payment Shield",
            "S.D.PHONE CLEANER Payment Shield Status: ACTIVE\n\n"
            "• Protects Google Pay (GPay), PhonePe, Paytm, BHIM UPI & Amazon Pay links.\n"
            f"• Scanned Installer Risks Detected: {suspicious_count} item(s).\n"
            "• Use '🛡️ Scan Risky APKs/EXEs' in System Boost & Risks to inspect installers before payment.",
        )

    def open_backup_vault_dialog(self) -> None:
        entries = self.engine.list_backup_vault()
        dlg = QDialog(self)
        dlg.setWindowTitle("♻️ Recent Deleted & Backup Vault")
        dlg.resize(680, 460)
        lay = QVBoxLayout(dlg)
        info = QLabel(
            f"{len(entries)} recoverable item(s) saved before deletion. "
            "Select an item to Restore to its original folder or Erase permanently."
        )
        info.setWordWrap(True)
        info.setStyleSheet("font-weight: 700; color: #0B57D0;")
        lay.addWidget(info)

        tbl = QTableWidget(len(entries), 4)
        tbl.setHorizontalHeaderLabels(["Name", "Category", "Size", "Deleted At"])
        tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for r, e in enumerate(entries):
            tbl.setItem(r, 0, QTableWidgetItem(str(e.get("name", ""))))
            tbl.setItem(r, 1, QTableWidgetItem(str(e.get("category", ""))))
            tbl.setItem(r, 2, QTableWidgetItem(format_bytes(int(e.get("size_bytes", 0)))))
            tbl.setItem(r, 3, QTableWidgetItem(str(e.get("deleted_at", ""))))
        lay.addWidget(tbl, 1)

        btns = QHBoxLayout()
        btn_restore = QPushButton("♻️ Restore Selected")
        btn_restore.setObjectName("PrimaryBtn")
        btn_erase = QPushButton("🗑️ Erase Selected")
        btn_erase.setObjectName("DangerBtn")
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(dlg.accept)

        def do_restore() -> None:
            row = tbl.currentRow()
            if row < 0 or row >= len(entries):
                return
            ok, msg = self.engine.restore_backup_item(str(entries[row]["id"]))
            QMessageBox.information(dlg, "Restore Backup", msg)
            if ok:
                dlg.accept()
                if self.targets:
                    self.start_scan()

        def do_erase() -> None:
            row = tbl.currentRow()
            if row < 0 or row >= len(entries):
                return
            self.engine.delete_backup_item(str(entries[row]["id"]))
            dlg.accept()
            self.open_backup_vault_dialog()

        btn_restore.clicked.connect(do_restore)
        btn_erase.clicked.connect(do_erase)
        btns.addWidget(btn_restore)
        btns.addWidget(btn_erase)
        btns.addStretch()
        btns.addWidget(btn_close)
        lay.addLayout(btns)
        dlg.exec()

    def _open_selected_externally(self) -> None:
        item = self.current_preview_item
        if not item:
            return
        local = self.engine.ensure_preview_file(item)
        if local and os.path.exists(local):
            QDesktopServices.openUrl(QUrl.fromLocalFile(local))
        else:
            QMessageBox.information(self, "Preview", f"Cannot open {item.name} directly from this device mode.")

    # ---------------- DUPLICATE VIEWS ----------------
    def _clear_layout_cards(self, layout: QVBoxLayout) -> None:
        while layout.count() > 1:
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def _populate_duplicate_views(self, res: ScanResult) -> None:
        self._clear_layout_cards(self.dup_photos_layout)
        self._clear_layout_cards(self.dup_files_layout)
        self.dup_photo_cards = []
        self.dup_file_cards = []

        if res.duplicate_photos:
            reclaim_p = sum(g.reclaimable_bytes for g in res.duplicate_photos)
            self.lbl_dup_photos_info.setText(
                f"Found {len(res.duplicate_photos)} duplicate/similar photo group(s) — can free up to {format_bytes(reclaim_p)}."
            )
            for grp in res.duplicate_photos:
                card = DuplicateGroupCard(
                    grp,
                    resolve_preview=self.engine.ensure_preview_file,
                    on_selection_changed=self._update_dup_photo_btn,
                )
                self.dup_photos_layout.insertWidget(self.dup_photos_layout.count() - 1, card)
                self.dup_photo_cards.append(card)
        else:
            self.lbl_dup_photos_info.setText("No duplicate or visually similar photos found.")

        if res.duplicate_files:
            reclaim_f = sum(g.reclaimable_bytes for g in res.duplicate_files)
            self.lbl_dup_files_info.setText(
                f"Found {len(res.duplicate_files)} duplicate file group(s) — can free up to {format_bytes(reclaim_f)}."
            )
            for grp in res.duplicate_files:
                card = DuplicateGroupCard(
                    grp,
                    resolve_preview=None,
                    on_selection_changed=self._update_dup_file_btn,
                )
                self.dup_files_layout.insertWidget(self.dup_files_layout.count() - 1, card)
                self.dup_file_cards.append(card)
        else:
            self.lbl_dup_files_info.setText("No duplicate files (videos, APKs, documents, audio) found.")

        self._update_dup_photo_btn()
        self._update_dup_file_btn()

    def _select_extras_in_cards(self, cards: list[DuplicateGroupCard], update_fn: Callable[[], None]) -> None:
        for card in cards:
            card.select_all_except_best()
        update_fn()

    def _update_dup_photo_btn(self) -> None:
        cnt = sum(len(c.get_checked_items()) for c in self.dup_photo_cards)
        self.btn_del_dup_photos.setText(f"🗑️ Delete Selected Photos ({cnt})")
        self.btn_del_dup_photos.setEnabled(cnt > 0)

    def _update_dup_file_btn(self) -> None:
        cnt = sum(len(c.get_checked_items()) for c in self.dup_file_cards)
        self.btn_del_dup_files.setText(f"🗑️ Delete Selected Files ({cnt})")
        self.btn_del_dup_files.setEnabled(cnt > 0)

    # ---------------- MANDATORY PERMISSION-GATED DELETION ----------------
    def _delete_from_table(self) -> None:
        items = self._get_checked_table_items()
        self._request_permission_and_delete(items)

    def _delete_from_cards(self, cards: list[DuplicateGroupCard]) -> None:
        items: list[FileItem] = []
        for card in cards:
            items.extend(card.get_checked_items())
        self._request_permission_and_delete(items)

    def _request_permission_and_delete(self, items: list[FileItem]) -> None:
        if not items:
            return
        dlg = PermissionDialog(items, parent=self)
        dlg.exec()
        if not dlg.permission_granted:
            self.lbl_status.setText("Deletion cancelled — no permission granted, all files kept safely.")
            return

        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(items))
        self.delete_worker = DeleteWorker(
            engine=self.engine,
            items=items,
            user_confirmed=True,
            use_recycle_bin=dlg.use_recycle_bin,
        )
        self.delete_worker.progress.connect(self._on_scan_progress)
        self.delete_worker.finished_delete.connect(self._on_delete_finished)
        self.delete_worker.failed_delete.connect(self._on_scan_failed)
        self.delete_worker.start()

    def _on_delete_finished(self, res: DeleteResult) -> None:
        self.progress_bar.setVisible(False)
        self._refresh_audit_log()
        self.ai_memory.total_freed_lifetime += res.freed_bytes
        self.ai_memory.cleanup_sessions += 1
        self.ai_memory.save()
        mode = "moved to Recycle Bin" if res.used_recycle_bin else "deleted"
        msg = f"Successfully {mode} {len(res.deleted_paths)} file(s), freeing {format_bytes(res.freed_bytes)}."
        if res.failed_items:
            msg += f"\n{len(res.failed_items)} item(s) could not be deleted."
        QMessageBox.information(self, "S.D.PHONE CLEANER — Cleanup Complete", msg)
        # Re-scan current target so dashboard & duplicates reflect live state
        self.start_scan()

    def _refresh_audit_log(self) -> None:
        logs = self.engine.permission_log
        self.table_audit.setRowCount(len(logs))
        for row, entry in enumerate(reversed(logs)):
            self.table_audit.setItem(row, 0, QTableWidgetItem(entry["timestamp"]))
            self.table_audit.setItem(row, 1, QTableWidgetItem(str(entry["requested"])))
            self.table_audit.setItem(row, 2, QTableWidgetItem(str(entry["deleted"])))
            self.table_audit.setItem(row, 3, QTableWidgetItem(format_bytes(entry["freed_bytes"])))
            mode = "Recycle Bin (Permitted)" if entry["recycle_bin"] else "Direct Delete (Permitted)"
            self.table_audit.setItem(row, 4, QTableWidgetItem(mode))

    # ---------------- ANDROID PORTAL & ZIP DOWNLOAD ----------------
    def open_portal_dialog(self) -> None:
        phone_url = self.portal.start()
        win_url = self.portal.windows_download_url
        qr_bytes = make_qr_png_bytes(phone_url)
        apk_qr_bytes = make_qr_png_bytes(ANDROID_APK_DOWNLOAD_URL)
        dlg = PhonePortalDialog(
            phone_url=phone_url,
            win_download_url=win_url,
            qr_png_bytes=qr_bytes,
            on_save_zip=self.save_windows_zip_dialog,
            apk_qr_bytes=apk_qr_bytes,
            apk_url=ANDROID_APK_DOWNLOAD_URL,
            parent=self,
        )
        dlg.exec()

    def save_windows_zip_dialog(self) -> None:
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save S.D.PHONE CLEANER Windows 11 Package",
            str(Path.home() / "Downloads" / "SD_PHONE_CLEANER_Windows11.zip"),
            "ZIP Archive (*.zip)",
        )
        if not save_path:
            return
        data = create_windows_zip_bytes()
        Path(save_path).write_bytes(data)
        QMessageBox.information(
            self,
            "Package Saved",
            f"Saved downloadable Windows 11 package to:\n{save_path}",
        )

    def closeEvent(self, event) -> None:
        self._stop_media()
        self.voice_guide.stop()
        if hasattr(self, "cyber_bg"):
            self.cyber_bg.stop_animation()
        if hasattr(self, "aurora_hero"):
            self.aurora_hero.stop_animation()
        if hasattr(self, "jarvis_sidebar"):
            self.jarvis_sidebar.stop_animation()
        if hasattr(self, "jarvis_safety"):
            self.jarvis_safety.stop_animation()
        if self.update_worker and self.update_worker.isRunning():
            self.update_worker.quit()
            self.update_worker.wait(800)
        self.portal.stop()
        super().closeEvent(event)
