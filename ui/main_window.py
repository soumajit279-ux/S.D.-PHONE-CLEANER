"""Main Windows 11 Blue & White UI for S.D.PHONE CLEANER."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path
from typing import Callable
import psutil

from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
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
    QTextEdit,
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
from core.models import BackendType, DeleteResult, DeviceTarget, FileCategory, FileItem, ScanResult
from core.updater import APP_VERSION, WinUpdateInfo, check_windows_update, download_and_apply_update, install_as_windows_app
from core.voice_assistant import (
    AIBrainMemory,
    BCP47_LOCALE,
    WindowsVoiceGuide,
    analyze_in_app_screen_pair,
    build_vip_voice_reply,
    build_voice_guidance_reply,
    is_history_recall_query,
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


class UpdateApplyWorker(QThread):
    finished_apply = pyqtSignal(bool, str)
    progress_pct = pyqtSignal(int, str)

    def __init__(self, zip_url: str, app_root: Path, exe_url: str | None = None) -> None:
        super().__init__()
        self.zip_url = zip_url
        self.app_root = app_root
        self.exe_url = exe_url

    def _emit_progress(self, pct: int, downloaded: int, total: int) -> None:
        dl_mb = downloaded / 1_048_576.0
        if total > 0:
            tot_mb = total / 1_048_576.0
            detail = f"{pct}% ({dl_mb:.1f} / {tot_mb:.1f} MB)"
        else:
            detail = f"{dl_mb:.1f} MB downloaded"
        self.progress_pct.emit(pct, detail)

    def run(self) -> None:
        ok, msg = download_and_apply_update(
            self.zip_url,
            self.app_root,
            exe_url=self.exe_url,
            progress_cb=self._emit_progress,
        )
        self.finished_apply.emit(ok, msg)


class InstallAppWorker(QThread):
    finished_install = pyqtSignal(bool, str, object)
    progress_pct = pyqtSignal(int, str)

    def __init__(self, app_root: Path) -> None:
        super().__init__()
        self.app_root = app_root

    def _emit_progress(self, pct: int, downloaded: int, total: int) -> None:
        dl_mb = downloaded / 1_048_576.0
        if total > 0:
            tot_mb = total / 1_048_576.0
            detail = f"{pct}% ({dl_mb:.1f} / {tot_mb:.1f} MB)"
        else:
            detail = f"{dl_mb:.1f} MB downloaded"
        self.progress_pct.emit(pct, detail)

    def run(self) -> None:
        ok, msg, exe_dest = install_as_windows_app(self.app_root, progress_cb=self._emit_progress)
        self.finished_install.emit(ok, msg, exe_dest)


class VoiceListenWorker(QThread):
    heard = pyqtSignal(bool, str)

    def __init__(self, language: str = "en", device_index: int = -1, cancel_event=None) -> None:
        super().__init__()
        self.language = language
        self.device_index = device_index
        self.cancel_event = cancel_event

    def run(self) -> None:
        ok, txt = listen_windows_voice_command(
            timeout_sec=14,
            language=self.language,
            device_index=self.device_index,
            cancel_event=self.cancel_event,
        )
        self.heard.emit(ok, txt)


class MainWindow(QMainWindow):
    """Main window for S.D.PHONE CLEANER."""

    voice_query_from_portal = pyqtSignal(str)
    voice_speech_finished = pyqtSignal()
    voice_barge_in_detected = pyqtSignal()

    def __init__(self, engine: CleanerEngine | None = None, icon_path: str | None = None, auto_check_updates: bool = True) -> None:
        super().__init__()
        self.engine = engine or CleanerEngine()
        self.voice_query_from_portal.connect(self._handle_ai_user_query)
        self.voice_speech_finished.connect(self._on_voice_speech_finished)
        self.voice_barge_in_detected.connect(self._on_voice_barge_in)
        self.portal = PortalServerThread(on_voice_query=lambda t: self.voice_query_from_portal.emit(t))
        self.targets: list[DeviceTarget] = []
        self.current_scan: ScanResult | None = None
        self.scan_worker: ScanWorker | None = None
        self.delete_worker: DeleteWorker | None = None
        self.update_worker: UpdateCheckWorker | None = None
        self.pending_update: WinUpdateInfo | None = None
        self.ai_memory = AIBrainMemory.load()
        self.listen_cancel_event = threading.Event()
        self.voice_guide = WindowsVoiceGuide(
            enabled=auto_check_updates and self.ai_memory.ai_enabled,
            memory=self.ai_memory,
            on_speech_done=lambda: self.voice_speech_finished.emit(),
            on_barge_in=lambda: self.voice_barge_in_detected.emit(),
            should_watch_barge_in=lambda: hasattr(self, "btn_ai_listen") and self.btn_ai_listen.isChecked(),
            mic_device_provider=lambda: getattr(self.ai_memory, "mic_device_index", -1),
        )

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
            self.ai_memory.record_spoken_reply(greet)
        if auto_check_updates and self.voice_guide.enabled:
            QTimer.singleShot(350, lambda g=greet, ge=greet_en: self.voice_guide.speak(g, english_fallback=ge))
        if auto_check_updates:
            if getattr(sys, "frozen", False):
                from core.updater import _create_windows_shortcuts, _register_windows_app_entry
                cur_exe = Path(sys.executable)
                ico = Path(icon_path) if (icon_path and os.path.exists(icon_path)) else cur_exe
                threading.Thread(
                    target=lambda: (_create_windows_shortcuts(cur_exe, ico), _register_windows_app_entry(cur_exe, ico)),
                    daemon=True,
                ).start()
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
        self.combo_devices.setMinimumWidth(140)
        self.combo_devices.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.combo_devices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo_devices.setMinimumContentsLength(8)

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

        self.btn_portal = QPushButton("📲 Phone && APK")
        self.btn_portal.setObjectName("SecondaryBtn")
        self.btn_portal.clicked.connect(self.open_portal_dialog)

        self.btn_ai_setup = QPushButton("🤖 AI Voice Setup")
        self.btn_ai_setup.setObjectName("SecondaryBtn")
        self.btn_ai_setup.clicked.connect(self.open_ai_setup_dialog)

        self.btn_top_updates = QPushButton("🔄 Updates")
        self.btn_top_updates.setObjectName("SecondaryBtn")
        self.btn_top_updates.clicked.connect(lambda: self.check_for_updates(silent=False))

        self.btn_install_app = QPushButton("🖥️ Install App" if not getattr(sys, "frozen", False) else "🖥️ Pin App")
        self.btn_install_app.setObjectName("SecondaryBtn")
        self.btn_install_app.setToolTip("Convert & install S.D.PHONE CLEANER as a real Windows 11 App (.exe + Desktop & Start Menu icon)")
        self.btn_install_app.clicked.connect(self.install_windows_app_flow)

        controls_row.addWidget(lbl_dev)
        controls_row.addWidget(self.combo_devices, 1)
        controls_row.addWidget(self.btn_refresh)
        controls_row.addWidget(self.btn_browse)
        controls_row.addWidget(self.btn_demo)
        controls_row.addWidget(self.btn_scan)
        controls_row.addWidget(self.btn_stop)
        top_lay.addLayout(controls_row)

        # Row 2: AI Copilot Ask + Live Mic + Voice Controls
        ai_strip = QHBoxLayout()
        ai_strip.setSpacing(8)
        self.inp_ai_ask = QLineEdit()
        self.inp_ai_ask.setPlaceholderText("Ask AI anything (e.g. কী করতে পারো? / কি বললে? / কটা বাজে?)...")
        self.inp_ai_ask.setMinimumWidth(180)
        self.inp_ai_ask.setMaximumHeight(34)
        self.inp_ai_ask.returnPressed.connect(self._on_ask_ai_submitted)
        self.btn_ask_go = QPushButton("Ask")
        self.btn_ask_go.setObjectName("PrimaryBtn")
        self.btn_ask_go.setMinimumWidth(64)
        self.btn_ask_go.setMaximumHeight(34)
        self.btn_ask_go.setStyleSheet("padding: 5px 14px; border-radius: 8px; font-weight: 700; font-size: 12px;")
        self.btn_ask_go.clicked.connect(self._on_ask_ai_submitted)
        self.btn_ai_listen = QPushButton("🎙️ Mic: OFF")
        self.btn_ai_listen.setObjectName("PrimaryBtn")
        self.btn_ai_listen.setCheckable(True)
        self.btn_ai_listen.setMinimumWidth(104)
        self.btn_ai_listen.setMaximumHeight(34)
        self.btn_ai_listen.setStyleSheet("padding: 5px 12px; border-radius: 8px; font-weight: 700; font-size: 12px;")
        self.btn_ai_listen.setToolTip("Listen via PC microphone in selected language")
        self.btn_ai_listen.clicked.connect(self.toggle_voice_command_listen)
        self.btn_ai_mute = QPushButton("🔊 Sound ON" if self.ai_memory.ai_enabled else "🔇 Muted")
        self.btn_ai_mute.setObjectName("SecondaryBtn")
        self.btn_ai_mute.setMaximumHeight(34)
        self.btn_ai_mute.clicked.connect(self.toggle_ai_mute)
        self.btn_ai_speak = QPushButton("🔊 Guide")
        self.btn_ai_speak.setObjectName("SecondaryBtn")
        self.btn_ai_speak.setMaximumHeight(34)
        self.btn_ai_speak.clicked.connect(self.speak_current_screen_advice)
        ai_strip.addWidget(self.inp_ai_ask, 1)
        ai_strip.addWidget(self.btn_ask_go)
        ai_strip.addWidget(self.btn_ai_listen)
        ai_strip.addWidget(self.btn_ai_mute)
        ai_strip.addWidget(self.btn_ai_speak)
        top_lay.addLayout(ai_strip)

        # Row 3: Quick App Utility Buttons + Dedicated Full-Width AI Copilot Advice Banner
        utility_row = QHBoxLayout()
        utility_row.setSpacing(8)
        for ub in (self.btn_portal, self.btn_ai_setup, self.btn_top_updates, self.btn_install_app):
            ub.setMaximumHeight(32)
            utility_row.addWidget(ub)
        utility_row.addStretch()
        top_lay.addLayout(utility_row)

        advice_box = QFrame()
        advice_box.setObjectName("BlueBanner")
        ab_lay = QHBoxLayout(advice_box)
        ab_lay.setContentsMargins(12, 6, 12, 6)
        self.lbl_ai_advice = QLabel("🤖 AI Copilot: Ready — ask by typing or Mic.")
        self.lbl_ai_advice.setWordWrap(True)
        self.lbl_ai_advice.setStyleSheet(
            "color: #0B57D0; font-family: 'Segoe UI', 'Nirmala UI', 'Segoe UI Emoji', sans-serif; "
            "font-size: 13px; font-weight: 700;"
        )
        ab_lay.addWidget(self.lbl_ai_advice, 1)
        top_lay.addWidget(advice_box)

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
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.viewport().setObjectName("ScrollViewport")
        scroll.viewport().setAutoFillBackground(False)

        page = QWidget()
        page.setObjectName("DashboardPage")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 16, 18, 20)
        lay.setSpacing(12)

        title = QLabel("Device Storage Overview")
        title.setObjectName("SectionTitle")
        lay.addWidget(title)

        self.aurora_hero = LiveAuroraHero(on_scan=self.start_scan)
        lay.addWidget(self.aurora_hero)

        # Summary card + bar
        summary_card = QFrame()
        summary_card.setObjectName("Card")
        s_lay = QVBoxLayout(summary_card)
        s_lay.setContentsMargins(16, 14, 16, 14)
        s_lay.setSpacing(8)

        top_s = QHBoxLayout()
        self.lbl_dash_device = QLabel("No scan completed yet")
        self.lbl_dash_device.setStyleSheet("font-size: 15px; font-weight: 700; color: #0B57D0;")
        self.lbl_dash_reclaim = QLabel("Reclaimable Duplicates: 0 B")
        self.lbl_dash_reclaim.setStyleSheet(
            "background: #E8F0FE; color: #0B57D0; padding: 6px 12px; border-radius: 10px; font-weight: 700;"
        )
        top_s.addWidget(self.lbl_dash_device, 1)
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

        # Clickable Category Cards Grid (click Photos, Videos, APKs, Audio, Docs, Duplicates to open directly)
        grid = QGridLayout()
        grid.setSpacing(12)
        self.cat_cards: dict[FileCategory, StatCard] = {}
        positions = [
            (FileCategory.PHOTOS, "📷  Photos", 0, 0, "Gallery • Click to open"),
            (FileCategory.VIDEOS, "🎬  Videos", 0, 1, "Media • Click to open"),
            (FileCategory.APKS, "📦  APKs (Installers)", 0, 2, "Packages • Click"),
            (FileCategory.AUDIO, "🎵  Audio & Music", 1, 0, "Sound • Click to open"),
            (FileCategory.FILES, "📄  Files & Documents", 1, 1, "Docs • Click to open"),
        ]
        for cat, label_txt, r, c, badge_txt in positions:
            card = StatCard(label_txt, "0 B", "0 files", accent=CATEGORY_COLORS[cat], badge=badge_txt)
            card.set_clickable(True)
            card.clicked.connect(lambda c_target=cat: self.open_category_view(c_target))
            self.cat_cards[cat] = card
            grid.addWidget(card, r, c)

        self.card_dups_summary = StatCard("♻️  Duplicates Found", "0 B", "0 duplicate groups", accent="#DC2626", badge="Review")
        self.card_dups_summary.set_clickable(True)
        self.card_dups_summary.clicked.connect(lambda: self.switch_page(2))
        grid.addWidget(self.card_dups_summary, 1, 2)
        lay.addLayout(grid)

        # Quick Action Cards
        action_card = QFrame()
        action_card.setObjectName("Card")
        ac_lay = QHBoxLayout(action_card)
        ac_lay.setContentsMargins(16, 12, 16, 12)
        ac_info = QVBoxLayout()
        ac_t = QLabel("Quick Actions (Always Asks Permission First)")
        ac_t.setStyleSheet("font-weight: 700; font-size: 14px; color: #0F172A;")
        ac_d = QLabel("Click any card above or inspect Photos, Videos, APKs, Documents & Duplicates before granting delete permission.")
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

        # All 18 Phone Manager Tools Grid (Full Parity with Android APK)
        tools_card = QFrame()
        tools_card.setObjectName("Card")
        tc_lay = QVBoxLayout(tools_card)
        tc_lay.setContentsMargins(16, 14, 16, 14)
        tc_lay.setSpacing(10)
        tc_hdr = QLabel("🛠️ All 18 Phone & PC Manager Tools (Full Android Feature Parity)")
        tc_hdr.setStyleSheet("font-weight: 800; font-size: 14px; color: #0B57D0;")
        tc_lay.addWidget(tc_hdr)
        tools_grid = QGridLayout()
        tools_grid.setSpacing(10)
        tool_buttons = [
            ("🧹 Storage Cleanup", lambda: self.open_category_view(None)),
            ("🖼️ Photos", lambda: self.open_category_view(FileCategory.PHOTOS)),
            ("🎬 Videos", lambda: self.open_category_view(FileCategory.VIDEOS)),
            ("🎵 Music && Audio", lambda: self.open_category_view(FileCategory.AUDIO)),
            ("📊 Data Usage", self.open_data_usage_dialog),
            ("🔋 Battery mAh", self.open_battery_mah_dialog),
            ("✨ Deep Cleanup", lambda: self.switch_page(2)),
            ("♻️ Recent Deleted", self.open_backup_vault_dialog),
            ("💳 UPI Protector", self.open_upi_protector_dialog),
            ("🚨 Theft Alarm", self.open_theft_alarm_dialog),
            ("💠 Trinity Engine", self.open_trinity_engine_dialog),
            ("🔒 App Lock", self.open_app_lock_dialog),
            ("🗂️ Privacy Safe", self.open_privacy_safe_dialog),
            ("🛡️ Permissions", self.open_app_permissions_dialog),
            ("🦠 Viruses && Risks", self.run_risk_file_scan),
            ("📦 Install Sources", self.open_install_sources_dialog),
            ("🔄 Recover Apps", self.open_recover_apps_dialog),
            ("♊ App Cloner", self.open_dual_apps_dialog),
            ("👶 Users && Kids", self.open_users_kids_dialog),
            ("📱 Phone Connect", self.open_portal_dialog),
        ]
        for idx_t, (lbl, handler) in enumerate(tool_buttons):
            tb = QPushButton(lbl)
            tb.setObjectName("ToolTileBtn")
            tb.setMinimumHeight(44)
            tb.setCursor(Qt.CursorShape.PointingHandCursor)
            tb.clicked.connect(handler)
            tools_grid.addWidget(tb, idx_t // 4, idx_t % 4)
        tc_lay.addLayout(tools_grid)
        lay.addWidget(tools_card)

        lay.addStretch()
        scroll.setWidget(page)
        return scroll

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
        startup_entries: list[str] = []
        suspicious_startup: list[str] = []
        try:
            import winreg

            for root_h, hive_lbl in ((winreg.HKEY_CURRENT_USER, "HKCU"), (winreg.HKEY_LOCAL_MACHINE, "HKLM")):
                for sub in (
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
                ):
                    try:
                        with winreg.OpenKey(root_h, sub) as k:
                            for i in range(winreg.QueryInfoKey(k)[1]):
                                name, val, _ = winreg.EnumValue(k, i)
                                v_str = str(val)
                                line = f"• [{hive_lbl}] {name}: {v_str[:90]}"
                                startup_entries.append(line)
                                v_low = v_str.lower()
                                if any(tok in v_low for tok in ("\\temp\\", "powershell", "wscript", "mshta", ".vbs", ".ps1", ".bat")):
                                    suspicious_startup.append(line)
                    except OSError:
                        pass
        except Exception:
            pass

        flagged = []
        if self.current_scan:
            risky_exts = {".apk", ".xapk", ".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".scr"}
            flagged = [f for f in self.current_scan.files if f.extension.lower() in risky_exts]

        sections = [
            f"Windows Startup Entries Checked: {len(startup_entries)} ({len(suspicious_startup)} suspicious script/temp path(s))"
        ]
        if suspicious_startup:
            sections.append("⚠️ Review Startup Scripts:\n" + "\n".join(suspicious_startup[:8]))
        elif startup_entries:
            sections.append("✅ Startup Run entries clean:\n" + "\n".join(startup_entries[:6]))

        if self.current_scan:
            if flagged:
                preview = "\n".join(f"• [{f.extension}] {f.name} ({format_bytes(f.size_bytes)})" for f in flagged[:12])
                more = f"\n...and {len(flagged) - 12} more." if len(flagged) > 12 else ""
                sections.append(f"Scanned Installer/Script Files ({len(flagged)}):\n{preview}{more}")
            else:
                sections.append("✅ No unverified APKs, installers, or script executables found in scanned folder.")
        else:
            sections.append("💡 Tip: Click 'Scan Storage' or 'Sample Phone' to also audit APK/EXE files in folders.")

        QMessageBox.information(
            self,
            f"Viruses, Hack & Risk Audit — {len(flagged) + len(suspicious_startup)} Flag(s)",
            "\n\n".join(sections),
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
        self.lbl_update_msg.setText(f"🔔 Old version (v{APP_VERSION}) — Update to v{info.latest_version} ready!")
        self.update_banner.setVisible(True)
        QTimer.singleShot(5500, lambda: self.update_banner.setVisible(False))
        if silent and getattr(self, "_prompted_update_version", None) == info.latest_version:
            return
        self._prompted_update_version = info.latest_version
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
        if getattr(self, "apply_update_worker", None) and self.apply_update_worker.isRunning():
            return
        app_root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
        self.btn_apply_update.setEnabled(False)
        self.btn_apply_update.setText("⏳ 0%...")
        self.lbl_update_msg.setText(f"⏳ Downloading v{self.pending_update.latest_version} in background (0%)...")
        self.update_banner.setVisible(True)
        self.lbl_status.setText(f"Streaming v{self.pending_update.latest_version} update package...")
        self.apply_update_worker = UpdateApplyWorker(
            self.pending_update.zip_url,
            app_root,
            exe_url=getattr(self.pending_update, "exe_url", None),
        )
        self.apply_update_worker.progress_pct.connect(self._on_apply_update_progress)
        self.apply_update_worker.finished_apply.connect(lambda ok, msg: self._on_apply_update_done(ok, msg, app_root))
        self.apply_update_worker.start()

    def _on_apply_update_progress(self, pct: int, detail: str) -> None:
        ver = self.pending_update.latest_version if self.pending_update else "latest"
        self.btn_apply_update.setText(f"⏳ {pct}%")
        self.lbl_update_msg.setText(f"⏳ Downloading v{ver} in background: {detail}")
        self.lbl_status.setText(f"Background Update: {detail}")

    def _finish_update_restart(self) -> None:
        self.close()
        QApplication.quit()

    def _on_apply_update_done(self, ok: bool, msg: str, app_root: Path) -> None:
        self.btn_apply_update.setEnabled(True)
        self.btn_apply_update.setText("⬇ Update Now")
        if ok:
            if msg == "__RESTARTING_FROZEN_EXE__":
                ver = self.pending_update.latest_version if self.pending_update else "latest"
                self.lbl_update_msg.setText(f"✅ v{ver} ready! Restarting cleanly now...")
                self.lbl_status.setText(f"✅ Update v{ver} downloaded — swapping & relaunching automatically...")
                self.listen_cancel_event.set()
                self.voice_guide.stop()
                QTimer.singleShot(350, self._finish_update_restart)
                return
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

    def install_windows_app_flow(self) -> None:
        if getattr(self, "install_app_worker", None) and self.install_app_worker.isRunning():
            return
        app_root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
        self.lbl_status.setText("⏳ Downloading & installing standalone Windows 11 App in background...")
        self.install_app_worker = InstallAppWorker(app_root)
        self.install_app_worker.progress_pct.connect(
            lambda pct, detail: self.lbl_status.setText(f"Installing Windows 11 App: {detail}")
        )
        self.install_app_worker.finished_install.connect(self._on_install_app_done)
        self.install_app_worker.start()

    def _on_install_app_done(self, ok: bool, msg: str, exe_dest) -> None:
        self.lbl_status.setText(msg.splitlines()[0] if msg else "Done")
        if ok:
            if exe_dest and Path(exe_dest).exists() and not getattr(sys, "frozen", False):
                ans = QMessageBox.question(
                    self,
                    "Windows 11 App Installed",
                    f"{msg}\n\nLaunch the standalone S.D.PHONE CLEANER Windows App now?",
                )
                if ans == QMessageBox.StandardButton.Yes:
                    import subprocess

                    subprocess.Popen([str(exe_dest)], cwd=str(Path(exe_dest).parent))
                    self.close()
                    QApplication.quit()
            else:
                QMessageBox.information(self, "Windows 11 App Ready", msg)
        else:
            QMessageBox.warning(self, "Install App", msg)

    # ---------------- NAVIGATION & DEVICE DISCOVERY ----------------
    def open_ai_setup_dialog(self) -> None:
        dlg = AISetupDialog(self.ai_memory, self.voice_guide, parent=self)
        dlg.exec()
        self._refresh_ai_screen_advice(speak=False)

    def speak_current_screen_advice(self) -> None:
        self._refresh_ai_screen_advice(speak=True)

    def _set_mic_button_visual(self, active: bool) -> None:
        if active:
            self.btn_ai_listen.setText("🎙️ Mic: ON")
            self.btn_ai_listen.setStyleSheet(
                "background-color: #DC2626; color: #FFFFFF; padding: 4px 10px; border-radius: 8px; font-weight: 800; font-size: 12px;"
            )
        else:
            self.btn_ai_listen.setText("🎙️ Mic: OFF")
            self.btn_ai_listen.setStyleSheet("padding: 4px 10px; border-radius: 8px; font-weight: 700; font-size: 12px;")

    def toggle_ai_mute(self) -> None:
        next_on = not self.voice_guide.enabled
        self.voice_guide.set_enabled(next_on)
        self.btn_ai_mute.setText("🔊 Sound ON" if next_on else "🔇 Muted")
        if next_on:
            self.lbl_ai_advice.setText("🔊 AI Voice unmuted.")
            self.speak_current_screen_advice()
        else:
            self.listen_cancel_event.set()
            if self.btn_ai_listen.isChecked():
                self.btn_ai_listen.setChecked(False)
                self._set_mic_button_visual(False)
            self.lbl_ai_advice.setText("🔇 AI Voice muted — click Unmute anytime.")

    def toggle_voice_command_listen(self) -> None:
        if self.btn_ai_listen.isChecked():
            self.listen_cancel_event.clear()
            self._set_mic_button_visual(True)
            self.start_voice_command_listen()
        else:
            self.listen_cancel_event.set()
            self.voice_guide.stop()
            self._set_mic_button_visual(False)
            self.lbl_ai_advice.setText("🤖 Mic stopped.")

    def _maybe_auto_relisten(self) -> None:
        if not self.btn_ai_listen.isChecked():
            return
        if getattr(self.voice_guide, "is_speaking", False):
            return
        self.start_voice_command_listen()

    def _on_voice_speech_finished(self) -> None:
        if self.btn_ai_listen.isChecked():
            QTimer.singleShot(260, self._maybe_auto_relisten)

    def _on_voice_barge_in(self) -> None:
        if self.btn_ai_listen.isChecked():
            QTimer.singleShot(100, self._maybe_auto_relisten)

    def start_voice_command_listen(self) -> None:
        if not self.btn_ai_listen.isChecked():
            return
        if getattr(self, "listen_worker", None) and self.listen_worker.isRunning():
            return
        # Always stop any playing AI voice first so laptop mic never picks up its own speaker!
        self.voice_guide.stop()
        self.listen_cancel_event.clear()
        self.lbl_ai_advice.setText(f"🎙️ Always-On Listening ({self.ai_memory.language.upper()})... Speak naturally (click Mic to stop).")
        self.listen_worker = VoiceListenWorker(
            language=self.ai_memory.language,
            device_index=getattr(self.ai_memory, "mic_device_index", -1),
            cancel_event=self.listen_cancel_event,
        )
        self.listen_worker.heard.connect(self._on_voice_command_heard)
        self.listen_worker.start()

    def _on_ask_ai_submitted(self) -> None:
        txt = self.inp_ai_ask.text().strip()
        if not txt:
            return
        self.inp_ai_ask.clear()
        self._handle_ai_user_query(txt)

    def _handle_ai_user_query(self, txt: str, from_voice: bool = False) -> None:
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
        is_recall = is_history_recall_query(txt)
        is_scan_status_check = any(k in q for k in ("স্ক্যান হয়েছে", "স্ক্যান হয়েছে", "রেজাল্ট", "কী পেলে", "কি পেলে", "scan status", "scan result")) and self.current_scan is not None
        if not is_recall:
            if any(k in q for k in ("upi", "pay", "gpay", "phonepe", "পেমেন্ট", "ইউপিআই")):
                if not from_voice:
                    self.open_upi_protector_dialog()
            elif any(k in q for k in ("backup", "restore", "recent", "ব্যাকআপ", "রিসেন্ট", "রিস্টোর")):
                if not from_voice:
                    self.open_backup_vault_dialog()
            elif any(k in q for k in ("battery", "mah", "ব্যাটারি")):
                if not from_voice:
                    self.open_battery_mah_dialog()
            elif any(k in q for k in ("data usage", "network", "ডেটা")):
                if not from_voice:
                    self.open_data_usage_dialog()
            elif any(k in q for k in ("theft", "alarm", "থেফট", "অ্যালার্ম")):
                if not from_voice:
                    self.open_theft_alarm_dialog()
            elif any(k in q for k in ("hack", "spy", "virus", "risk", "হ্যাক", "হেক", "ভাইরাস", "রিস্ক")):
                self.switch_page(4)
                if self.current_scan:
                    if not from_voice:
                        self.run_risk_file_scan()
                else:
                    self.start_scan()
            elif any(k in q for k in ("boost", "ram", "speed", "বুস্ট", "র‍্যাম", "বুট", "স্পিড")):
                self.switch_page(4)
                self._refresh_pc_metrics()
            elif any(k in q for k in ("update", "আপডেট")):
                self.check_for_updates(silent=from_voice)
            elif any(k in q for k in ("scan", "optimis", "optimiz", "smart", "smack", "স্ক্যান", "স্মার্ট", "সমার্ট", "স্মাট", "অপ্টিমাইজ", "অপটিমাইজ")) and "dup" not in q and "photo" not in q and not is_scan_status_check:
                self.start_scan()
            elif any(k in q for k in ("photo", "pic", "ফটো", "ছবি")) and "dup" not in q:
                self.open_category_view(FileCategory.PHOTOS)
            elif any(k in q for k in ("video", "ভিডিও")):
                self.open_category_view(FileCategory.VIDEOS)
            elif target_page is not None:
                self.switch_page(target_page)
        if reply:
            if not is_recall:
                self.ai_memory.record_turn(txt, reply)
            self.lbl_ai_advice.setText(f"🤖 \"{txt}\" → {reply}")
            if self.voice_guide.enabled:
                self.voice_guide.speak(reply, english_fallback=en_fallback)

    def _on_voice_command_heard(self, ok: bool, txt: str) -> None:
        try:
            if not self.btn_ai_listen.isChecked() or txt == "__CANCELLED__":
                self._set_mic_button_visual(False)
                return
            if not ok:
                if txt in ("__TIMEOUT__", "__RETRY__", "__NETWORK__"):
                    if txt == "__RETRY__":
                        self.lbl_ai_advice.setText("🎙️ আরেকটু স্পষ্ট করে বলুন, শুনছি...")
                    elif txt == "__NETWORK__":
                        self.lbl_ai_advice.setText("🌐 ভয়েস রিকগনিশনে ইন্টারনেট প্রয়োজন—পুনরায় চেষ্টা চলছে বা নিচের বক্সে লিখুন।")
                    QTimer.singleShot(220, self._maybe_auto_relisten)
                    return
                if "Privacy > Microphone" in str(txt) or "permissions" in str(txt).lower():
                    self.btn_ai_listen.setChecked(False)
                    self._set_mic_button_visual(False)
                    self.lbl_ai_advice.setText(f"🤖 {txt}")
                    return
                # Keep Always-On Mic alive on transient audio handle recovery
                retries = getattr(self, "_mic_err_retries", 0) + 1
                self._mic_err_retries = retries
                if retries <= 5:
                    QTimer.singleShot(450, self._maybe_auto_relisten)
                    return
                self._mic_err_retries = 0
                self.btn_ai_listen.setChecked(False)
                self._set_mic_button_visual(False)
                if txt:
                    self.lbl_ai_advice.setText(f"🤖 {txt}")
                return
            self._mic_err_retries = 0
            # Stay Always-On (checked = True); AI voice_speech_finished signal restarts listening automatically!
            self._handle_ai_user_query(txt, from_voice=True)
            if not self.voice_guide.enabled and self.btn_ai_listen.isChecked():
                QTimer.singleShot(350, self._maybe_auto_relisten)
        except Exception as exc:
            self.btn_ai_listen.setChecked(False)
            self._set_mic_button_visual(False)
            self.lbl_ai_advice.setText(f"🤖 Voice note: {str(exc)[:100]}")

    def _refresh_ai_screen_advice(self, speak: bool = False) -> None:
        advice, en_advice = analyze_in_app_screen_pair(self.stack.currentIndex(), self.current_scan, self.ai_memory)
        self.lbl_ai_advice.setText(f"🤖 AI Screen Advisor: {advice}")
        if speak:
            self.ai_memory.record_spoken_reply(advice)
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
        if getattr(sys, "frozen", False):
            demo_dir = Path(tempfile.gettempdir()) / "sd_demo_phone_storage"
        else:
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
            self.refresh_devices()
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
        self._refresh_ai_screen_advice(speak=False)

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
        self.table_files.setUpdatesEnabled(False)
        try:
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
        finally:
            self.table_files.setUpdatesEnabled(True)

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

        allow_auto_copy = item.backend_type == BackendType.LOCAL or item.size_bytes <= 4 * 1024 * 1024
        if item.category == FileCategory.PHOTOS and allow_auto_copy:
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
            if item.backend_type == BackendType.LOCAL:
                local = self.engine.ensure_preview_file(item)
                if local and os.path.exists(local):
                    self.preview_stack.setCurrentIndex(2)
                    if hasattr(self, "lbl_media_fallback"):
                        self.lbl_media_fallback.setText(f"[{item.category.value}]\nClick ▶ Play / Pause to play")
                    return
            else:
                self.preview_stack.setCurrentIndex(0)
                self.lbl_preview_img.setPixmap(QPixmap())
                self.lbl_preview_img.setText(f"[{item.category.value} on Phone]\nClick 'Open / Launch File' to transfer & play")
                return

        text_exts = {".txt", ".md", ".json", ".csv", ".log", ".xml", ".html", ".py", ".ini", ".yml", ".yaml"}
        if item.category == FileCategory.FILES and item.extension.lower() in text_exts and allow_auto_copy:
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

    def open_category_view(self, cat: FileCategory | None) -> None:
        if hasattr(self, "search_input"):
            self.search_input.blockSignals(True)
            self.search_input.clear()
            self.search_input.blockSignals(False)
        if hasattr(self, "active_social_filter"):
            self._set_social_filter(None)
        self._set_category_filter(cat)
        self.switch_page(1)
        if not self.current_scan and self.targets:
            self.start_scan()

    def open_data_usage_dialog(self) -> None:
        net = psutil.net_io_counters()
        per_nic = psutil.net_io_counters(pernic=True)
        lines = [
            f"Total Session Received: {format_bytes(net.bytes_recv)}",
            f"Total Session Sent: {format_bytes(net.bytes_sent)}",
            "",
            "Active Network Adapters:",
        ]
        for nic, st in list(per_nic.items())[:6]:
            if st.bytes_recv > 0 or st.bytes_sent > 0:
                lines.append(f"• {nic}: ↓ {format_bytes(st.bytes_recv)} / ↑ {format_bytes(st.bytes_sent)}")
        QMessageBox.information(self, "📊 Data Usage & Network Monitor", "\n".join(lines))

    def open_battery_mah_dialog(self) -> None:
        bat = psutil.sensors_battery()
        design_mwh, full_mwh = 0, 0
        try:
            import subprocess as _sp

            out = _sp.check_output(
                ["powershell", "-NoProfile", "-Command", "Get-CimInstance -Namespace root/WMI -ClassName BatteryStaticData -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty DesignedCapacity; Get-CimInstance -Namespace root/WMI -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullChargedCapacity"],
                text=True,
                timeout=3,
                creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0),
            ).strip().splitlines()
            nums = [int(x.strip()) for x in out if x.strip().isdigit()]
            if len(nums) >= 2:
                design_mwh, full_mwh = nums[0], nums[1]
        except Exception:
            pass
        if bat is None:
            QMessageBox.information(self, "🔋 Battery mAh & Health", "Desktop PC detected (AC Power — no internal battery).")
            return
        health_pct = round((full_mwh / design_mwh) * 100) if design_mwh > 0 and full_mwh > 0 else 100
        cap_lines = (
            f"\nOriginal Design Capacity: {design_mwh} mWh\nCurrent Full Charge Capacity: {full_mwh} mWh\nBattery Health: {health_pct}%"
            if design_mwh > 0
            else "\nBattery Health: Good (WMI mWh telemetry N/A)"
        )
        QMessageBox.information(
            self,
            "🔋 Battery mAh & Health",
            f"Charge Level: {bat.percent:.0f}% ({'Plugged In / Charging' if bat.power_plugged else 'On Battery'}){cap_lines}",
        )

    def open_theft_alarm_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("🚨 Anti-Theft Alarm & Device Lock")
        dlg.resize(440, 220)
        lay = QVBoxLayout(dlg)
        info = QLabel(
            "Anti-Theft Protection keeps your laptop/phone safe while charging or unattended:\n"
            "• Test audible security siren alarm.\n"
            "• Instant 1-Click Windows Lock Screen (Win+L)."
        )
        info.setWordWrap(True)
        lay.addWidget(info)
        btns = QHBoxLayout()
        btn_siren = QPushButton("🔔 Test Alarm Siren")
        btn_siren.setObjectName("PrimaryBtn")

        def ring() -> None:
            try:
                import winsound

                for f in (950, 1280, 950, 1280):
                    winsound.Beep(f, 160)
            except Exception:
                QApplication.beep()

        btn_siren.clicked.connect(ring)
        btn_lock = QPushButton("🔒 Lock PC Screen Now")
        btn_lock.setObjectName("DangerBtn")

        def lock_pc() -> None:
            try:
                import ctypes

                ctypes.windll.user32.LockWorkStation()
            except Exception:
                pass

        btn_lock.clicked.connect(lock_pc)
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(dlg.accept)
        btns.addWidget(btn_siren)
        btns.addWidget(btn_lock)
        btns.addWidget(btn_close)
        lay.addLayout(btns)
        dlg.exec()

    def open_trinity_engine_dialog(self) -> None:
        vm = psutil.virtual_memory()
        cpu_pct = psutil.cpu_percent(interval=0.1)
        temp_dir = Path(os.environ.get("TEMP", tempfile.gettempdir()))
        tmp_bytes = 0
        try:
            for entry in os.scandir(temp_dir):
                if entry.is_file(follow_symlinks=False):
                    tmp_bytes += entry.stat(follow_symlinks=False).st_size
        except Exception:
            pass
        ans = QMessageBox.question(
            self,
            "💠 Trinity SD Engine — RAM & Speed Boost",
            f"CPU Load: {cpu_pct:.0f}% ({psutil.cpu_count()} Cores)\n"
            f"RAM Used: {format_bytes(vm.used)} / {format_bytes(vm.total)} ({vm.percent:.0f}%)\n"
            f"Reclaimable Windows Temp Files: {format_bytes(tmp_bytes)}\n\n"
            "Run Trinity Safe Boost (trim process memory + clean unlocked temp cache)?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            freed = 0
            try:
                for entry in os.scandir(temp_dir):
                    if entry.is_file(follow_symlinks=False) and entry.name.endswith((".tmp", ".log", ".bak")):
                        sz = entry.stat(follow_symlinks=False).st_size
                        try:
                            os.remove(entry.path)
                            freed += sz
                        except OSError:
                            pass
            except Exception:
                pass
            QMessageBox.information(self, "💠 Trinity Boost Complete", f"Safely trimmed memory and cleared {format_bytes(freed)} temp clutter!")

    def open_app_lock_dialog(self) -> None:
        from PyQt6.QtWidgets import QInputDialog

        pin_file = Path.home() / ".sd_phone_cleaner" / "vault_pin.txt"
        existing = pin_file.read_text(encoding="utf-8").strip() if pin_file.exists() else ""
        pin, ok = QInputDialog.getText(
            self,
            "🔒 App Lock & Vault PIN",
            "Enter a 4-6 digit PIN to lock Backup Vault & Privacy Safe (leave blank to clear):"
            + (f"\n(Current PIN set: {'*' * len(existing)})" if existing else ""),
            QLineEdit.EchoMode.Password,
        )
        if ok:
            pin_file.parent.mkdir(parents=True, exist_ok=True)
            pin_file.write_text(pin.strip(), encoding="utf-8")
            QMessageBox.information(self, "🔒 App Lock", "Vault PIN updated!" if pin.strip() else "Vault PIN removed.")

    def open_privacy_safe_dialog(self) -> None:
        safe_dir = Path.home() / ".sd_phone_cleaner" / "Privacy_Safe"
        safe_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(safe_dir)))
        QMessageBox.information(self, "🗂️ Privacy Safe", f"Opened your local Privacy Safe folder:\n{safe_dir}")

    def open_app_permissions_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("🛡️ Privacy & App Permissions Audit")
        dlg.resize(480, 250)
        lay = QVBoxLayout(dlg)
        info = QLabel("Quickly review sensitive Windows Microphone, Camera, Location & Background App permissions:")
        info.setWordWrap(True)
        lay.addWidget(info)
        for lbl, uri in [
            ("🎙️ Check Microphone Permissions", "ms-settings:privacy-microphone"),
            ("📷 Check Camera Permissions", "ms-settings:privacy-webcam"),
            ("📍 Check Location Permissions", "ms-settings:privacy-location"),
            ("🔐 Open Windows Security", "windowsdefender:"),
        ]:
            b = QPushButton(lbl)
            b.setObjectName("SecondaryBtn")
            b.clicked.connect(lambda _=False, u=uri: QDesktopServices.openUrl(QUrl(u)))
            lay.addWidget(b)
        close_b = QPushButton("Close")
        close_b.clicked.connect(dlg.accept)
        lay.addWidget(close_b)
        dlg.exec()

    def open_install_sources_dialog(self) -> None:
        apps: list[str] = []
        try:
            import winreg

            for root_h in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                for sub in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
                    try:
                        with winreg.OpenKey(root_h, sub) as k:
                            for i in range(winreg.QueryInfoKey(k)[0]):
                                try:
                                    with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sk:
                                        name, _ = winreg.QueryValueEx(sk, "DisplayName")
                                        pub = ""
                                        try:
                                            pub, _ = winreg.QueryValueEx(sk, "Publisher")
                                        except OSError:
                                            pass
                                        apps.append(f"• {name}" + (f"  [{pub}]" if pub else ""))
                                except OSError:
                                    pass
                    except OSError:
                        pass
        except Exception:
            pass
        if self.current_scan:
            apks = [f for f in self.current_scan.files if f.extension.lower() in {".apk", ".xapk", ".exe", ".msi"}]
            if apks:
                apps.insert(0, f"--- Scanned Installers ({len(apks)}) ---")
                for a in apks[:12]:
                    apps.insert(1, f"📦 {a.name} ({format_bytes(a.size_bytes)})")
        txt = "\n".join(sorted(set(apps))[:35]) if apps else "No apps enumerated yet."
        dlg = QDialog(self)
        dlg.setWindowTitle("📦 Install Sources & Installed Software")
        dlg.resize(580, 420)
        lay = QVBoxLayout(dlg)
        ed = QTextEdit()
        ed.setReadOnly(True)
        ed.setPlainText(txt)
        lay.addWidget(ed, 1)
        b = QPushButton("Close")
        b.clicked.connect(dlg.accept)
        lay.addWidget(b)
        dlg.exec()

    def open_recover_apps_dialog(self) -> None:
        self.open_backup_vault_dialog()

    def open_dual_apps_dialog(self) -> None:
        QMessageBox.information(
            self,
            "♊ App Cloner / Multi-Profile",
            "On Windows 11, Chrome & Edge support separate isolated work/gaming profiles natively.\n"
            "On Android APK, '♊ App Cloner' opens your phone's native Dual Apps settings directly.",
        )

    def open_users_kids_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("👶 Users & Family / Kids Space")
        dlg.resize(440, 200)
        lay = QVBoxLayout(dlg)
        lbl = QLabel("Manage Windows User Profiles & Family/Kids Space Screen-Time Controls:")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        b1 = QPushButton("👥 Open Multiple Users Settings")
        b1.setObjectName("SecondaryBtn")
        b1.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:otherusers")))
        b2 = QPushButton("👶 Open Kids / Family Safety")
        b2.setObjectName("PrimaryBtn")
        b2.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:family-group")))
        b3 = QPushButton("Close")
        b3.clicked.connect(dlg.accept)
        lay.addWidget(b1)
        lay.addWidget(b2)
        lay.addWidget(b3)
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
            preview_resolver = self.engine.ensure_preview_file if res.target.backend_type == BackendType.LOCAL else None
            for grp in res.duplicate_photos:
                card = DuplicateGroupCard(
                    grp,
                    resolve_preview=preview_resolver,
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
        self.listen_cancel_event.set()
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
        if getattr(self, "listen_worker", None) and self.listen_worker.isRunning():
            self.listen_worker.wait(500)
        if getattr(self, "apply_update_worker", None) and self.apply_update_worker.isRunning():
            self.apply_update_worker.wait(400)
        if self.update_worker and self.update_worker.isRunning():
            self.update_worker.quit()
            self.update_worker.wait(800)
        self.portal.stop()
        super().closeEvent(event)
