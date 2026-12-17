"""Offline + Online Neural-Fallback Windows 11 Multilingual AI Voice Assistant & Brain Memory."""

from __future__ import annotations

import array
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import wave
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from core.classifier import format_bytes
from core.models import FileCategory, ScanResult

MEMORY_FILE = Path.home() / ".sd_phone_cleaner_ai_memory.json"

SUPPORTED_LANGUAGES = [
    ("en", "English"),
    ("bn", "বাংলা (Bengali)"),
    ("hi", "हिन्दी (Hindi)"),
    ("ta", "தமிழ் (Tamil)"),
    ("te", "తెలుగు (Telugu)"),
    ("mr", "मराठी (Marathi)"),
    ("es", "Español (Spanish)"),
    ("ar", "العربية (Arabic)"),
    ("fr", "Français (French)"),
    ("de", "Deutsch (German)"),
    ("pt", "Português (Portuguese)"),
    ("ru", "Русский (Russian)"),
    ("ja", "日本語 (Japanese)"),
    ("ko", "한국어 (Korean)"),
    ("zh", "中文 (Chinese)"),
    ("it", "Italiano (Italian)"),
    ("tr", "Türkçe (Turkish)"),
    ("id", "Bahasa Indonesia"),
]

BCP47_LOCALE = {
    "en": "en-IN",
    "bn": "bn-IN",
    "hi": "hi-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "mr": "mr-IN",
    "es": "es-ES",
    "ar": "ar-SA",
    "fr": "fr-FR",
    "de": "de-DE",
    "pt": "pt-BR",
    "ru": "ru-RU",
    "ja": "ja-JP",
    "ko": "ko-KR",
    "zh": "zh-CN",
    "it": "it-IT",
    "tr": "tr-TR",
    "id": "id-ID",
}

EDGE_VOICES = {
    "en": ("en-IN-NeerjaNeural", "en-IN-PrabhatNeural"),
    "bn": ("bn-IN-TanishaaNeural", "bn-IN-BashkarNeural"),
    "hi": ("hi-IN-SwaraNeural", "hi-IN-MadhurNeural"),
    "ta": ("ta-IN-PallaviNeural", "ta-IN-ValluvarNeural"),
    "te": ("te-IN-ShrutiNeural", "te-IN-MohanNeural"),
    "mr": ("mr-IN-AarohiNeural", "mr-IN-ManoharNeural"),
    "es": ("es-ES-ElviraNeural", "es-ES-AlvaroNeural"),
    "ar": ("ar-SA-ZariyahNeural", "ar-SA-HamedNeural"),
    "fr": ("fr-FR-DeniseNeural", "fr-FR-HenriNeural"),
    "de": ("de-DE-KatjaNeural", "de-DE-ConradNeural"),
    "pt": ("pt-BR-FranciscaNeural", "pt-BR-AntonioNeural"),
    "ru": ("ru-RU-SvetlanaNeural", "ru-RU-DmitryNeural"),
    "ja": ("ja-JP-NanamiNeural", "ja-JP-KeitaNeural"),
    "ko": ("ko-KR-SunHiNeural", "ko-KR-InJoonNeural"),
    "zh": ("zh-CN-XiaoxiaoNeural", "zh-CN-YunxiNeural"),
    "it": ("it-IT-ElsaNeural", "it-IT-DiegoNeural"),
    "tr": ("tr-TR-EmelNeural", "tr-TR-AhmetNeural"),
    "id": ("id-ID-GadisNeural", "id-ID-ArdiNeural"),
}


def _pronounce_for_tts(text: str, lang_code: str) -> str:
    spoken_app = (
        "এসডি ফোন ক্লিনার"
        if lang_code == "bn"
        else "एसडी फ़ोन क्लीनर"
        if lang_code == "hi"
        else "SD Phone Cleaner"
    )
    text = re.sub(r"S\.?D\.?\s*PHONE\s+CLEANER", spoken_app, text, flags=re.IGNORECASE)
    text = re.sub(
        r"\bS\.D\.(?=\s|$|[.,!?—-])",
        "এসডি" if lang_code == "bn" else "एसडी" if lang_code == "hi" else "SD",
        text,
        flags=re.IGNORECASE,
    )
    if lang_code == "bn":
        text = re.sub(r"\bSoumajit\b", "সৌমজিৎ", text, flags=re.IGNORECASE)
    elif lang_code == "hi":
        text = re.sub(r"\bSoumajit\b", "सौमजीत", text, flags=re.IGNORECASE)
    return text

VOICE_PERSONAS = [
    ("female_warm", "Ananya (Female • Natural)", "Female", 0),
    ("male_jarvis", "JARVIS Core (Male • Balanced)", "Male", 0),
    ("female_crisp", "Nova AI (Female • Clear)", "Female", 0),
    ("male_calm", "Aarav (Male • Steady)", "Male", 0),
]


def clean_spoken_name(name: str, email: str = "") -> str:
    """Strip digits, domains, and punctuation from account names (e.g. Soumajit279 -> Soumajit)."""
    src = name.strip() if name and name.strip() else (email.split("@", 1)[0] if email else "")
    before_at = src.split("@", 1)[0]
    cleaned = re.sub(r"[0-9]+", " ", before_at)
    cleaned = re.sub(r"[_.\-]+", " ", cleaned).strip()
    tokens = [t for t in cleaned.split() if t]
    if not tokens:
        return ""
    return " ".join(t[:1].upper() + t[1:] for t in tokens)


def _split_tts_chunks(text: str, max_len: int = 165) -> list[str]:
    clean = " ".join(text.split()).strip()
    if not clean:
        return []
    parts = re.split(r"(?<=[।.!?])\s+", clean)
    chunks: list[str] = []
    cur = ""
    for p in parts:
        if len(p) > max_len:
            words = p.split()
            for w in words:
                if len(cur) + len(w) + 1 <= max_len:
                    cur = (cur + " " + w).strip()
                else:
                    if cur:
                        chunks.append(cur)
                    cur = w[:max_len]
        elif len(cur) + len(p) + 1 <= max_len:
            cur = (cur + " " + p).strip()
        else:
            if cur:
                chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    return chunks


@dataclass
class AIBrainMemory:
    """Persistent user profile & cleanup memory across sessions."""

    signed_in: bool = False
    user_name: str = ""
    user_email: str = ""
    language: str = "en"
    voice_persona: str = "female_warm"
    ai_enabled: bool = True
    total_freed_lifetime: int = 0
    cleanup_sessions: int = 0
    last_device_scanned: str = ""
    last_assistant_reply: str = ""
    notes: list[str] = field(default_factory=list)
    chat_history: list[dict[str, str]] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path = MEMORY_FILE) -> "AIBrainMemory":
        try:
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                raw_hist = data.get("chat_history") or []
                clean_hist = [
                    {"user": str(item.get("user", "")), "assistant": str(item.get("assistant", ""))}
                    for item in raw_hist
                    if isinstance(item, dict) and item.get("user") and item.get("assistant")
                ][-12:]
                return cls(
                    signed_in=bool(data.get("signed_in", False)),
                    user_name=str(data.get("user_name", "")),
                    user_email=str(data.get("user_email", "")),
                    language=str(data.get("language", "en")),
                    voice_persona=str(data.get("voice_persona", "female_warm")),
                    ai_enabled=bool(data.get("ai_enabled", True)),
                    total_freed_lifetime=int(data.get("total_freed_lifetime", 0)),
                    cleanup_sessions=int(data.get("cleanup_sessions", 0)),
                    last_device_scanned=str(data.get("last_device_scanned", "")),
                    last_assistant_reply=str(data.get("last_assistant_reply", "")),
                    notes=list(data.get("notes", []))[-10:],
                    chat_history=clean_hist,
                )
        except Exception:
            pass
        return cls()

    def save(self, path: Path = MEMORY_FILE) -> None:
        try:
            payload = {
                "signed_in": self.signed_in,
                "user_name": self.user_name,
                "user_email": self.user_email,
                "language": self.language,
                "voice_persona": self.voice_persona,
                "ai_enabled": self.ai_enabled,
                "total_freed_lifetime": self.total_freed_lifetime,
                "cleanup_sessions": self.cleanup_sessions,
                "last_device_scanned": self.last_device_scanned,
                "last_assistant_reply": self.last_assistant_reply[:400],
                "notes": self.notes[-10:],
                "chat_history": self.chat_history[-12:],
            }
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    def record_spoken_reply(self, assistant_text: str, path: Path = MEMORY_FILE) -> None:
        a = " ".join(assistant_text.split()).strip()
        if not a:
            return
        self.last_assistant_reply = a[:400]
        self.save(path=path)

    def record_turn(self, user_text: str, assistant_text: str, path: Path = MEMORY_FILE) -> None:
        u = " ".join(user_text.split()).strip()
        a = " ".join(assistant_text.split()).strip()
        if not u or not a:
            return
        self.last_assistant_reply = a[:400]
        self.chat_history = [*self.chat_history, {"user": u[:280], "assistant": a[:360]}][-12:]
        self.save(path=path)


