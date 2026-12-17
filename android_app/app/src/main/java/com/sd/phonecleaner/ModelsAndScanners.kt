package com.sd.phonecleaner

import android.app.ActivityManager
import android.app.AppOpsManager
import android.app.DownloadManager
import android.app.usage.NetworkStatsManager
import android.app.usage.StorageStatsManager
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.ConnectivityManager
import android.net.TrafficStats
import android.net.Uri
import android.os.BatteryManager
import android.os.Build
import android.os.Environment
import android.os.Process
import android.os.StatFs
import android.os.storage.StorageManager
import android.provider.MediaStore
import android.provider.Settings
import android.speech.tts.TextToSpeech
import android.util.Size
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.Calendar
import java.util.Locale
import java.util.UUID

data class PhoneItem(
    val uri: Uri,
    val name: String,
    val category: String,
    val sizeBytes: Long,
    val modifiedSec: Long = 0L,
    val relPath: String = "",
    val socialSource: String = "" // "WhatsApp", "Messenger", "Instagram", "Facebook", or ""
)

data class DuplicateGroup(
    val id: String,
    val matchLabel: String,
    val items: List<PhoneItem>
) {
    val reclaimableBytes: Long
        get() = if (items.size <= 1) 0L else items.drop(1).sumOf { it.sizeBytes }
}

data class DeviceSpaceInfo(
    val totalBytes: Long,
    val freeBytes: Long,
    val usedBytes: Long
)

data class RamInfo(
    val totalBytes: Long,
    val availBytes: Long,
    val usedBytes: Long
)

data class BatteryDetails(
    val levelPct: Int,
    val healthLabel: String,
    val tempC: Float,
    val voltageMv: Int,
    val statusLabel: String,
    val pluggedLabel: String,
    val technology: String,
    val designCapacityMah: Int = 0,
    val effectiveCapacityMah: Int = 0,
    val currentChargeMah: Int = 0,
    val healthPct: Int = 100,
    val cycleCount: Int = -1,
    val currentNowMa: Int = 0
)

data class InstalledAppInfo(
    val packageName: String,
    val appName: String,
    val isSystem: Boolean,
    val isEnabled: Boolean,
    val installerSource: String, // "Play Store", "Sideloaded / Unknown", "System"
    val approxSizeBytes: Long,
    val riskScore: Int, // 0 = Safe, 1 = Review, 2 = High Risk
    val riskReasons: List<String>,
    val sensitivePermissions: List<String>
)

data class NetworkUsageSummary(
    val hasUsagePermission: Boolean,
    val wifiBytesMonth: Long,
    val mobileBytesMonth: Long,
    val sessionTotalBytes: Long,
    val dailySamplePoints: List<Float>
)

data class UpdateInfo(
    val latestBuild: Int,
    val title: String,
    val downloadUrl: String
)

enum class ToolId(
    val key: String,
    val emoji: String,
    val title: String,
    val subtitle: String,
    val group: String
) {
    DATA_USAGE("data_usage", "📊", "Data usage", "Mobile & Wi-Fi monitor", "Core"),
    BATTERY("battery", "🔋", "Battery mAh", "Health & temperature", "Core"),
    DEEP_CLEANUP("deep_cleanup", "✨", "Deep cleanup", "Duplicates & large files", "Core"),
    RECENT_DELETED("recent_deleted", "♻️", "Recent Deleted & Backup", "Restore deleted files", "Core"),
    PAYMENT_PROTECTION("payment_protection", "💳", "UPI Protector", "UPI & Pay app shield", "Security"),
    THEFT_PROTECTION("theft_protection", "🚨", "Theft Alarm", "Anti-theft & lock", "Security"),
    SD_ENGINE("sd_engine", "💠", "Trinity Engine", "RAM, storage & speed", "Core"),
    APP_LOCK("app_lock", "🔒", "App Lock", "PIN vault & privacy lock", "Privacy"),
    PRIVATE_SAFE("private_safe", "🗂️", "Privacy Safe", "Protected files & vault", "Privacy"),
    APP_PERMISSIONS("app_permissions", "🛡️", "App permissions", "Camera, Mic & SMS audit", "Privacy"),
    EMERGENCY_SOS("emergency_sos", "🆘", "Emergency SOS", "Quick SOS & safety", "Security"),
    MEDICAL_INFO("medical_info", "🩺", "Medical info", "Emergency health card", "Security"),
    INSTALL_SOURCES("install_sources", "📦", "Install sources", "Unknown & store apps", "Security"),
    RECOVER_SYSTEM("recover_system", "🔄", "Recover apps", "Disabled & system apps", "Apps"),
    APP_CLONER("app_cloner", "♊", "App cloner", "Dual apps settings", "Utilities"),
    MULTIPLE_USERS("multiple_users", "👥", "Multiple users", "Device user profiles", "Utilities"),
    KID_SPACE("kid_space", "👶", "Kids Space", "Parental & kid mode", "Utilities"),
    ALL_APPS("all_apps", "📱", "All apps", "Manage installed apps", "Apps")
}

val DEFAULT_PINNED_TOOLS = listOf(
    ToolId.DATA_USAGE,
    ToolId.BATTERY,
    ToolId.DEEP_CLEANUP,
    ToolId.PAYMENT_PROTECTION,
    ToolId.RECENT_DELETED,
    ToolId.THEFT_PROTECTION,
    ToolId.SD_ENGINE,
    ToolId.APP_LOCK,
    ToolId.PRIVATE_SAFE,
    ToolId.APP_PERMISSIONS,
    ToolId.EMERGENCY_SOS,
    ToolId.MEDICAL_INFO,
    ToolId.INSTALL_SOURCES,
    ToolId.RECOVER_SYSTEM,
    ToolId.APP_CLONER,
    ToolId.KID_SPACE
)

private const val PREFS_NAME = "sd_cleaner_prefs"
private const val KEY_PINNED_TOOLS = "pinned_tools_v3"
private const val KEY_PROTECTED_UPI = "protected_upi"
private const val KEY_APP_PIN = "vault_pin"
private const val KEY_MED_NAME = "med_name"
private const val KEY_MED_BLOOD = "med_blood"
private const val KEY_MED_CONTACT = "med_contact"
private const val KEY_MED_NOTES = "med_notes"
private const val KEY_AI_SIGNED_IN = "ai_signed_in"
private const val KEY_AI_USER_NAME = "ai_user_name"
private const val KEY_AI_USER_EMAIL = "ai_user_email"
private const val KEY_AI_LANG = "ai_lang"
private const val KEY_AI_VOICE = "ai_voice"
private const val KEY_AI_ENABLED = "ai_enabled"
private const val KEY_AI_LIFETIME_FREED = "ai_lifetime_freed"
private const val KEY_AI_SESSIONS = "ai_sessions"
private const val KEY_CHAT_HISTORY_JSON = "ai_chat_history_json"
private const val KEY_LAST_AI_REPLY = "ai_last_reply"

data class ChatTurn(
    val user: String,
    val assistant: String
)

fun isRepeatLastReplyQuery(text: String): Boolean {
    val q = text.lowercase().trim()
    val pastMarkers = listOf("ছিলাম", "ছিলে", "ছিল", "আগে", "আগের", "earlier", "previous", "before", "पहले", "पिछली")
    val explicitMissed = listOf("আরেকবার", "আরেক বার", "আর একবার", "বুঝ", "শুনতে", "শোনা", "কিভাবে বললে", "কীভাবে বললে")
    if (pastMarkers.any { it in q } && explicitMissed.none { it in q }) {
        return false
    }
    if (q in setOf("মানে", "মানে?", "মানে কী", "মানে কি", "কী?", "কি?", "কী", "কি", "আবার?", "পুনরায়?")) {
        return true
    }
    val keys = listOf(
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
        "क्या बोला", "कह रहे थे", "समझ नहीं", "फिर से बोलो", "दोबारा बोलो", "सुना नहीं"
    )
    return keys.any { it in q } || q.endsWith("কি বলছ") || q.endsWith("কী বলছ")
}

