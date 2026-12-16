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
    ("female_warm", "Ananya (Female • Natural)", "Female", 0),
    ("male_jarvis", "JARVIS Core (Male • Balanced)", "Male", 0),
    ("female_crisp", "Nova AI (Female • Clear)", "Female", 0),
    ("male_calm", "Aarav (Male • Steady)", "Male", 0),
]


def clean_spoken_name(name: str, email: str = "") -> str:
    """Strip digits, domains, and punctuation from account names (e.g. Soumajit279 -> Soumajit)."""
    import re

    src = name.strip() if name and name.strip() else (email.split("@", 1)[0] if email else "")
    before_at = src.split("@", 1)[0]
    cleaned = re.sub(r"[0-9]+", " ", before_at)
    cleaned = re.sub(r"[_.\-]+", " ", cleaned).strip()
    tokens = [t for t in cleaned.split() if t]
    if not tokens:
        return ""
    return " ".join(t[:1].upper() + t[1:] for t in tokens)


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

    def speak(self, message: str, english_fallback: str | None = None) -> None:
        """Speak guidance aloud asynchronously with true Male/Female Windows voice + SSML pitch."""
        if not self.enabled or not message.strip():
            return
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

        primary_text = " ".join(message.split())[:320]
        fallback_text = " ".join((english_fallback or message).split())[:320]
        has_non_ascii = any(ord(ch) > 127 for ch in primary_text)
        lang_prefix = self.memory.language if self.memory.language in ("bn", "hi", "es") else "en"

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

        def _worker() -> None:
            with self._lock:
                if self._proc and self._proc.poll() is None:
                    try:
                        self._proc.terminate()
                    except Exception:
                        pass
                try:
                    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    env = os.environ.copy()
                    env["SD_SPEAK_PRIMARY"] = primary_text
                    env["SD_SPEAK_FALLBACK"] = fallback_text
                    self._proc = subprocess.Popen(
                        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        env=env,
                        creationflags=flags,
                    )
                except Exception:
                    self._proc = None

        threading.Thread(target=_worker, daemon=True).start()