class WindowsVoiceGuide:
    """Serialized single-thread multilingual AI voice guide (zero overlapping/echo playback)."""

    def __init__(
        self,
        enabled: bool = True,
        memory: AIBrainMemory | None = None,
        on_speech_done=None,
        on_barge_in=None,
        should_watch_barge_in=None,
        mic_device_provider=None,
    ) -> None:
        self.memory = memory or AIBrainMemory.load()
        self.enabled = enabled and self.memory.ai_enabled and os.environ.get("QT_QPA_PLATFORM") != "offscreen"
        self._cond = threading.Condition()
        self._gen = 0
        self._pending: tuple[int, str, str, str, str, int, str, bool] | None = None
        self._proc: subprocess.Popen | None = None
        self.is_speaking: bool = False
        self._barge_triggered_gen: int = -1
        self._on_speech_done = on_speech_done
        self._on_barge_in = on_barge_in
        self._should_watch_barge_in = should_watch_barge_in
        self._mic_device_provider = mic_device_provider
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            threading.Thread(target=self._audio_loop, daemon=True).start()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled and os.environ.get("QT_QPA_PLATFORM") != "offscreen"
        self.memory.ai_enabled = enabled
        self.memory.save()
        if not enabled:
            self.stop()

    def stop(self) -> None:
        with self._cond:
            self._gen += 1
            self._pending = None
            if self._proc and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
                self._proc = None
            self._cond.notify_all()

    def _play_mp3_mci_poll(self, mp3_path: str, alias: str, my_gen: int) -> bool:
        """Play MP3 strictly on its owning audio thread, aborting within 40ms on stop/replace."""
        winmm = ctypes.windll.winmm
        opened = False
        try:
            with self._cond:
                if self._gen != my_gen or not self.enabled:
                    return True
            buf = ctypes.create_unicode_buffer(256)
            rc = winmm.mciSendStringW(f'open "{mp3_path}" type mpegvideo alias {alias}', buf, 255, 0)
            if rc != 0:
                return False
            opened = True
            winmm.mciSendStringW(f"play {alias}", None, 0, 0)
            while True:
                with self._cond:
                    if self._gen != my_gen or not self.enabled:
                        return True
                status_buf = ctypes.create_unicode_buffer(64)
                rc_st = winmm.mciSendStringW(f"status {alias} mode", status_buf, 63, 0)
                mode = (status_buf.value or "").strip().lower()
                if rc_st != 0 or mode in ("stopped", "not ready", ""):
                    break
                time.sleep(0.04)
            return True
        except Exception:
            return False
        finally:
            if opened:
                try:
                    winmm.mciSendStringW(f"stop {alias}", None, 0, 0)
                    winmm.mciSendStringW(f"close {alias}", None, 0, 0)
                except Exception:
                    pass
            try:
                if os.path.exists(mp3_path):
                    os.remove(mp3_path)
            except OSError:
                pass

    def _start_barge_in_watcher(self, my_gen: int) -> None:
        """Monitor Windows mic during AI playback so speaking interrupts TTS seamlessly."""
        if not self._on_barge_in:
            return

        def _watch() -> None:
            try:
                import sounddevice as sd

                dev_idx = self._mic_device_provider() if self._mic_device_provider else -1
                dev_arg = None if dev_idx is None or int(dev_idx) < 0 else int(dev_idx)
                try:
                    info = sd.query_devices(dev_arg, kind="input") if dev_arg is not None else sd.query_devices(kind="input")
                    sr = int(float(info.get("default_samplerate", 16000)))
                except Exception:
                    dev_arg = None
                    sr = 16000
                try:
                    sd.check_input_settings(device=dev_arg, samplerate=16000, channels=1, dtype="int16")
                    sr = 16000
                except Exception:
                    pass
                block_frames = max(160, int(sr * 0.05))
                start_t = time.monotonic()
                echo_samples: list[float] = []
                gate = 620.0
                voiced_hits = 0
                gap_miss = 0
                triggered = False
                with sd.RawInputStream(device=dev_arg, samplerate=sr, channels=1, dtype="int16", blocksize=block_frames) as stream:
                    while True:
                        with self._cond:
                            if self._gen != my_gen or not self.enabled or not self.is_speaking:
                                break
                        if self._should_watch_barge_in and not self._should_watch_barge_in():
                            break
                        data, _ov = stream.read(block_frames)
                        elapsed = time.monotonic() - start_t
                        if elapsed < 0.55:
                            continue
                        raw = bytes(data)
                        rms, is_voiced, _band = _analyze_pcm16_speech(raw, sample_rate=sr, min_rms=gate)
                        if elapsed < 0.85:
                            echo_samples.append(rms)
                            base = sum(echo_samples) / max(1, len(echo_samples))
                            gate = max(620.0, base * 2.15)
                            continue
                        if is_voiced:
                            voiced_hits += 1
                            gap_miss = 0
                            if voiced_hits >= 5:
                                triggered = True
                                break
                        else:
                            gap_miss += 1
                            if gap_miss >= 2:
                                voiced_hits = 0
                if triggered:
                    # Wait for RawInputStream __exit__ below before signalling barge-in
                    pass
            except Exception:
                pass
            if triggered:
                self._barge_triggered_gen = my_gen
                self.stop()
                self._on_barge_in()

        threading.Thread(target=_watch, daemon=True).start()

    def _audio_loop(self) -> None:
        """Dedicated single playback thread so two voices can NEVER overlap or echo."""
        while True:
            with self._cond:
                while self._pending is None:
                    self._cond.wait()
                job = self._pending
                self._pending = None

            my_gen, primary_text, fallback_text, lang_prefix, gender, rate, pitch_pct, has_non_ascii = job
            if my_gen != self._gen or not self.enabled:
                continue

            self.is_speaking = True
            try:
                if self._should_watch_barge_in and self._should_watch_barge_in():
                    self._start_barge_in_watcher(my_gen)

                played = False
                try:
                    import certifi  # type: ignore

                    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
                except Exception:
                    pass
                try:
                    import asyncio
                    import edge_tts  # type: ignore

                    pair = EDGE_VOICES.get(lang_prefix, EDGE_VOICES["en"])
                    voice_name = pair[1] if gender == "Male" else pair[0]
                    spoken_txt = _pronounce_for_tts(primary_text, lang_prefix)
                    mp3_path = os.path.join(tempfile.gettempdir(), f"sd_edge_{os.getpid()}_{my_gen}.mp3")
                    loop = asyncio.new_event_loop()
                    try:
                        loop.run_until_complete(edge_tts.Communicate(spoken_txt, voice_name, rate="+10%").save(mp3_path))
                    finally:
                        loop.close()
                    if my_gen == self._gen and os.path.exists(mp3_path) and os.path.getsize(mp3_path) >= 256:
                        played = self._play_mp3_mci_poll(mp3_path, f"sdedge_{my_gen}", my_gen)
                except Exception:
                    played = False

                if not played and my_gen == self._gen and self.enabled:
                    chunks = _split_tts_chunks(_pronounce_for_tts(primary_text, lang_prefix), max_len=165)
                    tl = lang_prefix if lang_prefix in BCP47_LOCALE else "en"
                    ok_google = bool(chunks)
                    for idx, chunk in enumerate(chunks):
                        if my_gen != self._gen or not self.enabled:
                            ok_google = True
                            break
                        mp3_path = os.path.join(tempfile.gettempdir(), f"sd_tts_{os.getpid()}_{my_gen}_{idx}.mp3")
                        try:
                            q = urllib.parse.quote(chunk)
                            tts_url = f"https://translate.googleapis.com/translate_tts?ie=UTF-8&client=tw-ob&tl={tl}&q={q}"
                            req = urllib.request.Request(tts_url, headers={"User-Agent": "Mozilla/5.0"})
                            with urllib.request.urlopen(req, timeout=6) as resp:
                                audio_bytes = resp.read()
                            if not audio_bytes or len(audio_bytes) < 256:
                                ok_google = False
                                break
                            Path(mp3_path).write_bytes(audio_bytes)
                            if not self._play_mp3_mci_poll(mp3_path, f"sdtts_{my_gen}_{idx}", my_gen):
                                ok_google = False
                                break
                        except Exception:
                            ok_google = False
                            break
                    played = ok_google

                if not played and my_gen == self._gen and self.enabled:
                    ps_cmd = (
                        "Add-Type -AssemblyName System.Speech; "
                        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                        "$voices = $s.GetInstalledVoices(); "
                        "$pTxt = [System.Security.SecurityElement]::Escape($env:SD_SPEAK_PRIMARY); "
                        "$fTxt = [System.Security.SecurityElement]::Escape($env:SD_SPEAK_FALLBACK); "
                        f"$exactLang = $voices | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Culture.Name -like '{lang_prefix}*' -and ($_.VoiceInfo.Gender.ToString() -eq '{gender}') }} | Select-Object -First 1; "
                        "if ($exactLang) { $s.SelectVoice($exactLang.VoiceInfo.Name); $txt = $pTxt; } "
                        "else { "
                        f"  $gMatch = $voices | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Gender.ToString() -eq '{gender}' }} | Select-Object -First 1; "
                        "  if ($gMatch) { $s.SelectVoice($gMatch.VoiceInfo.Name) }; "
                        f"  $hasNonAscii = {'$true' if has_non_ascii else '$false'}; "
                        f"  $hasLocalPack = ($voices | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Culture.Name -like '{lang_prefix}*' }} | Measure-Object).Count -gt 0; "
                        "  $txt = if ($hasNonAscii -and -not $hasLocalPack) { $fTxt } else { $pTxt }; "
                        "}; "
                        "if ($txt) { "
                        f"  $s.Rate = {rate}; "
                        f"  $ssml = \"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-US'><prosody pitch='{pitch_pct}'>$txt</prosody></speak>\"; "
                        "  try { $s.SpeakSsml($ssml) } catch { $s.Speak($txt) } "
                        "}"
                    )
                    try:
                        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                        env = os.environ.copy()
                        env["SD_SPEAK_PRIMARY"] = _pronounce_for_tts(primary_text, lang_prefix)
                        env["SD_SPEAK_FALLBACK"] = _pronounce_for_tts(fallback_text, "en")
                        p = subprocess.Popen(
                            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            env=env,
                            creationflags=flags,
                        )
                        with self._cond:
                            if self._gen != my_gen or not self.enabled:
                                p.terminate()
                                continue
                            self._proc = p
                        p.wait()
                    except Exception:
                        pass
            finally:
                self.is_speaking = False
            if my_gen == self._gen and self.enabled and self._barge_triggered_gen != my_gen and self._on_speech_done:
                try:
                    self._on_speech_done()
                except Exception:
                    pass

    def _play_edge_neural_tts(self, text: str, lang_code: str, gender: str) -> bool:
        """Synthesize & play via edge-tts + polled MCI (used directly in verification tests)."""
        if os.name != "nt":
            return False
        try:
            import asyncio
            import edge_tts  # type: ignore

            pair = EDGE_VOICES.get(lang_code, EDGE_VOICES["en"])
            voice_name = pair[1] if gender == "Male" else pair[0]
            spoken_txt = _pronounce_for_tts(text, lang_code)
            mp3_path = os.path.join(tempfile.gettempdir(), f"sd_edge_chk_{os.getpid()}.mp3")
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(edge_tts.Communicate(spoken_txt, voice_name).save(mp3_path))
            finally:
                loop.close()
            if not os.path.exists(mp3_path) or os.path.getsize(mp3_path) < 256:
                return False
            return self._play_mp3_mci_poll(mp3_path, f"sdedge_chk_{os.getpid()}", self._gen)
        except Exception:
            return False

    def speak(self, message: str, english_fallback: str | None = None) -> None:
        """Speak cleanly through single serialized audio thread (never echoes/overlaps)."""
        if not self.enabled or not message.strip():
            return
        lang_prefix = self.memory.language if self.memory.language in BCP47_LOCALE else "en"
        primary_text = " ".join(message.split())[:420]
        fallback_text = " ".join((english_fallback or message).split())[:320]
        has_non_ascii = any(ord(ch) > 127 for ch in primary_text)

        gender = "Female"
        rate = 0
        pitch_pct = "+0%"
        for key, _lbl, g, r in VOICE_PERSONAS:
            if key == self.memory.voice_persona:
                gender = g
                rate = r
                if key == "male_jarvis":
                    pitch_pct = "-3%"
                elif key == "male_calm":
                    pitch_pct = "-1%"
                elif key == "female_crisp":
                    pitch_pct = "+2%"
                break

        with self._cond:
            self._gen += 1
            if self._proc and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
                self._proc = None
            self._pending = (self._gen, primary_text, fallback_text, lang_prefix, gender, rate, pitch_pct, has_non_ascii)
            self._cond.notify_all()


def list_windows_input_devices() -> list[tuple[int, str]]:
    """Return clean unique Windows microphone input devices as [(device_index, label), ...]."""
    devices: list[tuple[int, str]] = [(-1, "System Default Microphone")]
    try:
        import sounddevice as sd

        skip_words = ("stereo mix", "pc speaker", "sound mapper", "primary sound capture", "input ()", "speakers wave")
        seen_names: set[str] = set()
        for idx, dev in enumerate(sd.query_devices()):
            if int(dev.get("max_input_channels", 0)) > 0:
                name = str(dev.get("name", f"Microphone #{idx}")).replace("\r", " ").replace("\n", " ").strip()
                low = name.lower()
                if not name or any(sw in low for sw in skip_words):
                    continue
                if low not in seen_names:
                    seen_names.add(low)
                    devices.append((idx, name[:55]))
    except Exception:
        pass
    return devices