fun isHistoryRecallQuery(text: String): Boolean {
    if (isRepeatLastReplyQuery(text)) return true
    val q = text.lowercase().trim()
    val keys = listOf(
        "আগে কী বল", "আগে কি বল", "আগে কী কথা", "আগে কি কথা", "আগের কথা", "আগের কনভার",
        "আগের প্রশ্ন", "কী বলছিলাম", "কি বলছিলাম", "কী বলেছিলে", "কি বলেছিলে",
        "কী বলছিলে", "কি বলছিলে", "কী বলছিল", "কি বলছিল", "কী বলেছিল", "কি বলেছিল",
        "বলো কী বল", "বলো কি বল", "বলতো আগে", "আবার বলো",
        "মনে আছে", "রিপিট", "কথা হচ্ছিল", "earlier", "previous", "before", "conversation",
        "what did i", "what did you", "repeat", "history", "last message", "earlier talk",
        "पहले क्या", "पिछली बात", "क्या बोला", "याद है"
    )
    return keys.any { it in q }
}

fun loadLastAiReply(context: Context): String {
    return try {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_LAST_AI_REPLY, "") ?: ""
    } catch (_: Throwable) {
        ""
    }
}

fun saveLastAiReply(context: Context, reply: String) {
    try {
        val clean = reply.trim().take(400)
        if (clean.isEmpty()) return
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
            .putString(KEY_LAST_AI_REPLY, clean)
            .apply()
    } catch (_: Throwable) {
    }
}

fun loadChatHistory(context: Context): List<ChatTurn> {
    return try {
        val raw = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_CHAT_HISTORY_JSON, "[]") ?: "[]"
        val arr = JSONArray(raw)
        buildList {
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                val u = obj.optString("user", "").trim()
                val a = obj.optString("assistant", "").trim()
                if (u.isNotEmpty() && a.isNotEmpty()) add(ChatTurn(u, a))
            }
        }.takeLast(12)
    } catch (_: Throwable) {
        emptyList()
    }
}

fun saveChatHistory(context: Context, history: List<ChatTurn>) {
    try {
        val arr = JSONArray()
        for (turn in history.takeLast(12)) {
            arr.put(JSONObject().apply {
                put("user", turn.user.take(280))
                put("assistant", turn.assistant.take(360))
            })
        }
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
            .putString(KEY_CHAT_HISTORY_JSON, arr.toString())
            .apply()
    } catch (_: Throwable) {
    }
}

data class AiBrainState(
    val signedIn: Boolean = false,
    val userName: String = "",
    val userEmail: String = "",
    val languageCode: String = "en",
    val voiceId: String = "female_warm",
    val aiEnabled: Boolean = true,
    val lifetimeFreedBytes: Long = 0L,
    val sessionCount: Int = 0
)

fun loadAiBrainState(context: Context): AiBrainState {
    val p = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    return AiBrainState(
        signedIn = p.getBoolean(KEY_AI_SIGNED_IN, false),
        userName = p.getString(KEY_AI_USER_NAME, "") ?: "",
        userEmail = p.getString(KEY_AI_USER_EMAIL, "") ?: "",
        languageCode = p.getString(KEY_AI_LANG, "en") ?: "en",
        voiceId = p.getString(KEY_AI_VOICE, "female_warm") ?: "female_warm",
        aiEnabled = p.getBoolean(KEY_AI_ENABLED, true),
        lifetimeFreedBytes = p.getLong(KEY_AI_LIFETIME_FREED, 0L),
        sessionCount = p.getInt(KEY_AI_SESSIONS, 0)
    )
}

fun saveAiBrainState(context: Context, state: AiBrainState) {
    context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
        .putBoolean(KEY_AI_SIGNED_IN, state.signedIn)
        .putString(KEY_AI_USER_NAME, state.userName)
        .putString(KEY_AI_USER_EMAIL, state.userEmail)
        .putString(KEY_AI_LANG, state.languageCode)
        .putString(KEY_AI_VOICE, state.voiceId)
        .putBoolean(KEY_AI_ENABLED, state.aiEnabled)
        .putLong(KEY_AI_LIFETIME_FREED, state.lifetimeFreedBytes)
        .putInt(KEY_AI_SESSIONS, state.sessionCount)
        .apply()
}

data class VoicePersonaOption(val id: String, val label: String, val pitch: Float, val rate: Float)

fun cleanSpokenName(raw: String, email: String = ""): String {
    val src = if (raw.isNotBlank()) raw else email.substringBefore('@')
    val beforeAt = src.substringBefore('@')
    val tokens = beforeAt
        .replace(Regex("[0-9]+"), " ")
        .replace(Regex("[_.-]+"), " ")
        .trim()
        .split(Regex("\\s+"))
        .filter { it.isNotBlank() }
    if (tokens.isEmpty()) return ""
    return tokens.joinToString(" ") { t ->
        t.replaceFirstChar { ch -> if (ch.isLowerCase()) ch.titlecase() else ch.toString() }
    }
}

fun normalizeTtsPronunciation(text: String, langCode: String): String {
    val spokenApp = when (langCode) {
        "bn" -> "এসডি ফোন ক্লিনার"
        "hi" -> "एसडी फ़ोन क्लीनर"
        else -> "SD Phone Cleaner"
    }
    var out = text
        .replace(Regex("S\\.?D\\.?\\s*PHONE\\s+CLEANER", RegexOption.IGNORE_CASE), spokenApp)
        .replace(
            Regex("\\bS\\.D\\.(?=\\s|$|[.,!?—-])", RegexOption.IGNORE_CASE),
            when (langCode) {
                "bn", "hi" -> if (langCode == "bn") "এসডি" else "एसडी"
                else -> "SD"
            }
        )
    if (langCode == "bn") {
        out = out.replace(Regex("\\bSoumajit\\b", RegexOption.IGNORE_CASE), "সৌমজিৎ")
    } else if (langCode == "hi") {
        out = out.replace(Regex("\\bSoumajit\\b", RegexOption.IGNORE_CASE), "सौमजीत")
    }
    return out
}

val AI_VOICE_PERSONAS = listOf(
    VoicePersonaOption("female_warm", "Ananya (Female • Natural)", 1.00f, 1.10f),
    VoicePersonaOption("male_jarvis", "JARVIS Core (Male • Balanced)", 0.96f, 1.10f),
    VoicePersonaOption("female_crisp", "Nova AI (Female • Clear)", 1.02f, 1.12f),
    VoicePersonaOption("male_calm", "Aarav (Male • Steady)", 0.98f, 1.08f)
)

val AI_LANGUAGES = listOf(
    "en" to "English",
    "bn" to "বাংলা (Bengali)",
    "hi" to "हिन्दी (Hindi)",
    "ta" to "தமிழ் (Tamil)",
    "te" to "తెలుగు (Telugu)",
    "mr" to "मराठी (Marathi)",
    "es" to "Español (Spanish)",
    "ar" to "العربية (Arabic)",
    "fr" to "Français (French)",
    "de" to "Deutsch (German)",
    "pt" to "Português (Portuguese)",
    "ru" to "Русский (Russian)",
    "ja" to "日本語 (Japanese)",
    "ko" to "한국어 (Korean)",
    "zh" to "中文 (Chinese)",
    "it" to "Italiano (Italian)",
    "tr" to "Türkçe (Turkish)",
    "id" to "Bahasa Indonesia"
)

private const val VERSION_JSON_RAW_URL =
    "https://raw.githubusercontent.com/soumajit279-ux/S.D.-PHONE-CLEANER/main/version.json"
private const val GITHUB_LATEST_RELEASE_API =
    "https://api.github.com/repos/soumajit279-ux/S.D.-PHONE-CLEANER/releases/latest"

fun isLowRamPhone(context: Context): Boolean {
    return try {
        val am = context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager ?: return false
        val mi = ActivityManager.MemoryInfo()
        am.getMemoryInfo(mi)
        am.isLowRamDevice || mi.totalMem <= 1_800_000_000L
    } catch (_: Exception) {
        false
    }
}