def listen_windows_voice_command(timeout_sec: int = 7) -> tuple[bool, str]:
    """Listen once via native Windows SpeechRecognitionEngine and return (ok, text_or_status)."""
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        return (False, "Offscreen mode")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine; "
        "$rec.SetInputToDefaultAudioDevice(); "
        "$rec.InitialSilenceTimeout = [TimeSpan]::FromSeconds(6); "
        "$rec.EndSilenceTimeout = [TimeSpan]::FromSeconds(0.8); "
        "$choices = New-Object System.Speech.Recognition.Choices @("
        "'what can you do','who are you','capabilities','help','help me','guide me',"
        "'smart scan','optimise','optimize','scan storage','scan my phone','sample phone',"
        "'is my phone hacked','phone hacked','hack check','virus scan','scan risks',"
        "'upi protector','payment protection','recent deleted','backup vault',"
        "'how many photos','check photos','photos','how many videos','videos','how many apps','apks',"
        "'scan duplicates','open duplicates','duplicate photos','duplicate files',"
        "'whatsapp','instagram','facebook','battery','data usage','how much storage','boost','risk','updates','check updates',"
        "'speak bengali','speak in bengali','bengali','bangla','speak english','english','speak hindi','hindi',"
        "'can you hear me','hello','hello jarvis','dashboard','open dashboard','weather','news'); "
        "$gb = New-Object System.Speech.Recognition.GrammarBuilder($choices); "
        "$rec.LoadGrammar((New-Object System.Speech.Recognition.Grammar($gb))); "
        "try { $rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar)) } catch {}; "
        f"$res = $rec.Recognize([TimeSpan]::FromSeconds({int(timeout_sec)})); "
        "if ($res -and $res.Text -and $res.Confidence -ge 0.26) { Write-Output ('HEARD:' + $res.Text) } else { Write-Output 'TIMEOUT' }"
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
    hist = f" You have already freed {format_bytes(memory.total_freed_lifetime)}." if memory.total_freed_lifetime > 0 else ""
    en_msg = f"{en_gr}{name}! Welcome to S.D. Phone Cleaner.{hist} Ask me to Smart Scan, check duplicates, or inspect risks."

    if lang == "bn":
        gr = {"morning": "শুভ সকাল", "afternoon": "শুভ দুপুর", "evening": "শুভ সন্ধ্যা", "night": "শুভ রাত্রি"}[slot]
        return (f"{gr}{name}! আমি এস ডি এআই ভয়েস অ্যাসিস্ট্যান্ট। আপনার স্টোরেজ, ফটো ও সিকিউরিটি পরীক্ষা করতে প্রস্তুত।", en_msg)
    if lang == "hi":
        gr = {"morning": "सुप्रभात", "afternoon": "शुभ दोपहर", "evening": "शुभ संध्या", "night": "शुभ रात्रि"}[slot]
        return (f"{gr}{name}! मैं एस डी एआई वॉइस असिस्टेंट हूँ। स्कैन शुरू करने के लिए तैयार हूँ।", en_msg)
    if lang == "es":
        gr = {"morning": "Buenos días", "afternoon": "Buenas tardes", "evening": "Buenas tardes", "night": "Buenas noches"}[slot]
        return (f"{gr}{name}! Soy S.D. AI Asistente, listo para optimizar tu dispositivo.", en_msg)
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
        f"You already freed {format_bytes(memory.total_freed_lifetime)} across {memory.cleanup_sessions} past cleanup(s). "
        if memory.cleanup_sessions > 0
        else ""
    )

    if scan is None:
        en_none = f"{greeting}I only inspect screens inside S.D. Phone Cleaner. {hist}Click Scan Storage or Sample Phone to analyze duplicates and social clutter."
        if lang == "bn":
            return (f"{greeting}আমি শুধু এই অ্যাপের স্ক্রিন দেখছি। শুরু করতে উপরের Scan Storage বা Sample Phone বোতামে ক্লিক করুন।", en_none)
        if lang == "hi":
            return (f"{greeting}मैं केवल इस ऐप की स्क्रीन देख रहा हूँ। शुरू करने के लिए ऊपर Scan Storage पर क्लिक करें।", en_none)
        if lang == "es":
            return (f"{greeting}Solo veo esta pantalla. Haz clic en Scan Storage para analizar tu dispositivo.", en_none)
        return (en_none, en_none)

    reclaim = format_bytes(scan.total_reclaimable_bytes)
    dup_photos_cnt = len(scan.duplicate_photos)
    dup_files_cnt = len(scan.duplicate_files)
    wa_cnt = sum(1 for f in scan.files if f.social_source == "WhatsApp")

    if page_index == 2:
        en_p2 = f"{greeting}I see {dup_photos_cnt} duplicate photo groups here. Tap Select All Extra Copies to keep originals safe and reclaim up to {reclaim}."
        if lang == "bn":
            return (f"{greeting}স্ক্রিনে {dup_photos_cnt}টি ডুপ্লিকেট ফটোর গ্রুপ রয়েছে। Select All Extra Copies চাপলে আসল ছবি নিরাপদ থাকবে এবং {reclaim} খালি করা যাবে।", en_p2)
        if lang == "hi":
            return (f"{greeting}स्क्रीन पर {dup_photos_cnt} डुप्लीकेट फोटो समूह दिख रहे हैं। Select All Extra Copies दबाकर {reclaim} सुरक्षित रूप से खाली करें।", en_p2)
        return (en_p2, en_p2)

    if page_index == 1:
        en_p1 = f"{greeting}Showing {len(scan.files)} scanned files ({wa_cnt} from WhatsApp). Click any photo, video, audio track, or text document to preview before deleting."
        if lang == "bn":
            return (f"{greeting}এখানে {len(scan.files)}টি ফাইল রয়েছে (WhatsApp থেকে {wa_cnt}টি)। যেকোনো ভিডিও, অডিও বা ছবি সিলেক্ট করলে পাশেই দেখা যাবে।", en_p1)
        if lang == "hi":
            return (f"{greeting}यहाँ {len(scan.files)} फ़ाइलें हैं (WhatsApp की {wa_cnt})। किसी भी फ़ाइल को प्रीव्यू में देखें।", en_p1)
        return (en_p1, en_p1)

    if page_index == 4:
        en_p4 = f"{greeting}On Boost, Risk and Updates, run Scan Risky APKs, check for updates, or scan the Direct APK QR code on your phone camera."
        if lang == "bn":
            return (f"{greeting}এটি আপনার JARVIS Cyber HUD ও QR জোন। এখানে ঝুঁকিপূর্ণ APK/EXE স্ক্যান করতে পারবেন এবং QR কোড স্ক্যান করে ফোনে APK নামাতে পারবেন।", en_p4)
        if lang == "hi":
            return (f"{greeting}यह आपका JARVIS Cyber HUD पैनल है। यहाँ जोखिम भरे APK स्कैन करें या फ़ोन में इंस्टॉल करने के लिए QR कोड स्कैन करें।", en_p4)
        return (en_p4, en_p4)

    en_def = (
        f"{greeting}{hist}Scanned {len(scan.files)} files totaling {format_bytes(scan.total_bytes_scanned)}. "
        f"You can safely reclaim {reclaim} across {dup_photos_cnt + dup_files_cnt} duplicate groups."
    )
    if lang == "bn":
        return (f"{greeting}মোট {len(scan.files)}টি ফাইল পাওয়া গেছে। {reclaim} ডুপ্লিকেট ফাইল রয়েছে—ডিলিট করার আগে অ্যাপ সবসময় আপনার অনুমতি নেবে।", en_def)
    if lang == "hi":
        return (f"{greeting}कुल {len(scan.files)} फ़ाइलें स्कैन हुईं। {reclaim} डुप्लीकेट स्पेस खाली करने के लिए Review Duplicate Photos खोलें।", en_def)
    return (en_def, en_def)