def test_windows_microphone(device_index: int = -1, duration_sec: float = 0.8) -> tuple[bool, float, str]:
    """Sample selected Windows microphone and return (ok, peak_rms, status_message)."""
    try:
        import sounddevice as sd

        dev_arg = None if device_index < 0 else int(device_index)
        info = sd.query_devices(dev_arg, kind="input") if dev_arg is not None else sd.query_devices(kind="input")
        sr_val = 16000
        try:
            sd.check_input_settings(device=dev_arg, samplerate=16000, channels=1, dtype="int16")
        except Exception:
            sr_val = int(float(info.get("default_samplerate", 44100)))

        frames = max(1600, int(sr_val * duration_sec))
        block = max(160, int(sr_val * 0.1))
        peak_rms = 0.0
        with sd.RawInputStream(device=dev_arg, samplerate=sr_val, channels=1, dtype="int16", blocksize=block) as stream:
            steps = max(1, frames // block)
            for _ in range(steps):
                data, _ = stream.read(block)
                peak_rms = max(peak_rms, _pcm16_rms(bytes(data)))
        if peak_rms < 40.0:
            return (True, peak_rms, f"Mic connected ({info.get('name', 'Mic')}), level low (RMS {peak_rms:.0f}). Speak near mic!")
        return (True, peak_rms, f"Mic ready ({info.get('name', 'Mic')})! Signal RMS: {peak_rms:.0f}")
    except Exception as exc:
        return (False, 0.0, f"Mic error: {str(exc)[:110]}")


def _pcm16_rms(pcm_bytes: bytes) -> float:
    if len(pcm_bytes) < 2:
        return 0.0
    samples = array.array("h")
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    samples.frombytes(pcm_bytes[:usable])
    if not samples:
        return 0.0
    total = sum(s * s for s in samples)
    return math.sqrt(total / len(samples))


def _analyze_pcm16_speech(
    pcm_bytes: bytes,
    sample_rate: int = 16000,
    min_rms: float = 120.0,
) -> tuple[float, bool, bool]:
    """Classify a PCM16 mono frame: returns (rms, is_voiced_human_speech, is_speech_band) rejecting knocks & coughs."""
    if len(pcm_bytes) < 64:
        return (0.0, False, False)
    samples = array.array("h")
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    samples.frombytes(pcm_bytes[:usable])
    n = len(samples)
    if n < 32:
        return (0.0, False, False)

    mean_dc = sum(samples) / float(n)
    total_sq = 0.0
    peak = 0.0
    crossings = 0
    alpha = min(0.80, (2.0 * math.pi * 1350.0) / float(max(8000, sample_rate)))
    lp = 0.0
    low_sq = 0.0
    decim_step = max(1, int(round(sample_rate / 8000.0)))
    lp_decim: list[float] = []
    prev_pos = (samples[0] - mean_dc) >= 0.0

    for idx, raw_s in enumerate(samples):
        x = raw_s - mean_dc
        total_sq += x * x
        ax = abs(x)
        if ax > peak:
            peak = ax
        cur_pos = x >= 0.0
        if idx > 0 and cur_pos != prev_pos:
            crossings += 1
        prev_pos = cur_pos
        lp += alpha * (x - lp)
        low_sq += lp * lp
        if idx % decim_step == 0:
            lp_decim.append(lp)

    rms = math.sqrt(total_sq / float(n))
    if rms < min_rms:
        return (rms, False, False)

    crest = peak / max(rms, 1e-6)
    low_ratio = low_sq / max(total_sq, 1.0)
    zcr = crossings / float(max(1, n - 1))

    # Reject transient knocks/claps (crest > 5.5) and broadband cough/hiss bursts (low_ratio < 0.30 or zcr > 0.27)
    is_speech_band = (crest <= 5.5) and (low_ratio >= 0.30) and (0.01 <= zcr <= 0.27)
    if not is_speech_band or len(lp_decim) < 60:
        return (rms, False, False)

    m = len(lp_decim)
    lp_mean = sum(lp_decim) / float(m)
    lp_zm = [v - lp_mean for v in lp_decim]
    eff_sr = float(sample_rate) / float(decim_step)
    min_lag = max(10, int(eff_sr / 340.0))
    max_lag = min(m // 2 - 2, int(eff_sr / 75.0))
    if max_lag <= min_lag:
        return (rms, False, is_speech_band)

    best_corr = 0.0
    for lag in range(min_lag, max_lag + 1):
        seg = m - lag
        dot = 0.0
        e0 = 0.0
        e1 = 0.0
        for i in range(seg):
            a = lp_zm[i]
            b = lp_zm[i + lag]
            dot += a * b
            e0 += a * a
            e1 += b * b
        denom = math.sqrt(e0 * e1)
        if denom > 1e-6:
            c = dot / denom
            if c > best_corr:
                best_corr = c
                if best_corr >= 0.72:
                    break

    return (rms, best_corr >= 0.48, is_speech_band)


def _record_mic_wav_vad(
    max_sec: float = 9.0,
    device_index: int = -1,
    cancel_event: threading.Event | None = None,
) -> tuple[bool, bytes | str]:
    """Capture 16kHz 16-bit mono WAV bytes cleanly inside Windows app with rolling pre-roll & abort support."""
    try:
        import sounddevice as sd

        dev_arg = None if device_index < 0 else int(device_index)
        target_sr = 16000
        try:
            dev_info = sd.query_devices(dev_arg, kind="input") if dev_arg is not None else sd.query_devices(kind="input")
            dev_sr = int(float(dev_info.get("default_samplerate", 16000)))
        except Exception:
            dev_arg = None
            try:
                dev_sr = int(float(sd.query_devices(kind="input").get("default_samplerate", 16000)))
            except Exception:
                dev_sr = 16000

        use_sr = target_sr
        try:
            sd.check_input_settings(device=dev_arg, samplerate=target_sr, channels=1, dtype="int16")
        except Exception:
            use_sr = dev_sr

        block_dur = 0.08
        block_frames = max(160, int(use_sr * block_dur))
        pre_roll: list[bytes] = []
        captured_blocks: list[bytes] = []
        heard_voice = False
        voiced_start = 0
        voiced_blocks_in_utt = 0
        silent_blocks = 0
        max_blocks = max(30, int(max_sec / block_dur))
        wait_limit_blocks = max(25, int(min(max_sec - 2.0, 10.5) / block_dur))

        ambient_samples: list[float] = []
        speech_gate = 48.0
        with sd.RawInputStream(device=dev_arg, samplerate=use_sr, channels=1, dtype="int16", blocksize=block_frames) as stream:
            for idx in range(max_blocks):
                if cancel_event is not None and cancel_event.is_set():
                    return (False, "__CANCELLED__")
                data, _overflow = stream.read(block_frames)
                raw = bytes(data)
                if idx == 0 and not heard_voice:
                    rms0 = _pcm16_rms(raw)
                    ambient_samples.append(rms0)
                    speech_gate = max(48.0, min(180.0, rms0 * 1.85))
                    pre_roll.append(raw)
                    continue
                rms, is_voiced, is_band = _analyze_pcm16_speech(raw, sample_rate=use_sr, min_rms=speech_gate)
                if not heard_voice:
                    pre_roll.append(raw)
                    if len(pre_roll) > 10:
                        pre_roll.pop(0)
                    if is_voiced:
                        voiced_start += 1
                    elif is_band and rms >= speech_gate and voiced_start >= 1:
                        voiced_start += 1
                    else:
                        # Gently decay on single consonant rather than dropping short words like 'কি বললে?'
                        voiced_start = max(0, voiced_start - 1)
                        if not is_band and rms < speech_gate * 1.1:
                            ambient_samples.append(rms)
                            if len(ambient_samples) > 10:
                                ambient_samples.pop(0)
                            speech_gate = max(45.0, min(180.0, (sum(ambient_samples) / len(ambient_samples)) * 1.85))
                    if voiced_start >= 2:
                        heard_voice = True
                        voiced_blocks_in_utt = max(1, voiced_start)
                        silent_blocks = 0
                        captured_blocks.extend(pre_roll)
                        pre_roll.clear()
                    elif idx >= wait_limit_blocks:
                        return (False, "__TIMEOUT__")
                else:
                    captured_blocks.append(raw)
                    if is_voiced:
                        voiced_blocks_in_utt += 1
                        silent_blocks = 0
                    elif is_band and rms >= speech_gate * 0.65:
                        silent_blocks = 0
                    else:
                        silent_blocks += 1
                        if silent_blocks >= 12 and len(captured_blocks) >= 7:
                            break

        if cancel_event is not None and cancel_event.is_set():
            return (False, "__CANCELLED__")
        if not heard_voice or len(captured_blocks) < 5 or voiced_blocks_in_utt < 2:
            return (False, "__TIMEOUT__")

        full_pcm = b"".join(captured_blocks)
        src_arr = array.array("h")
        usable = len(full_pcm) - (len(full_pcm) % 2)
        src_arr.frombytes(full_pcm[:usable])
        if use_sr != target_sr and src_arr:
            step = use_sr / float(target_sr)
            out_arr = array.array("h")
            pos = 0.0
            n = len(src_arr)
            while int(pos) < n - 1:
                i0 = int(pos)
                frac = pos - i0
                val = int(src_arr[i0] + (src_arr[i0 + 1] - src_arr[i0]) * frac)
                out_arr.append(max(-32767, min(32767, val)))
                pos += step
            src_arr = out_arr

        # Soft automatic gain boost so quiet laptop Realtek mics recognize accurately in STT
        if src_arr:
            peak = max(abs(x) for x in src_arr)
            if 100 < peak < 9000:
                gain = min(8.0, 14000.0 / float(peak))
                src_arr = array.array("h", (max(-32767, min(32767, int(x * gain))) for x in src_arr))
            full_pcm = src_arr.tobytes()

        buf = io.BytesIO() if "io" in globals() else __import__("io").BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(target_sr)
            wf.writeframes(full_pcm)
        return (True, buf.getvalue())
    except ImportError:
        pass
    except Exception as exc:
        msg = str(exc)
        if "device" in msg.lower() or "unanticipated" in msg.lower() or "permission" in msg.lower():
            return (False, "Mic blocked/missing — turn ON Settings > Privacy > Microphone for desktop apps.")
        msg = str(exc)
        if "No Default Input Device" in msg or "Error querying device" in msg:
            return (False, "No Windows microphone found — check Mic privacy & plug-in.")

    # Zero-dependency fallback via built-in Windows winmm.dll MCI waveaudio
    if os.name == "nt":
        wav_path = os.path.join(tempfile.gettempdir(), f"sd_mic_{os.getpid()}_{int(time.time() * 1000)}.wav")
        alias = f"sdmic_{os.getpid()}"
        winmm = ctypes.windll.winmm
        try:
            rc = winmm.mciSendStringW(f"open new type waveaudio alias {alias}", None, 0, 0)
            if rc != 0:
                return (False, "Microphone unavailable in Windows Sound Settings.")
            winmm.mciSendStringW(
                f"set {alias} time format ms bitspersample 16 channels 1 samplespersec 16000 bytespersec 32000 alignment 2",
                None,
                0,
                0,
            )
            winmm.mciSendStringW(f"record {alias}", None, 0, 0)
            rec_deadline = time.monotonic() + min(3.8, max(2.2, max_sec))
            while time.monotonic() < rec_deadline:
                if cancel_event is not None and cancel_event.is_set():
                    return (False, "__CANCELLED__")
                time.sleep(0.15)
            winmm.mciSendStringW(f"stop {alias}", None, 0, 0)
            winmm.mciSendStringW(f'save {alias} "{wav_path}"', None, 0, 0)
            winmm.mciSendStringW(f"close {alias}", None, 0, 0)
            if os.path.exists(wav_path):
                data = Path(wav_path).read_bytes()
                if len(data) > 44 and _pcm16_rms(data[44:]) < 65.0:
                    return (False, "__TIMEOUT__")
                return (True, data)
        except Exception as exc:
            return (False, str(exc))
        finally:
            try:
                winmm.mciSendStringW(f"close {alias}", None, 0, 0)
            except Exception:
                pass
            try:
                if os.path.exists(wav_path):
                    os.remove(wav_path)
            except OSError:
                pass
    return (False, "__TIMEOUT__")


def listen_windows_voice_command(
    timeout_sec: int = 9,
    language: str = "en",
    device_index: int = -1,
    cancel_event: threading.Event | None = None,
) -> tuple[bool, str]:
    """Listen directly inside Windows app via chosen mic (never opens Chrome browser)."""
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return (False, "Offscreen mode")

    ok_cap, wav_or_err = _record_mic_wav_vad(
        max_sec=float(timeout_sec),
        device_index=device_index,
        cancel_event=cancel_event,
    )
    if not ok_cap:
        return (False, str(wav_or_err))

    try:
        import io
        import speech_recognition as sr  # type: ignore

        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            sr_bin_dir = os.path.join(meipass, "speech_recognition")
            if os.path.isdir(sr_bin_dir) and sr_bin_dir not in os.environ.get("PATH", ""):
                os.environ["PATH"] = sr_bin_dir + os.pathsep + os.environ.get("PATH", "")

        rec = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(wav_or_err)) as source:
            audio = rec.record(source)

        primary_bcp = BCP47_LOCALE.get(language, "en-IN")
        try_order = [primary_bcp]
        if language == "bn":
            try_order = ["bn-IN", "bn-BD", "en-IN"]
        elif language == "en":
            try_order = ["en-IN", "en-US"]
        elif primary_bcp != "en-IN":
            try_order.append("en-IN")

        saw_req_err = False
        for try_lang in try_order:
            try:
                text = rec.recognize_google(audio, language=try_lang)
                if text and text.strip():
                    return (True, text.strip())
            except sr.UnknownValueError:
                continue
            except sr.RequestError:
                saw_req_err = True
                continue
        if saw_req_err:
            return (False, "__NETWORK__")
        return (False, "__RETRY__")
    except ImportError:
        return (False, "Speech module missing — click 'Update' or 'Install App' for latest release.")
    except Exception:
        if language != "en":
            return (False, "__RETRY__")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine; "
        "$rec.SetInputToDefaultAudioDevice(); "
        "$rec.InitialSilenceTimeout = [TimeSpan]::FromSeconds(4); "
        "$rec.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.7); "
        "$choices = New-Object System.Speech.Recognition.Choices @("
        "'what can you do','who are you','capabilities','help me','guide me',"
        "'smart scan','optimise my phone','scan storage','sample phone',"
        "'is my phone hacked','phone hacked','hack check','virus scan','scan risks',"
        "'upi protector','payment protection','recent deleted','backup vault',"
        "'how many photos','check photos','how many videos','how many apps',"
        "'scan duplicates','open duplicates','duplicate photos','duplicate files',"
        "'whatsapp clutter','battery health','data usage','how much storage','system boost','check updates',"
        "'speak bengali','speak in bengali','speak english','speak hindi',"
        "'can you hear me','hello jarvis','weather today','latest news'); "
        "$gb = New-Object System.Speech.Recognition.GrammarBuilder($choices); "
        "$gChoices = New-Object System.Speech.Recognition.Grammar($gb); "
        "$gChoices.Name = 'SDChoices'; "
        "$rec.LoadGrammar($gChoices); "
        "try { $d = New-Object System.Speech.Recognition.DictationGrammar; $d.Name = 'SDDictation'; $rec.LoadGrammar($d) } catch {}; "
        f"$res = $rec.Recognize([TimeSpan]::FromSeconds({int(timeout_sec)})); "
        "if ($res -and $res.Text -and $res.Grammar.Name -eq 'SDChoices' -and $res.Confidence -ge 0.62) { Write-Output ('HEARD:' + $res.Text) } else { Write-Output 'TIMEOUT' }"
    )
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=timeout_sec + 6,
            creationflags=flags,
        )
        out = (proc.stdout or "").strip()
        for line in out.splitlines():
            if line.startswith("HEARD:"):
                return (True, line.split(":", 1)[1].strip())
        if "TIMEOUT" in out:
            return (False, "__TIMEOUT__")
        if proc.returncode != 0:
            err = (proc.stderr or "Microphone unavailable").strip().splitlines()[-1]
            return (False, err[:140])
        return (False, "__TIMEOUT__")
    except Exception as exc:
        return (False, str(exc))


