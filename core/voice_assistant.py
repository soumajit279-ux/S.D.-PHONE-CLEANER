"""Offline Windows 11 Multilingual AI Voice Assistant with Voice Personas, Screen Awareness & Brain Memory."""

from __future__ import annotations

import json
import os
import subprocess
import threading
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
    ("es", "Español (Spanish)"),
]

VOICE_PERSONAS = [
    ("female_warm", "Ananya (Female • Warm & Clear)", "Female", 0),
    ("male_jarvis", "JARVIS Core (Male • Deep Tech)", "Male", -1),
    ("female_crisp", "Nova AI (Female • Crisp & Fast)", "Female", 1),
    ("male_calm", "Aarav (Male • Calm Advisor)", "Male", 0),
]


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
    notes: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path = MEMORY_FILE) -> "AIBrainMemory":
        try:
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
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
                    notes=list(data.get("notes", []))[-10:],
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
                "notes": self.notes[-10:],
            }
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass


class WindowsVoiceGuide:
    """Non-blocking multilingual AI voice guide using native Windows SpeechSynthesizer."""

    def __init__(self, enabled: bool = True, memory: AIBrainMemory | None = None) -> None:
        self.memory = memory or AIBrainMemory.load()
        self.enabled = enabled and self.memory.ai_enabled and os.environ.get("QT_QPA_PLATFORM") != "offscreen"
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled and os.environ.get("QT_QPA_PLATFORM") != "offscreen"
        self.memory.ai_enabled = enabled
        self.memory.save()
        if not enabled:
            self.stop()

    def stop(self) -> None:
        with self._lock:
            if self._proc and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
                self._proc = None

    def speak(self, message: str) -> None:
        """Speak guidance aloud asynchronously with chosen male/female voice persona."""
        if not self.enabled or not message.strip():
            return
        safe_text = message.replace("'", " ").replace('"', " ").replace("\n", " ")[:320]
        gender = "Female"
        rate = 0
        for key, _lbl, g, r in VOICE_PERSONAS:
            if key == self.memory.voice_persona:
                gender = g
                rate = r
                break

        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"try {{ $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::{gender}) }} catch {{}}; "
            f"$s.Rate = {rate}; "
            f"$s.Speak('{safe_text}')"
        )

        def _worker() -> None:
            with self._lock:
                if self._proc and self._proc.poll() is None:
                    try:
                        self._proc.terminate()
                    except Exception:
                        pass
                try:
                    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    self._proc = subprocess.Popen(
                        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=flags,
                    )
                except Exception:
                    self._proc = None

        threading.Thread(target=_worker, daemon=True).start()


def listen_windows_voice_command(timeout_sec: int = 6) -> tuple[bool, str]:
    """Listen once via native Windows SpeechRecognitionEngine and return (ok, text_or_error)."""
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return (False, "Offscreen mode")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine; "
        "$rec.SetInputToDefaultAudioDevice(); "
        "$rec.InitialSilenceTimeout = [TimeSpan]::FromSeconds(5); "
        "$rec.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.7); "
        "$choices = New-Object System.Speech.Recognition.Choices @("
        "'scan storage','scan my phone','sample phone','scan duplicates','open duplicates','duplicate photos','duplicate files',"
        "'whatsapp','photos','videos','battery','boost','risk','updates','check updates',"
        "'jarvis','phone download','dashboard','open dashboard','guide me','help me','hello','hello jarvis'); "
        "$gb = New-Object System.Speech.Recognition.GrammarBuilder($choices); "
        "$rec.LoadGrammar((New-Object System.Speech.Recognition.Grammar($gb))); "
        "$rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar)); "
        f"$res = $rec.Recognize([TimeSpan]::FromSeconds({int(timeout_sec)})); "
        "if ($res -and $res.Text) { Write-Output ('HEARD:' + $res.Text) } else { Write-Output 'NONE' }"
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
        if proc.returncode != 0:
            err = (proc.stderr or "Microphone unavailable").strip().splitlines()[-1]
            return (False, err[:140])
        return (False, "No speech detected — speak clearly after clicking Listen.")
    except Exception as exc:
        return (False, str(exc))


