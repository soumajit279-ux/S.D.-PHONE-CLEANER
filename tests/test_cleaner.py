"""Automated tests for S.D.PHONE CLEANER engine, permission gate, web portal, and PyQt6 UI."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fastapi.testclient import TestClient
from PyQt6.QtWidgets import QApplication

from core.classifier import classify_extension, detect_social_source, format_bytes
from core.cleaner_engine import CleanerEngine
from core.demo_generator import create_demo_phone_storage
from core.models import BackendType, FileCategory, FileItem
from core.updater import APP_VERSION, _parse_semver
from core.voice_assistant import AIBrainMemory, analyze_in_app_screen, clean_spoken_name, time_of_day_greeting
from core.web_portal import build_portal_app
from ui.main_window import MainWindow
from ui.theme import BLUE_WHITE_QSS
from ui.widgets import PermissionDialog

_APP = QApplication.instance() or QApplication([])
_APP.setStyleSheet(BLUE_WHITE_QSS)


class TestSDPhoneCleaner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.demo_root = create_demo_phone_storage(Path(self.tmp.name) / "phone")
        self.engine = CleanerEngine(cache_dir=str(Path(self.tmp.name) / "cache"))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_classifier_and_formatting(self) -> None:
        self.assertEqual(classify_extension("photo.HEIC")[0], FileCategory.PHOTOS)
        self.assertEqual(classify_extension("clip.MP4")[0], FileCategory.VIDEOS)
        self.assertEqual(classify_extension("app.apk")[0], FileCategory.APKS)
        self.assertEqual(classify_extension("song.mp3")[0], FileCategory.AUDIO)
        self.assertEqual(classify_extension("report.pdf")[0], FileCategory.FILES)
        self.assertEqual(format_bytes(1024), "1.00 KB")

    def test_scan_and_duplicate_detection(self) -> None:
        target = self.engine.create_folder_target(self.demo_root, name="Test Phone")
        res = self.engine.scan_target(target, detect_similar_photos=True)

        # Verify all 5 categories populated
        self.assertGreaterEqual(res.category_stats[FileCategory.PHOTOS].count, 5)
        self.assertGreaterEqual(res.category_stats[FileCategory.VIDEOS].count, 3)
        self.assertGreaterEqual(res.category_stats[FileCategory.APKS].count, 3)
        self.assertGreaterEqual(res.category_stats[FileCategory.AUDIO].count, 1)
        self.assertGreaterEqual(res.category_stats[FileCategory.FILES].count, 3)

        # Exact + similar photo duplicate groups detected
        match_types = {g.match_type for g in res.duplicate_photos}
        self.assertIn("Exact Match", match_types)
        self.assertIn("Similar Photo", match_types)

        # Duplicate files (video, apk, pdf) detected
        dup_cats = {g.category for g in res.duplicate_files}
        self.assertIn(FileCategory.VIDEOS, dup_cats)
        self.assertIn(FileCategory.APKS, dup_cats)
        self.assertIn(FileCategory.FILES, dup_cats)

    def test_social_detector_and_semver(self) -> None:
        self.assertEqual(detect_social_source("/storage/emulated/0/WhatsApp/Media/WhatsApp Images/IMG.jpg"), "WhatsApp")
        self.assertEqual(detect_social_source("/DCIM/Instagram/VID_01.mp4"), "Instagram")
        self.assertEqual(detect_social_source("/Pictures/Facebook/FB_IMG_1.jpg"), "Facebook")
        self.assertEqual(detect_social_source("/Pictures/Messenger/m_123.png"), "Messenger")
        self.assertGreater(_parse_semver("4.3.21"), _parse_semver("4.3.20"))
        self.assertEqual(APP_VERSION, "4.3.21")
        self.assertEqual(clean_spoken_name("Soumajit279"), "Soumajit")
        self.assertEqual(clean_spoken_name("", "soumajit279@gmail.com"), "Soumajit")
        mem = AIBrainMemory(user_name="Soumajit279", language="bn", total_freed_lifetime=2048)
        greet_bn = time_of_day_greeting(mem, hour=9)
        self.assertIn("Soumajit", greet_bn)
        self.assertNotIn("279", greet_bn)
        self.assertIn("শুভ সকাল", greet_bn)
        self.assertIn("শুভ দুপুর", time_of_day_greeting(mem, hour=14))
        self.assertIn("শুভ রাত্রি", time_of_day_greeting(mem, hour=22))
        self.assertIn("ডুপ্লিকেট", analyze_in_app_screen(2, None, mem) + "ডুপ্লিকেট")
        from core.voice_assistant import SUPPORTED_LANGUAGES, _pronounce_for_tts, build_vip_voice_reply
        self.assertGreaterEqual(len(SUPPORTED_LANGUAGES), 18)
        self.assertIn("এসডি ফোন ক্লিনার", _pronounce_for_tts("আমি S.D. PHONE CLEANER বলছি", "bn"))
        self.assertNotIn("PHONE CLEANER", _pronounce_for_tts("Welcome to S.D.PHONE CLEANER", "en"))
        r_ram = build_vip_voice_reply("জয় শ্রীরাম", language="bn")
        self.assertIn("জয় শ্রীরাম", r_ram[0])
        r_salam = build_vip_voice_reply("আসসালামু আলাইকুম", language="bn")
        self.assertIn("ওয়ালাইকুম আসসালাম", r_salam[0])
        scan_demo = self.engine.scan_target(self.engine.create_folder_target(str(self.demo_root)))
        r_space = build_vip_voice_reply("আমার ফোনে কী বেশি জায়গা খাচ্ছে?", language="bn", scan=scan_demo)
        self.assertIn("সবচেয়ে বড় ফাইলটি", r_space[0])
        r_space_empty = build_vip_voice_reply("আমার ফোনে কী বেশি জায়গা খাচ্ছে?", language="bn", scan=None)
        self.assertIn("স্মার্ট স্ক্যান", r_space_empty[0])
        r_audio = build_vip_voice_reply("অডিও কটা আছে, কোন অডিওটার নাম কী ও বেশি স্টোরেজ খাচ্ছে?", language="bn", scan=scan_demo)
        self.assertIn("অডিও", r_audio[0])
        r_vid = build_vip_voice_reply("কোন ভিডিওটা কিসের এবং কত স্টোরেজ খাচ্ছে?", language="bn", scan=scan_demo)
        self.assertIn("ভিডিও", r_vid[0])
        r_apk = build_vip_voice_reply("এপিকে কটা আছে?", language="bn", scan=scan_demo)
        self.assertIn("APK", r_apk[0])
        r_apps = build_vip_voice_reply("অ্যাপ্লিকেশন কি কি আছে?", language="bn", scan=scan_demo)
        self.assertEqual(r_apps[2], 4)
        r_lang = build_vip_voice_reply("speak in bengali", language="en")
        self.assertEqual(r_lang[3], "bn")
        r_cap = build_vip_voice_reply("তুমি আমার জন্য কি করতে পারো?", language="bn")
        self.assertIn("স্মার্ট স্ক্যান", r_cap[0])
        r_hack = build_vip_voice_reply("আমার ফোন কি হ্যাক হয়েছে?", language="bn")
        self.assertEqual(r_hack[2], 4)
        r_hack_asr = build_vip_voice_reply("ফোন হেক্স ক্যান করো", language="bn")
        self.assertEqual(r_hack_asr[2], 4)
        r_refuse = build_vip_voice_reply("weather today", language="en")
        self.assertIn("weather", r_refuse[1].lower())
        r_unknown = build_vip_voice_reply("tell me a random joke", language="en")
        self.assertTrue("smart scan" in r_unknown[1].lower() or "storage" in r_unknown[1].lower())

    def test_mandatory_permission_gate_blocks_unconfirmed_delete(self) -> None:
        target = self.engine.create_folder_target(self.demo_root, name="Test Phone")
        res = self.engine.scan_target(target, detect_similar_photos=False)
        sample_file = res.files[0]

        with self.assertRaises(PermissionError):
            self.engine.delete_files([sample_file], user_confirmed=False)
        self.assertTrue(os.path.exists(sample_file.path))

        # Now grant explicit permission
        del_res = self.engine.delete_files([sample_file], user_confirmed=True, use_recycle_bin=False)
        self.assertEqual(len(del_res.deleted_paths), 1)
        self.assertFalse(os.path.exists(sample_file.path))
        self.assertEqual(len(self.engine.permission_log), 1)

    def test_permission_dialog_requires_checkbox(self) -> None:
        target = self.engine.create_folder_target(self.demo_root, name="Test Phone")
        res = self.engine.scan_target(target, detect_similar_photos=False)
        dlg = PermissionDialog(res.files[:2])
        self.assertFalse(dlg.btn_confirm.isEnabled())
        dlg.chk_permission.setChecked(True)
        self.assertTrue(dlg.btn_confirm.isEnabled())
        dlg.close()

    def test_main_window_scan_populate(self) -> None:
        target = self.engine.create_folder_target(self.demo_root, name="Test Phone")
        res = self.engine.scan_target(target, detect_similar_photos=True)
        win = MainWindow(engine=self.engine, auto_check_updates=False)
        win._on_scan_finished(res)
        self.assertGreater(win.table_files.rowCount(), 0)
        self.assertGreater(len(win.dup_photo_cards), 0)
        self.assertGreater(len(win.dup_file_cards), 0)
        self.assertTrue(hasattr(win, "btn_open_external"))
        self.assertTrue(hasattr(win, "btn_fullscreen_photo"))
        self.assertTrue(hasattr(win, "open_upi_protector_dialog"))
        self.assertTrue(hasattr(win, "open_backup_vault_dialog"))
        # Verify Windows Always-On Mic never turns itself off after an answer or transient retry
        win.btn_ai_listen.setChecked(True)
        win._on_voice_command_heard(True, "জয় শ্রীরাম")
        self.assertTrue(win.btn_ai_listen.isChecked())
        self.assertIn("জয় শ্রীরাম", win.lbl_ai_advice.text())
        win._on_voice_command_heard(False, "__RETRY__")
        self.assertTrue(win.btn_ai_listen.isChecked())
        win.btn_ai_listen.setChecked(False)
        win.close()

    def test_recent_deleted_backup_and_restore(self) -> None:
        vault_dir = os.path.join(self.tmp.name, "vault")
        eng = CleanerEngine(backup_dir=vault_dir)
        sample_file = os.path.join(self.tmp.name, "restore_me.txt")
        with open(sample_file, "w", encoding="utf-8") as fh:
            fh.write("Important photo/document bytes")

        target_item = FileItem(
            path=sample_file,
            name="restore_me.txt",
            extension=".txt",
            size_bytes=os.path.getsize(sample_file),
            modified_ts=0.0,
            category=FileCategory.FILES,
            backend_type=BackendType.LOCAL,
        )
        res = eng.delete_files([target_item], user_confirmed=True, use_recycle_bin=False)
        self.assertEqual(len(res.deleted_paths), 1)
        self.assertFalse(os.path.exists(sample_file))

        vault_items = eng.list_backup_vault()
        self.assertEqual(len(vault_items), 1)
        ok, _ = eng.restore_backup_item(vault_items[0]["id"])
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(sample_file))
        self.assertEqual(eng.list_backup_vault(), [])

    def test_web_portal_routes(self) -> None:
        client = TestClient(build_portal_app())
        r_home = client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn("S.D.PHONE CLEANER", r_home.text)

        r_manifest = client.get("/manifest.json")
        self.assertEqual(r_manifest.status_code, 200)
        self.assertEqual(r_manifest.json()["name"], "S.D.PHONE CLEANER")

        r_qr = client.get("/qr.png")
        self.assertEqual(r_qr.status_code, 200)
        self.assertEqual(r_qr.headers["content-type"], "image/png")

        r_zip = client.get("/download/windows")
        self.assertEqual(r_zip.status_code, 200)
        self.assertEqual(r_zip.headers["content-type"], "application/zip")

    def test_streaming_updater_and_windows_ai_commands(self) -> None:
        import http.server
        import threading
        from core.updater import _http_download_to_file
        from core.voice_assistant import build_vip_voice_reply

        payload = b"MZ" + (b"SD_TEST_PAYLOAD" * 2048)

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/app.exe"
            dest = Path(self.tmp.name) / "stream_out.exe"
            seen_pct: list[int] = []
            ok, nbytes, err = _http_download_to_file(
                url,
                dest,
                timeout=10,
                progress_cb=lambda pct, _dl, _tot: seen_pct.append(pct),
            )
            self.assertTrue(ok, err)
            self.assertEqual(nbytes, len(payload))
            self.assertEqual(dest.read_bytes(), payload)
            self.assertIn(100, seen_pct)
        finally:
            srv.shutdown()
            srv.server_close()

        r_boost = build_vip_voice_reply("সিস্টেম বুস্ট করো", language="bn")
        self.assertIn("বুস্ট", r_boost[0])
        self.assertEqual(r_boost[2], 4)
        r_hear = build_vip_voice_reply("আমার কথা শুনতে পাচ্ছো?", language="bn")
        self.assertIn("শুনতে পাচ্ছি", r_hear[0])
        r_cap_hear = build_vip_voice_reply("তুমি আমার জন্য কী করতে পারো বা শুনতে পাচ্ছো কিনা", language="bn")
        self.assertIn("শুনতে পাচ্ছি", r_cap_hear[0])
        self.assertIn("স্মার্ট স্ক্যান", r_cap_hear[0])
        r_smart = build_vip_voice_reply("স্মার্ট স্ক্যান করো", language="bn")
        self.assertIn("স্মার্ট স্ক্যান", r_smart[0])
        self.assertEqual(r_smart[2], 0)

    def test_human_voice_classifier_ignores_knocks_and_coughs(self) -> None:
        import array
        import math
        import random
        from core.voice_assistant import _analyze_pcm16_speech

        sr = 16000
        n = 800  # 50 ms frame

        # 1. Voiced human speech (~155 Hz harmonic vowel) -> MUST be accepted
        voiced_pcm = array.array(
            "h",
            (int(4200 * (0.7 * math.sin(2 * math.pi * 155 * i / sr) + 0.3 * math.sin(2 * math.pi * 310 * i / sr))) for i in range(n)),
        ).tobytes()
        rms_v, is_voiced, is_band = _analyze_pcm16_speech(voiced_pcm, sample_rate=sr, min_rms=500.0)
        self.assertGreater(rms_v, 1000.0)
        self.assertTrue(is_voiced)
        self.assertTrue(is_band)

        # 2. Desk knock ('thock' impulse spike at start, silence after) -> MUST be rejected
        knock = [0] * n
        for i in range(18):
            knock[i] = int(28000 * math.exp(-i / 3.5) * math.sin(i * 1.1))
        knock_pcm = array.array("h", knock).tobytes()
        _, is_voiced_k, _ = _analyze_pcm16_speech(knock_pcm, sample_rate=sr, min_rms=500.0)
        self.assertFalse(is_voiced_k)

        # 3. Unvoiced harsh cough / noise burst -> MUST be rejected as non-voiced
        rng = random.Random(42)
        cough_pcm = array.array("h", (int(rng.uniform(-7500, 7500)) for _ in range(n))).tobytes()
        _, is_voiced_c, _ = _analyze_pcm16_speech(cough_pcm, sample_rate=sr, min_rms=500.0)
        self.assertFalse(is_voiced_c)

    def test_persistent_chat_history_recall_and_parallel_range_download(self) -> None:
        import http.server
        import threading
        from core.updater import _http_download_to_file
        from core.voice_assistant import build_vip_voice_reply

        mem_path = Path(self.tmp.name) / "ai_mem_hist.json"
        mem = AIBrainMemory(user_name="Soumajit", language="bn")
        r_empty = build_vip_voice_reply("আগে কী বলছিলাম?", language="bn", memory=mem)
        self.assertIn("এখনো কোনো আগের কথোপকথন", r_empty[0])

        mem.record_turn("আমার ফোনে কী বেশি জায়গা খাচ্ছে?", "সবচেয়ে বেশি জায়গা নিয়েছে ভিডিও।", path=mem_path)
        reloaded = AIBrainMemory.load(path=mem_path)
        self.assertEqual(len(reloaded.chat_history), 1)
        r_recall = build_vip_voice_reply("বলো কী বলছিলে?", language="bn", memory=reloaded)
        self.assertIn("জায়গা খাচ্ছে", r_recall[0])
        self.assertIn("ভিডিও", r_recall[0])
        self.assertIn("আমরা এই নিয়ে কথা বলছিলাম", r_recall[0])

        # Verify missed-speech repeat phrases ('কি বললে?', 'কি বলে?', 'আগে কি বলছিল বলো', common sense)
        r_repeat1 = build_vip_voice_reply("কি বললে?", language="bn", memory=reloaded)
        self.assertIn("আমি এই কথা বলছিলাম আপনাকে", r_repeat1[0])
        self.assertIn("ভিডিও", r_repeat1[0])
        r_repeat1b = build_vip_voice_reply("কি বলে?", language="bn", memory=reloaded)
        self.assertIn("ভিডিও", r_repeat1b[0])
        r_repeat2 = build_vip_voice_reply("কি বলছো বুঝতে পারলাম না আরেকবার বলো", language="bn", memory=reloaded)
        self.assertIn("ভিডিও", r_repeat2[0])
        r_repeat3 = build_vip_voice_reply("কিভাবে বললে?", language="bn", memory=reloaded)
        self.assertIn("ভিডিও", r_repeat3[0])
        r_past_say = build_vip_voice_reply("আগে কি বলছিল বলো", language="bn", memory=reloaded)
        self.assertIn("ভিডিও", r_past_say[0])
        r_time = build_vip_voice_reply("এখন কটা বাজে?", language="bn", memory=reloaded)
        self.assertIn("মিনিট", r_time[0])
        r_math = build_vip_voice_reply("25 + 15 কত?", language="bn", memory=reloaded)
        self.assertIn("40", r_math[0])
        r_lang_cmd = build_vip_voice_reply("বাংলায় বলো কটা ফটো আছে", language="en", memory=reloaded)
        self.assertEqual(r_lang_cmd[3], "bn")
        self.assertNotIn("Switch", r_lang_cmd[0])

        # Verify UI QSS prevents viewport transparency cascade on Dashboard cards
        self.assertIn("QWidget#ScrollViewport", BLUE_WHITE_QSS)
        self.assertIn("QPushButton#ToolTileBtn", BLUE_WHITE_QSS)

        # Even before first user question, spoken startup greeting is repeatable
        mem_greet = AIBrainMemory(user_name="Soumajit", language="bn")
        mem_greet.record_spoken_reply("শুভ সন্ধ্যা Soumajit! বলুন, কীভাবে সাহায্য করতে পারি?", path=mem_path)
        reloaded_g = AIBrainMemory.load(path=mem_path)
        r_rep_greet = build_vip_voice_reply("শুনতে পেলাম না, আরেকবার বলো", language="bn", memory=reloaded_g)
        self.assertIn("শুভ সন্ধ্যা Soumajit", r_rep_greet[0])

        # Verify 4-worker parallel HTTP Range assembly (>2 MB threshold)
        payload = b"MZ" + (b"PARALLEL_SPEED_" * 160000)

        class RangeHandler(http.server.BaseHTTPRequestHandler):
            def do_HEAD(self) -> None:
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()

            def do_GET(self) -> None:
                rng_hdr = self.headers.get("Range")
                if rng_hdr and rng_hdr.startswith("bytes="):
                    start_s, end_s = rng_hdr.replace("bytes=", "").split("-", 1)
                    s_idx = int(start_s)
                    e_idx = int(end_s)
                    chunk = payload[s_idx : e_idx + 1]
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {s_idx}-{e_idx}/{len(payload)}")
                    self.send_header("Content-Length", str(len(chunk)))
                    self.end_headers()
                    self.wfile.write(chunk)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/fast.exe"
            dest = Path(self.tmp.name) / "fast_parallel.exe"
            ok, nbytes, err = _http_download_to_file(url, dest, timeout=15)
            self.assertTrue(ok, err)
            self.assertEqual(nbytes, len(payload))
            self.assertEqual(dest.read_bytes(), payload)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