def time_of_day_greeting_pair(memory: AIBrainMemory, hour: int | None = None) -> tuple[str, str]:
    """Return (localized_display_greeting, spoken_english_fallback) using clean name without numbers."""
    h = datetime.now().hour if hour is None else hour
    lang = memory.language
    clean_name = clean_spoken_name(memory.user_name, memory.user_email)
    name = f" {clean_name}" if clean_name else ""
    slot = "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 17 else "evening" if 17 <= h < 21 else "night"
    en_gr = {"morning": "Good morning", "afternoon": "Good afternoon", "evening": "Good evening", "night": "Good night"}[slot]
    en_msg = f"{en_gr}{name}! S.D. Phone Cleaner is ready — ask me anything inside this app."

    if lang == "bn":
        gr = {"morning": "শুভ সকাল", "afternoon": "শুভ দুপুর", "evening": "শুভ সন্ধ্যা", "night": "শুভ রাত্রি"}[slot]
        return (f"{gr}{name}! বলুন, কীভাবে সাহায্য করতে পারি?", en_msg)
    if lang == "hi":
        gr = {"morning": "सुप्रभात", "afternoon": "शुभ दोपहर", "evening": "शुभ संध्या", "night": "शुभ रात्रि"}[slot]
        return (f"{gr}{name}! बताइए, कैसे मदद कर सकता हूँ?", en_msg)
    if lang == "ta":
        return (f"வணக்கம்{name}! S.D. Phone Cleaner தயாராக உள்ளது.", en_msg)
    if lang == "te":
        return (f"నమస్కారం{name}! S.D. Phone Cleaner సిద్ధంగా ఉంది.", en_msg)
    if lang == "mr":
        return (f"नमस्कार{name}! S.D. Phone Cleaner तयार आहे.", en_msg)
    if lang == "es":
        gr = {"morning": "Buenos días", "afternoon": "Buenas tardes", "evening": "Buenas tardes", "night": "Buenas noches"}[slot]
        return (f"{gr}{name}! S.D. Phone Cleaner listo para ayudar.", en_msg)
    if lang == "ar":
        return (f"مرحباً{name}! مساعد S.D. Phone Cleaner جاهز.", en_msg)
    if lang == "fr":
        return (f"Bonjour{name}! S.D. Phone Cleaner est prêt.", en_msg)
    if lang == "de":
        return (f"Hallo{name}! S.D. Phone Cleaner ist bereit.", en_msg)
    if lang == "pt":
        return (f"Olá{name}! O S.D. Phone Cleaner está pronto para ajudar.", en_msg)
    if lang == "ru":
        return (f"Привет{name}! S.D. Phone Cleaner готов помочь.", en_msg)
    if lang == "ja":
        return (f"こんにちは{name}さん！S.D. Phone Cleanerの準備ができました。", en_msg)
    if lang == "ko":
        return (f"안녕하세요{name}님! S.D. Phone Cleaner가 준비되었습니다.", en_msg)
    if lang == "zh":
        return (f"你好{name}！S.D. Phone Cleaner已准备就绪。", en_msg)
    if lang == "it":
        return (f"Ciao{name}! S.D. Phone Cleaner è pronto.", en_msg)
    if lang == "tr":
        return (f"Merhaba{name}! S.D. Phone Cleaner yardıma hazır.", en_msg)
    if lang == "id":
        return (f"Halo{name}! S.D. Phone Cleaner siap membantu.", en_msg)
    return (en_msg, en_msg)


def time_of_day_greeting(memory: AIBrainMemory, hour: int | None = None) -> str:
    """Return personalized time-aware greeting in user's chosen language."""
    return time_of_day_greeting_pair(memory, hour=hour)[0]


def analyze_in_app_screen_pair(
    page_index: int,
    scan: ScanResult | None,
    memory: AIBrainMemory,
) -> tuple[str, str]:
    """Return (localized_screen_advice, spoken_english_fallback) using clean name."""
    lang = memory.language
    clean_name = clean_spoken_name(memory.user_name, memory.user_email)
    greeting = f"{clean_name}, " if clean_name else ""
    hist = (
        f"You already freed {format_bytes(memory.total_freed_lifetime)} across {memory.cleanup_sessions} cleanup(s). "
        if memory.cleanup_sessions > 0
        else ""
    )

    if scan is None:
        en_none = f"{greeting}Click Scan Storage or Sample Phone to inspect files, duplicates, and safety risks."
        msgs = {
            "bn": f"{greeting}শুরু করতে ওপরের Scan Storage বা Sample Phone বোতামে ক্লিক করুন।",
            "hi": f"{greeting}शुरू करने के लिए ऊपर Scan Storage या Sample Phone दबाएँ।",
            "ta": f"{greeting}தொடங்க Scan Storage அல்லது Sample Phone கிளிக் செய்யவும்.",
            "te": f"{greeting}ప్రారంభించడానికి Scan Storage లేదా Sample Phone క్లిక్ చేయండి.",
            "mr": f"{greeting}सुरू करण्यासाठी Scan Storage किंवा Sample Phone दाबा.",
            "es": f"{greeting}Haz clic en Scan Storage para comenzar.",
            "ar": f"{greeting}اضغط على Scan Storage للبدء.",
            "fr": f"{greeting}Cliquez sur Scan Storage pour analyser.",
            "de": f"{greeting}Klicken Sie auf Scan Storage zum Starten.",
        }
        return (msgs.get(lang, en_none), en_none)

    reclaim = format_bytes(scan.total_reclaimable_bytes)
    dup_photos_cnt = len(scan.duplicate_photos)
    dup_files_cnt = len(scan.duplicate_files)
    wa_cnt = sum(1 for f in scan.files if f.social_source == "WhatsApp")

    if page_index == 2:
        en_p2 = f"{greeting}{dup_photos_cnt} duplicate photo group(s) found — safely reclaim up to {reclaim}."
        if lang == "bn":
            return (f"{greeting}{dup_photos_cnt}টি ডুপ্লিকেট ছবির গ্রুপ পাওয়া গেছে—নিরাপদে {reclaim} খালি করতে পারবেন।", en_p2)
        if lang == "hi":
            return (f"{greeting}{dup_photos_cnt} डुप्लीकेट फोटो समूह मिले—आप {reclaim} खाली कर सकते हैं।", en_p2)
        return (en_p2, en_p2)

    if page_index == 1:
        en_p1 = f"{greeting}Showing {len(scan.files)} files ({wa_cnt} from WhatsApp). Tap any photo, video, or doc to preview."
        if lang == "bn":
            return (f"{greeting}মোট {len(scan.files)}টি ফাইল দেখা যাচ্ছে (WhatsApp {wa_cnt}টি)।", en_p1)
        if lang == "hi":
            return (f"{greeting}कुल {len(scan.files)} फ़ाइलें दिख रही हैं (WhatsApp {wa_cnt})।", en_p1)
        return (en_p1, en_p1)

    if page_index == 4:
        en_p4 = f"{greeting}Boost, Risk & Updates ready — scan APKs/EXEs or check updates here."
        if lang == "bn":
            return (f"{greeting}এখানে ঝুঁকিপূর্ণ APK/EXE স্ক্যান ও অটো-আপডেট চেক করতে পারবেন।", en_p4)
        if lang == "hi":
            return (f"{greeting}यहाँ जोखिम भरे APK/EXE स्कैन और अपडेट चेक कर सकते हैं।", en_p4)
        return (en_p4, en_p4)

    en_def = f"{greeting}{hist}Scanned {len(scan.files)} files ({format_bytes(scan.total_bytes_scanned)}). {reclaim} duplicates ready for review."
    if lang == "bn":
        return (f"{greeting}মোট {len(scan.files)}টি ফাইল স্ক্যান হয়েছে ({format_bytes(scan.total_bytes_scanned)})। ডিলিটের আগে অ্যাপ অনুমতি নেবে।", en_def)
    if lang == "hi":
        return (f"{greeting}कुल {len(scan.files)} फ़ाइलें स्कैन हुईं ({format_bytes(scan.total_bytes_scanned)})।", en_def)
    return (en_def, en_def)


def analyze_in_app_screen(page_index: int, scan: ScanResult | None, memory: AIBrainMemory) -> str:
    return analyze_in_app_screen_pair(page_index, scan, memory)[0]


def _describe_file_context(item: object, lang: str) -> str:
    p = str(getattr(item, "path", "") or "").lower()
    n = str(getattr(item, "name", "") or "").lower()
    s = str(getattr(item, "social_source", "") or "")
    if s:
        return f"{s} থেকে পাওয়া" if lang == "bn" else f"from {s}"
    if "screenrecord" in p or "screenrecord" in n or "recorder" in n:
        return "স্ক্রিন রেকর্ডিং" if lang == "bn" else "screen recording"
    if "screenshot" in p or "screenshot" in n:
        return "স্ক্রিনশট" if lang == "bn" else "screenshot"
    if "call" in p or "call" in n:
        return "কল রেকর্ডিং" if lang == "bn" else "call recording"
    if "camera" in p or "dcim" in p:
        return "ক্যামেরায় তোলা বা রেকর্ড করা" if lang == "bn" else "camera capture"
    if "download" in p:
        return "ডাউনলোড ফোল্ডার" if lang == "bn" else "Downloads folder"
    if "music" in p or "audio" in p:
        return "মিউজিক ও অডিও ফোল্ডার" if lang == "bn" else "Music folder"
    return "স্টোরেজ ফোল্ডার" if lang == "bn" else "storage folder"