def analyze_in_app_screen(
    page_index: int,
    scan: ScanResult | None,
    memory: AIBrainMemory,
) -> str:
    """In-app screen-aware AI guidance (never reads anything outside S.D.PHONE CLEANER)."""
    return analyze_in_app_screen_pair(page_index, scan, memory)[0]


def build_vip_voice_reply(
    query: str,
    language: str = "en",
    scan: ScanResult | None = None,
    memory: AIBrainMemory | None = None,
) -> tuple[str, str, int | None, str | None]:
    """Conversational Gemini-style VIP assistant restricted strictly to in-app telemetry.

    Returns (display_text, speech_fallback_en, optional_page_index, optional_new_language).
    """
    q = query.lower().strip()
    lang = language

    # 1. Live language switch commands
    if any(k in q for k in ("bengali", "bangla", "বাংলা")):
        return (
            "হ্যাঁ, অবশ্যই! আমি আপনার কথা শুনতে পাচ্ছি—এখন থেকে গুছিয়ে বাংলায় কথা বলব। বলুন, ফটো, ভিডিও বা ডুপ্লিকেট কী দেখে দেব?",
            "Yes, of course! I hear you clearly and switched to Bengali.",
            None,
            "bn",
        )
    if any(k in q for k in ("english", "ইংরেজি")):
        return (
            "Sure! Switching to English now — ask me about your photos, videos, duplicates, WhatsApp clutter, or storage.",
            "Sure! Switching to English now — ask me about your photos, videos, duplicates, or storage.",
            None,
            "en",
        )
    if any(k in q for k in ("hindi", "হিন্দি", "हिंदी")):
        return (
            "हाँ बिल्कुल! अब से मैं हिंदी में बात करूँगा। बताइए, फ़ोटो, वीडियो या डुप्लीकेट क्या चेक करना है?",
            "Yes of course, switched to Hindi! Tell me what you want to check.",
            None,
            "hi",
        )

    # 1b. Capabilities / Who are you
    if any(k in q for k in (
        "what can you do", "who are you", "capabilities", "help", "feature",
        "কী করতে পারো", "কি করতে পারো", "কী পারো", "কি পারো", "কি কি", "কী কী", "তুমি কে", "সাহায্য",
        "ki korte paro", "ki paro", "ki koro",
    )):
        bn_cap = "আমি S.D.PHONE CLEANER অ্যাপের ভেতরের সব কাজ করতে পারি—স্মার্ট স্ক্যান, ডুপ্লিকেট ফটো ও ফাইল খোঁজা, ফোন হ্যাক/রিস্ক স্ক্যান, UPI প্রোটেক্টর ও ব্যাকআপ ভল্ট খোলা। তবে অ্যাপের বাইরের কাজের অ্যাক্সেস আমার নেই।"
        en_cap = "I can handle everything inside S.D.PHONE CLEANER — Smart Scan, Duplicate Photos & Files, Hack/Risk Check, UPI Protector, and Backup Vault. Outside this app, I don't have access."
        return (bn_cap if lang == "bn" else en_cap, en_cap, None, None)

    # 2. Honest out-of-scope refusal (anything outside S.D.PHONE CLEANER)
    if any(k in q for k in ("weather", "news", "cricket", "movie", "song", "youtube", "google", "আবহাওয়া", "খবর")):
        bn_r = "দুঃখিত, আমি কেবল S.D.PHONE CLEANER অ্যাপের ভেতরের স্ক্রিন ও স্টোরেজ দেখতে পারি—অ্যাপের বাইরের কাজের অ্যাক্সেস আমার নেই। তবে ফটো, ভিডিও বা ডুপ্লিকেট নিয়ে যেকোনো প্রশ্ন করতে পারেন!"
        en_r = "Sorry, I can only inspect files and screens inside S.D.PHONE CLEANER — I don't have access outside this app. Ask me about photos, duplicates, or storage!"
        return (bn_r if lang == "bn" else en_r, en_r, None, None)

    # 3. Greeting / Mic check
    if any(k in q for k in ("hear", "hello", "hi", "hey", "শুনতে", "হ্যালো", "কেমন")):
        bn_g = "হ্যাঁ, একদম স্পষ্ট শুনতে পাচ্ছি! বলুন, আমি কি এখন আপনার স্টোরেজ, ফটো বা ডুপ্লিকেট ফাইল দেখে দেব?"
        en_g = "Yes, I hear you clearly! Would you like me to check your photos, duplicates, or storage?"
        return (bn_g if lang == "bn" else en_g, en_g, None, None)

    # 4. Exact telemetry Q&A when scan results exist
    if any(k in q for k in ("photo", "pic", "image", "ফটো", "ছবি")):
        if "dup" in q or "similar" in q or "ডুপ্লিকেট" in q:
            if scan is None:
                bn_m = "এখনো স্ক্যান করা হয়নি—আমি স্ক্যান শুরু করে ডুপ্লিকেট ছবিগুলো দেখে দিচ্ছি।"
                en_m = "No scan yet — starting a quick scan to check duplicate photos now."
                return (bn_m if lang == "bn" else en_m, en_m, 2, None)
            cnt = len(scan.duplicate_photos)
            rec = format_bytes(scan.total_reclaimable_bytes)
            bn_m = f"আমি দেখে বলছি—{cnt}টি ডুপ্লিকেট ছবির গ্রুপ পাওয়া গেছে ({rec})। আসল ছবি সুরক্ষিত রেখে বাড়তি কপি ডিলিট করতে পারবেন।"
            en_m = f"Checking right now — found {cnt} duplicate photo groups reclaiming {rec} safely."
            return (bn_m if lang == "bn" else en_m, en_m, 2, None)
        if scan is None:
            bn_p = "আমি এখনই দেখে বলছি—প্রথমে উপরের Scan Storage বোতামে ক্লিক করুন, আমি মোট ছবির সংখ্যা ও সাইজ বলে দেব।"
            en_p = "Let me check — tap Scan Storage first and I will count all your photos and sizes."
            return (bn_p if lang == "bn" else en_p, en_p, 1, None)
        st = scan.category_stats[FileCategory.PHOTOS]
        bn_p = f"হ্যাঁ, চেক করে বলছি—আপনার ফোনে মোট {st.count}টি ফটো রয়েছে ({format_bytes(st.total_bytes)})। সোশ্যাল মিডিয়া ও ছবি সেকশন খুলে দিচ্ছি।"
        en_p = f"Checking right now — you have {st.count} photos using {format_bytes(st.total_bytes)}. Opening Photos view."
        return (bn_p if lang == "bn" else en_p, en_p, 1, None)

    if any(k in q for k in ("dup", "similar", "copy", "ডুপ্লিকেট")):
        if scan is None:
            bn_d = "ডুপ্লিকেট দেখতে Scan Storage বা Sample Phone চালান, আমি এক্ষুনি খুঁজে বের করব।"
            en_d = "Run Scan Storage or Sample Phone and I will detect exact and similar duplicates."
            return (bn_d if lang == "bn" else en_d, en_d, 2, None)
        tot_g = len(scan.duplicate_photos) + len(scan.duplicate_files)
        rec = format_bytes(scan.total_reclaimable_bytes)
        bn_d = f"আমি দেখে বলছি—মোট {tot_g}টি ডুপ্লিকেট গ্রুপে {rec} জায়গা পুনরুদ্ধার করা সম্ভব। ডুপ্লিকেট ট্যাব খুলে দিচ্ছি।"
        en_d = f"Checking now — found {tot_g} duplicate groups reclaiming up to {rec}. Opening Duplicates."
        return (bn_d if lang == "bn" else en_d, en_d, 2, None)

    if any(k in q for k in ("video", "ভিডিও")):
        if scan is not None:
            st = scan.category_stats[FileCategory.VIDEOS]
            bn_v = f"হ্যাঁ, দেখে বলছি—মোট {st.count}টি ভিডিও রয়েছে ({format_bytes(st.total_bytes)})। প্রিভিউতে প্লে করে দেখতে পারেন।"
            en_v = f"Checking right now — found {st.count} videos totaling {format_bytes(st.total_bytes)}. Opening Social & Storage Data."
            return (bn_v if lang == "bn" else en_v, en_v, 1, None)

    if any(k in q for k in ("whatsapp", "insta", "facebook", "social", "audio", "pdf", "doc", "ফাইল")):
        if scan is not None:
            wa_cnt = sum(1 for f in scan.files if f.social_source == "WhatsApp")
            bn_s = f"আমি চেক করে বলছি—মোট {len(scan.files)}টি ফাইলের মধ্যে WhatsApp-এ {wa_cnt}টি মিডিয়া রয়েছে। তালিকা খুলে দিচ্ছি।"
            en_s = f"Checking now — out of {len(scan.files)} files, {wa_cnt} are from WhatsApp. Opening Social and Storage Data."
            return (bn_s if lang == "bn" else en_s, en_s, 1, None)
        en_s = "Opening Social and Storage Data to inspect WhatsApp, Instagram, audio, and PDFs."
        return ("সোশ্যাল মিডিয়া ও ফাইল তালিকা খুলে দিচ্ছি।" if lang == "bn" else en_s, en_s, 1, None)

    if any(k in q for k in ("optimis", "optimiz", "smart", "scan", "storage", "space", "total", "স্ক্যান", "স্টোরেজ", "অপ্টিমাইজ", "অপটিমাইজ")):
        if "optimis" in q or "optimiz" in q or "smart" in q or "অপ্টিমাইজ" in q or "অপটিমাইজ" in q or "স্ক্যান" in q:
            return (
                "এখনই স্মার্ট স্ক্যান ও অপ্টিমাইজ শুরু করছি।" if lang == "bn" else "Starting Smart Scan and system optimisation right now.",
                "Starting Smart Scan and system optimisation right now.",
                0,
                None,
            )
        if scan is not None:
            bn_st = f"দেখে বলছি—স্ক্যান করা {len(scan.files)}টি ফাইলের মোট সাইজ {format_bytes(scan.total_bytes_scanned)}।"
            en_st = f"Scanned {len(scan.files)} files totaling {format_bytes(scan.total_bytes_scanned)}."
            return (bn_st if lang == "bn" else en_st, en_st, 0, None)
        return (
            "আমি এখনই স্টোরেজ স্ক্যান শুরু করছি।" if lang == "bn" else "Starting a storage scan for you right now.",
            "Starting a storage scan for you right now.",
            0,
            None,
        )

    if any(k in q for k in ("upi", "pay", "gpay", "phonepe", "পেমেন্ট", "ইউপিআই")):
        return (
            "UPI প্রোটেক্টর খুলে দিচ্ছি।" if lang == "bn" else "Opening UPI Protector security check.",
            "Opening UPI Protector security check.",
            0,
            None,
        )

    if any(k in q for k in ("backup", "restore", "recent", "ব্যাকআপ", "রিসেন্ট", "রিস্টোর")):
        return (
            "রিসেন্ট ডিলিটেড ও ব্যাকআপ ভল্ট খুলে দিচ্ছি।" if lang == "bn" else "Opening Recent Deleted & Backup Vault.",
            "Opening Recent Deleted & Backup Vault.",
            0,
            None,
        )

    if any(k in q for k in ("hack", "spy", "virus", "risk", "malware", "হ্যাক")):
        if scan is not None:
            apk_cnt = sum(1 for f in scan.files if f.category == FileCategory.APKS)
            bn_hk = f"আমি স্ক্যান করে দেখেছি—{apk_cnt}টি APK ইনস্টলার পাওয়া গেছে। রিস্ক স্ক্যানার ট্যাবে গিয়ে ঝুঁকিপূর্ণ ফাইলগুলো যাচাই করতে পারেন।"
            en_hk = f"Checking security now — found {apk_cnt} APK file(s) in scanned storage. Opening Boost & Risk Scanner to inspect any suspicious installers."
            return (bn_hk if lang == "bn" else en_hk, en_hk, 4, None)
        bn_hk2 = "সিকিউরিটি ও হ্যাক রিস্ক চেক করতে সিকিউরিটি স্ক্যানার খুলছি।"
        en_hk2 = "Opening Virus and Risk Scanner to check APKs and scripts."
        return (bn_hk2 if lang == "bn" else en_hk2, en_hk2, 4, None)

    if any(k in q for k in ("apk", "update", "battery", "jarvis", "hud", "qr", "আপডেট", "সিকিউরিটি", "ব্যাটারি")):
        bn_h = "জার্ভিস সাইবার HUD, রিস্ক স্ক্যানার ও অটো-আপডেট সেকশন খুলে দিচ্ছি।"
        en_h = "Opening Boost, Risk and Updates with JARVIS Cyber HUD and direct phone QR code."
        return (bn_h if lang == "bn" else en_h, en_h, 4, None)

    if any(k in q for k in ("delete", "remove", "clean", "permission", "ডিলিট")):
        bn_del = "নিরাপত্তার জন্য আমি অটো-ডিলিট করি না। প্রথমে ফাইল সিলেক্ট করে Delete চাপুন এবং পারমিশন বক্সে টিক দিন।"
        en_del = "For your safety, I never auto-delete. Select files, click Delete Selected, tick confirmation, and approve."
        return (bn_del if lang == "bn" else en_del, en_del, None, None)

    bn_unk = "দুঃখিত, ওটার অ্যাক্সেস বা উত্তর আমার কাছে নেই। আমি কেবল এই অ্যাপের ভেতরের স্মার্ট স্ক্যান, ফটো, ডুপ্লিকেট, হ্যাক/রিস্ক ও স্টোরেজ নিয়ে সাহায্য করতে পারি।"
    en_unk = "Sorry, I don't have access outside S.D.PHONE CLEANER. Ask me to scan storage, find duplicates, check risks, or open UPI Protector and Backup Vault."
    return (bn_unk if lang == "bn" else en_unk, en_unk, None, None)


def build_voice_guidance_reply(query: str, language: str = "en") -> tuple[str, int | None]:
    """Interpret a user command/question and return localized spoken guidance + optional page index."""
    msg, _en, page, _new_lang = build_vip_voice_reply(query, language=language)
    return (msg, page)