fun loadPinnedTools(context: Context): List<ToolId> {
    val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    val raw = prefs.getString(KEY_PINNED_TOOLS, null)
    if (raw.isNullOrBlank()) return DEFAULT_PINNED_TOOLS
    val mapped = raw.split(",").mapNotNull { k -> ToolId.entries.firstOrNull { it.key == k } }
    return if (mapped.isEmpty()) DEFAULT_PINNED_TOOLS else mapped
}

fun savePinnedTools(context: Context, tools: List<ToolId>) {
    context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        .edit()
        .putString(KEY_PINNED_TOOLS, tools.joinToString(",") { it.key })
        .apply()
}

fun loadProtectedUpiApps(context: Context): Set<String> {
    val defaults = setOf(
        "in.amazon.mShop.android.shopping",
        "com.google.android.apps.nbu.paisa.user",
        "com.phonepe.app",
        "net.one97.paytm",
        "com.bharatpe.app",
        "in.org.npci.upiapp"
    )
    val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    return prefs.getStringSet(KEY_PROTECTED_UPI, defaults) ?: defaults
}

fun saveProtectedUpiApps(context: Context, pkgs: Set<String>) {
    context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        .edit()
        .putStringSet(KEY_PROTECTED_UPI, pkgs)
        .apply()
}

fun loadVaultPin(context: Context): String {
    return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).getString(KEY_APP_PIN, "") ?: ""
}

fun saveVaultPin(context: Context, pin: String) {
    context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit().putString(KEY_APP_PIN, pin).apply()
}

data class MedicalCardData(
    val name: String,
    val bloodGroup: String,
    val emergencyContact: String,
    val notes: String
)

fun loadMedicalCard(context: Context): MedicalCardData {
    val p = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    return MedicalCardData(
        name = p.getString(KEY_MED_NAME, "") ?: "",
        bloodGroup = p.getString(KEY_MED_BLOOD, "") ?: "",
        emergencyContact = p.getString(KEY_MED_CONTACT, "") ?: "",
        notes = p.getString(KEY_MED_NOTES, "") ?: ""
    )
}

fun saveMedicalCard(context: Context, data: MedicalCardData) {
    context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).edit()
        .putString(KEY_MED_NAME, data.name)
        .putString(KEY_MED_BLOOD, data.bloodGroup)
        .putString(KEY_MED_CONTACT, data.emergencyContact)
        .putString(KEY_MED_NOTES, data.notes)
        .apply()
}

fun hasUsageStatsPermission(context: Context): Boolean {
    return try {
        val appOps = context.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
        val mode = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            appOps.unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName)
        } else {
            @Suppress("DEPRECATION")
            appOps.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), context.packageName)
        }
        mode == AppOpsManager.MODE_ALLOWED
    } catch (_: Exception) {
        false
    }
}

fun openSystemSettings(context: Context, vararg actions: String) {
    for (act in actions) {
        try {
            val intent = Intent(act).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
            return
        } catch (_: Exception) {
        }
    }
    try {
        context.startActivity(Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    } catch (_: Exception) {
    }
}

fun openAppDetailsSettings(context: Context, pkg: String) {
    try {
        val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS).apply {
            data = Uri.fromParts("package", pkg, null)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(intent)
    } catch (_: Exception) {
    }
}

fun launchPackageSafely(context: Context, pkg: String): Boolean {
    return try {
        val intent = context.packageManager.getLaunchIntentForPackage(pkg) ?: return false
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        context.startActivity(intent)
        true
    } catch (_: Exception) {
        false
    }
}

fun requestUninstallApp(context: Context, pkg: String) {
    try {
        val intent = Intent(Intent.ACTION_DELETE).apply {
            data = Uri.parse("package:$pkg")
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        context.startActivity(intent)
    } catch (_: Exception) {
        openAppDetailsSettings(context, pkg)
    }
}

fun readDeviceSpace(context: Context): DeviceSpaceInfo {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        try {
            val ssm = context.getSystemService(StorageStatsManager::class.java)
            if (ssm != null) {
                val total = ssm.getTotalBytes(StorageManager.UUID_DEFAULT)
                val free = ssm.getFreeBytes(StorageManager.UUID_DEFAULT)
                if (total > 0L) {
                    return DeviceSpaceInfo(totalBytes = total, freeBytes = free, usedBytes = (total - free).coerceAtLeast(0L))
                }
            }
        } catch (_: Exception) {
        }
    }
    return try {
        val stat = StatFs(Environment.getDataDirectory().path)
        val total = stat.totalBytes
        val free = stat.availableBytes
        DeviceSpaceInfo(totalBytes = total, freeBytes = free, usedBytes = (total - free).coerceAtLeast(0L))
    } catch (_: Exception) {
        DeviceSpaceInfo(0L, 0L, 0L)
    }
}

fun readRamInfo(context: Context): RamInfo {
    return try {
        val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        val mi = ActivityManager.MemoryInfo()
        am.getMemoryInfo(mi)
        RamInfo(
            totalBytes = mi.totalMem,
            availBytes = mi.availMem,
            usedBytes = (mi.totalMem - mi.availMem).coerceAtLeast(0L)
        )
    } catch (_: Exception) {
        RamInfo(0L, 0L, 0L)
    }
}

private fun readSysfsInt(vararg paths: String): Int? {
    for (p in paths) {
        try {
            val txt = File(p).readText().trim()
            val v = txt.toLongOrNull() ?: continue
            if (v > 0L) return if (v > 50_000L) (v / 1000L).toInt() else v.toInt()
        } catch (_: Exception) {
        }
    }
    return null
}

private fun readDesignCapacityMah(context: Context): Int {
    val sysDesign = readSysfsInt(
        "/sys/class/power_supply/battery/charge_full_design",
        "/sys/class/power_supply/bms/charge_full_design"
    )
    if (sysDesign != null && sysDesign in 1000..15000) return sysDesign
    return try {
        val cls = Class.forName("com.android.internal.os.PowerProfile")
        val instance = cls.getConstructor(Context::class.java).newInstance(context)
        val cap = (cls.getMethod("getBatteryCapacity").invoke(instance) as? Double) ?: 0.0
        cap.toInt().coerceAtLeast(0)
    } catch (_: Exception) {
        0
    }
}

fun readBatteryDetails(context: Context): BatteryDetails {
    val intent = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
    val level = intent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
    val scale = intent?.getIntExtra(BatteryManager.EXTRA_SCALE, 100) ?: 100
    val pct = if (level >= 0 && scale > 0) (level * 100) / scale else 0
    val healthCode = intent?.getIntExtra(BatteryManager.EXTRA_HEALTH, BatteryManager.BATTERY_HEALTH_UNKNOWN) ?: 0
    val healthStr = when (healthCode) {
        BatteryManager.BATTERY_HEALTH_GOOD -> "Good"
        BatteryManager.BATTERY_HEALTH_OVERHEAT -> "Overheating"
        BatteryManager.BATTERY_HEALTH_DEAD -> "Weak / Replace"
        BatteryManager.BATTERY_HEALTH_OVER_VOLTAGE -> "Over Voltage"
        BatteryManager.BATTERY_HEALTH_COLD -> "Cold"
        else -> "Normal"
    }
    val tempTenths = intent?.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 0) ?: 0
    val voltage = intent?.getIntExtra(BatteryManager.EXTRA_VOLTAGE, 0) ?: 0
    val statusCode = intent?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
    val statusStr = when (statusCode) {
        BatteryManager.BATTERY_STATUS_CHARGING -> "Charging"
        BatteryManager.BATTERY_STATUS_FULL -> "Full"
        BatteryManager.BATTERY_STATUS_DISCHARGING -> "Discharging"
        else -> "Not Charging"
    }
    val pluggedCode = intent?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0
    val pluggedStr = when (pluggedCode) {
        BatteryManager.BATTERY_PLUGGED_AC -> "AC Fast/Wall"
        BatteryManager.BATTERY_PLUGGED_USB -> "USB Cable"
        BatteryManager.BATTERY_PLUGGED_WIRELESS -> "Wireless"
        else -> "Battery Power"
    }
    val tech = intent?.getStringExtra(BatteryManager.EXTRA_TECHNOLOGY) ?: "Li-ion"

    val bm = context.getSystemService(Context.BATTERY_SERVICE) as? BatteryManager
    val designMah = readDesignCapacityMah(context)
    var chargeNowMah = 0
    var currentNowMa = 0
    if (bm != null) {
        val rawCharge = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CHARGE_COUNTER)
        if (rawCharge > 0 && rawCharge != Int.MIN_VALUE) {
            chargeNowMah = if (rawCharge > 50_000) rawCharge / 1000 else rawCharge
        }
        val rawCur = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CURRENT_NOW)
        if (rawCur != Int.MIN_VALUE) {
            currentNowMa = if (kotlin.math.abs(rawCur) > 10_000) rawCur / 1000 else rawCur
        }
    }

    val sysFull = readSysfsInt(
        "/sys/class/power_supply/battery/charge_full",
        "/sys/class/power_supply/bms/charge_full"
    )
    val estimatedFull = when {
        sysFull != null && sysFull in 800..15000 -> sysFull
        chargeNowMah > 200 && pct >= 5 -> ((chargeNowMah.toLong() * 100L) / pct).toInt().coerceIn(800, 15000)
        designMah > 0 -> designMah
        else -> 0
    }
    val healthPct = when {
        designMah > 0 && estimatedFull > 0 -> ((estimatedFull.toFloat() / designMah.toFloat()) * 100f).toInt().coerceIn(30, 100)
        healthCode == BatteryManager.BATTERY_HEALTH_DEAD -> 55
        healthCode == BatteryManager.BATTERY_HEALTH_GOOD -> 100
        else -> 90
    }
    val cycles = if (Build.VERSION.SDK_INT >= 34) {
        val c = intent?.getIntExtra(BatteryManager.EXTRA_CYCLE_COUNT, -1) ?: -1
        if (c >= 0) c else (readSysfsInt("/sys/class/power_supply/battery/cycle_count") ?: -1)
    } else {
        readSysfsInt("/sys/class/power_supply/battery/cycle_count") ?: -1
    }

    return BatteryDetails(
        levelPct = pct,
        healthLabel = healthStr,
        tempC = tempTenths / 10f,
        voltageMv = voltage,
        statusLabel = statusStr,
        pluggedLabel = pluggedStr,
        technology = tech,
        designCapacityMah = designMah,
        effectiveCapacityMah = estimatedFull,
        currentChargeMah = chargeNowMah,
        healthPct = healthPct,
        cycleCount = cycles,
        currentNowMa = currentNowMa
    )
}