def time_of_day_greeting(memory: AIBrainMemory, hour: int | None = None) -> str:
    """Return personalized time-aware greeting in user's chosen language."""
    h = datetime.now().hour if hour is None else hour
    lang = memory.language
    name = f" {memory.user_name}" if memory.user_name else ""
    slot = "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 17 else "evening" if 17 <= h < 21 else "night"

    if lang == "bn":
        gr = {"morning": "সুপ্রভাত", "afternoon": "শুভ অপরাহ্ণ", "evening": "শুভ সন্ধ্যা", "night": "শুভ রাত্রি"}[slot]
        return f"{gr}{name}! আমি এস ডি এআই ভয়েস অ্যাসিস্ট্যান্ট। আপনার স্টোরেজ ও সিকিউরিটি পরীক্ষা করতে সাহায্য করছি।"
    if lang == "hi":
        gr = {"morning": "सुप्रभात", "afternoon": "शुभ दोपहर", "evening": "शुभ संध्या", "night": "शुभ रात्रि"}[slot]
        return f"{gr}{name}! मैं एस डी एआई वॉइस असिस्टेंट हूँ। स्कैन शुरू करने के लिए तैयार हूँ।"
    if lang == "es":
        gr = {"morning": "Buenos días", "afternoon": "Buenas tardes", "evening": "Buenas tardes", "night": "Buenas noches"}[slot]
        return f"{gr}{name}! Soy S.D. AI Asistente, listo para optimizar tu dispositivo."
    gr = {"morning": "Good morning", "afternoon": "Good afternoon", "evening": "Good evening", "night": "Good night"}[slot]
    hist = f" You have already freed {format_bytes(memory.total_freed_lifetime)}." if memory.total_freed_lifetime > 0 else ""
    return f"{gr}{name}! Welcome to S.D. Phone Cleaner.{hist} How can I help you optimize safely today?"


def analyze_in_app_screen(
    page_index: int,
    scan: ScanResult | None,
    memory: AIBrainMemory,
) -> str:
    """In-app screen-aware AI guidance (never reads anything outside S.D.PHONE CLEANER)."""
    lang = memory.language
    greeting = f"{memory.user_name}, " if memory.user_name else ""
    hist = (
        f"You already freed {format_bytes(memory.total_freed_lifetime)} across {memory.cleanup_sessions} past cleanup(s). "
        if memory.cleanup_sessions > 0
        else ""
    )

    if scan is None:
        if lang == "bn":
            return f"{greeting}আমি শুধু এই অ্যাপের স্ক্রিন দেখছি। শুরু করতে উপরের Scan Storage বা Sample Phone বোতামে ক্লিক করুন।"
        if lang == "hi":
            return f"{greeting}मैं केवल इस ऐप की स्क्रीन देख रहा हूँ। शुरू करने के लिए ऊपर Scan Storage पर क्लिक करें।"
        if lang == "es":
            return f"{greeting}Solo veo esta pantalla. Haz clic en Scan Storage para analizar tu dispositivo."
        return f"{greeting}I only observe screens inside S.D. Phone Cleaner. {hist}Click Scan Storage or Sample Phone to analyze duplicates and social clutter."

    reclaim = format_bytes(scan.total_reclaimable_bytes)
    dup_photos_cnt = len(scan.duplicate_photos)
    dup_files_cnt = len(scan.duplicate_files)
    wa_cnt = sum(1 for f in scan.files if f.social_source == "WhatsApp")

    if page_index == 2:
        if lang == "bn":
            return f"{greeting}স্ক্রিনে {dup_photos_cnt}টি ডুপ্লিকেট ফটোর গ্রুপ রয়েছে। Select All Extra Copies চাপলে আসল ছবি নিরাপদ থাকবে এবং {reclaim} খালি করা যাবে।"
        if lang == "hi":
            return f"{greeting}स्क्रीन पर {dup_photos_cnt} डुप्लीकेट फोटो समूह दिख रहे हैं। Select All Extra Copies दबाकर {reclaim} सुरक्षित रूप से खाली करें।"
        return f"{greeting}I see {dup_photos_cnt} duplicate photo groups here. Tap Select All Extra Copies to keep originals safe and reclaim up to {reclaim}."

    if page_index == 1:
        if lang == "bn":
            return f"{greeting}এখানে {len(scan.files)}টি ফাইল রয়েছে (WhatsApp থেকে {wa_cnt}টি)। যেকোনো ভিডিও, অডিও বা ডকুমেন্ট সিলেক্ট করলে পাশেই প্লে বা ওপেন হবে।"
        if lang == "hi":
            return f"{greeting}यहाँ {len(scan.files)} फ़ाइलें हैं (WhatsApp की {wa_cnt})। किसी भी वीडियो, ऑडियो या दस्तावेज़ को डिलीट से पहले प्रीव्यू में चलाकर देखें।"
        return f"{greeting}Showing {len(scan.files)} scanned files ({wa_cnt} from WhatsApp). Click any video, audio track, or text document to play or read it before deleting."

    if page_index == 4:
        if lang == "bn":
            return f"{greeting}এটি আপনার JARVIS Cyber HUD ও QR জোন। এখানে ঝুঁকিপূর্ণ APK/EXE স্ক্যান করতে পারবেন এবং ডানদিকের QR কোড স্ক্যান করে ফোনে APK নামাতে পারবেন।"
        if lang == "hi":
            return f"{greeting}यह आपका JARVIS Cyber HUD पैनल है। यहाँ जोखिम भरे APK स्कैन करें या फ़ोन में इंस्टॉल करने के लिए QR कोड स्कैन करें।"
        return f"{greeting}On Boost, Risk and Updates, run Scan Risky APKs, check for updates, or scan the Direct APK QR code on your phone camera."

    # Default dashboard advice
    if lang == "bn":
        return f"{greeting}মোট {len(scan.files)}টি ফাইল পাওয়া গেছে। {reclaim} ডুপ্লিকেট ফাইল রয়েছে—ডিলিট করার আগে অ্যাপ সবসময় আপনার অনুমতি নেবে।"
    if lang == "hi":
        return f"{greeting}कुल {len(scan.files)} फ़ाइलें स्कैन हुईं। {reclaim} डुप्लीकेट स्पेस खाली करने के लिए Review Duplicate Photos खोलें।"
    return (
        f"{greeting}{hist}Scanned {len(scan.files)} files totaling {format_bytes(scan.total_bytes_scanned)}. "
        f"You can safely reclaim {reclaim} across {dup_photos_cnt + dup_files_cnt} duplicate groups."
    )