def is_repeat_last_query(query: str) -> bool:
    """Return True if the user missed or didn't understand what the assistant just said and asks it to repeat."""
    q = query.lower().strip()
    if any(p in q for p in ("ছিলাম", "ছিলে", "ছিল", "আগে", "আগের", "earlier", "previous", "before", "पहले", "पिछली")) and not any(
        x in q for x in ("আরেকবার", "আরেক বার", "আর একবার", "বুঝ", "শুনতে", "শোনা", "কিভাবে বললে", "কীভাবে বললে")
    ):
        return False
    if q in {"মানে", "মানে?", "মানে কী", "মানে কি", "কী?", "কি?", "কী", "কি", "আবার?", "পুনরায়?"}:
        return True
    return any(
        k in q
        for k in (
            "কি বললে", "কী বললে", "কি বলে", "কী বলে", "কি বলো", "কী বলো", "কি বললা", "কী বললা",
            "কি বলছো", "কী বলছো", "কি বলছ?", "কী বলছ?", "কি বলছ!", "কী বলছ!",
            "কি বললো", "কী বললো", "কি বলল", "কী বলল", "কি বলছে", "কী বলছে",
            "কি বলছেন", "কী বলছেন", "কি বলেছ", "কী বলেছ", "কিভাবে বললে", "কীভাবে বললে",
            "আরেকবার", "আরেক বার", "আর একবার", "আবার বল", "বুঝতে পারলাম না", "বুঝতে পারছি না", "বুঝতে পারিনি", "বুঝলাম না",
            "বুঝিনি", "বুঝি নি", "বুঝি নাই", "বোঝা যাচ্ছে না", "বুঝা যায় না", "বুঝা যাচ্ছে না",
            "শুনতে পেলাম না", "শুনতে পাইনি", "শুনতে পাই নাই", "শুনতে পাই না", "শোনা যাচ্ছে না",
            "একটু জোরে বল", "আরেকবার শুনি",
            "what did you say", "what were you saying", "say again", "say that again",
            "come again", "repeat that", "pardon", "didn't understand", "did not understand",
            "didn't catch", "did not catch", "couldn't hear", "could not hear",
            "क्या बोला", "कह रहे थे", "समझ नहीं", "फिर से बोलो", "दोबारा बोलो", "सुना नहीं",
        )
    ) or q.endswith(("কি বলছ", "কী বলছ"))


def is_history_recall_query(query: str) -> bool:
    """Return True if the user asks to repeat the last reply or recall earlier conversation turns."""
    if is_repeat_last_query(query):
        return True
    q = query.lower().strip()
    return any(
        k in q
        for k in (
            "আগে কী বল", "আগে কি বল", "আগে কী কথা", "আগে কি কথা", "আগের কথা", "আগের কনভার",
            "আগের প্রশ্ন", "কী বলছিলাম", "কি বলছিলাম", "কী বলেছিলে", "কি বলেছিলে",
            "কী বলছিলে", "কি বলছিলে", "কী বলছিল", "কি বলছিল", "কী বলেছিল", "কি বলেছিল",
            "বলো কী বল", "বলো কি বল", "বলতো আগে", "আবার বলো",
            "মনে আছে", "রিপিট", "কথা হচ্ছিল", "earlier", "previous", "before", "conversation",
            "what did i", "what did you", "repeat", "history", "last message", "earlier talk",
            "पहले क्या", "पिछली बात", "क्या बोला", "याद है",
        )
    )