suspend fun readNetworkUsage(context: Context): NetworkUsageSummary = withContext(Dispatchers.IO) {
    val perm = hasUsageStatsPermission(context)
    val sessionBytes = (TrafficStats.getTotalRxBytes().coerceAtLeast(0L) + TrafficStats.getTotalTxBytes().coerceAtLeast(0L))
    var wifiMonth = 0L
    var mobileMonth = 0L
    val dailyPoints = mutableListOf<Float>()

    if (perm) {
        try {
            val nsm = context.getSystemService(Context.NETWORK_STATS_SERVICE) as NetworkStatsManager
            val cal = Calendar.getInstance()
            val end = cal.timeInMillis
            cal.set(Calendar.DAY_OF_MONTH, 1)
            cal.set(Calendar.HOUR_OF_DAY, 0)
            cal.set(Calendar.MINUTE, 0)
            val start = cal.timeInMillis

            val wifiBucket = nsm.querySummaryForDevice(ConnectivityManager.TYPE_WIFI, null, start, end)
            wifiMonth = wifiBucket.rxBytes + wifiBucket.txBytes

            val mobBucket = nsm.querySummaryForDevice(ConnectivityManager.TYPE_MOBILE, null, start, end)
            mobileMonth = mobBucket.rxBytes + mobBucket.txBytes

            // Sample last 14 days activity curve
            val dayMs = 24L * 3600L * 1000L
            for (d in 13 downTo 0) {
                val dEnd = end - d * dayMs
                val dStart = dEnd - dayMs
                val wB = nsm.querySummaryForDevice(ConnectivityManager.TYPE_WIFI, null, dStart, dEnd)
                val mB = nsm.querySummaryForDevice(ConnectivityManager.TYPE_MOBILE, null, dStart, dEnd)
                val totalDayMb = ((wB.rxBytes + wB.txBytes + mB.rxBytes + mB.txBytes) / (1024f * 1024f)).coerceAtLeast(0f)
                dailyPoints.add(totalDayMb)
            }
        } catch (_: Exception) {
        }
    }
    NetworkUsageSummary(perm, wifiMonth, mobileMonth, sessionBytes, dailyPoints)
}

suspend fun scanInstalledApps(
    context: Context,
    includeSystemDetails: Boolean = false
): List<InstalledAppInfo> = withContext(Dispatchers.IO) {
    val pm = context.packageManager
    val out = mutableListOf<InstalledAppInfo>()
    val usageOk = hasUsageStatsPermission(context)
    val ssm = if (usageOk) context.getSystemService(StorageStatsManager::class.java) else null

    val resolvedPkgs = HashSet<String>()
    val launcherIntent = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
    val resolveList = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        pm.queryIntentActivities(launcherIntent, PackageManager.ResolveInfoFlags.of(PackageManager.MATCH_ALL.toLong()))
    } else {
        @Suppress("DEPRECATION")
        pm.queryIntentActivities(launcherIntent, 0)
    }
    resolveList.forEach { resolvedPkgs.add(it.activityInfo.packageName) }

    val installed = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        pm.getInstalledApplications(PackageManager.ApplicationInfoFlags.of(0))
    } else {
        @Suppress("DEPRECATION")
        pm.getInstalledApplications(0)
    }
    val appInfoMap = HashMap<String, ApplicationInfo>(installed.size)
    installed.forEach {
        appInfoMap[it.packageName] = it
        resolvedPkgs.add(it.packageName)
    }

    val riskyPerms = setOf(
        "android.permission.SYSTEM_ALERT_WINDOW" to "Screen Overlay",
        "android.permission.REQUEST_INSTALL_PACKAGES" to "Install APKs",
        "android.permission.READ_SMS" to "Read SMS",
        "android.permission.RECEIVE_SMS" to "Intercept SMS",
        "android.permission.ACCESS_FINE_LOCATION" to "Precise Location",
        "android.permission.CAMERA" to "Camera",
        "android.permission.RECORD_AUDIO" to "Microphone"
    )
    val officialStores = setOf(
        "com.android.vending",
        "com.heytap.market",
        "com.heytap.appplatform",
        "com.oppo.market",
        "com.coloros.appmarket",
        "com.coloros.appstore",
        "com.oplus.appdetail",
        "com.oneplus.appstore",
        "com.xiaomi.market",
        "com.xiaomi.mipicks",
        "com.miui.packageinstaller",
        "com.sec.android.app.samsungapps",
        "com.vivo.appstore",
        "com.huawei.appmarket",
        "com.amazon.venezia"
    )
    val oemBuiltinPrefixes = listOf(
        "com.coloros.",
        "com.oplus.",
        "com.oppo.",
        "com.heytap.",
        "com.nearme.",
        "com.realme.",
        "com.oneplus.",
        "com.miui.",
        "com.xiaomi.",
        "com.samsung.android.",
        "com.google.android.",
        "com.android."
    )
    val sysPartitionPrefixes = listOf(
        "/system/",
        "/vendor/",
        "/product/",
        "/system_ext/",
        "/odm/",
        "/my_product/",
        "/my_heytap/",
        "/my_stock/",
        "/my_preload/",
        "/apex/"
    )

    for (pkg in resolvedPkgs) {
        if (pkg == context.packageName) continue
        try {
            val appInfo = appInfoMap[pkg] ?: if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                pm.getApplicationInfo(pkg, PackageManager.ApplicationInfoFlags.of(0))
            } else {
                @Suppress("DEPRECATION")
                pm.getApplicationInfo(pkg, 0)
            }
            val srcDir = appInfo.sourceDir.orEmpty()
            val hasSysFlag = (appInfo.flags and ApplicationInfo.FLAG_SYSTEM) != 0 ||
                (appInfo.flags and ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0
            val inSysPartition = sysPartitionPrefixes.any { srcDir.startsWith(it) }
            val isOemPkg = oemBuiltinPrefixes.any { pkg.startsWith(it) }
            val isSys = hasSysFlag || inSysPartition || isOemPkg
            val label = pm.getApplicationLabel(appInfo)?.toString() ?: pkg

            val installerPkg = if (isSys && !includeSystemDetails) {
                null
            } else {
                try {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        pm.getInstallSourceInfo(pkg).installingPackageName
                    } else {
                        @Suppress("DEPRECATION")
                        pm.getInstallerPackageName(pkg)
                    }
                } catch (_: Exception) {
                    null
                }
            }

            val sourceLabel = when {
                isSys -> "System"
                installerPkg == "com.android.vending" -> "Play Store"
                installerPkg in officialStores -> "Official Store"
                installerPkg.isNullOrBlank() -> "Sideloaded / Unknown"
                else -> "Official / $installerPkg"
            }

            var sizeBytes = try {
                File(appInfo.sourceDir).length()
            } catch (_: Exception) {
                0L
            }
            if (ssm != null && (!isSys || includeSystemDetails)) {
                try {
                    val st = ssm.queryStatsForPackage(StorageManager.UUID_DEFAULT, pkg, Process.myUserHandle())
                    sizeBytes = st.appBytes + st.dataBytes + st.cacheBytes
                } catch (_: Exception) {
                }
            }

            val pkgPerms = if (isSys && !includeSystemDetails) {
                emptySet()
            } else {
                try {
                    val pi = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                        pm.getPackageInfo(pkg, PackageManager.PackageInfoFlags.of(PackageManager.GET_PERMISSIONS.toLong()))
                    } else {
                        @Suppress("DEPRECATION")
                        pm.getPackageInfo(pkg, PackageManager.GET_PERMISSIONS)
                    }
                    pi.requestedPermissions?.toSet() ?: emptySet()
                } catch (_: Exception) {
                    emptySet()
                }
            }

            val foundSensitive = riskyPerms.filter { it.first in pkgPerms }.map { it.second }
            val reasons = mutableListOf<String>()
            var risk = 0
            val isVerifiedStore = isSys || sourceLabel == "Play Store" || sourceLabel == "Official Store"
            if (!isVerifiedStore && sourceLabel == "Sideloaded / Unknown") {
                reasons.add("Installed outside Google Play Store")
                risk = 1
                if ("Screen Overlay" in foundSensitive && ("Read SMS" in foundSensitive || "Intercept SMS" in foundSensitive)) {
                    reasons.add("Unverified APK with SMS + Screen Overlay")
                    risk = 2
                } else if ("Install APKs" in foundSensitive) {
                    reasons.add("Unknown source with APK install permission")
                    risk = 2
                }
            }

            out.add(
                InstalledAppInfo(
                    packageName = pkg,
                    appName = label,
                    isSystem = isSys,
                    isEnabled = appInfo.enabled,
                    installerSource = sourceLabel,
                    approxSizeBytes = sizeBytes,
                    riskScore = risk,
                    riskReasons = reasons,
                    sensitivePermissions = foundSensitive
                )
            )
        } catch (_: Exception) {
        }
    }
    out.sortedWith(compareByDescending<InstalledAppInfo> { !it.isSystem }.thenByDescending { it.approxSizeBytes })
}