def build_voice_guidance_reply(query: str, language: str = "en") -> tuple[str, int | None]:
    """Interpret a user command/question and return localized spoken guidance + optional page index."""
    q = query.lower().strip()
    if any(k in q for k in ("dup", "photo", "similar", "copy", "ডুপ্লিকেট")):
        msg = {
            "bn": "ডুপ্লিকেট ফটো সেকশন খুলছি। আসল ছবি সুরক্ষিত রেখে শুধু বাড়তি কপি ডিলিট করার পরামর্শ দিচ্ছি।",
            "hi": "डुप्लीकेट फ़ोटो खोल रहा हूँ। मूल फ़ोटो सुरक्षित रखकर केवल अतिरिक्त कॉपी हटाएं।",
            "es": "Abriendo fotos duplicadas. Las originales se mantienen seguras.",
        }.get(language, "Opening Duplicate Photos. Original copies stay safe while extra copies can be cleaned with permission.")
        return (msg, 2)
    if any(k in q for k in ("whatsapp", "insta", "facebook", "social", "video", "audio", "pdf", "doc", "ফাইল", "ভিডিও")):
        msg = {
            "bn": "সোশ্যাল মিডিয়া ও ফাইল তালিকা খুলছি। যেকোনো ভিডিও, অডিও বা নথি ডিলিট করার আগে প্রিভিউতে চালিয়ে দেখে নিন।",
            "hi": "सोशल मीडिया और फ़ाइल सूची खोल रहा हूँ। किसी भी वीडियो या दस्तावेज़ को हटाने से पहले प्रीव्यू में देखें।",
            "es": "Abriendo archivos y redes sociales. Reproduce videos o lee documentos antes de eliminar.",
        }.get(language, "Opening Social and Storage Data. Click any WhatsApp filter, or select a video, audio, or document to play it first.")
        return (msg, 1)
    if any(k in q for k in ("risk", "virus", "apk", "update", "battery", "jarvis", "hud", "qr", "আপডেট", "সিকিউরিটি")):
        msg = {
            "bn": "জার্ভিস সাইবার HUD এবং সিকিউরিটি প্যানেল খুলছি। এখান থেকে QR কোড স্ক্যান করে ফোনে ইনস্টল করা যাবে।",
            "hi": "JARVIS Cyber HUD खोल रहा हूँ। यहाँ से फ़ोन में इंस्टॉल के लिए QR कोड स्कैन करें।",
            "es": "Abriendo el panel JARVIS Cyber HUD y código QR de descarga.",
        }.get(language, "Opening Boost, Risk and Updates with JARVIS Cyber HUD, APK risk scanner, and phone download QR code.")
        return (msg, 4)
    if any(k in q for k in ("delete", "remove", "clean", "permission", "ডিলিট")):
        msg = {
            "bn": "নিরাপত্তার জন্য ফাইল ডিলিট করতে প্রথমে ফাইল বেছে নিয়ে পারমিশন বক্সে টিক দিতে হবে।",
            "hi": "सुरक्षा के लिए किसी भी फ़ाइल को हटाने से पहले अनुमति बॉक्स पर टिक करना ज़रूरी है।",
            "es": "Para tu seguridad, siempre debes confirmar el permiso antes de eliminar.",
        }.get(language, "Deletion is always permission-gated. Select items, click Delete Selected, tick confirmation, and approve.")
        return (msg, None)
    msg = {
        "bn": "আমি S.D. AI অ্যাসিস্ট্যান্ট। স্ক্যান করুন বা যেকোনো ট্যাবে গেলে আমি এই অ্যাপের স্ক্রিন দেখে আপনাকে সাহায্য করব।",
        "hi": "मैं S.D. AI असिस्टेंट हूँ। स्कैन शुरू करें और मैं स्क्रीन देखकर आपको सही सलाह दूँगा।",
        "es": "Soy S.D. AI Asistente. Inicia un escaneo para recibir guía inteligente en pantalla.",
    }.get(language, "I am S.D. AI Guide with persistent memory. Start a scan and I will guide you step-by-step on this screen.")
    return (msg, 0)