def _build_vip_voice_reply_inner(
    query: str,
    language: str = "en",
    scan: ScanResult | None = None,
    memory: AIBrainMemory | None = None,
) -> tuple[str, str, int | None, str | None]:
    """Core intent router invoked by build_vip_voice_reply after language detection."""
    q = query.lower().strip()
    lang = language
    detected_new_lang: str | None = None
    clean_name = clean_spoken_name(memory.user_name, memory.user_email) if memory else ""
    who = f"{clean_name}, " if clean_name else ""

    # 1b. Repeat missed reply & Conversation History recall (HIGHEST PRIORITY after explicit language-only toggle)
    if is_history_recall_query(q):
        hist = list(getattr(memory, "chat_history", []) or []) if memory else []
        last_spoken = str(getattr(memory, "last_assistant_reply", "") or "").strip() if memory else ""
        if not last_spoken and hist:
            last_spoken = hist[-1].get("assistant", "").strip()

        if is_repeat_last_query(q):
            if last_spoken:
                bn_rep = f"আমি এই কথা বলছিলাম আপনাকে: '{last_spoken}'।"
                hi_rep = f"मैं आपसे यही कह रहा था: '{last_spoken}'।"
                en_rep = f"Here is what I just said: '{last_spoken}'."
                return (bn_rep if lang == "bn" else hi_rep if lang == "hi" else en_rep, en_rep, None, detected_new_lang)
            bn_none = "আমি এখনো নতুন কিছু বলিনি—বলুন, স্মার্ট স্ক্যান, ফটো, ভিডিও নাকি হ্যাক চেক করে দেব?"
            hi_none = "मैंने अभी कुछ नहीं कहा—बताइए स्मार्ट स्कैन, फ़ोटो या हैक चेक में क्या मदद करूँ?"
            en_none = "I haven't spoken a reply yet — ask me about Smart Scan, storage, photos, or security!"
            return (bn_none if lang == "bn" else hi_none if lang == "hi" else en_none, en_none, None, detected_new_lang)

        if hist:
            last_t = hist[-1]
            lu = last_t.get("user", "")
            la = last_t.get("assistant", "")
            earlier = f" এর আগেও আমরা '{hist[-2].get('user', '')}' নিয়ে কথা বলছিলাম।" if len(hist) > 1 and hist[-2].get("user") else ""
            bn_rec = f"আমরা এই নিয়ে কথা বলছিলাম—এর আগে আপনি জিজ্ঞাসা করেছিলেন: '{lu}', আর আমি বলেছিলাম: '{la}'।{earlier}"
            hi_rec = f"हम इस बारे में बात कर रहे थे—इससे पहले आपने पूछा था: '{lu}', और मैंने कहा था: '{la}'।"
            en_rec = f"We were talking about this—earlier you asked '{lu}', and I replied: '{la}'."
            return (bn_rec if lang == "bn" else hi_rec if lang == "hi" else en_rec, en_rec, None, detected_new_lang)
        if last_spoken:
            bn_sp = f"একটু আগে আমি বলেছিলাম: '{last_spoken}'। আর কিছু জানতে চাইলে বলুন।"
            en_sp = f"Just now I said: '{last_spoken}'. Ask me anything else anytime."
            return (bn_sp if lang == "bn" else en_sp, en_sp, None, detected_new_lang)
        bn_empty = "এখনো কোনো আগের কথোপকথন জমা নেই—এখন থেকে আপনার প্রতিটি কথা আমি মনে রাখব।"
        hi_empty = "अभी तक पिछली बातचीत सहेजी नहीं गई है—अब से मैं हमारी बातचीत याद रखूँगा।"
        en_empty = "We haven't had an earlier exchange saved yet, but I'll remember our conversation from now on."
        return (bn_empty if lang == "bn" else hi_empty if lang == "hi" else en_empty, en_empty, None, detected_new_lang)

    # 1c. Capabilities / What can you do
    if any(k in q for k in (
        "what can you do", "who are you", "capabilities", "feature", "help",
        "কী করতে পারো", "কি করতে পারো", "কী পারো", "কি পারো", "করতে পারবে", "কি কি করবে", "কী কী করবে",
        "কি কি কাজ", "কী কী কাজ", "কি কি পারো", "কী কী পারো", "তুমি কে", "তোমার নাম", "সাহায্য",
        "ki korte paro", "ki paro", "ki koro", "kya kar sakte", "क्या कर सकते",
    )):
        hear_ack = "হ্যাঁ একদম পরিষ্কার শুনতে পাচ্ছি! " if "শুন" in q or "hear" in q else ""
        en_ack = "Yes, I can hear you clearly! " if "hear" in q else ""
        en_cap = f"{who}{en_ack}I'm S.D. Phone Cleaner, your smart assistant. I can scan drives or your USB phone, check duplicates, inspect risky APKs/EXEs, check free space, battery & data usage, and open Backup Vault."
        bn_cap = f"{who}{hear_ack}আমি এসডি ফোন ক্লিনার, আপনার স্মার্ট অ্যাসিস্ট্যান্ট। আমি পিসি বা ইউএসবি ফোনের স্মার্ট স্ক্যান, ডুপ্লিকেট ফটো-ফাইল খোঁজা, হ্যাক/ভাইরাস চেক, ফ্রি স্পেস দেখা ও সিকিউরিটি টুল চালাতে পারি।"
        hi_cap = f"{who}मैं एसडी फ़ोन क्लीनर असिस्टेंट हूँ—स्मार्ट स्कैन, डिवाइस हैक चेक, डुप्लीकेट फ़ोटो/फ़ाइलें, बैटरी और स्टोरेज में तुरंत मदद कर सकता हूँ।"
        return (bn_cap if lang == "bn" else hi_cap if lang == "hi" else en_cap, en_cap, None, detected_new_lang)

    # 1e. Everyday Common-Sense Q&A (Current time, Date, Identity, Safety reassurance, How-to, Math)
    if any(k in q for k in ("কটা বাজে", "কয়টা বাজে", "কয়টা বাজে", "সময় কত", "সময় কত", "what time", "time now", "कितने बजे")):
        now = datetime.now()
        hr12 = now.hour % 12 or 12
        ampm_bn = "ভোর" if now.hour < 6 else "সকাল" if now.hour < 12 else "দুপুর" if now.hour < 17 else "সন্ধ্যা" if now.hour < 20 else "রাত"
        en_tm = f"It's {now.strftime('%I:%M %p')} right now."
        bn_tm = f"এখন {ampm_bn} {hr12}টা বেজে {now.minute} মিনিট।"
        return (bn_tm if lang == "bn" else en_tm, en_tm, None, detected_new_lang)

    if any(k in q for k in ("তারিখ", "কী বার", "কি বার", "আজকে কি দিন", "what date", "what day", "today's date")):
        now = datetime.now()
        days_bn = ["সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার"]
        en_dt = f"Today is {now.strftime('%A, %d %B %Y')}."
        bn_dt = f"আজ {days_bn[now.weekday()]}, {now.strftime('%d %B %Y')}।"
        return (bn_dt if lang == "bn" else en_dt, en_dt, None, detected_new_lang)

    if any(k in q for k in ("আমার নাম", "আমাকে চেনো", "my name", "who am i")):
        if clean_name:
            bn_me = f"অবশ্যই চিনি! আপনার নাম {clean_name}।"
            en_me = f"Yes, you're {clean_name}!"
            return (bn_me if lang == "bn" else en_me, en_me, None, detected_new_lang)
        return ("এখনো আপনার নাম সেভ করা নেই—AI Voice Setup থেকে আপনার নাম সেট করে নিতে পারেন।" if lang == "bn" else "Your name isn't saved yet — set it anytime in AI Voice Setup.", "Set your name in AI Voice Setup.", None, detected_new_lang)

    if any(k in q for k in ("ফিরে পাব", "হারিয়ে যাবে", "হারিয়ে যাবে", "রিসাইকেল বিন", "recycle bin", "safe delete", "lose file")):
        bn_sf = "চিন্তা নেই! আমি অনুমতি ছাড়া কোনো ফাইল ডিলিট করি না। লোকাল ফাইল ডিলিট করলে তা Windows Recycle Bin ও আমাদের Backup Vault-এ নিরাপদে জমা থাকে, সেখান থেকে সহজেই ফিরিয়ে আনতে পারবেন।"
        en_sf = "Don't worry — nothing is deleted without your permission. Deleted PC files go safely to Windows Recycle Bin and our Recent Deleted Backup Vault so you can restore them anytime."
        return (bn_sf if lang == "bn" else en_sf, en_sf, None, detected_new_lang)

    if any(k in q for k in ("কীভাবে কানেক্ট", "কিভাবে কানেক্ট", "ফোন কানেক্ট", "usb", "mtp", "কাজ করে কীভাবে", "কিভাবে কাজ")):
        bn_cn = "ফোন USB কেবলে ল্যাপটপে লাগিয়ে ফোনে 'File Transfer (MTP)' অন করুন এবং ওপরে 'Refresh' টিপে 'Scan Storage' চাপুন। পিসির যেকোনো ড্রাইভও সরাসরি সিলেক্ট করে স্ক্যান করতে পারেন।"
        en_cn = "Plug your phone via USB cable, choose 'File Transfer (MTP)' on the phone, click Refresh, and hit Scan Storage. You can also scan any PC drive directly."
        return (bn_cn if lang == "bn" else en_cn, en_cn, None, detected_new_lang)

    if any(k in q for k in ("ফ্রি স্পেস", "খালি আছে", "ফাঁকা আছে", "বাকি আছে", "free space", "how much free", "disk space")):
        if scan is not None and scan.target.total_bytes > 0:
            en_fs = f"On {scan.target.name}, {format_bytes(scan.target.free_bytes)} is free out of {format_bytes(scan.target.total_bytes)}."
            bn_fs = f"{scan.target.name}-এ মোট {format_bytes(scan.target.total_bytes)}-এর মধ্যে {format_bytes(scan.target.free_bytes)} জায়গা খালি আছে।"
            return (bn_fs if lang == "bn" else en_fs, en_fs, 0, detected_new_lang)
        try:
            import psutil

            sys_u = psutil.disk_usage(str(Path.home()))
            en_fs2 = f"Your main Windows drive has {format_bytes(sys_u.free)} free out of {format_bytes(sys_u.total)}."
            bn_fs2 = f"আপনার উইন্ডোজ ড্রাইভে মোট {format_bytes(sys_u.total)}-এর মধ্যে {format_bytes(sys_u.free)} জায়গা খালি আছে।"
            return (bn_fs2 if lang == "bn" else en_fs2, en_fs2, 0, detected_new_lang)
        except Exception:
            pass

    if any(k in q for k in ("স্ক্যান হয়েছে", "স্ক্যান হয়েছে", "রেজাল্ট", "কী পেলে", "কি পেলে", "scan status", "scan result")):
        if scan is not None:
            dups = len(scan.duplicate_photos) + len(scan.duplicate_files)
            bn_sr = f"স্ক্যান সম্পন্ন—মোট {len(scan.files)}টি ফাইল ({format_bytes(scan.total_bytes_scanned)}) পাওয়া গেছে, যার মধ্যে {dups}টি ডুপ্লিকেট গ্রুপ থেকে {format_bytes(scan.total_reclaimable_bytes)} খালি করা যাবে।"
            en_sr = f"Scan complete — found {len(scan.files)} files ({format_bytes(scan.total_bytes_scanned)}) with {dups} duplicate groups ({format_bytes(scan.total_reclaimable_bytes)} reclaimable)."
            return (bn_sr if lang == "bn" else en_sr, en_sr, 0, detected_new_lang)
        return ("এখনো কোনো স্ক্যান চালানো হয়নি—চাইলে এখনি 'Scan Storage' চালিয়ে দেখে দিচ্ছি।" if lang == "bn" else "No scan has run yet — say 'Smart Scan' and I can start right now.", "No scan yet.", 0, detected_new_lang)

    # Simple quick arithmetic common sense (e.g. "25 + 15", "১২ আর ১৮ কত")
    m_math = re.search(r"(-?\d+(?:\.\d+)?)\s*([+\-*/x×]|আর|এবং|যোগ|বিয়োগ|গুণ|ভাগ)\s*(-?\d+(?:\.\d+)?)", q)
    if m_math and any(w in q for w in ("কত", "হয়", "হয়", "=", "+", "-", "*", "/", "plus", "minus", "times", "divide")):
        try:
            a_v, op_v, b_v = float(m_math.group(1)), m_math.group(2), float(m_math.group(3))
            if op_v in ("+", "আর", "এবং", "যোগ"):
                ans_v = a_v + b_v
            elif op_v in ("-", "বিয়োগ"):
                ans_v = a_v - b_v
            elif op_v in ("*", "x", "×", "গুণ"):
                ans_v = a_v * b_v
            elif op_v in ("/", "ভাগ") and b_v != 0:
                ans_v = a_v / b_v
            else:
                ans_v = None
            if ans_v is not None:
                fmt_ans = int(ans_v) if ans_v == int(ans_v) else round(ans_v, 2)
                return (f"উত্তর হলো {fmt_ans}।" if lang == "bn" else f"The answer is {fmt_ans}.", f"The answer is {fmt_ans}.", None, detected_new_lang)
        except Exception:
            pass

    if q in {"হ্যাঁ", "হুম", "আচ্ছা", "ঠিক আছে", "ওকে", "ওকে ঠিক আছে", "বলো", "শুনছো", "হ্যালো ভাই", "অ্যাই", "ok", "okay", "yes", "yeah", "sure"}:
        return ("হ্যাঁ শুনছি! বলুন, ড্রাইভ বা ফোন স্ক্যান করব, নাকি অন্য কিছু দেখব?" if lang == "bn" else "I'm listening! Would you like to run a scan, check duplicates, or check security?", "I'm listening!", None, detected_new_lang)

    # 1c. Cultural, religious & polite conversational greetings
    if any(k in q for k in ("জয় শ্রীরাম", "জয় শ্রীরাম", "জয় শ্রী রাম", "জয় শ্রী রাম", "শ্রীরাম", "jai shri ram", "jai shree ram", "jay shri ram", "jay shree ram", "जय श्री राम")):
        return ("জয় শ্রীরাম! ভালো আছেন তো? বলুন কীভাবে সাহায্য করতে পারি?", "Jai Shri Ram! How can I help you today?", None, None)
    if any(k in q for k in ("রাম রাম", "ram ram", "राम राम")):
        return ("রাম রাম! বলুন, ফোনে কী দেখে দেব?", "Ram Ram! What should I check for you?", None, None)
    if any(k in q for k in ("আসসালামু আলাইকুম", "আসসালামু", "আসসালাম", "ওয়ালাইকুম", "ওয়ালাইকুম", "assalam", "salam", "सलाम")):
        return ("ওয়ালাইকুম আসসালাম! কেমন আছেন? বলুন কীভাবে সাহায্য করতে পারি?", "Wa alaikum assalam! How can I help you today?", None, None)
    if any(k in q for k in ("আল্লাহু আকবার", "আলহামদুলিল্লাহ", "মাশাআল্লাহ", "ইনশাআল্লাহ", "সুবহানাল্লাহ", "খোদা হাফেজ", "allahu akbar", "alhamdulillah", "mashallah", "inshallah", "subhanallah")):
        if "হাফেজ" in q or "hafiz" in q:
            return ("খোদা হাফেজ! আবার প্রয়োজন হলে অবশ্যই বলবেন।", "Khuda Hafiz! Talk anytime.", None, None)
        return ("আল্লাহু আকবার, খুব ভালো! বলুন ফোনে কী সাহায্য করতে পারি?", "Alhamdulillah! Tell me how I can help you today.", None, None)
    if any(k in q for k in ("হরে কৃষ্ণ", "রাধে রাধে", "হর হর মহাদেব", "জয় মা", "জয় মা", "জয় গুরু", "হরে রাম", "hare krishna", "radhe radhe", "har har mahadev")):
        if "রাধে" in q or "radhe" in q:
            return ("রাধে রাধে! বলুন কীভাবে সাহায্য করতে পারি?", "Radhe Radhe! How can I help?", None, None)
        if "মহাদেব" in q or "mahadev" in q:
            return ("হর হর মহাদেব! বলুন ফোনে কী দেখে দেব?", "Har Har Mahadev! What should I check?", None, None)
        return ("হরে কৃষ্ণ! ভালো আছেন তো? বলুন কী সাহায্য করতে পারি?", "Hare Krishna! Tell me how I can help.", None, None)
    if any(k in q for k in ("নমস্কার", "নমস্তে", "প্রণাম", "আদাব", "সত শ্রী অকাল", "namaste", "nomoshkar", "pranam", "adab", "sat sri akal", "नमस्ते")):
        return ("নমস্কার! বলুন, আপনার ফোনে কী দেখে দেব?", "Namaste! How can I help you today?", None, None)
    if any(k in q for k in ("ধন্যবাদ", "থ্যাংক", "শুকরিয়া", "জাজাকাল্লাহ", "দারুণ", "সুপার", "খুব ভালো", "thank", "thanks", "awesome", "great")):
        return ("অসংখ্য ধন্যবাদ! যেকোনো প্রয়োজনে আমাকে বলবেন, আমি পাশে আছি।", "You're very welcome! Ask anytime.", None, None)
    if any(k in q for k in ("ভালো থেকো", "টাটা", "বাই", "আসি", "চলি", "bye", "good night", "শুভ রাত্রি")):
        return ("ভালো থাকবেন! আবার দরকার হলে নিশ্চিন্তে বলবেন।", "Take care! Talk to you anytime.", None, None)

    # 2. Honest out-of-scope refusal
    if any(k in q for k in ("weather", "news", "cricket", "movie", "song", "youtube", "google", "আবহাওয়া", "খবর", "ক্রিকেট", "মৌসম", "मौसम")):
        en_r = "I don't have live outside info like news or weather, but I'm right here if you want me to check your storage, photos, or security."
        bn_r = "বাইরের খবর বা আবহাওয়ার তথ্য আমার কাছে নেই, তবে ফোনের স্টোরেজ, ফটো, হ্যাক চেক বা স্পিড নিয়ে যেকোনো কিছু এখনি দেখে দিতে পারি।"
        hi_r = "बाहर की ताज़ा खबरें या मौसम की जानकारी मेरे पास नहीं है, लेकिन फ़ोन की स्टोरेज, फ़ोटो या हैक चेक के लिए तुरंत मदद कर सकता हूँ।"
        return (bn_r if lang == "bn" else hi_r if lang == "hi" else en_r, en_r, None, None)

    # 3. Warm human Greeting / Mic check
    if any(k in q for k in (
        "hear", "hello", "hi ", "hey", "কেমন আছ", "কী খবর", "ভালো আছ", "শুভ সকাল", "শুভ দুপুর", "শুভ সন্ধ্যা",
        "গুড মর্নিং", "গুড ইভনিং", "good morning", "good afternoon", "good evening",
        "শুনতে", "হ্যালো", "কেমন", "শুনছ", "কথা বল", "উত্তর দাও", "জবাব দাও", "আছো", "হাই",
        "how are you",
    )):
        en_g = f"I'm doing great, {who}and I can hear you clearly! What can I help you check?"
        bn_g = f"আমি বেশ ভালো আছি! একদম পরিষ্কার শুনতে পাচ্ছি—বলুন কী সাহায্য করতে পারি?"
        hi_g = f"मैं बिल्कुल ठीक हूँ और साफ़ सुन रहा हूँ! बताइए कैसे मदद करूँ?"
        return (bn_g if lang == "bn" else hi_g if lang == "hi" else en_g, en_g, None, detected_new_lang)

    # 4. Exact Hack / Risk verdict (live inspection of scanned APK/EXE installers!)
    if any(k in q for k in (
        "hack", "hex", "heck", "spy", "virus", "risk", "malware", "safe", "security",
        "হ্যাক", "হেক্স", "হেক", "হ্যাগ", "হ্যক", "হাক", "ভাইরাস", "রিস্ক", "সিকিউরিটি",
        "নিরাপত্তা", "সুরক্ষিত", "নিরাপদ", "ম্যালওয়্যার", "हैक्ड",
    )):
        if scan is not None:
            risky_exts = {".apk", ".xapk", ".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".scr"}
            flagged = [f for f in scan.files if f.extension.lower() in risky_exts]
            if flagged:
                names = ", ".join(f.name for f in flagged[:3])
                bn_hk = f"আমি স্ক্যান করে দেখেছি—{len(flagged)}টি ঝুঁকিপূর্ণ ইনস্টলার/স্ক্রিপ্ট পাওয়া গেছে ({names})। কোনো সন্দেহজনক অ্যাপ বা আননোন ফাইল থাকলে যাচাই করে নিন।"
                hi_hk = f"मैंने स्कैन जांच लिया है—{len(flagged)} संदिग्ध APK/EXE फ़ाइलें मिलीं ({names})।"
                en_hk = f"I checked your scan — found {len(flagged)} installer/script file(s) ({names}). Opening Virus & Risk Scanner so you can review them."
                return (bn_hk if lang == "bn" else hi_hk if lang == "hi" else en_hk, en_hk, 4, None)
            bn_ok = "আমি সম্পূর্ণ স্ক্যান যাচাই করেছি—কোনো সন্দেহজনক APK, EXE বা হ্যাকিং স্ক্রিপ্ট পাওয়া যায়নি। আপনার ফাইল নিরাপদ রয়েছে।"
            hi_ok = "मैंने जांच कर ली है—कोई संदिग्ध APK या हैक जोखिम नहीं मिला। डिवाइस सुरक्षित है।"
            en_ok = "I inspected your scanned storage — zero suspicious APKs or hack scripts found. Your device looks safe."
            return (bn_ok if lang == "bn" else hi_ok if lang == "hi" else en_ok, en_ok, 4, None)
        bn_hk2 = "ডিভাইস হ্যাক বা ঝুঁকি পরীক্ষা করতে রিস্ক স্ক্যানার খুলছি—প্রথমে একটি দ্রুত স্ক্যান চালিয়ে যাচাই করে নিন।"
        en_hk2 = "Opening Risk Scanner — running a quick scan so I can verify if any risky installers or hack scripts exist."
        return (bn_hk2 if lang == "bn" else en_hk2, en_hk2, 4, None)

    # 5. Telemetry & Feature Commands (media/audio/video/APK/apps BEFORE generic space-hog)
    if any(k in q for k in ("audio", "music", "song", "mp3", "recording", "অডিও", "ওডিও", "গান", "মিউজিক", "রেকর্ডিং", "ভয়েস নোট", "ভয়েস নোট")):
        if scan is not None:
            audios = sorted([f for f in scan.files if f.category == FileCategory.AUDIO], key=lambda f: f.size_bytes, reverse=True)
            if audios:
                a_total = format_bytes(sum(f.size_bytes for f in audios))
                top_a = audios[0]
                src_a = _describe_file_context(top_a, lang)
                top_names = ", ".join(f"{f.name} ({format_bytes(f.size_bytes)})" for f in audios[:3])
                bn_au = f"মোট {len(audios)}টি অডিও ফাইল রয়েছে ({a_total})। সবচেয়ে বেশি জায়গা নিয়েছে {top_a.name} ({format_bytes(top_a.size_bytes)}, {src_a})। অডিওগুলো: {top_names}।"
                en_au = f"You have {len(audios)} audio file(s) ({a_total}). Largest is {top_a.name} ({format_bytes(top_a.size_bytes)}, {src_a}). Top files: {top_names}."
                return (bn_au if lang == "bn" else en_au, en_au, 1, None)
            return ("স্ক্যান করা ফোল্ডারে কোনো অডিও ফাইল পাওয়া যায়নি।" if lang == "bn" else "No audio files found in scanned folders.", "No audio files found.", 1, None)
        return ("কটা অডিও আছে ও কোনটার সাইজ বেশি তা দেখতে স্ক্যান শুরু করছি।" if lang == "bn" else "Starting scan to inspect audio files and sizes.", "Scanning audio files.", 0, None)

    if any(k in q for k in ("photo", "pic", "image", "ফটো", "ছবি", "ফোটো", "স্ক্রিনশট")):
        if "dup" in q or "similar" in q or "ডুপ্লিকেট" in q:
            if scan is None:
                return ("এখনো স্ক্যান হয়নি—ডুপ্লিকেট ফটো দেখতে স্ক্যান শুরু করছি।" if lang == "bn" else "Starting a scan to find duplicate photos now.", "Starting scan for duplicate photos.", 2, None)
            cnt = len(scan.duplicate_photos)
            rec = format_bytes(scan.total_reclaimable_bytes)
            return (f"{cnt}টি ডুপ্লিকেট ফটোর গ্রুপ রয়েছে ({rec})। ডুপ্লিকেট ফটো সেকশন খুলে দিচ্ছি।" if lang == "bn" else f"Found {cnt} duplicate photo groups reclaiming {rec}. Opening Duplicate Photos.", f"Found {cnt} duplicate photo groups.", 2, None)
        if scan is None:
            return ("ফটো দেখতে স্ক্যান শুরু করছি।" if lang == "bn" else "Opening Photos view — run Scan Storage to count every photo.", "Opening Photos view.", 1, None)
        photos = sorted([f for f in scan.files if f.category == FileCategory.PHOTOS], key=lambda f: f.size_bytes, reverse=True)
        st = scan.category_stats[FileCategory.PHOTOS]
        if photos:
            top_p = photos[0]
            src_p = _describe_file_context(top_p, lang)
            return (
                f"মোট {st.count}টি ফটো রয়েছে ({format_bytes(st.total_bytes)})। সবচেয়ে বড় ছবি হলো {top_p.name} ({format_bytes(top_p.size_bytes)}, {src_p})।"
                if lang == "bn"
                else f"You have {st.count} photos ({format_bytes(st.total_bytes)}). Largest is {top_p.name} ({format_bytes(top_p.size_bytes)}, {src_p}).",
                f"You have {st.count} photos.",
                1,
                None,
            )
        return (f"আপনার {st.count}টি ফটো রয়েছে ({format_bytes(st.total_bytes)})।" if lang == "bn" else f"You have {st.count} photos.", f"You have {st.count} photos.", 1, None)

    if any(k in q for k in ("dup", "similar", "copy", "ডুপ্লিকেট")):
        if scan is None:
            return ("ডুপ্লিকেট খুঁজতে Scan Storage চালান, আমি এক্ষুনি দেখিয়ে দেব।" if lang == "bn" else "Run Scan Storage and I will find duplicate files and photos.", "Run Scan Storage to find duplicates.", 2, None)
        tot_g = len(scan.duplicate_photos) + len(scan.duplicate_files)
        rec = format_bytes(scan.total_reclaimable_bytes)
        return (f"মোট {tot_g}টি ডুপ্লিকেট গ্রুপ পাওয়া গেছে ({rec})।" if lang == "bn" else f"Found {tot_g} duplicate groups reclaiming {rec}.", f"Found {tot_g} duplicate groups.", 2, None)

    if any(k in q for k in ("video", "ভিডিও", "বিডিও")):
        if scan is not None:
            vids = sorted([f for f in scan.files if f.category == FileCategory.VIDEOS], key=lambda f: f.size_bytes, reverse=True)
            st = scan.category_stats[FileCategory.VIDEOS]
            if vids:
                top_v = vids[0]
                src_v = _describe_file_context(top_v, lang)
                return (
                    f"মোট {st.count}টি ভিডিও রয়েছে ({format_bytes(st.total_bytes)})। সবচেয়ে বেশি জায়গা খাচ্ছে {top_v.name} ({format_bytes(top_v.size_bytes)}), যেটি {src_v}।"
                    if lang == "bn"
                    else f"Found {st.count} videos ({format_bytes(st.total_bytes)}). Largest is {top_v.name} ({format_bytes(top_v.size_bytes)}, {src_v}).",
                    f"Found {st.count} videos.",
                    1,
                    None,
                )
            return ("কোনো ভিডিও ফাইল পাওয়া যায়নি।" if lang == "bn" else "No video files found.", "No videos found.", 1, None)
        return ("কোন ভিডিও বেশি জায়গা খাচ্ছে তা দেখতে স্ক্যান করছি।" if lang == "bn" else "Opening Videos list.", "Opening Videos list.", 1, None)

    if any(k in q for k in ("apk", "এপিকে", "এপি কে", "এ পি কে", "অ্যাপিকে", "ইনস্টলার")):
        if scan is not None:
            apks = sorted([f for f in scan.files if f.category == FileCategory.APKS], key=lambda f: f.size_bytes, reverse=True)
            if apks:
                names = ", ".join(f"{f.name} ({format_bytes(f.size_bytes)})" for f in apks[:3])
                return (
                    f"মোট {len(apks)}টি APK ফাইল পাওয়া গেছে ({format_bytes(sum(f.size_bytes for f in apks))})—যেমন {names}।"
                    if lang == "bn"
                    else f"Found {len(apks)} APK file(s): {names}.",
                    f"Found {len(apks)} APK files.",
                    1,
                    None,
                )
            return ("কোনো APK ফাইল পাওয়া যায়নি।" if lang == "bn" else "No APK installer files found.", "No APKs found.", 1, None)
        return ("কটা APK ফাইল আছে তা দেখতে স্ক্যান ও রিস্ক মনিটর খুলছি।" if lang == "bn" else "Opening APK & Risk Monitor.", "Opening APK Monitor.", 4, None)

    if any(k in q for k in ("application", "all app", "apps", "অ্যাপ্লিকেশন", "এপ্লিকেশন", "অ্যাপলিকেশন", "অ্যাপস", "কি কি অ্যাপ", "কী কী অ্যাপ", "কটা অ্যাপ")):
        return (
            "ফোনের অ্যাপ ও ইনস্টলার তালিকা দেখতে Apps টুল ও রিস্ক স্ক্যানার খুলে দিচ্ছি।"
            if lang == "bn"
            else "Opening Applications & Install Sources overview.",
            "Opening Applications overview.",
            4,
            None,
        )

    if any(k in q for k in ("whatsapp", "insta", "facebook", "social", "pdf", "doc", "ফাইল")):
        if scan is not None:
            wa_cnt = sum(1 for f in scan.files if f.social_source == "WhatsApp")
            return (f"মোট {len(scan.files)}টি ফাইলের মধ্যে WhatsApp-এ {wa_cnt}টি মিডিয়া রয়েছে। তালিকা খুলে দিচ্ছি।" if lang == "bn" else f"Found {len(scan.files)} files ({wa_cnt} from WhatsApp). Opening Social & Files.", f"Found {len(scan.files)} files.", 1, None)
        return ("সোশ্যাল মিডিয়া ও ফাইল তালিকা খুলে দিচ্ছি।" if lang == "bn" else "Opening Social & Storage Data.", "Opening Social & Storage Data.", 1, None)

    # 5b. Common-sense storage breakdown: "What is taking up the most space?"
    if any(k in q for k in (
        "জায়গা খাচ্ছে", "জায়গা খাচ্ছে", "জায়গা নিচ্ছে", "জায়গা নিচ্ছে", "বেশি জায়গা", "বেশি জায়গা",
        "ভরে গেছে", "ফুল হয়ে", "ফুল হয়ে", "খেয়ে নিচ্ছে", "খেয়ে নিচ্ছে", "বড় ফাইল", "বড় ফাইল", "बड़ी फ़ाइल",
        "most space", "taking up", "taking space", "eating space", "full storage", "largest", "biggest", "heavy",
    )):
        if scan is not None and scan.files:
            cat_names_bn = {
                FileCategory.VIDEOS: "ভিডিও",
                FileCategory.PHOTOS: "ফটো",
                FileCategory.FILES: "ডকুমেন্ট ও বড় ফাইল",
                FileCategory.AUDIO: "অডিও",
                FileCategory.APKS: "APK/ইনস্টলার",
            }
            ranked = sorted(
                ((cat, st.total_bytes, st.count) for cat, st in scan.category_stats.items() if st.total_bytes > 0),
                key=lambda x: x[1],
                reverse=True,
            )
            top_f = max(scan.files, key=lambda f: f.size_bytes)
            dup_rec = format_bytes(scan.total_reclaimable_bytes)
            if ranked:
                top_cat, top_b, top_c = ranked[0]
                sec = f" ও {cat_names_bn.get(ranked[1][0], 'অন্যান্য ফাইল')} ({format_bytes(ranked[1][1])})" if len(ranked) > 1 else ""
                bn_sp = (
                    f"সবচেয়ে বেশি জায়গা নিয়েছে {cat_names_bn.get(top_cat, top_cat.value)} ({top_c}টি ফাইল, {format_bytes(top_b)}){sec}। "
                    f"সবচেয়ে বড় ফাইলটি হলো {top_f.name} ({format_bytes(top_f.size_bytes)}), আর ডুপ্লিকেট থেকে {dup_rec} খালি করা যাবে।"
                )
                en_sp = (
                    f"Most space is used by {top_cat.value} ({top_c} files, {format_bytes(top_b)}). "
                    f"Your largest file is {top_f.name} ({format_bytes(top_f.size_bytes)}), with {dup_rec} reclaimable from duplicates."
                )
                return (bn_sp if lang == "bn" else en_sp, en_sp, 1, None)
        return (
            "কোন ফাইল বা ক্যাটাগরি সবচেয়ে বেশি জায়গা খাচ্ছে তা দেখতে এখনই একটি স্মার্ট স্ক্যান শুরু করছি।",
            "Let me scan your storage right now to see what is using the most space.",
            0,
            None,
        )

    if any(k in q for k in (
        "optimis", "optimiz", "smart", "smart skin", "smack scan", "start scan", "scan", "storage", "space", "total",
        "স্ক্যান", "স্মার্ট", "সমার্ট", "স্মাট", "মাঠ স্ক্যান", "স্টোরেজ", "জায়গা", "জায়গা", "অপ্টিমাইজ", "অপটিমাইজ",
    )):
        if any(k in q for k in ("optimis", "optimiz", "smart", "smack", "start scan", "অপ্টিমাইজ", "অপটিমাইজ", "স্ক্যান", "স্মার্ট", "সমার্ট", "স্মাট")):
            return ("এখনই স্মার্ট স্ক্যান ও অপ্টিমাইজ শুরু করছি।" if lang == "bn" else "Starting Smart Scan right now.", "Starting Smart Scan right now.", 0, None)
        if scan is not None:
            return (f"স্ক্যান করা {len(scan.files)}টি ফাইলের মোট সাইজ {format_bytes(scan.total_bytes_scanned)}।" if lang == "bn" else f"Scanned {len(scan.files)} files ({format_bytes(scan.total_bytes_scanned)}).", f"Scanned {len(scan.files)} files.", 0, None)
        return ("স্টোরেজ স্ক্যান শুরু করছি।" if lang == "bn" else "Starting a storage scan right now.", "Starting storage scan.", 0, None)

    if any(k in q for k in ("upi", "pay", "gpay", "phonepe", "পেমেন্ট", "ইউপিআই")):
        return ("UPI প্রোটেক্টর খুলে দিচ্ছি।" if lang == "bn" else "Opening UPI Protector security check.", "Opening UPI Protector.", 0, None)

    if any(k in q for k in ("backup", "restore", "recent", "ব্যাকআপ", "রিসেন্ট", "রিস্টোর")):
        return ("রিসেন্ট ডিলিটেড ও ব্যাকআপ ভল্ট খুলে দিচ্ছি।" if lang == "bn" else "Opening Recent Deleted & Backup Vault.", "Opening Backup Vault.", 0, None)

    if any(k in q for k in ("battery", "mah", "ব্যাটারি")):
        return ("ব্যাটারি হেলথ ও mAh তথ্য খুলে দিচ্ছি।" if lang == "bn" else "Opening Battery mAh & health details.", "Opening Battery Health.", 0, None)

    if any(k in q for k in ("data usage", "network", "ডেটা")):
        return ("ডেটা ইউজেস ও নেটওয়ার্ক মনিটর খুলে দিচ্ছি।" if lang == "bn" else "Opening Data Usage monitor.", "Opening Data Usage.", 0, None)

    if any(k in q for k in ("theft", "alarm", "থেফট", "অ্যালার্ম")):
        return ("থেফট অ্যালার্ম ও পিসি লক টুল খুলছি।" if lang == "bn" else "Opening Anti-Theft Alarm.", "Opening Anti-Theft Alarm.", 0, None)

    if any(k in q for k in ("lock", "privacy", "permission", "লক", "প্রাইভেসি", "পারমিশন")):
        return ("অ্যাপ লক ও প্রাইভেসি পারমিশন টুল খুলছি।" if lang == "bn" else "Opening Privacy & App Lock tools.", "Opening Privacy tools.", 0, None)

    if any(k in q for k in ("boost", "ram", "speed", "বুস্ট", "র‍্যাম", "বুট", "ফাস্ট", "স্পিড", "স্লো", "হ্যাং")):
        return (
            "এখনই সিস্টেম বুস্ট ও টেম্পোরারি মেমোরি অপ্টিমাইজ করছি।"
            if lang == "bn"
            else "Running System Boost and freeing temporary memory cache now.",
            "Running System Boost right now.",
            4,
            None,
        )

    if any(k in q for k in ("apk", "update", "jarvis", "hud", "qr", "আপডেট", "সিকিউরিটি")):
        return ("রিস্ক স্ক্যানার ও অটো-আপডেট সেকশন খুলে দিচ্ছি।" if lang == "bn" else "Opening Boost, Risk and Updates.", "Opening Risk and Updates.", 4, None)

    if any(k in q for k in ("delete", "remove", "clean", "ডিলিট")):
        return ("নিরাপত্তার জন্য আমি অটো-ডিলিট করি না—আগে ফাইল সিলেক্ট করে Delete চাপুন ও অনুমতি দিন।" if lang == "bn" else "For your safety, I never auto-delete. Select files, click Delete, and approve permission.", "Select files first and confirm permission to delete.", None, None)

    # 6. Warm, polite conversational clarification (natural, zero robotic "no info" phrasing)
    en_unk = "I didn't quite catch what you need — would you like me to run Smart Scan, check photos or duplicates, check device security, or answer something about your storage?"
    bn_unk = "আপনার কথাটা পুরোপুরি ধরতে পারিনি—আপনি কি ড্রাইভ বা ফোন স্ক্যান, ফটো-ভিডিও দেখা, ডুপ্লিকেট ফাইল বা সিকিউরিটি চেকের কথা বলছেন? আরেকটু স্পষ্ট করে বলুন।"
    hi_unk = "मैं आपकी बात पूरी तरह समझ नहीं पाया—क्या आप स्मार्ट स्कैन, फ़ोटो, डुप्लीकेट या सुरक्षा जांच के बारे में पूछ रहे हैं?"
    return (bn_unk if lang == "bn" else hi_unk if lang == "hi" else en_unk, en_unk, None, detected_new_lang)


def build_vip_voice_reply(
    query: str,
    language: str = "en",
    scan: ScanResult | None = None,
    memory: AIBrainMemory | None = None,
) -> tuple[str, str, int | None, str | None]:
    """Conversational Gemini-style assistant with common-sense awareness, repeat/recall, and in-app tools."""
    q = query.lower().strip()
    detected_new_lang: str | None = None
    effective_lang = language
    lang_map = [
        (("bengali", "bangla", "বাংলা", "বাংলায়", "বাংলায়"), "bn", "হ্যাঁ, এখন থেকে আমি বাংলায় কথা বলব। বলুন, স্মার্ট স্ক্যান, ফটো নাকি হ্যাক চেক করব?", "Switching to Bengali."),
        (("english", "ইংরেজি", "ইংরেজিতে"), "en", "Sure! Switching to English now — ask me about photos, duplicates, hack check, or tools.", "Switching to English."),
        (("hindi", "হিন্দি", "हिंदी"), "hi", "हाँ बिल्कुल! अब से मैं हिंदी में बात करूँगा। बताइए क्या चेक करना है?", "Switching to Hindi."),
        (("tamil", "তামিল", "தமிழ்"), "ta", "சரி, இப்போது தமிழ் மொழியில் பேசுகிறேன்.", "Switching to Tamil."),
        (("telugu", "তেলুগু", "తెలుగు"), "te", "సరే, ఇప్పుడు తెలుగులో మాట్లాడుతున్నాను.", "Switching to Telugu."),
        (("marathi", "মারাঠি", "मराठी"), "mr", "होय, आता मी मराठीत बोलत आहे.", "Switching to Marathi."),
        (("spanish", "español", "স্প্যানিশ"), "es", "¡Claro! Ahora hablo en español.", "Switching to Spanish."),
        (("arabic", "আরবি", "العربية"), "ar", "حسناً، سأتحدث بالعربية الآن.", "Switching to Arabic."),
        (("french", "français", "ফ্রেঞ্চ"), "fr", "D'accord, je parle français maintenant.", "Switching to French."),
        (("german", "deutsch", "জার্মান"), "de", "Verstanden, ich spreche jetzt Deutsch.", "Switching to German."),
        (("portuguese", "português", "পর্তুগিজ"), "pt", "Tudo bem, agora falo português.", "Switching to Portuguese."),
        (("russian", "русский", "রুশ", "রাশিয়ান"), "ru", "Хорошо, теперь я говорю по-русски.", "Switching to Russian."),
        (("japanese", "日本語", "জাপানি"), "ja", "はい、これからは日本語でお話しします。", "Switching to Japanese."),
        (("korean", "한국어", "কোরিয়ান"), "ko", "네, 이제 한국어로 말씀드리겠습니다.", "Switching to Korean."),
        (("chinese", "mandarin", "中文", "চাইনিজ", "চীনা"), "zh", "好的，现在开始我用中文交流。", "Switching to Chinese."),
        (("italian", "italiano", "ইতালিয়ান"), "it", "Perfetto, ora parlo italiano.", "Switching to Italian."),
        (("turkish", "türkçe", "তুর্কি"), "tr", "Tamam, artık Türkçe konuşuyorum.", "Switching to Turkish."),
        (("indonesian", "bahasa", "ইন্দোনেশিয়ান"), "id", "Baik, sekarang saya berbicara Bahasa Indonesia.", "Switching to Indonesian."),
    ]
    action_hints = (
        "ফটো", "ভিডিও", "অডিও", "গান", "স্ক্যান", "হ্যাক", "ভাইরাস", "ডুপ্লিকেট", "ব্যাটারি", "জায়গা", "জায়গা",
        "কত", "কটা", "বাজে", "তারিখ", "নাম", "করতে পারো", "বললে", "বলছিল", "photo", "video", "scan",
        "hack", "space", "time", "date", "what did you", "battery", "dup",
    )
    for triggers, code, ack_loc, ack_en in lang_map:
        if any(k in q for k in triggers):
            detected_new_lang = code
            effective_lang = code
            if not any(ah in q for ah in action_hints) and len(q.split()) <= 5:
                return (ack_loc, ack_en, None, code)
            break

    msg, en_msg, page, ret_lang = _build_vip_voice_reply_inner(query, language=effective_lang, scan=scan, memory=memory)
    return (msg, en_msg, page, ret_lang or detected_new_lang)


def build_voice_guidance_reply(query: str, language: str = "en") -> tuple[str, int | None]:
    """Interpret a user command/question and return localized spoken guidance + optional page index."""
    msg, _en, page, _new_lang = build_vip_voice_reply(query, language=language)
    return (msg, page)