fun detectSocialSource(name: String, relPath: String): String {
    val combined = "$name $relPath".lowercase()
    return when {
        "whatsapp" in combined || "-wa" in combined || "wa0" in combined -> "WhatsApp"
        "messenger" in combined || "orca" in combined -> "Messenger"
        "instagram" in combined || "insta" in combined -> "Instagram"
        "facebook" in combined || "/fb" in combined || "fb_img" in combined -> "Facebook"
        else -> ""
    }
}

fun classifyName(name: String): String {
    val ext = name.substringAfterLast('.', "").lowercase()
    return when (ext) {
        "jpg", "jpeg", "png", "webp", "heic", "heif", "gif", "bmp" -> "Photos"
        "mp4", "mkv", "mov", "avi", "3gp", "webm", "m4v" -> "Videos"
        "apk", "xapk", "apks" -> "APKs"
        "mp3", "wav", "m4a", "aac", "ogg", "flac", "opus" -> "Audio"
        else -> "Files & Docs"
    }
}

fun formatBytes(b: Long): String {
    if (b < 1024) return "$b B"
    val kb = b / 1024.0
    if (kb < 1024) return "%.1f KB".format(kb)
    val mb = kb / 1024.0
    if (mb < 1024) return "%.2f MB".format(mb)
    val gb = mb / 1024.0
    return "%.2f GB".format(gb)
}

fun formatHardwareTotalStorage(totalBytes: Long): String {
    if (totalBytes <= 0L) return "0 GB"
    val decimalGb = totalBytes / 1_000_000_000.0
    val tiers = listOf(16, 32, 64, 128, 256, 512, 1024)
    val matched = tiers.firstOrNull { t -> decimalGb >= t * 0.68 && decimalGb <= t * 1.06 }
    return when {
        matched == 1024 -> "1 TB"
        matched != null -> "$matched GB"
        else -> "%.0f GB".format(decimalGb)
    }
}

fun rebuildDupGroupsAfterDelete(groups: List<DuplicateGroup>, deleted: Set<Uri>): List<DuplicateGroup> {
    return groups.mapNotNull { g ->
        val remaining = g.items.filterNot { it.uri in deleted }
        if (remaining.size >= 2) g.copy(items = remaining) else null
    }
}

suspend fun scanMediaStore(context: Context): List<PhoneItem> = withContext(Dispatchers.IO) {
    val out = mutableListOf<PhoneItem>()
    val seen = HashSet<String>()
    val collections = listOf(
        MediaStore.Images.Media.EXTERNAL_CONTENT_URI to "Photos",
        MediaStore.Video.Media.EXTERNAL_CONTENT_URI to "Videos",
        MediaStore.Audio.Media.EXTERNAL_CONTENT_URI to "Audio"
    )
    val relColName = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) MediaStore.MediaColumns.RELATIVE_PATH else null
    val baseProj = if (relColName != null) {
        arrayOf(
            MediaStore.MediaColumns._ID,
            MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.SIZE,
            MediaStore.MediaColumns.DATE_MODIFIED,
            relColName
        )
    } else {
        arrayOf(
            MediaStore.MediaColumns._ID,
            MediaStore.MediaColumns.DISPLAY_NAME,
            MediaStore.MediaColumns.SIZE,
            MediaStore.MediaColumns.DATE_MODIFIED
        )
    }

    for ((uri, cat) in collections) {
        try {
            val cursor = try {
                context.contentResolver.query(uri, baseProj, null, null, "${MediaStore.MediaColumns.SIZE} DESC")
            } catch (_: Throwable) {
                null
            } ?: context.contentResolver.query(uri, baseProj, null, null, null)
            cursor?.use { c ->
                val idCol = c.getColumnIndex(MediaStore.MediaColumns._ID)
                val nameCol = c.getColumnIndex(MediaStore.MediaColumns.DISPLAY_NAME)
                val sizeCol = c.getColumnIndex(MediaStore.MediaColumns.SIZE)
                val modCol = c.getColumnIndex(MediaStore.MediaColumns.DATE_MODIFIED)
                val relCol = if (relColName != null) c.getColumnIndex(relColName) else -1
                if (idCol < 0 || nameCol < 0 || sizeCol < 0) return@use
                while (c.moveToNext()) {
                    val itemUri = ContentUris.withAppendedId(uri, c.getLong(idCol))
                    if (seen.add(itemUri.toString())) {
                        val name = c.getString(nameCol) ?: "file"
                        val rel = if (relCol >= 0) (c.getString(relCol) ?: "") else ""
                        val modSec = if (modCol >= 0) c.getLong(modCol) else 0L
                        out.add(
                            PhoneItem(
                                uri = itemUri,
                                name = name,
                                category = cat,
                                sizeBytes = c.getLong(sizeCol),
                                modifiedSec = modSec,
                                relPath = rel,
                                socialSource = detectSocialSource(name, rel)
                            )
                        )
                    }
                }
            }
        } catch (_: Exception) {
        }
    }
    try {
        val filesUri = MediaStore.Files.getContentUri("external")
        val fCursor = try {
            context.contentResolver.query(filesUri, baseProj, "${MediaStore.MediaColumns.SIZE} > 0", null, "${MediaStore.MediaColumns.SIZE} DESC")
        } catch (_: Throwable) {
            null
        } ?: context.contentResolver.query(filesUri, baseProj, null, null, null)
        fCursor?.use { c ->
            val idCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns._ID)
            val nameCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DISPLAY_NAME)
            val sizeCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.SIZE)
            val modCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DATE_MODIFIED)
            val relCol = if (relColName != null) c.getColumnIndex(relColName) else -1
            var count = 0
            while (c.moveToNext() && count < 1500) {
                val name = c.getString(nameCol) ?: continue
                val cat = classifyName(name)
                if (cat == "APKs" || cat == "Files & Docs") {
                    val itemUri = ContentUris.withAppendedId(filesUri, c.getLong(idCol))
                    if (seen.add(itemUri.toString())) {
                        val rel = if (relCol >= 0) (c.getString(relCol) ?: "") else ""
                        out.add(
                            PhoneItem(
                                uri = itemUri,
                                name = name,
                                category = cat,
                                sizeBytes = c.getLong(sizeCol),
                                modifiedSec = c.getLong(modCol),
                                relPath = rel,
                                socialSource = detectSocialSource(name, rel)
                            )
                        )
                        count++
                    }
                }
            }
        }
    } catch (_: Exception) {
    }
    out
}

private fun computeDHash64(context: Context, uri: Uri): Long? {
    var bmp: Bitmap? = null
    var scaled: Bitmap? = null
    return try {
        bmp = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            context.contentResolver.loadThumbnail(uri, Size(64, 64), null)
        } else {
            context.contentResolver.openInputStream(uri)?.use { stream ->
                val opts = BitmapFactory.Options().apply {
                    inSampleSize = 12
                    inPreferredConfig = Bitmap.Config.RGB_565
                }
                BitmapFactory.decodeStream(stream, null, opts)
            }
        } ?: return null
        scaled = Bitmap.createScaledBitmap(bmp, 9, 8, true)
        var hash = 0L
        var bit = 0
        for (y in 0 until 8) {
            for (x in 0 until 8) {
                val p1 = scaled.getPixel(x, y)
                val p2 = scaled.getPixel(x + 1, y)
                val l1 = ((p1 shr 16) and 0xFF) * 30 + ((p1 shr 8) and 0xFF) * 59 + (p1 and 0xFF) * 11
                val l2 = ((p2 shr 16) and 0xFF) * 30 + ((p2 shr 8) and 0xFF) * 59 + (p2 and 0xFF) * 11
                if (l1 > l2) hash = hash or (1L shl bit)
                bit++
            }
        }
        hash
    } catch (_: Exception) {
        null
    } finally {
        try { if (scaled != null && scaled != bmp) scaled.recycle() } catch (_: Exception) {}
        try { bmp?.recycle() } catch (_: Exception) {}
    }
}

suspend fun findAllDuplicates(context: Context, items: List<PhoneItem>): List<DuplicateGroup> =
    withContext(Dispatchers.IO) {
        val lowRam = isLowRamPhone(context)
        val result = mutableListOf<DuplicateGroup>()
        val exactMatched = HashSet<String>()

        val bySize = items.filter { it.sizeBytes > 0 }.groupBy { it.sizeBytes }.values.filter { it.size >= 2 }
        val byHash = mutableMapOf<String, MutableList<PhoneItem>>()
        val readBuf = ByteArray(if (lowRam) 16384 else 32768)
        for (grp in bySize) {
            for (item in grp) {
                try {
                    val digest = MessageDigest.getInstance("SHA-256")
                    context.contentResolver.openInputStream(item.uri)?.use { stream ->
                        var read: Int
                        while (stream.read(readBuf).also { read = it } != -1) {
                            digest.update(readBuf, 0, read)
                        }
                    }
                    val hex = digest.digest().joinToString("") { "%02x".format(it) }
                    byHash.getOrPut(hex) { mutableListOf() }.add(item)
                } catch (_: Exception) {
                }
            }
        }
        var idx = 1
        for (grp in byHash.values) {
            if (grp.size >= 2) {
                val ordered = grp.sortedWith(compareByDescending<PhoneItem> { it.sizeBytes }.thenByDescending { it.modifiedSec })
                result.add(DuplicateGroup("exact-$idx", "Exact Match 100%", ordered))
                idx++
                ordered.drop(1).forEach { exactMatched.add(it.uri.toString()) }
            }
        }

        val photoLimit = if (lowRam) 120 else 250
        val photoPool = items.filter { it.category == "Photos" && it.uri.toString() !in exactMatched }.take(photoLimit)
        val dhashed = photoPool.mapNotNull { p -> computeDHash64(context, p.uri)?.let { p to it } }
        val visited = HashSet<Int>()
        var simIdx = 1
        for (i in dhashed.indices) {
            if (i in visited) continue
            val (p1, h1) = dhashed[i]
            val cluster = mutableListOf(p1)
            for (j in i + 1 until dhashed.size) {
                if (j in visited) continue
                val (p2, h2) = dhashed[j]
                val dist = java.lang.Long.bitCount(h1 xor h2)
                if (dist <= 5) {
                    visited.add(j)
                    cluster.add(p2)
                }
            }
            if (cluster.size >= 2) {
                visited.add(i)
                val ordered = cluster.sortedWith(compareByDescending<PhoneItem> { it.sizeBytes }.thenByDescending { it.modifiedSec })
                result.add(DuplicateGroup("sim-$simIdx", "Similar Photo", ordered))
                simIdx++
            }
        }

        result.sortedByDescending { it.reclaimableBytes }
    }

private fun compareSemverStrings(remoteVer: String, localVer: String): Int {
    val a = remoteVer.trim().removePrefix("v").split(".").map { it.toIntOrNull() ?: 0 }
    val b = localVer.trim().removePrefix("v").split(".").map { it.toIntOrNull() ?: 0 }
    val n = maxOf(a.size, b.size)
    for (i in 0 until n) {
        val av = a.getOrElse(i) { 0 }
        val bv = b.getOrElse(i) { 0 }
        if (av != bv) return av.compareTo(bv)
    }
    return 0
}

suspend fun checkLatestRelease(
    currentBuild: Int,
    currentVersion: String = "0.0.0",
    currentVersionCode: Int = 0
): UpdateInfo? = withContext(Dispatchers.IO) {
    // 1. Primary: Cache-busted version.json on raw.githubusercontent.com (zero REST API rate limit)
    try {
        val rawConn = (URL("$VERSION_JSON_RAW_URL?cb=${System.currentTimeMillis()}").openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 5000
            readTimeout = 5000
            useCaches = false
            setRequestProperty("Cache-Control", "no-cache, no-store")
            setRequestProperty("Pragma", "no-cache")
            setRequestProperty("User-Agent", "SD-PHONE-CLEANER")
        }
        if (rawConn.responseCode == 200) {
            val vJson = JSONObject(rawConn.inputStream.bufferedReader().use { it.readText() })
            val remoteBuild = vJson.optInt("android_build", 0)
            val remoteVer = vJson.optString("android_version", vJson.optString("version", "")).trim()
            val remoteCode = vJson.optInt("version_code", 0)
            val apkUrl = vJson.optString("apk_url", "")
            val hasNewVer = remoteVer.isNotBlank() && compareSemverStrings(remoteVer, currentVersion) > 0
            val hasNewCode = remoteCode > 0 && currentVersionCode > 0 && remoteCode > currentVersionCode
            val hasNewBuild = remoteBuild > currentBuild
            if ((hasNewVer || hasNewCode || hasNewBuild) && apkUrl.isNotBlank()) {
                return@withContext UpdateInfo(
                    latestBuild = maxOf(remoteBuild, currentBuild + 1),
                    title = vJson.optString("title", "S.D.PHONE CLEANER Update"),
                    downloadUrl = apkUrl
                )
            }
            if (!hasNewVer && !hasNewCode && remoteBuild in 1..currentBuild) {
                return@withContext null
            }
        }
    } catch (_: Exception) {
    }

    // 2. Fallback: GitHub Releases API
    try {
        val conn = (URL(GITHUB_LATEST_RELEASE_API).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 5000
            readTimeout = 5000
            setRequestProperty("Accept", "application/vnd.github+json")
            setRequestProperty("User-Agent", "SD-PHONE-CLEANER")
        }
        if (conn.responseCode != 200) return@withContext null
        val json = JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
        val body = json.optString("body", "")
        val match = Regex("BUILD:(\\d+)").find(body)
        val remoteBuild = match?.groupValues?.getOrNull(1)?.toIntOrNull() ?: return@withContext null
        if (remoteBuild <= currentBuild) return@withContext null

        val assets = json.optJSONArray("assets") ?: return@withContext null
        var apkUrl: String? = null
        for (i in 0 until assets.length()) {
            val asset = assets.getJSONObject(i)
            val name = asset.optString("name", "")
            if (name.endsWith(".apk", ignoreCase = true)) {
                apkUrl = asset.optString("browser_download_url", "")
                break
            }
        }
        if (apkUrl.isNullOrBlank()) return@withContext null
        UpdateInfo(
            latestBuild = remoteBuild,
            title = json.optString("name", "S.D.PHONE CLEANER Update"),
            downloadUrl = apkUrl
        )
    } catch (_: Exception) {
        null
    }
}

private fun isValidDownloadedApk(file: File): Boolean {
    if (!file.exists() || file.length() < 5_000_000L) return false
    return try {
        val magic = ByteArray(2)
        FileInputStream(file).use { it.read(magic) }
        magic[0].toInt() == 0x50 && magic[1].toInt() == 0x4B
    } catch (_: Throwable) {
        false
    }
}

private suspend fun resolveDirectApkUrl(startUrl: String): String {
    var curUrl = startUrl
    var hops = 0
    while (hops < 6) {
        val c = (URL(curUrl).openConnection() as HttpURLConnection).apply {
            instanceFollowRedirects = false
            requestMethod = "GET"
            connectTimeout = 15000
            readTimeout = 20000
            useCaches = false
            setRequestProperty("User-Agent", "SD-PHONE-CLEANER")
        }
        val code = c.responseCode
        if (code in 300..399) {
            val loc = c.getHeaderField("Location")
            c.disconnect()
            if (loc.isNullOrBlank()) break
            curUrl = URL(URL(curUrl), loc).toString()
            hops++
        } else {
            c.disconnect()
            break
        }
    }
    return curUrl
}

suspend fun downloadApkUpdateFile(
    context: Context,
    url: String,
    onProgress: (Int) -> Unit
): File? = withContext(Dispatchers.IO) {
    // 1. Primary path: Android OS DownloadManager (survives background/minimized app + shows system status progress)
    try {
        val dm = context.getSystemService(Context.DOWNLOAD_SERVICE) as? DownloadManager
        val extDir = context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
        if (dm != null && extDir != null) {
            extDir.mkdirs()
            val dmFile = File(extDir, "SD_PHONE_CLEANER_update.apk")
            if (dmFile.exists()) dmFile.delete()
            val resolvedUrl = resolveDirectApkUrl(url)
            val req = DownloadManager.Request(Uri.parse(resolvedUrl)).apply {
                setTitle("S.D.PHONE CLEANER Update")
                setDescription("Downloading verified APK update...")
                setMimeType("application/vnd.android.package-archive")
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                setAllowedOverMetered(true)
                setAllowedOverRoaming(true)
                addRequestHeader("User-Agent", "SD-PHONE-CLEANER")
                setDestinationInExternalFilesDir(context, Environment.DIRECTORY_DOWNLOADS, "SD_PHONE_CLEANER_update.apk")
            }
            val downloadId = dm.enqueue(req)
            val deadline = System.currentTimeMillis() + 240_000L
            var lastPct = -1
            while (System.currentTimeMillis() < deadline) {
                val cursor = dm.query(DownloadManager.Query().setFilterById(downloadId))
                var status = DownloadManager.STATUS_PENDING
                var downloaded = 0L
                var total = 0L
                cursor?.use { c ->
                    if (c.moveToFirst()) {
                        val stIdx = c.getColumnIndex(DownloadManager.COLUMN_STATUS)
                        val dlIdx = c.getColumnIndex(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR)
                        val totIdx = c.getColumnIndex(DownloadManager.COLUMN_TOTAL_SIZE_BYTES)
                        if (stIdx >= 0) status = c.getInt(stIdx)
                        if (dlIdx >= 0) downloaded = c.getLong(dlIdx)
                        if (totIdx >= 0) total = c.getLong(totIdx)
                    }
                }
                if (total > 0L) {
                    val pct = ((downloaded * 100L) / total).toInt().coerceIn(0, 100)
                    if (pct != lastPct) {
                        lastPct = pct
                        withContext(Dispatchers.Main) { onProgress(pct) }
                    }
                }
                if (status == DownloadManager.STATUS_SUCCESSFUL) {
                    withContext(Dispatchers.Main) { onProgress(100) }
                    if (isValidDownloadedApk(dmFile)) {
                        return@withContext dmFile
                    }
                    dmFile.delete()
                    break
                }
                if (status == DownloadManager.STATUS_FAILED) {
                    dm.remove(downloadId)
                    break
                }
                delay(350)
            }
        }
    } catch (_: Throwable) {
    }

    // 2. Resilient fallback: direct streaming HttpURLConnection to FileProvider path
    try {
        var curUrl = url
        var conn: HttpURLConnection? = null
        var hops = 0
        while (hops < 6) {
            val c = (URL(curUrl).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = false
                requestMethod = "GET"
                connectTimeout = 15000
                readTimeout = 45000
                useCaches = false
                setRequestProperty("User-Agent", "SD-PHONE-CLEANER")
            }
            val code = c.responseCode
            if (code in 300..399) {
                val loc = c.getHeaderField("Location")
                c.disconnect()
                if (loc.isNullOrBlank()) return@withContext null
                curUrl = URL(URL(curUrl), loc).toString()
                hops++
            } else {
                conn = c
                break
            }
        }
        val activeConn = conn ?: return@withContext null
        if (activeConn.responseCode !in 200..299) {
            activeConn.disconnect()
            return@withContext null
        }
        val dir = (context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
            ?: File(context.cacheDir, "updates")).apply { mkdirs() }
        val tmp = File(dir, "SD_PHONE_CLEANER_tmp.apk")
        val finalApk = File(dir, "SD_PHONE_CLEANER_update.apk")
        if (tmp.exists()) tmp.delete()
        val total = activeConn.contentLengthLong
        var copied = 0L
        var lastPct = -1
        activeConn.inputStream.use { inp ->
            FileOutputStream(tmp).use { out ->
                val buf = ByteArray(32768)
                while (true) {
                    val n = inp.read(buf)
                    if (n <= 0) break
                    out.write(buf, 0, n)
                    copied += n
                    if (total > 0L) {
                        val pct = ((copied * 100L) / total).toInt().coerceIn(0, 100)
                        if (pct != lastPct) {
                            lastPct = pct
                            withContext(Dispatchers.Main) { onProgress(pct) }
                        }
                    }
                }
            }
        }
        activeConn.disconnect()
        if (!isValidDownloadedApk(tmp)) {
            tmp.delete()
            return@withContext null
        }
        if (finalApk.exists()) finalApk.delete()
        if (!tmp.renameTo(finalApk)) {
            tmp.copyTo(finalApk, overwrite = true)
            tmp.delete()
        }
        finalApk
    } catch (_: Throwable) {
        null
    }
}

data class BackupDeletedItem(
    val id: String,
    val name: String,
    val category: String,
    val sizeBytes: Long,
    val backupFilePath: String,
    val deletedAtMs: Long,
    val mimeType: String
)

private const val BACKUP_MAX_FILE_BYTES = 64L * 1024L * 1024L
private const val BACKUP_MAX_VAULT_BYTES = 300L * 1024L * 1024L

private fun backupVaultDir(context: Context): File =
    File(context.filesDir, "recent_deleted_backup").apply { mkdirs() }

private fun backupFilesDir(context: Context): File =
    File(backupVaultDir(context), "files").apply { mkdirs() }

private fun backupIndexFile(context: Context): File =
    File(backupVaultDir(context), "index.json")

private fun readBackupIndex(context: Context): MutableList<BackupDeletedItem> {
    val f = backupIndexFile(context)
    if (!f.exists()) return mutableListOf()
    return try {
        val arr = JSONArray(f.readText())
        val out = mutableListOf<BackupDeletedItem>()
        for (i in 0 until arr.length()) {
            val o = arr.getJSONObject(i)
            val fp = o.optString("backupFilePath", "")
            if (fp.isNotBlank() && File(fp).exists()) {
                out.add(
                    BackupDeletedItem(
                        id = o.optString("id"),
                        name = o.optString("name", "file"),
                        category = o.optString("category", "Files"),
                        sizeBytes = o.optLong("sizeBytes", File(fp).length()),
                        backupFilePath = fp,
                        deletedAtMs = o.optLong("deletedAtMs", System.currentTimeMillis()),
                        mimeType = o.optString("mimeType", "application/octet-stream")
                    )
                )
            }
        }
        out.sortedByDescending { it.deletedAtMs }.toMutableList()
    } catch (_: Exception) {
        mutableListOf()
    }
}

private fun writeBackupIndex(context: Context, entries: List<BackupDeletedItem>) {
    val arr = JSONArray()
    entries.forEach { e ->
        arr.put(
            JSONObject().apply {
                put("id", e.id)
                put("name", e.name)
                put("category", e.category)
                put("sizeBytes", e.sizeBytes)
                put("backupFilePath", e.backupFilePath)
                put("deletedAtMs", e.deletedAtMs)
                put("mimeType", e.mimeType)
            }
        )
    }
    try {
        backupIndexFile(context).writeText(arr.toString())
    } catch (_: Exception) {
    }
}

suspend fun stageBackupCopiesForItems(
    context: Context,
    items: List<PhoneItem>
): List<BackupDeletedItem> = withContext(Dispatchers.IO) {
    val filesDir = backupFilesDir(context)
    var currentTotal = filesDir.listFiles()?.sumOf { it.length() } ?: 0L
    val staged = mutableListOf<BackupDeletedItem>()
    for (item in items) {
        if (item.sizeBytes <= 0L || item.sizeBytes > BACKUP_MAX_FILE_BYTES) continue
        if (currentTotal + item.sizeBytes > BACKUP_MAX_VAULT_BYTES) {
            // Trim oldest entries in vault to make room
            val existing = readBackupIndex(context).sortedBy { it.deletedAtMs }.toMutableList()
            while (currentTotal + item.sizeBytes > BACKUP_MAX_VAULT_BYTES && existing.isNotEmpty()) {
                val oldest = existing.removeAt(0)
                val oldFile = File(oldest.backupFilePath)
                currentTotal = (currentTotal - oldFile.length()).coerceAtLeast(0L)
                try { oldFile.delete() } catch (_: Exception) {}
            }
            writeBackupIndex(context, existing)
        }
        val id = UUID.randomUUID().toString()
        val safeName = item.name.replace(Regex("[^A-Za-z0-9._-]"), "_").ifBlank { "file" }
        val dst = File(filesDir, "${id}_$safeName")
        val copied = try {
            context.contentResolver.openInputStream(item.uri)?.use { input ->
                FileOutputStream(dst).use { output -> input.copyTo(output, 16384) }
            } != null && dst.exists() && dst.length() > 0L
        } catch (_: Exception) {
            try { dst.delete() } catch (_: Exception) {}
            false
        }
        if (copied) {
            currentTotal += dst.length()
            val mime = context.contentResolver.getType(item.uri) ?: when (item.category) {
                "Photos" -> "image/jpeg"
                "Videos" -> "video/mp4"
                "Audio" -> "audio/mpeg"
                else -> "application/octet-stream"
            }
            staged.add(
                BackupDeletedItem(
                    id = id,
                    name = item.name,
                    category = item.category,
                    sizeBytes = dst.length(),
                    backupFilePath = dst.absolutePath,
                    deletedAtMs = System.currentTimeMillis(),
                    mimeType = mime
                )
            )
        }
    }
    staged
}

suspend fun commitBackupItems(context: Context, entries: List<BackupDeletedItem>) = withContext(Dispatchers.IO) {
    if (entries.isEmpty()) return@withContext
    val cur = readBackupIndex(context)
    val merged = (entries + cur).distinctBy { it.id }.sortedByDescending { it.deletedAtMs }
    writeBackupIndex(context, merged)
}

suspend fun discardBackupItems(context: Context, entries: List<BackupDeletedItem>) = withContext(Dispatchers.IO) {
    entries.forEach { e ->
        try { File(e.backupFilePath).delete() } catch (_: Exception) {}
    }
}

suspend fun loadBackupVaultItems(context: Context): List<BackupDeletedItem> = withContext(Dispatchers.IO) {
    readBackupIndex(context)
}

suspend fun deleteBackupVaultItem(context: Context, entry: BackupDeletedItem): List<BackupDeletedItem> = withContext(Dispatchers.IO) {
    try { File(entry.backupFilePath).delete() } catch (_: Exception) {}
    val next = readBackupIndex(context).filterNot { it.id == entry.id }
    writeBackupIndex(context, next)
    next
}

suspend fun clearBackupVault(context: Context): List<BackupDeletedItem> = withContext(Dispatchers.IO) {
    backupFilesDir(context).listFiles()?.forEach { try { it.delete() } catch (_: Exception) {} }
    writeBackupIndex(context, emptyList())
    emptyList()
}

suspend fun restoreBackupVaultItem(context: Context, entry: BackupDeletedItem): Pair<Boolean, String> = withContext(Dispatchers.IO) {
    val src = File(entry.backupFilePath)
    if (!src.exists()) return@withContext false to "Backup file missing"
    try {
        val resolver = context.contentResolver
        val restoredLabel: String
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val (collection, relDir) = when (entry.category) {
                "Photos" -> MediaStore.Images.Media.EXTERNAL_CONTENT_URI to (Environment.DIRECTORY_PICTURES + "/SD_Restored")
                "Videos" -> MediaStore.Video.Media.EXTERNAL_CONTENT_URI to (Environment.DIRECTORY_MOVIES + "/SD_Restored")
                "Audio" -> MediaStore.Audio.Media.EXTERNAL_CONTENT_URI to (Environment.DIRECTORY_MUSIC + "/SD_Restored")
                else -> MediaStore.Downloads.EXTERNAL_CONTENT_URI to (Environment.DIRECTORY_DOWNLOADS + "/SD_Restored")
            }
            val cv = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, entry.name)
                put(MediaStore.MediaColumns.MIME_TYPE, entry.mimeType)
                put(MediaStore.MediaColumns.RELATIVE_PATH, relDir)
                put(MediaStore.MediaColumns.IS_PENDING, 1)
            }
            val outUri = resolver.insert(collection, cv)
                ?: return@withContext false to "Could not create restored MediaStore file"
            resolver.openOutputStream(outUri)?.use { out ->
                FileInputStream(src).use { inp -> inp.copyTo(out, 16384) }
            }
            cv.clear()
            cv.put(MediaStore.MediaColumns.IS_PENDING, 0)
            resolver.update(outUri, cv, null, null)
            restoredLabel = relDir
        } else {
            val baseDir = when (entry.category) {
                "Photos" -> Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES)
                "Videos" -> Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES)
                "Audio" -> Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MUSIC)
                else -> Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
            }
            val outDir = File(baseDir, "SD_Restored").apply { mkdirs() }
            val dst = File(outDir, entry.name)
            FileInputStream(src).use { inp -> FileOutputStream(dst).use { out -> inp.copyTo(out, 16384) } }
            restoredLabel = dst.absolutePath
        }
        deleteBackupVaultItem(context, entry)
        true to "Restored to $restoredLabel"
    } catch (e: Exception) {
        false to (e.message ?: "Restore failed")
    }
}
