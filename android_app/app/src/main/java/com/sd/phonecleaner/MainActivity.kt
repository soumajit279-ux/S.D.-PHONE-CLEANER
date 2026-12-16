package com.sd.phonecleaner

import android.Manifest
import android.accounts.AccountManager
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.pdf.PdfRenderer
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import android.provider.Settings
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.widget.MediaController
import android.widget.Toast
import android.widget.VideoView
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.*
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.documentfile.provider.DocumentFile
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Calendar
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            SDPhoneCleanerApp()
        }
    }
}

sealed class ActiveRoute {
    data object Home : ActiveRoute()
    data class Storage(val filter: String = "All") : ActiveRoute()
    data object Viruses : ActiveRoute()
    data object Boost : ActiveRoute()
    data class AppMgr(val mode: String = "manage") : ActiveRoute()
    data object DataUsage : ActiveRoute()
    data object Battery : ActiveRoute()
    data object Theft : ActiveRoute()
    data object Engine : ActiveRoute()
    data object Payment : ActiveRoute()
}

@Composable
fun LiveTechBackground(modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val lowRam = remember { isLowRamPhone(context) }
    val wavePath = remember { Path() }
    val transition = rememberInfiniteTransition(label = "techBg")
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = (2f * PI).toFloat(),
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = if (lowRam) 16000 else 11000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "phase"
    )

    Box(modifier = modifier.fillMaxSize()) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val w = size.width
            val h = size.height

            drawRect(
                brush = Brush.verticalGradient(
                    colors = listOf(Color(0xFF061A40), Color(0xFF0B57D0), Color(0xFF0284C7), Color(0xFF093A8E))
                )
            )

            if (!lowRam) {
                val step = 52f
                var gx = step * 0.5f
                while (gx < w) {
                    drawLine(
                        color = Color(0xFF38BDF8).copy(alpha = 0.09f),
                        start = Offset(gx, 0f),
                        end = Offset(gx, h),
                        strokeWidth = 1f
                    )
                    var gy = step * 0.5f
                    while (gy < h) {
                        drawCircle(
                            color = Color(0xFF7DD3FC).copy(alpha = 0.14f),
                            radius = 2.2f,
                            center = Offset(gx, gy)
                        )
                        gy += step
                    }
                    gx += step
                }
            }

            val waveCount = if (lowRam) 2 else 3
            val waveConfigs = listOf(
                Triple(h * 0.19f, 54f, Color(0xFF38BDF8).copy(alpha = 0.16f)),
                Triple(h * 0.52f, 46f, CyanGlow.copy(alpha = 0.18f)),
                Triple(h * 0.82f, 42f, Color(0xFF7DD3FC).copy(alpha = 0.12f))
            )
            for (idx in 0 until waveCount) {
                val (baseY, amp, tint) = waveConfigs[idx]
                val dir = if (idx % 2 == 0) 1f else -1f
                wavePath.reset()
                wavePath.moveTo(0f, baseY)
                var x = 0f
                val stepPx = if (lowRam) 48f else 28f
                while (x <= w + stepPx) {
                    val y = baseY + amp * sin((x / w) * 2.4f * PI.toFloat() + phase * dir + idx)
                    wavePath.lineTo(x, y)
                    x += stepPx
                }
                wavePath.lineTo(w, h)
                wavePath.lineTo(0f, h)
                wavePath.close()
                drawPath(wavePath, color = tint)
            }

            val orb1 = Offset(w * (0.18f + 0.14f * cos(phase)), h * (0.14f + 0.07f * sin(phase)))
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(BrandBlue.copy(alpha = 0.28f), Color.Transparent),
                    center = orb1,
                    radius = w * 0.60f
                ),
                radius = w * 0.60f,
                center = orb1
            )

            val orb2 = Offset(w * (0.86f + 0.11f * sin(phase * 1.25f)), h * (0.45f + 0.08f * cos(phase)))
            drawCircle(
                brush = Brush.radialGradient(
                    colors = listOf(CyanGlow.copy(alpha = 0.24f), Color.Transparent),
                    center = orb2,
                    radius = w * 0.54f
                ),
                radius = w * 0.54f,
                center = orb2
            )
        }

        // Zomato-inspired 3D parallax floating tech capsules (Shields, Bolts, Chips, Rockets)
        val floatIcons = listOf(
            Triple(Icons.Rounded.Security, 0.10f, 0.14f),
            Triple(Icons.Rounded.Bolt, 0.85f, 0.18f),
            Triple(Icons.Rounded.Memory, 0.20f, 0.44f),
            Triple(Icons.Rounded.RocketLaunch, 0.88f, 0.56f),
            Triple(Icons.Rounded.BatteryChargingFull, 0.12f, 0.78f),
            Triple(Icons.Rounded.CleaningServices, 0.80f, 0.84f)
        )
        val visibleCount = if (lowRam) 3 else floatIcons.size
        BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
            val bw = constraints.maxWidth.toFloat()
            val bh = constraints.maxHeight.toFloat()
            for (idx in 0 until visibleCount) {
                val (ico, fx, fy) = floatIcons[idx]
                val driftX = 18f * cos(phase + idx * 1.1f)
                val driftY = 24f * sin(phase * 1.3f + idx * 0.9f)
                val tilt = 12f * sin(phase + idx)
                Surface(
                    shape = CircleShape,
                    color = Color.White.copy(alpha = 0.65f),
                    shadowElevation = 6.dp,
                    modifier = Modifier
                        .size(44.dp)
                        .graphicsLayer {
                            translationX = bw * fx - 22f + driftX
                            translationY = bh * fy - 22f + driftY
                            rotationZ = tilt
                        }
                        .border(1.2.dp, Color.White.copy(alpha = 0.92f), CircleShape)
                ) {
                    Box(
                        modifier = Modifier.background(
                            Brush.linearGradient(listOf(BrandBlue.copy(alpha = 0.18f), SkyBlue.copy(alpha = 0.08f)))
                        ),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(ico, contentDescription = null, tint = BrandBlue.copy(alpha = 0.75f), modifier = Modifier.size(22.dp))
                    }
                }
            }
        }
    }
}

@Composable
fun SDPhoneCleanerApp() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var deviceSpace by remember { mutableStateOf(readDeviceSpace(context)) }
    var itemsList by remember { mutableStateOf<List<PhoneItem>>(emptyList()) }
    var dupGroups by remember { mutableStateOf<List<DuplicateGroup>>(emptyList()) }
    var selectedUris by remember { mutableStateOf<Set<Uri>>(emptySet()) }
    var pinnedTools by remember { mutableStateOf(loadPinnedTools(context)) }

    var bottomTab by remember { mutableStateOf(0) } // 0=Overview, 1=Social & Files, 2=Duplicates, 3=Tools
    var subRoute by remember { mutableStateOf<ActiveRoute>(ActiveRoute.Home) }
    var previewItem by remember { mutableStateOf<PhoneItem?>(null) }

    var scanning by remember { mutableStateOf(false) }
    var optimising by remember { mutableStateOf(false) }
    var scanStatus by remember { mutableStateOf("Tap Optimise or Smart Scan to inspect device") }
    var totalFreedSession by remember { mutableStateOf(0L) }

    var showPermissionDialog by remember { mutableStateOf(false) }
    var permissionChecked by remember { mutableStateOf(false) }
    var showToolsEditor by remember { mutableStateOf(false) }
    var showMedicalDialog by remember { mutableStateOf(false) }
    var showAppLockDialog by remember { mutableStateOf(false) }
    var showBackupDialog by remember { mutableStateOf(false) }
    var backupItems by remember { mutableStateOf<List<BackupDeletedItem>>(emptyList()) }
    var pendingMediaBackups by remember { mutableStateOf<List<BackupDeletedItem>>(emptyList()) }
    var aiState by remember { mutableStateOf(loadAiBrainState(context)) }
    var showAiDialog by remember { mutableStateOf(!aiState.signedIn) }
    var showAskAiDialog by remember { mutableStateOf(false) }
    var askAiInput by remember { mutableStateOf("") }

    var availableUpdate by remember { mutableStateOf<UpdateInfo?>(null) }
    var showUpdateDialog by remember { mutableStateOf(false) }
    var checkingUpdate by remember { mutableStateOf(false) }
    var updateCheckMessage by remember { mutableStateOf<String?>(null) }

    val mainHandler = remember { Handler(Looper.getMainLooper()) }
    var liveMicOn by remember { mutableStateOf(false) }
    var micListeningNow by remember { mutableStateOf(false) }
    var aiSpeakingNow by remember { mutableStateOf(false) }
    val bargeInRunning = remember { AtomicBoolean(false) }
    val startListeningRef = remember { arrayOfNulls<() -> Unit>(1) }
    var activeBargeInRecord by remember { mutableStateOf<AudioRecord?>(null) }
    var activeBargeInAec by remember { mutableStateOf<AcousticEchoCanceler?>(null) }
    var activeRelistenRunnable by remember { mutableStateOf<Runnable?>(null) }

    var ttsReady by remember { mutableStateOf(false) }
    val tts = remember {
        var engineRef: TextToSpeech? = null
        engineRef = TextToSpeech(context.applicationContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                ttsReady = true
            }
        }
        engineRef
    }

    fun cancelScheduledRelisten() {
        activeRelistenRunnable?.let { mainHandler.removeCallbacks(it) }
        activeRelistenRunnable = null
    }

    fun stopBargeInWatcher() {
        bargeInRunning.set(false)
        try { activeBargeInAec?.release() } catch (_: Throwable) {}
        activeBargeInAec = null
        try { activeBargeInRecord?.stop() } catch (_: Throwable) {}
        try { activeBargeInRecord?.release() } catch (_: Throwable) {}
        activeBargeInRecord = null
    }

    fun scheduleAutoRelisten(delayMs: Long = 280L) {
        cancelScheduledRelisten()
        if (!liveMicOn || !aiState.aiEnabled) return
        val r = Runnable {
            activeRelistenRunnable = null
            if (liveMicOn && aiState.aiEnabled && !micListeningNow && !aiSpeakingNow) {
                startListeningRef[0]?.invoke()
            }
        }
        activeRelistenRunnable = r
        mainHandler.postDelayed(r, delayMs)
    }

    fun startBargeInWatcher() {
        if (!liveMicOn || !aiState.aiEnabled) return
        if (context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return
        stopBargeInWatcher()
        if (!bargeInRunning.compareAndSet(false, true)) return
        scope.launch(Dispatchers.IO) {
            var recorder: AudioRecord? = null
            var aec: AcousticEchoCanceler? = null
            try {
                val sampleRate = 16000
                val minBuf = AudioRecord.getMinBufferSize(
                    sampleRate,
                    AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT
                ).coerceAtLeast(1280)
                val rec = AudioRecord(
                    MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                    sampleRate,
                    AudioFormat.CHANNEL_IN_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                    minBuf * 2
                )
                if (rec.state != AudioRecord.STATE_INITIALIZED) {
                    try { rec.release() } catch (_: Throwable) {}
                    return@launch
                }
                recorder = rec
                if (AcousticEchoCanceler.isAvailable()) {
                    try {
                        aec = AcousticEchoCanceler.create(rec.audioSessionId)?.also { it.setEnabled(true) }
                    } catch (_: Throwable) {}
                }
                withContext(Dispatchers.Main) {
                    activeBargeInRecord = rec
                    activeBargeInAec = aec
                }
                rec.startRecording()
                val startMs = System.currentTimeMillis()
                val frame = ShortArray(640) // 40ms @ 16kHz
                var hotFrames = 0
                while (bargeInRunning.get()) {
                    val read = rec.read(frame, 0, frame.size)
                    if (read <= 0) break
                    if (System.currentTimeMillis() - startMs < 500L) continue
                    var sumSq = 0.0
                    for (i in 0 until read) {
                        val s = frame[i].toDouble()
                        sumSq += s * s
                    }
                    val rms = sqrt(sumSq / read.coerceAtLeast(1))
                    if (rms > 1650.0) {
                        hotFrames++
                        if (hotFrames >= 3) {
                            bargeInRunning.set(false)
                            break
                        }
                    } else {
                        hotFrames = 0
                    }
                }
                val triggered = !bargeInRunning.get() && hotFrames >= 3
                try { aec?.release() } catch (_: Throwable) {}
                try { rec.stop() } catch (_: Throwable) {}
                try { rec.release() } catch (_: Throwable) {}
                recorder = null
                aec = null
                withContext(Dispatchers.Main) {
                    if (activeBargeInRecord === rec) activeBargeInRecord = null
                    activeBargeInAec = null
                    if (triggered && liveMicOn) {
                        cancelScheduledRelisten()
                        try { tts.stop() } catch (_: Exception) {}
                        aiSpeakingNow = false
                        startListeningRef[0]?.invoke()
                    }
                }
            } catch (_: Throwable) {
                bargeInRunning.set(false)
                try { aec?.release() } catch (_: Throwable) {}
                try { recorder?.stop() } catch (_: Throwable) {}
                try { recorder?.release() } catch (_: Throwable) {}
            }
        }
    }

    LaunchedEffect(ttsReady) {
        if (ttsReady) {
            tts.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(utteranceId: String?) {
                    mainHandler.post {
                        aiSpeakingNow = true
                        if (liveMicOn && aiState.aiEnabled) startBargeInWatcher()
                    }
                }
                override fun onDone(utteranceId: String?) {
                    mainHandler.post {
                        aiSpeakingNow = false
                        stopBargeInWatcher()
                        if (liveMicOn) scheduleAutoRelisten(260L)
                    }
                }
                @Deprecated("Deprecated in Java")
                override fun onError(utteranceId: String?) {
                    mainHandler.post {
                        aiSpeakingNow = false
                        stopBargeInWatcher()
                        if (liveMicOn) scheduleAutoRelisten(320L)
                    }
                }
                override fun onStop(utteranceId: String?, interrupted: Boolean) {
                    mainHandler.post {
                        aiSpeakingNow = false
                        stopBargeInWatcher()
                    }
                }
            })
        }
    }
    DisposableEffect(Unit) {
        onDispose {
            cancelScheduledRelisten()
            stopBargeInWatcher()
            try {
                tts.stop()
                tts.shutdown()
            } catch (_: Exception) {
            }
        }
    }

    fun speakAi(text: String, stateOverride: AiBrainState = aiState) {
        val spokenText = normalizeTtsPronunciation(text, stateOverride.languageCode)
        if (!stateOverride.aiEnabled || !ttsReady || spokenText.isBlank()) {
            if (liveMicOn) scheduleAutoRelisten(320L)
            return
        }
        try {
            cancelScheduledRelisten()
            val loc = when (stateOverride.languageCode) {
                "bn" -> Locale("bn", "IN")
                "hi" -> Locale("hi", "IN")
                "ta" -> Locale("ta", "IN")
                "te" -> Locale("te", "IN")
                "mr" -> Locale("mr", "IN")
                "es" -> Locale("es", "ES")
                "ar" -> Locale("ar", "SA")
                "fr" -> Locale("fr", "FR")
                "de" -> Locale("de", "DE")
                else -> Locale("en", "IN")
            }
            tts.language = loc
            val persona = AI_VOICE_PERSONAS.firstOrNull { it.id == stateOverride.voiceId } ?: AI_VOICE_PERSONAS.first()
            tts.setPitch(persona.pitch)
            tts.setSpeechRate(persona.rate)
            val voices = tts.voices
            if (voices != null) {
                val wantMale = stateOverride.voiceId.contains("male")
                val sameLang = voices.filter { v -> v.locale.language == loc.language }
                val maleMarkers = listOf("male", "-bnm-", "-end-", "-iom-", "-tpd-", "-rjs-", "-mid-", "-gbd-", "-sfd-")
                val femaleMarkers = listOf("female", "-bnf-", "-ene-", "-tpf-", "-iol-", "-sfg-", "-gba-")
                val match = sameLang.firstOrNull { v ->
                    val n = v.name.lowercase()
                    if (wantMale) {
                        maleMarkers.any { n.contains(it) } && femaleMarkers.none { n.contains(it) }
                    } else {
                        femaleMarkers.any { n.contains(it) }
                    }
                } ?: if (wantMale) sameLang.firstOrNull { v -> femaleMarkers.none { v.name.lowercase().contains(it) } } else sameLang.firstOrNull()
                if (match != null) tts.voice = match
            }
            tts.speak(spokenText, TextToSpeech.QUEUE_FLUSH, null, "sd_ai_msg")
        } catch (_: Exception) {
            aiSpeakingNow = false
            stopBargeInWatcher()
            if (liveMicOn) scheduleAutoRelisten(320L)
        }
    }

    fun timeGreeting(st: AiBrainState): String {
        val h = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
        val slot = when (h) {
            in 5..11 -> "morning"
            in 12..16 -> "afternoon"
            in 17..20 -> "evening"
            else -> "night"
        }
        val cleaned = cleanSpokenName(st.userName, st.userEmail)
        val who = if (cleaned.isNotBlank()) " $cleaned" else ""
        return when (st.languageCode) {
            "bn" -> {
                val g = mapOf("morning" to "শুভ সকাল", "afternoon" to "শুভ দুপুর", "evening" to "শুভ সন্ধ্যা", "night" to "শুভ রাত্রি")[slot]!!
                "$g$who! বলুন, ফটো, স্ক্যান বা হ্যাক চেক কী করব?"
            }
            "hi" -> {
                val g = mapOf("morning" to "सुप्रभात", "afternoon" to "शुभ दोपहर", "evening" to "शुभ संध्या", "night" to "शुभ रात्रि")[slot]!!
                "$g$who! बताइए क्या चेक करना है?"
            }
            "ta" -> "வணக்கம்$who! S.D. PHONE CLEANER தயார்."
            "te" -> "నమస్కారం$who! S.D. PHONE CLEANER సిద్ధంగా ఉంది."
            "mr" -> "नमस्कार$who! S.D. PHONE CLEANER तयार आहे."
            "es" -> {
                val g = mapOf("morning" to "Buenos días", "afternoon" to "Buenas tardes", "evening" to "Buenas tardes", "night" to "Buenas noches")[slot]!!
                "$g$who! Bienvenido a S.D. Phone Cleaner."
            }
            "ar" -> "مرحباً$who! مساعد S.D. Phone Cleaner جاهز."
            "fr" -> "Bonjour$who! S.D. Phone Cleaner est prêt."
            "de" -> "Hallo$who! S.D. Phone Cleaner ist bereit."
            else -> {
                val g = mapOf("morning" to "Good morning", "afternoon" to "Good afternoon", "evening" to "Good evening", "night" to "Good night")[slot]!!
                "$g$who! Ask me to Smart Scan, Hack Check, or inspect Duplicates."
            }
        }
    }

    fun speechLocaleTag(code: String): String = when (code) {
        "bn" -> "bn-IN"
        "hi" -> "hi-IN"
        "ta" -> "ta-IN"
        "te" -> "te-IN"
        "mr" -> "mr-IN"
        "es" -> "es-ES"
        "ar" -> "ar-SA"
        "fr" -> "fr-FR"
        "de" -> "de-DE"
        else -> "en-IN"
    }

    var lastHeardText by remember { mutableStateOf<String?>(null) }
    var lastAiReply by remember { mutableStateOf<String?>(null) }
    var requestSmartScanTick by remember { mutableStateOf(0) }
    var requestOptimiseTick by remember { mutableStateOf(0) }
    var requestHackScanTick by remember { mutableStateOf(0) }
    var micConsecutiveErrors by remember { mutableStateOf(0) }

    val speechRecognizer = remember {
        try {
            if (SpeechRecognizer.isRecognitionAvailable(context)) SpeechRecognizer.createSpeechRecognizer(context) else null
        } catch (_: Exception) {
            null
        }
    }

    fun handleVoiceInput(spokenRaw: String): String {
        val spoken = spokenRaw.lowercase()
        val lang = aiState.languageCode
        val photos = itemsList.filter { it.category == "Photos" }
        val videos = itemsList.filter { it.category == "Videos" }
        val apks = itemsList.filter { it.category == "APKs" }
        val wa = itemsList.filter { it.socialSource == "WhatsApp" }
        return when {
            "bengali" in spoken || "bangla" in spoken || "বাংলা" in spoken -> {
                val upd = aiState.copy(languageCode = "bn")
                aiState = upd
                saveAiBrainState(context, upd)
                "হ্যাঁ, শুনতে পাচ্ছি! এখন থেকে আমি গুছিয়ে বাংলায় কথা বলব—আপনার স্টোরেজ বা ছবি নিয়ে যা জানতে চান বলুন।"
            }
            "english" in spoken || "ইংরেজি" in spoken -> {
                val upd = aiState.copy(languageCode = "en")
                aiState = upd
                saveAiBrainState(context, upd)
                "Sure, switching to English now — I can check your photos, duplicates, or battery anytime."
            }
            "hindi" in spoken || "হিন্দি" in spoken || "हिंदी" in spoken -> {
                val upd = aiState.copy(languageCode = "hi")
                aiState = upd
                saveAiBrainState(context, upd)
                "हाँ बिल्कुल! अब से मैं हिंदी में बात करूँगा। बताइए क्या चेक करना है?"
            }
            "tamil" in spoken || "தமிழ்" in spoken -> {
                val upd = aiState.copy(languageCode = "ta"); aiState = upd; saveAiBrainState(context, upd)
                "சரி, இப்போது தமிழ் மொழியில் பேசுகிறேன். என்ன சரிபார்க்க வேண்டும்?"
            }
            "telugu" in spoken || "తెలుగు" in spoken -> {
                val upd = aiState.copy(languageCode = "te"); aiState = upd; saveAiBrainState(context, upd)
                "సరే, ఇప్పుడు తెలుగులో మాట్లాడుతున్నాను. ఏమి చెక్ చేయాలి?"
            }
            "marathi" in spoken || "मराठी" in spoken -> {
                val upd = aiState.copy(languageCode = "mr"); aiState = upd; saveAiBrainState(context, upd)
                "होय, आता मी मराठीत बोलत आहे. काय तपासू?"
            }
            "french" in spoken || "français" in spoken -> {
                val upd = aiState.copy(languageCode = "fr"); aiState = upd; saveAiBrainState(context, upd)
                "D'accord, je parle français maintenant. Que souhaitez-vous analyser ?"
            }
            "german" in spoken || "deutsch" in spoken -> {
                val upd = aiState.copy(languageCode = "de"); aiState = upd; saveAiBrainState(context, upd)
                "Verstanden, ich spreche jetzt Deutsch. Was soll ich prüfen?"
            }
            "spanish" in spoken || "español" in spoken -> {
                val upd = aiState.copy(languageCode = "es"); aiState = upd; saveAiBrainState(context, upd)
                "¡Claro! Ahora hablo en español. ¿Qué quieres revisar?"
            }
            "arabic" in spoken || "العربية" in spoken -> {
                val upd = aiState.copy(languageCode = "ar"); aiState = upd; saveAiBrainState(context, upd)
                "حسناً، سأتحدث بالعربية الآن. ماذا تريد أن أفحص؟"
            }
            "what can you do" in spoken || "who are you" in spoken || "capabilities" in spoken || "help" in spoken || "feature" in spoken ||
                "কী করতে পারো" in spoken || "কি করতে পারো" in spoken || "কী পারো" in spoken || "কি পারো" in spoken || "কি কি" in spoken || "কী কী" in spoken || "তুমি কে" in spoken || "সাহায্য" in spoken ||
                "ki korte paro" in spoken || "ki paro" in spoken -> {
                when (lang) {
                    "bn" -> "আমি এসডি ফোন ক্লিনার অ্যাপের ভেতর আপনার সব কাজ করে দিতে পারি—স্মার্ট স্ক্যান, সিস্টেম অপ্টিমাইজ, ফোন হ্যাক চেক, ডুপ্লিকেট ফটো ও ফাইল খোঁজা, ব্যাটারি mAh ও UPI প্রোটেক্টর দেখা। তবে অ্যাপের বাইরের কাজের অ্যাক্সেস আমার নেই।"
                    "hi" -> "मैं एसडी फ़ोन क्लीनर ऐप के अंदर के सभी काम कर सकता हूँ—स्मार्ट स्कैन, सिस्टम ऑप्टिमाइज़, फ़ोन हैक चेक, डुप्लीकेट फ़ोटो व फ़ाइलें खोजना, बैटरी mAh और UPI प्रोटेक्टर। ऐप के बाहर की जानकारी का एक्सेस मेरे पास नहीं है।"
                    else -> "I can handle everything inside SD Phone Cleaner — Smart Scan, RAM Optimise, Phone Hack Check, Duplicate Photos & Files, Battery mAh, and UPI Protector. I don't have access outside this app."
                }
            }
            "weather" in spoken || "news" in spoken || "cricket" in spoken || "youtube" in spoken || "আবহাওয়া" in spoken || "খবর" in spoken -> {
                when (lang) {
                    "bn" -> "দুঃখিত, ওটার অ্যাক্সেস আমার নেই—আমি কেবল এসডি ফোন ক্লিনার অ্যাপের ভেতরের স্ক্রিন ও ফাইল নিয়েই সাহায্য করতে পারি।"
                    "hi" -> "माफ़ कीजिए, ऐप के बाहर की जानकारी का एक्सेस मेरे पास नहीं है—मैं केवल एसडी फ़ोन क्लीनर के अंदर मदद कर सकता हूँ।"
                    else -> "Sorry, I don't have access outside SD Phone Cleaner — I can only help with files, scans, and tools inside this app."
                }
            }
            "hack" in spoken || "হ্যাক" in spoken || "হেক্স" in spoken || "হেক" in spoken || "হ্যাগ" in spoken || "হ্যক" in spoken || "হাক" in spoken ||
                "hex" in spoken || "heck" in spoken || "spy" in spoken || "virus" in spoken || "risk" in spoken || "malware" in spoken ||
                "security" in spoken || "ভাইরাস" in spoken || "রিস্ক" in spoken || "সিকিউরিটি" in spoken || "সুরক্ষিত" in spoken || "নিরাপত্তা" in spoken ||
                "নিরাপদ" in spoken || "ম্যালওয়্যার" in spoken || "safe" in spoken -> {
                subRoute = ActiveRoute.Viruses
                requestHackScanTick++
                val waitMsg = if (lang == "bn") "আমি এখনই আপনার ফোনের সব অ্যাপ, আননোন সোর্স ও হ্যাক ঝুঁকি স্ক্যান করে দেখছি..."
                else "Scanning installed apps, sideloaded APKs, and hack risks right now..."
                "__DEFER_SPEAK__|$waitMsg"
            }
            "optimis" in spoken || "optimiz" in spoken || "অপ্টিমাইজ" in spoken || "অপটিমাইজ" in spoken || "অপটিমাইজেশন" in spoken -> {
                requestOptimiseTick++
                if (lang == "bn") "হ্যাঁ, এখনই র‍্যাম অপ্টিমাইজ, ক্যাশ ক্লিন ও স্মার্ট স্ক্যান শুরু করছি।"
                else "Starting RAM optimisation, cache clean, and Smart Scan right now."
            }
            "smart" in spoken || "scan" in spoken || "স্ক্যান" in spoken || "স্মার্ট" in spoken || "স্মাট" in spoken -> {
                requestSmartScanTick++
                if (lang == "bn") "স্মার্ট স্ক্যান শুরু করছি—ফটো, ভিডিও, ডুপ্লিকেট ও APK পরীক্ষা হচ্ছে।"
                else "Running Smart Scan across Photos, Videos, APKs, and Duplicates now."
            }
            "dup" in spoken || "similar" in spoken || "ডুপ্লিকেট" in spoken -> {
                subRoute = ActiveRoute.Home; bottomTab = 2
                val rec = dupGroups.sumOf { it.reclaimableBytes }
                if (lang == "bn") "আমি চেক করে বলছি—${dupGroups.size}টি ডুপ্লিকেট গ্রুপ পাওয়া গেছে (${formatBytes(rec)})। আসল ছবি নিরাপদ রেখে বাড়তি কপি ডিলিট করতে পারবেন।"
                else "Let me check that for you — found ${dupGroups.size} duplicate group(s) (${formatBytes(rec)}). Originals stay safe."
            }
            "photo" in spoken || "pic" in spoken || "image" in spoken || "ফটো" in spoken || "ছবি" in spoken -> {
                subRoute = ActiveRoute.Storage("Photos")
                val pSize = formatBytes(photos.sumOf { it.sizeBytes })
                if (lang == "bn") "হ্যাঁ, এখনই দেখে বলছি—আপনার ফোনে ${photos.size}টি ফটো রয়েছে ($pSize)। আমি ফটো সেকশনটি খুলে দিয়েছি।"
                else "Checking right now — you have ${photos.size} photo(s) using $pSize. Opening Photos for you."
            }
            "video" in spoken || "ভিডিও" in spoken -> {
                subRoute = ActiveRoute.Storage("Videos")
                val vSize = formatBytes(videos.sumOf { it.sizeBytes })
                if (lang == "bn") "আমি দেখে বলছি—আপনার ডিভাইসে ${videos.size}টি ভিডিও রয়েছে ($vSize)।"
                else "Checking right now — you have ${videos.size} video(s) totaling $vSize."
            }
            "apk" in spoken -> {
                subRoute = ActiveRoute.Storage("APKs")
                if (lang == "bn") "চেক করে বলছি—আপনার ডিভাইসে ${apks.size}টি APK ফাইল রয়েছে।"
                else "Found ${apks.size} APK installer file(s) ready to inspect."
            }
            "all app" in spoken || "অ্যাপস" in spoken || "সোর্স" in spoken || "install source" in spoken -> {
                subRoute = ActiveRoute.AppMgr(if ("source" in spoken || "সোর্স" in spoken) "sources" else "all")
                if (lang == "bn") "অ্যাপ ম্যানেজার ও ইনস্টল সোর্স খুলে দিচ্ছি।" else "Opening App Management & Install Sources."
            }
            "whatsapp" in spoken || "social" in spoken || "হোয়াটসঅ্যাপ" in spoken || "সোশ্যাল" in spoken -> {
                subRoute = ActiveRoute.Storage("WhatsApp")
                val wSize = formatBytes(wa.sumOf { it.sizeBytes })
                if (lang == "bn") "হ্যাঁ, এখনই দেখে বলছি—WhatsApp-এ ${wa.size}টি ফাইল রয়েছে ($wSize)।"
                else "Checking WhatsApp folder — ${wa.size} file(s) using $wSize."
            }
            "bat" in spoken || "mah" in spoken || "ব্যাটারি" in spoken -> {
                subRoute = ActiveRoute.Battery
                val bh = readBatteryDetails(context)
                if (lang == "bn") "আমি দেখে বলছি—ব্যাটারির আসল ক্ষমতা ${bh.designCapacityMah} mAh এবং বর্তমান কার্যক্ষমতা ${bh.effectiveCapacityMah} mAh (${bh.healthPct}%)।"
                else "Checking Battery Health — Original ${bh.designCapacityMah} mAh vs current effective ${bh.effectiveCapacityMah} mAh (${bh.healthPct}%)."
            }
            "storage" in spoken || "space" in spoken || "gb" in spoken || "স্টোরেজ" in spoken || "জায়গা" in spoken || "জিবি" in spoken -> {
                val hwTotal = formatHardwareTotalStorage(deviceSpace.totalBytes)
                if (lang == "bn") "আপনার ফোনের মোট স্টোরেজ $hwTotal (ব্যবহারযোগ্য ${formatBytes(deviceSpace.totalBytes)})—যার মধ্যে ${formatBytes(deviceSpace.freeBytes)} ফাঁকা রয়েছে।"
                else "Your phone has $hwTotal total storage (${formatBytes(deviceSpace.totalBytes)} usable), with ${formatBytes(deviceSpace.freeBytes)} currently free."
            }
            "hear" in spoken || "hello" in spoken || "hi" in spoken || "শুনতে" in spoken || "হ্যালো" in spoken -> {
                if (lang == "bn") "হ্যাঁ, বলুন—ফটো, ডুপ্লিকেট, স্মার্ট স্ক্যান বা হ্যাক চেক কী করব?"
                else "Yes, listening! Say Smart Scan, Optimise, Duplicates, Battery, or Hack Check."
            }
            "theft" in spoken || "alarm" in spoken || "চুরি" in spoken || "থেফট" in spoken -> {
                subRoute = ActiveRoute.Theft
                if (lang == "bn") "থেফট প্রোটেকশন ও চার্জার অ্যালার্ম খুলে দিচ্ছি।" else "Opening Theft Protection alarm."
            }
            "pay" in spoken || "upi" in spoken || "gpay" in spoken || "amazon" in spoken || "পেমেন্ট" in spoken || "ইউপিআই" in spoken -> {
                subRoute = ActiveRoute.Payment
                if (lang == "bn") "UPI প্রোটেক্টর ও পেমেন্ট সিকিউরিটি খুলে দিচ্ছি।" else "Opening UPI Protector security verifier."
            }
            "data" in spoken || "ডেটা" in spoken -> {
                subRoute = ActiveRoute.DataUsage
                if (lang == "bn") "ডেটা ইউজেস মনিটর খুলে দিচ্ছি।" else "Opening Data Usage monitor."
            }
            "trinity" in spoken || "engine" in spoken || "ট্রিনিটি" in spoken -> {
                subRoute = ActiveRoute.Engine
                if (lang == "bn") "ট্রিনিটি এসডি ইঞ্জিন খুলে দিচ্ছি।" else "Opening Trinity SD Engine."
            }
            "lock" in spoken || "লক" in spoken -> {
                showAppLockDialog = true
                if (lang == "bn") "অ্যাপ লক ও পিন সেটিংস খুলছি।" else "Opening App Lock."
            }
            "med" in spoken || "মেডিকেল" in spoken -> {
                showMedicalDialog = true
                if (lang == "bn") "ইমার্জেন্সি মেডিকেল ইনফো কার্ড খুলছি।" else "Opening Medical Info card."
            }
            "sos" in spoken || "emergency" in spoken || "ইমার্জেন্সি" in spoken -> {
                openSystemSettings(context, "android.settings.EMERGENCY_SETTINGS", Settings.ACTION_SECURITY_SETTINGS)
                if (lang == "bn") "ইমার্জেন্সি SOS সেটিংস খুলছি।" else "Opening Emergency SOS settings."
            }
            "priv" in spoken || "প্রাইভেসি" in spoken || "permission" in spoken || "পারমিশন" in spoken -> {
                if ("permi" in spoken || "পারমিশন" in spoken) {
                    subRoute = ActiveRoute.AppMgr("permissions")
                } else {
                    openSystemSettings(context, Settings.ACTION_SECURITY_SETTINGS, Settings.ACTION_PRIVACY_SETTINGS)
                }
                if (lang == "bn") "প্রাইভেসি ও অ্যাপ পারমিশন অডিট খুলছি।" else "Opening Privacy & App Permissions."
            }
            "recover" in spoken || "রিকাভার" in spoken || "system app" in spoken -> {
                subRoute = ActiveRoute.AppMgr("recover")
                if (lang == "bn") "সিস্টেম অ্যাপ রিকভারি খুলছি।" else "Opening Recover System Apps."
            }
            "util" in spoken || "tool" in spoken || "clon" in spoken || "kid" in spoken || "টুল" in spoken || "ক্লোন" in spoken || "কিড" in spoken -> {
                subRoute = ActiveRoute.Home; bottomTab = 3
                if (lang == "bn") "সব ইউটিলিটিস (অ্যাপ ক্লোনার, কিডস স্পেস, অল অ্যাপস) খুলে দিচ্ছি।" else "Opening all Utilities including App Cloner, Kids Space, and All Apps."
            }
            "virus" in spoken || "risk" in spoken || "ভাইরাস" in spoken -> {
                subRoute = ActiveRoute.Viruses
                if (lang == "bn") "সিকিউরিটি ও রিস্ক স্ক্যানার খুলে দিচ্ছি।" else "Opening Virus and Risk Scanner."
            }
            "boost" in spoken || "ram" in spoken || "বুস্ট" in spoken || "র‍্যাম" in spoken -> {
                subRoute = ActiveRoute.Boost
                if (lang == "bn") "সিস্টেম বুস্ট ও র‍্যাম অপ্টিমাইজার খুলে দিচ্ছি।" else "Opening System Boost."
            }
            "backup" in spoken || "restore" in spoken || "deleted" in spoken || "ব্যাকআপ" in spoken || "রিসেন্ট" in spoken || "রিস্টোর" in spoken -> {
                showBackupDialog = true
                if (lang == "bn") "রিসেন্ট ডিলিটেড ও ব্যাকআপ ভল্ট খুলে দিচ্ছি—এখান থেকে ডিলিট করা ফটো-ভিডিও রিস্টোর করতে পারবেন।"
                else "Opening Recent Deleted & Backup Vault to restore deleted photos, videos, and files."
            }
            else -> when (lang) {
                "bn" -> "দুঃখিত, এ বিষয়ে আমার অ্যাক্সেস নেই বা এটি অ্যাপের বাইরের প্রশ্ন। আমি কেবল এই অ্যাপের ভেতরের স্মার্ট স্ক্যান, ফোন হ্যাক চেক, ডুপ্লিকেট ফটো, ব্যাটারি ও স্টোরেজ নিয়ে সাহায্য করতে পারি।"
                "hi" -> "माफ़ कीजिए, इस बारे में मेरे पास जानकारी या एक्सेस नहीं है। मैं केवल इस ऐप के अंदर स्मार्ट स्कैन, हैक चेक, डुप्लीकेट फ़ाइलें और स्टोरेज में मदद कर सकता हूँ।"
                else -> "Sorry, I can't answer that — I don't have access outside SD Phone Cleaner. Ask me to Smart Scan, Optimise, check if your phone is hacked, or inspect duplicates and battery."
            }
        }
    }

    fun dispatchVoiceCommand(spokenText: String) {
        val raw = handleVoiceInput(spokenText)
        if (raw.startsWith("__DEFER_SPEAK__|")) {
            lastHeardText = spokenText
            lastAiReply = raw.substringAfter("__DEFER_SPEAK__|")
        } else if (raw.isNotBlank()) {
            lastHeardText = spokenText
            lastAiReply = raw
            speakAi(raw)
        } else if (liveMicOn) {
            scheduleAutoRelisten(320L)
        }
    }

    val voiceCommandLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { res ->
        if (res.resultCode == Activity.RESULT_OK) {
            val spoken = res.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull() ?: ""
            if (spoken.isNotBlank()) {
                dispatchVoiceCommand(spoken)
            }
        }
    }

    fun startInlineListening() {
        cancelScheduledRelisten()
        stopBargeInWatcher()
        try { tts.stop() } catch (_: Exception) {}
        aiSpeakingNow = false
        val sr = speechRecognizer
        if (sr == null) {
            try {
                val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE, speechLocaleTag(aiState.languageCode))
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, speechLocaleTag(aiState.languageCode))
                    putExtra(RecognizerIntent.EXTRA_PROMPT, "Listening in ${aiState.languageCode.uppercase()}...")
                }
                voiceCommandLauncher.launch(intent)
            } catch (_: Exception) {
                liveMicOn = false
            }
            return
        }
        try {
            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                putExtra(RecognizerIntent.EXTRA_LANGUAGE, speechLocaleTag(aiState.languageCode))
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, speechLocaleTag(aiState.languageCode))
                putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
            }
            sr.setRecognitionListener(object : RecognitionListener {
                override fun onReadyForSpeech(params: Bundle?) {
                    micListeningNow = true
                    micConsecutiveErrors = 0
                }
                override fun onBeginningOfSpeech() {
                    micConsecutiveErrors = 0
                }
                override fun onRmsChanged(rmsdB: Float) {}
                override fun onBufferReceived(buffer: ByteArray?) {}
                override fun onEndOfSpeech() { micListeningNow = false }
                override fun onError(error: Int) {
                    micListeningNow = false
                    if (!liveMicOn) return
                    if (error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
                        liveMicOn = false
                        lastAiReply = if (aiState.languageCode == "bn") "মাইক্রোফোন পারমিশন দিন যাতে কথা শুনতে পারি।" else "Microphone permission required for live voice."
                        return
                    }
                    if (error == SpeechRecognizer.ERROR_NO_MATCH || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
                        // Quiet silence in always-on conversation mode -> keep mic alive smoothly without modal popup
                        scheduleAutoRelisten(280L)
                        return
                    }
                    micConsecutiveErrors += 1
                    if (micConsecutiveErrors >= 6) {
                        liveMicOn = false
                        micConsecutiveErrors = 0
                        lastAiReply = if (aiState.languageCode == "bn") "ভয়েস সার্ভিস সাময়িক ব্যস্ত—মাইক বাটনে আবার ট্যাপ করুন বা 💬 লিখে বলুন।" else "Voice service busy — tap Mic again or 💬 Ask to type."
                        return
                    }
                    try { sr.cancel() } catch (_: Exception) {}
                    scheduleAutoRelisten(450L)
                }
                override fun onResults(results: Bundle?) {
                    micListeningNow = false
                    micConsecutiveErrors = 0
                    val scores = results?.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES)
                    if (scores != null && scores.isNotEmpty() && scores[0] > 0.01f && scores[0] < 0.22f) {
                        if (liveMicOn) scheduleAutoRelisten(320L)
                        return
                    }
                    val spoken = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull() ?: ""
                    val trimmed = spoken.trim()
                    if (trimmed.length >= 2 && !trimmed.all { it.isDigit() }) {
                        dispatchVoiceCommand(trimmed)
                    } else if (liveMicOn) {
                        scheduleAutoRelisten(320L)
                    }
                }
                override fun onPartialResults(partialResults: Bundle?) {}
                override fun onEvent(eventType: Int, params: Bundle?) {}
            })
            sr.startListening(intent)
        } catch (_: Exception) {
            micListeningNow = false
            if (liveMicOn) scheduleAutoRelisten(500L)
        }
    }

    startListeningRef[0] = { startInlineListening() }

    val recordAudioPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            liveMicOn = true
            startInlineListening()
        } else {
            liveMicOn = false
            try {
                val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE, speechLocaleTag(aiState.languageCode))
                }
                voiceCommandLauncher.launch(intent)
            } catch (_: Exception) {}
        }
    }

    DisposableEffect(Unit) {
        onDispose {
            liveMicOn = false
            try { speechRecognizer?.cancel(); speechRecognizer?.destroy() } catch (_: Exception) {}
        }
    }

    BackHandler(enabled = previewItem != null || subRoute != ActiveRoute.Home || bottomTab != 0) {
        when {
            previewItem != null -> previewItem = null
            subRoute != ActiveRoute.Home -> subRoute = ActiveRoute.Home
            bottomTab != 0 -> bottomTab = 0
        }
    }

    LaunchedEffect(aiState.languageCode, aiState.signedIn) {
        if (aiState.signedIn && lastAiReply.isNullOrBlank()) {
            lastAiReply = timeGreeting(aiState)
        }
    }

    LaunchedEffect(Unit) {
        backupItems = loadBackupVaultItems(context)
        val upd = checkLatestRelease(BuildConfig.CI_BUILD_NUMBER, BuildConfig.VERSION_NAME, BuildConfig.VERSION_CODE)
        if (upd != null) {
            availableUpdate = upd
            showUpdateDialog = true
        }
    }

    val deleteLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartIntentSenderForResult()
    ) { res ->
        val staged = pendingMediaBackups
        pendingMediaBackups = emptyList()
        if (res.resultCode == Activity.RESULT_OK) {
            val removedBytes = itemsList.filter { it.uri in selectedUris }.sumOf { it.sizeBytes }
            totalFreedSession += removedBytes
            itemsList = itemsList.filterNot { it.uri in selectedUris }
            dupGroups = rebuildDupGroupsAfterDelete(dupGroups, selectedUris)
            selectedUris = emptySet()
            deviceSpace = readDeviceSpace(context)
            scanStatus = "Cleaned ${formatBytes(removedBytes)} • Saved to Backup Vault"
            scope.launch {
                if (staged.isNotEmpty()) {
                    commitBackupItems(context, staged)
                    backupItems = loadBackupVaultItems(context)
                }
            }
            val nextAi = aiState.copy(
                lifetimeFreedBytes = aiState.lifetimeFreedBytes + removedBytes,
                sessionCount = aiState.sessionCount + 1
            )
            aiState = nextAi
            saveAiBrainState(context, nextAi)
            speakAi("Cleanup complete! Freed ${formatBytes(removedBytes)} and backed up to Recent Deleted.", nextAi)
        } else if (staged.isNotEmpty()) {
            scope.launch { discardBackupItems(context, staged) }
        }
    }

    val folderPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree()
    ) { treeUri ->
        if (treeUri != null) {
            scope.launch {
                scanning = true
                scanStatus = "Scanning selected folder..."
                val scanned = withContext(Dispatchers.IO) {
                    val root = DocumentFile.fromTreeUri(context, treeUri)
                    val out = mutableListOf<PhoneItem>()
                    fun walk(dir: DocumentFile?, prefix: String) {
                        dir?.listFiles()?.forEach { f ->
                            val name = f.name ?: "file"
                            val pathStr = if (prefix.isEmpty()) name else "$prefix/$name"
                            if (f.isDirectory) walk(f, pathStr)
                            else if (f.isFile) {
                                out.add(
                                    PhoneItem(
                                        uri = f.uri,
                                        name = name,
                                        category = classifyName(name),
                                        sizeBytes = f.length(),
                                        modifiedSec = f.lastModified() / 1000L,
                                        relPath = pathStr,
                                        socialSource = detectSocialSource(name, pathStr)
                                    )
                                )
                            }
                        }
                    }
                    walk(root, "")
                    out
                }
                val merged = (itemsList + scanned).distinctBy { it.uri.toString() }.sortedByDescending { it.sizeBytes }
                itemsList = merged
                dupGroups = findAllDuplicates(context, merged)
                deviceSpace = readDeviceSpace(context)
                scanning = false
                scanStatus = "Scanned ${merged.size} files • ${dupGroups.size} duplicate group(s)"
            }
        }
    }

    fun runDirectScan() {
        if (scanning) return
        scope.launch {
            scanning = true
            scanStatus = "Scanning Photos, Videos, APKs & Social media..."
            try {
                val media = scanMediaStore(context)
                val merged = (itemsList + media).distinctBy { it.uri.toString() }.sortedByDescending { it.sizeBytes }
                itemsList = merged
                scanStatus = "Matching exact & visually similar duplicates..."
                dupGroups = try {
                    findAllDuplicates(context, merged)
                } catch (_: Throwable) {
                    dupGroups
                }
                deviceSpace = readDeviceSpace(context)
                scanStatus = if (merged.isEmpty()) {
                    "0 media found — check App Permissions or tap Social & Files > Pick Folder."
                } else {
                    "Smart Scan Complete: ${merged.size} files • ${dupGroups.size} duplicate group(s)"
                }
            } catch (e: Throwable) {
                scanStatus = "Scan error: ${e.message?.take(45) ?: "Please retry"}"
            } finally {
                scanning = false
            }
        }
    }

    val mediaPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { grants ->
        val anyGranted = grants.values.any { it }
        if (anyGranted) {
            runDirectScan()
        } else {
            runDirectScan()
            Toast.makeText(context, "Grant Photos & Media permission in App Info to scan all folders", Toast.LENGTH_LONG).show()
            scanStatus = "Limited scan ran — allow Photos/Media in App Info or use Pick Folder"
            try {
                val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${context.packageName}"))
                context.startActivity(intent)
            } catch (_: Exception) {
            }
        }
    }

    fun triggerSmartScan() {
        val perms = if (Build.VERSION.SDK_INT >= 33) {
            arrayOf(
                Manifest.permission.READ_MEDIA_IMAGES,
                Manifest.permission.READ_MEDIA_VIDEO,
                Manifest.permission.READ_MEDIA_AUDIO
            )
        } else {
            arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE)
        }
        val alreadyGranted = perms.any { context.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }
        if (alreadyGranted) {
            runDirectScan()
        } else {
            mediaPermLauncher.launch(perms)
        }
    }

    fun runOptimiseFlow() {
        if (optimising) return
        scope.launch {
            optimising = true
            scanStatus = "Optimising RAM, clearing temp cache & checking APKs..."
            try {
                val freedCacheBytes = withContext(Dispatchers.IO) {
                    var bytes = 0L
                    fun cleanTmp(dir: java.io.File?) {
                        dir?.listFiles()?.forEach { f ->
                            if (f.isFile) {
                                bytes += f.length()
                                try { f.delete() } catch (_: Exception) {}
                            }
                        }
                    }
                    cleanTmp(context.cacheDir)
                    cleanTmp(context.externalCacheDir)
                    bytes
                }
                System.gc()
                delay(450)
                val ram = readRamInfo(context)
                val apps = withContext(Dispatchers.IO) { scanInstalledApps(context) }
                val riskCount = apps.count { !it.isSystem && it.installerSource == "Sideloaded / Unknown" }
                deviceSpace = readDeviceSpace(context)
                scanStatus = "Optimised RAM (${formatBytes(ram.availBytes)} free) • ${formatBytes(freedCacheBytes)} cache cleared • $riskCount sideloaded APK(s)"
            } catch (e: Throwable) {
                scanStatus = "Optimise error: ${e.message?.take(45) ?: "Please retry"}"
            } finally {
                optimising = false
            }
            triggerSmartScan()
        }
    }

    LaunchedEffect(requestSmartScanTick) {
        if (requestSmartScanTick > 0) triggerSmartScan()
    }

    LaunchedEffect(requestOptimiseTick) {
        if (requestOptimiseTick > 0) runOptimiseFlow()
    }

    LaunchedEffect(requestHackScanTick) {
        if (requestHackScanTick > 0) {
            val apps = withContext(Dispatchers.IO) { scanInstalledApps(context, includeSystemDetails = false) }
            val flagged = apps.filter { it.riskScore >= 1 }
            val highRisk = apps.filter { it.riskScore >= 2 }
            subRoute = ActiveRoute.Viruses
            val msg = if (flagged.isNotEmpty()) {
                val sampleNames = flagged.take(3).joinToString(", ") { it.appName }
                if (aiState.languageCode == "bn") {
                    "সতর্কতা! ${flagged.size}টি আননোন সোর্স অ্যাপ ${if (sampleNames.isNotBlank()) "($sampleNames)" else ""} ও ${highRisk.size}টি উচ্চ ঝুঁকির পারমিশন পাওয়া গেছে। Play Store-এর অ্যাপগুলো নিরাপদ রয়েছে।"
                } else {
                    "Security check: found ${flagged.size} sideloaded APK(s) (${highRisk.size} high-risk). Official Play Store apps are safe."
                }
            } else {
                if (aiState.languageCode == "bn") {
                    "সব ইনস্টল করা অ্যাপ পরীক্ষা সম্পন্ন—কোনো সন্দেহজনক আননোন সোর্স বা হ্যাক ঝুঁকি পাওয়া যায়নি। আপনার ফোন নিরাপদ রয়েছে।"
                } else {
                    "All installed apps passed security check — zero sideloaded threats or suspicious hack risks found."
                }
            }
            lastAiReply = msg
            speakAi(msg)
        }
    }

    fun openTool(tool: ToolId) {
        when (tool) {
            ToolId.DATA_USAGE -> subRoute = ActiveRoute.DataUsage
            ToolId.BATTERY -> subRoute = ActiveRoute.Battery
            ToolId.DEEP_CLEANUP -> {
                subRoute = ActiveRoute.Home
                bottomTab = 2
            }
            ToolId.RECENT_DELETED -> showBackupDialog = true
            ToolId.THEFT_PROTECTION -> subRoute = ActiveRoute.Theft
            ToolId.SD_ENGINE -> subRoute = ActiveRoute.Engine
            ToolId.PAYMENT_PROTECTION -> subRoute = ActiveRoute.Payment
            ToolId.APP_LOCK -> showAppLockDialog = true
            ToolId.PRIVATE_SAFE -> openSystemSettings(context, Settings.ACTION_SECURITY_SETTINGS, Settings.ACTION_PRIVACY_SETTINGS)
            ToolId.APP_PERMISSIONS -> subRoute = ActiveRoute.AppMgr("permissions")
            ToolId.EMERGENCY_SOS -> openSystemSettings(context, "android.settings.EMERGENCY_SETTINGS", Settings.ACTION_SECURITY_SETTINGS)
            ToolId.MEDICAL_INFO -> showMedicalDialog = true
            ToolId.INSTALL_SOURCES -> subRoute = ActiveRoute.AppMgr("sources")
            ToolId.RECOVER_SYSTEM -> subRoute = ActiveRoute.AppMgr("recover")
            ToolId.APP_CLONER -> openSystemSettings(context, "com.oplus.multiapp.APP_CLONER_SETTINGS", Settings.ACTION_APPLICATION_SETTINGS)
            ToolId.MULTIPLE_USERS -> openSystemSettings(context, Settings.ACTION_USER_DICTIONARY_SETTINGS, "android.settings.USER_SETTINGS", Settings.ACTION_SETTINGS)
            ToolId.KID_SPACE -> openSystemSettings(context, "android.settings.DIGITAL_WELLBEING_SETTINGS", Settings.ACTION_SETTINGS)
            ToolId.ALL_APPS -> subRoute = ActiveRoute.AppMgr("all")
        }
    }

    val totalReclaimable = remember(dupGroups) { dupGroups.sumOf { it.reclaimableBytes } }

    Box(modifier = Modifier.fillMaxSize()) {
        LiveTechBackground()

        Scaffold(
            containerColor = Color.Transparent,
            topBar = {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(Brush.horizontalGradient(listOf(DeepBlue, BrandBlue, SkyBlue)))
                        .statusBarsPadding()
                        .padding(horizontal = 16.dp, vertical = 12.dp)
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Image(
                            painter = painterResource(id = R.drawable.sd_logo),
                            contentDescription = "S.D.PHONE CLEANER",
                            modifier = Modifier
                                .size(42.dp)
                                .clip(RoundedCornerShape(11.dp))
                                .border(1.5.dp, Color.White.copy(alpha = 0.75f), RoundedCornerShape(11.dp))
                        )
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text("S.D.PHONE CLEANER", color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp)
                            Text(
                                if (totalFreedSession > 0L) "Freed ${formatBytes(totalFreedSession)} • v${BuildConfig.VERSION_NAME}"
                                else "Smart Storage & Security • v${BuildConfig.VERSION_NAME}",
                                color = Color.White.copy(alpha = 0.90f),
                                fontSize = 11.sp
                            )
                        }
                        IconButton(onClick = { showAiDialog = true }) {
                            Icon(Icons.Rounded.RecordVoiceOver, contentDescription = "AI Voice & Account", tint = Color.White)
                        }
                        IconButton(onClick = {
                            checkingUpdate = true
                            updateCheckMessage = "🔄 Checking for updates..."
                            scope.launch {
                                val upd = checkLatestRelease(BuildConfig.CI_BUILD_NUMBER, BuildConfig.VERSION_NAME, BuildConfig.VERSION_CODE)
                                checkingUpdate = false
                                if (upd != null) {
                                    availableUpdate = upd
                                    updateCheckMessage = "🔔 New update available: ${upd.title}"
                                    showUpdateDialog = true
                                } else {
                                    updateCheckMessage = "✅ Already up to date (v${BuildConfig.VERSION_NAME})"
                                }
                            }
                        }) {
                            BadgedBox(badge = { if (availableUpdate != null) Badge(containerColor = SafeGreen) }) {
                                Icon(Icons.Rounded.SystemUpdate, contentDescription = "Check Updates", tint = Color.White)
                            }
                        }
                    }
                }
            },
            bottomBar = {
                NavigationBar(containerColor = Color.White.copy(alpha = 0.96f), tonalElevation = 8.dp) {
                    NavigationBarItem(
                        selected = subRoute == ActiveRoute.Home && bottomTab == 0,
                        onClick = { subRoute = ActiveRoute.Home; bottomTab = 0 },
                        icon = { Icon(Icons.Rounded.Home, contentDescription = null) },
                        label = { Text("Home") },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = BrandBlue, selectedTextColor = DeepBlue, indicatorColor = SoftBlue)
                    )
                    NavigationBarItem(
                        selected = subRoute is ActiveRoute.Storage || (subRoute == ActiveRoute.Home && bottomTab == 1),
                        onClick = { subRoute = ActiveRoute.Home; bottomTab = 1 },
                        icon = { Icon(Icons.Rounded.FolderOpen, contentDescription = null) },
                        label = { Text("Social & Files") },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = BrandBlue, selectedTextColor = DeepBlue, indicatorColor = SoftBlue)
                    )
                    NavigationBarItem(
                        selected = subRoute == ActiveRoute.Home && bottomTab == 2,
                        onClick = { subRoute = ActiveRoute.Home; bottomTab = 2 },
                        icon = { Icon(Icons.Rounded.AutoAwesomeMotion, contentDescription = null) },
                        label = { Text("Duplicates") },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = BrandBlue, selectedTextColor = DeepBlue, indicatorColor = SoftBlue)
                    )
                    NavigationBarItem(
                        selected = subRoute == ActiveRoute.Home && bottomTab == 3,
                        onClick = { subRoute = ActiveRoute.Home; bottomTab = 3 },
                        icon = { Icon(Icons.Rounded.GridView, contentDescription = null) },
                        label = { Text("Utilities") },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = BrandBlue, selectedTextColor = DeepBlue, indicatorColor = SoftBlue)
                    )
                }
            },
            floatingActionButton = {
                if (selectedUris.isNotEmpty()) {
                    ExtendedFloatingActionButton(
                        onClick = {
                            permissionChecked = false
                            showPermissionDialog = true
                        },
                        containerColor = DangerRed,
                        contentColor = Color.White,
                        icon = { Icon(Icons.Rounded.DeleteSweep, contentDescription = null) },
                        text = { Text("Clean (${selectedUris.size})") }
                    )
                }
            }
        ) { pad ->
            val adviceText = buildAndroidScreenAdvice(
                subRoute = subRoute,
                bottomTab = bottomTab,
                itemCount = itemsList.size,
                dupGroupCount = dupGroups.size,
                reclaimBytes = totalReclaimable,
                aiState = aiState
            )
            Column(modifier = Modifier.padding(pad).fillMaxSize()) {
                AiCopilotBanner(
                    advice = when {
                        micListeningNow -> if (aiState.languageCode == "bn") "🎙️ শুনছি... বলুন (বন্ধ করতে মাইকে ট্যাপ করুন)" else "🎙️ Listening in ${aiState.languageCode.uppercase()}... Speak now"
                        liveMicOn && aiSpeakingNow -> if (aiState.languageCode == "bn") "🔊 বলছি... মাঝখানে কথা বললেই শুনব (বার্জ-ইন চালু)" else "🔊 Speaking — interrupt anytime to talk"
                        !lastAiReply.isNullOrBlank() -> if (!lastHeardText.isNullOrBlank()) "\"$lastHeardText\" → $lastAiReply" else lastAiReply!!
                        else -> adviceText
                    },
                    aiEnabled = aiState.aiEnabled,
                    liveMicOn = liveMicOn,
                    onSpeak = { speakAi(lastAiReply ?: adviceText) },
                    onToggleMute = {
                        val nextOn = !aiState.aiEnabled
                        val updated = aiState.copy(aiEnabled = nextOn)
                        aiState = updated
                        saveAiBrainState(context, updated)
                        if (!nextOn) {
                            liveMicOn = false
                            micListeningNow = false
                            aiSpeakingNow = false
                            cancelScheduledRelisten()
                            stopBargeInWatcher()
                            try { tts.stop() } catch (_: Exception) {}
                            try { speechRecognizer?.cancel() } catch (_: Exception) {}
                        } else {
                            speakAi(adviceText, updated)
                        }
                    },
                    onMic = {
                        if (liveMicOn) {
                            liveMicOn = false
                            micListeningNow = false
                            aiSpeakingNow = false
                            cancelScheduledRelisten()
                            stopBargeInWatcher()
                            try { tts.stop() } catch (_: Exception) {}
                            try { speechRecognizer?.cancel() } catch (_: Exception) {}
                        } else {
                            val hasRec = context.checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
                            if (hasRec) {
                                liveMicOn = true
                                startInlineListening()
                            } else {
                                recordAudioPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                            }
                        }
                    },
                    onAskText = {
                        askAiInput = ""
                        showAskAiDialog = true
                    },
                    onConfig = { showAiDialog = true }
                )
                Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
                    when (val route = subRoute) {
                    ActiveRoute.Home -> {
                        when (bottomTab) {
                            0 -> OverviewHubScreen(
                                deviceSpace = deviceSpace,
                                itemsList = itemsList,
                                dupGroups = dupGroups,
                                totalReclaimable = totalReclaimable,
                                pinnedTools = pinnedTools,
                                scanning = scanning,
                                optimising = optimising,
                                scanStatus = scanStatus,
                                availableUpdate = availableUpdate,
                                updateCheckMessage = updateCheckMessage,
                                onOpenUpdate = { showUpdateDialog = true },
                                onOptimise = { runOptimiseFlow() },
                                onSmartScan = { triggerSmartScan() },
                                onOpenStorage = { subRoute = ActiveRoute.Storage("All") },
                                onOpenStorageFilter = { subRoute = ActiveRoute.Storage(it) },
                                onOpenViruses = { subRoute = ActiveRoute.Viruses },
                                onOpenBoost = { subRoute = ActiveRoute.Boost },
                                onOpenApps = { subRoute = ActiveRoute.AppMgr("manage") },
                                onOpenTool = { openTool(it) },
                                onEditTools = { showToolsEditor = true }
                            )
                            1 -> StorageAndSocialScreen(
                                itemsList = itemsList,
                                initialFilter = "All",
                                selectedUris = selectedUris,
                                onPickFolder = { folderPicker.launch(null) },
                                onPreview = { previewItem = it },
                                onToggle = { uri, checked ->
                                    selectedUris = if (checked) selectedUris + uri else selectedUris - uri
                                }
                            )
                            2 -> DuplicatesScreen(
                                dupGroups = dupGroups,
                                totalReclaimable = totalReclaimable,
                                selectedUris = selectedUris,
                                onSelectAllExtras = {
                                    val extras = dupGroups.flatMap { it.items.drop(1) }.map { it.uri }.toSet()
                                    selectedUris = selectedUris + extras
                                },
                                onClearSelection = { selectedUris = emptySet() },
                                onPreview = { previewItem = it },
                                onToggle = { uri, checked ->
                                    selectedUris = if (checked) selectedUris + uri else selectedUris - uri
                                }
                            )
                            3 -> AllUtilitiesScreen(
                                pinnedTools = pinnedTools,
                                onOpenTool = { openTool(it) },
                                onEditTools = { showToolsEditor = true }
                            )
                        }
                    }
                    is ActiveRoute.Storage -> StorageAndSocialScreen(
                        itemsList = itemsList,
                        initialFilter = route.filter,
                        selectedUris = selectedUris,
                        onPickFolder = { folderPicker.launch(null) },
                        onPreview = { previewItem = it },
                        onToggle = { uri, checked ->
                            selectedUris = if (checked) selectedUris + uri else selectedUris - uri
                        },
                        onBack = { subRoute = ActiveRoute.Home }
                    )
                    ActiveRoute.Viruses -> VirusRiskScreen(
                        onBack = { subRoute = ActiveRoute.Home },
                        onOpenStorage = { subRoute = ActiveRoute.Storage("All") },
                        onOpenBoost = { subRoute = ActiveRoute.Boost },
                        externalScanTick = requestHackScanTick
                    )
                    ActiveRoute.Boost -> SystemBoostScreen(
                        onBack = { subRoute = ActiveRoute.Home },
                        onOpenStorage = { subRoute = ActiveRoute.Storage("All") },
                        onOpenVirus = { subRoute = ActiveRoute.Viruses }
                    )
                    is ActiveRoute.AppMgr -> AppManagementScreen(
                        mode = route.mode,
                        onBack = { subRoute = ActiveRoute.Home }
                    )
                    ActiveRoute.DataUsage -> DataUsageScreen(onBack = { subRoute = ActiveRoute.Home })
                    ActiveRoute.Battery -> BatteryHealthScreen(onBack = { subRoute = ActiveRoute.Home })
                    ActiveRoute.Theft -> TheftProtectionScreen(onBack = { subRoute = ActiveRoute.Home })
                    ActiveRoute.Engine -> SDEngineScreen(
                        totalReclaimable = totalReclaimable,
                        onBack = { subRoute = ActiveRoute.Home },
                        onOpenDuplicates = { subRoute = ActiveRoute.Home; bottomTab = 2 }
                    )
                    ActiveRoute.Payment -> PaymentProtectionScreen(onBack = { subRoute = ActiveRoute.Home })
                }
            }
            }
        }

        LaunchedEffect(updateCheckMessage) {
            val msg = updateCheckMessage
            if (!msg.isNullOrBlank() && !msg.startsWith("🔔") && !msg.startsWith("🔄")) {
                delay(3500)
                if (updateCheckMessage == msg) {
                    updateCheckMessage = null
                }
            }
        }

        AnimatedVisibility(
            visible = !updateCheckMessage.isNullOrBlank(),
            enter = fadeIn(tween(220)) + slideInVertically(initialOffsetY = { -it / 2 }),
            exit = fadeOut(tween(350)),
            modifier = Modifier
                .align(Alignment.TopCenter)
                .statusBarsPadding()
                .padding(top = 68.dp, start = 16.dp, end = 16.dp)
        ) {
            Surface(
                color = if (availableUpdate != null) Color(0xD9065F46) else Color(0xD6061A40),
                shape = RoundedCornerShape(999.dp),
                shadowElevation = 10.dp,
                modifier = Modifier
                    .border(1.2.dp, Color(0xFF38BDF8).copy(alpha = 0.85f), RoundedCornerShape(999.dp))
                    .clickable {
                        if (availableUpdate != null) showUpdateDialog = true
                        else updateCheckMessage = null
                    }
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 9.dp)
                ) {
                    Icon(
                        Icons.Rounded.SystemUpdate,
                        contentDescription = null,
                        tint = Color(0xFF7DD3FC),
                        modifier = Modifier.size(16.dp)
                    )
                    Spacer(Modifier.width(8.dp))
                    Text(
                        updateCheckMessage ?: "",
                        color = Color.White,
                        fontSize = 12.5.sp,
                        fontWeight = FontWeight.Bold
                    )
                }
            }
        }
    }

    if (showAiDialog) {
        AiOnboardingDialog(
            context = context,
            current = aiState,
            onDismiss = { showAiDialog = false },
            onTestVoice = { previewState -> speakAi(timeGreeting(previewState), previewState) },
            onSave = { updated ->
                aiState = updated
                saveAiBrainState(context, updated)
                showAiDialog = false
                if (updated.aiEnabled) speakAi(timeGreeting(updated), updated)
            }
        )
    }

    if (showToolsEditor) {
        ToolsEditorDialog(
            currentPinned = pinnedTools,
            onDismiss = { showToolsEditor = false },
            onSave = { updated ->
                pinnedTools = updated
                savePinnedTools(context, updated)
                showToolsEditor = false
            }
        )
    }

    if (showMedicalDialog) {
        MedicalCardDialog(
            context = context,
            onDismiss = { showMedicalDialog = false }
        )
    }

    if (showAppLockDialog) {
        AppLockDialog(
            context = context,
            onDismiss = { showAppLockDialog = false }
        )
    }

    if (showBackupDialog) {
        RecentDeletedBackupDialog(
            context = context,
            items = backupItems,
            onRestore = { entry ->
                scope.launch {
                    val (ok, msg) = restoreBackupVaultItem(context, entry)
                    backupItems = loadBackupVaultItems(context)
                    Toast.makeText(context, msg, Toast.LENGTH_LONG).show()
                    if (ok) runDirectScan()
                }
            },
            onErase = { entry ->
                scope.launch {
                    backupItems = deleteBackupVaultItem(context, entry)
                }
            },
            onClearAll = {
                scope.launch {
                    backupItems = clearBackupVault(context)
                }
            },
            onDismiss = { showBackupDialog = false }
        )
    }

    if (showUpdateDialog) {
        val upd = availableUpdate
        AlertDialog(
            onDismissRequest = {
                if (!checkingUpdate) showUpdateDialog = false
            },
            containerColor = Color.White,
            icon = { Icon(Icons.Rounded.SystemUpdate, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(34.dp)) },
            title = {
                Text(
                    when {
                        checkingUpdate -> "Checking for Updates..."
                        upd != null -> "You Are Using an Old Version"
                        else -> "Software Version Status"
                    },
                    color = DeepBlue,
                    fontWeight = FontWeight.ExtraBold
                )
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (checkingUpdate) {
                        LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                        Text(
                            "Checking GitHub releases for S.D.PHONE CLEANER v${BuildConfig.VERSION_NAME}...",
                            fontSize = 13.sp,
                            color = Color(0xFF334155)
                        )
                    } else if (upd != null) {
                        Text(
                            "Installed: v${BuildConfig.VERSION_NAME} (Build #${BuildConfig.CI_BUILD_NUMBER})\nNew: ${upd.title}\n\nTap Download to upgrade right now.",
                            fontSize = 13.sp,
                            color = Color(0xFF334155)
                        )
                    } else {
                        Text(
                            "✅ You are already on the latest version!\n\nInstalled: v${BuildConfig.VERSION_NAME} (Build #${BuildConfig.CI_BUILD_NUMBER})",
                            fontSize = 13.sp,
                            color = Color(0xFF065F46),
                            fontWeight = FontWeight.SemiBold
                        )
                    }
                }
            },
            confirmButton = {
                if (!checkingUpdate && upd != null) {
                    Button(
                        colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                        onClick = {
                            showUpdateDialog = false
                            try {
                                context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(upd.downloadUrl)))
                            } catch (_: Exception) {
                            }
                        }
                    ) { Text("Download Update") }
                } else if (!checkingUpdate) {
                    Button(
                        colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                        onClick = { showUpdateDialog = false }
                    ) { Text("OK") }
                }
            },
            dismissButton = {
                TextButton(onClick = {
                    checkingUpdate = false
                    showUpdateDialog = false
                }) { Text(if (checkingUpdate) "Hide" else "Close") }
            }
        )
    }

    previewItem?.let { item ->
        val pool = itemsList.filter { it.category == item.category }.ifEmpty { itemsList }
        FilePreviewDialog(
            item = item,
            previewPool = pool,
            onNavigateItem = { previewItem = it },
            onDismiss = { previewItem = null }
        )
    }

    if (showAskAiDialog) {
        AlertDialog(
            onDismissRequest = { showAskAiDialog = false },
            containerColor = Color.White,
            icon = { Icon(Icons.Rounded.AutoAwesome, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(30.dp)) },
            title = { Text("Ask S.D. AI (${aiState.languageCode.uppercase()})", color = DeepBlue, fontWeight = FontWeight.ExtraBold, fontSize = 16.sp) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = askAiInput,
                        onValueChange = { askAiInput = it },
                        placeholder = {
                            Text(
                                if (aiState.languageCode == "bn") "লিখুন: তুমি কী করতে পারো? / ফোন হ্যাক?"
                                else "Ask: What can you do? / Hack check / Photos...",
                                fontSize = 12.sp
                            )
                        },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Text(
                        if (aiState.languageCode == "bn") "উদাহরণ: তুমি আমার জন্য কী করতে পারো?, স্মার্ট স্ক্যান, ফোন হ্যাক চেক"
                        else "Examples: What can you do?, Smart Scan, Hack Check, Duplicates",
                        fontSize = 11.sp,
                        color = Color(0xFF64748B)
                    )
                }
            },
            confirmButton = {
                Button(
                    colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                    onClick = {
                        val q = askAiInput.trim()
                        showAskAiDialog = false
                        if (q.isNotBlank()) {
                            dispatchVoiceCommand(q)
                        }
                    }
                ) { Text("Ask") }
            },
            dismissButton = {
                TextButton(onClick = { showAskAiDialog = false }) { Text("Close") }
            }
        )
    }

    if (showPermissionDialog) {
        val selectedTotal = itemsList.filter { it.uri in selectedUris }.sumOf { it.sizeBytes }
        AlertDialog(
            onDismissRequest = { showPermissionDialog = false },
            containerColor = Color.White,
            icon = { Icon(Icons.Rounded.Security, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(34.dp)) },
            title = { Text("Permission Required Before Deleting", color = DeepBlue, fontWeight = FontWeight.ExtraBold, fontSize = 17.sp) },
            text = {
                Column {
                    Text(
                        "Review selected files before deleting:\n${selectedUris.size} item(s) • Total ${formatBytes(selectedTotal)}\n♻️ Recoverable backup copy is saved automatically in Recent Deleted & Backup Vault (up to 64 MB/file).",
                        fontSize = 13.sp,
                        color = Color(0xFF334155)
                    )
                    Spacer(Modifier.height(12.dp))
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(SoftBlue)
                            .clickable { permissionChecked = !permissionChecked }
                            .padding(8.dp)
                    ) {
                        Checkbox(checked = permissionChecked, onCheckedChange = { permissionChecked = it })
                        Text("I give explicit permission to delete these files.", fontWeight = FontWeight.SemiBold, fontSize = 13.sp, color = DeepBlue)
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = permissionChecked,
                    colors = ButtonDefaults.buttonColors(containerColor = DangerRed),
                    onClick = {
                        showPermissionDialog = false
                        val targets = selectedUris.toList()
                        val selectedItems = itemsList.filter { it.uri in selectedUris }
                        val mediaUris = targets.filter { it.authority == MediaStore.AUTHORITY }
                        val docUris = targets.filterNot { it.authority == MediaStore.AUTHORITY }

                        if (docUris.isNotEmpty()) {
                            val docItems = selectedItems.filter { it.uri in docUris }
                            scope.launch {
                                val docStaged = stageBackupCopiesForItems(context, docItems)
                                val deletedDocs = withContext(Dispatchers.IO) {
                                    docUris.filter { u ->
                                        DocumentFile.fromSingleUri(context, u)?.delete() == true
                                    }.toSet()
                                }
                                if (deletedDocs.isNotEmpty()) {
                                    val keptBackups = docStaged.filter { b -> docItems.any { it.uri in deletedDocs && it.name == b.name } }
                                    commitBackupItems(context, keptBackups)
                                    discardBackupItems(context, docStaged - keptBackups.toSet())
                                    backupItems = loadBackupVaultItems(context)
                                    val freed = itemsList.filter { it.uri in deletedDocs }.sumOf { it.sizeBytes }
                                    totalFreedSession += freed
                                    itemsList = itemsList.filterNot { it.uri in deletedDocs }
                                    dupGroups = rebuildDupGroupsAfterDelete(dupGroups, deletedDocs)
                                    selectedUris = selectedUris - deletedDocs
                                    deviceSpace = readDeviceSpace(context)
                                } else {
                                    discardBackupItems(context, docStaged)
                                }
                            }
                        }

                        if (mediaUris.isNotEmpty()) {
                            val mediaItems = selectedItems.filter { it.uri in mediaUris }
                            scope.launch {
                                val staged = stageBackupCopiesForItems(context, mediaItems)
                                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                                    pendingMediaBackups = staged
                                    val pi = MediaStore.createDeleteRequest(context.contentResolver, mediaUris)
                                    deleteLauncher.launch(IntentSenderRequest.Builder(pi.intentSender).build())
                                } else {
                                    val deletedMedia = withContext(Dispatchers.IO) {
                                        mediaUris.filter { u ->
                                            try {
                                                context.contentResolver.delete(u, null, null) > 0
                                            } catch (_: Exception) {
                                                false
                                            }
                                        }.toSet()
                                    }
                                    if (deletedMedia.isNotEmpty()) {
                                        val keptBackups = staged.filter { b -> mediaItems.any { it.uri in deletedMedia && it.name == b.name } }
                                        commitBackupItems(context, keptBackups)
                                        discardBackupItems(context, staged - keptBackups.toSet())
                                        backupItems = loadBackupVaultItems(context)
                                        val freed = itemsList.filter { it.uri in deletedMedia }.sumOf { it.sizeBytes }
                                        totalFreedSession += freed
                                        itemsList = itemsList.filterNot { it.uri in deletedMedia }
                                        dupGroups = rebuildDupGroupsAfterDelete(dupGroups, deletedMedia)
                                        selectedUris = selectedUris - deletedMedia
                                        deviceSpace = readDeviceSpace(context)
                                    } else {
                                        discardBackupItems(context, staged)
                                    }
                                }
                            }
                        }
                    }
                ) { Text("Grant Permission & Delete") }
            },
            dismissButton = { TextButton(onClick = { showPermissionDialog = false }) { Text("Cancel") } }
        )
    }
}

@Composable
private fun OverviewHubScreen(
    deviceSpace: DeviceSpaceInfo,
    itemsList: List<PhoneItem>,
    dupGroups: List<DuplicateGroup>,
    totalReclaimable: Long,
    pinnedTools: List<ToolId>,
    scanning: Boolean,
    optimising: Boolean,
    scanStatus: String,
    availableUpdate: UpdateInfo?,
    updateCheckMessage: String?,
    onOpenUpdate: () -> Unit,
    onOptimise: () -> Unit,
    onSmartScan: () -> Unit,
    onOpenStorage: () -> Unit,
    onOpenStorageFilter: (String) -> Unit,
    onOpenViruses: () -> Unit,
    onOpenBoost: () -> Unit,
    onOpenApps: () -> Unit,
    onOpenTool: (ToolId) -> Unit,
    onEditTools: () -> Unit
) {
    val usedPct = if (deviceSpace.totalBytes > 0) (deviceSpace.usedBytes.toFloat() / deviceSpace.totalBytes.toFloat()).coerceIn(0f, 1f) else 0f
    val scorePts = (98 - (usedPct * 42).toInt() - (dupGroups.size * 2).coerceAtMost(20)).coerceIn(35, 99)

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (availableUpdate != null) {
            val upd = availableUpdate
            Surface(
                color = Color(0xFFECFDF5),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .border(1.dp, Color(0xFFA7F3D0), RoundedCornerShape(14.dp))
                    .clickable { onOpenUpdate() }
            ) {
                Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.NewReleases, contentDescription = null, tint = SafeGreen)
                    Spacer(Modifier.width(10.dp))
                    Column(Modifier.weight(1f)) {
                        Text("Update Ready: ${upd.title}", fontWeight = FontWeight.Bold, color = Color(0xFF065F46), fontSize = 13.sp)
                        Text("Tap to download latest version", fontSize = 11.sp, color = Color(0xFF047857))
                    }
                    Icon(Icons.Rounded.ChevronRight, contentDescription = null, tint = SafeGreen)
                }
            }
        }

        // Hero Score & Storage Card with live orbital sweep
        val radarSpin = rememberInfiniteTransition(label = "radar").animateFloat(
            initialValue = 0f,
            targetValue = 360f,
            animationSpec = infiniteRepeatable(tween(4200, easing = LinearEasing), RepeatMode.Restart),
            label = "radarSpin"
        )
        Card(
            shape = RoundedCornerShape(24.dp),
            elevation = CardDefaults.cardElevation(defaultElevation = 10.dp),
            modifier = Modifier
                .fillMaxWidth()
                .border(1.5.dp, Color(0xFF38BDF8).copy(alpha = 0.72f), RoundedCornerShape(24.dp))
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Brush.linearGradient(listOf(Color(0xFF041533), Color(0xFF0A2D6E), BrandBlue, SkyBlue)))
            ) {
                // Floating 3D tech glow capsules inside JARVIS Hero Banner
                val floatOffset = (radarSpin.value / 360f) * 2f * PI.toFloat()
                listOf(
                    Triple(Icons.Rounded.Security, 0.78f, 0.16f),
                    Triple(Icons.Rounded.Bolt, 0.90f, 0.48f),
                    Triple(Icons.Rounded.RocketLaunch, 0.66f, 0.72f)
                ).forEachIndexed { i, (ic, rx, ry) ->
                    Box(
                        modifier = Modifier
                            .align(Alignment.TopStart)
                            .graphicsLayer {
                                translationX = 760f * rx + 14f * cos(floatOffset + i)
                                translationY = 340f * ry + 12f * sin(floatOffset * 1.4f + i)
                                rotationZ = 14f * sin(floatOffset + i)
                            }
                            .size(34.dp)
                            .clip(CircleShape)
                            .background(Color.White.copy(alpha = 0.14f))
                            .border(1.dp, Color(0xFF7DD3FC).copy(alpha = 0.5f), CircleShape),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(ic, contentDescription = null, tint = Color.White.copy(alpha = 0.85f), modifier = Modifier.size(18.dp))
                    }
                }
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth().padding(14.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Box(modifier = Modifier.size(90.dp), contentAlignment = Alignment.Center) {
                            Canvas(modifier = Modifier.fillMaxSize()) {
                                val rOuter = size.minDimension / 2f - 4f
                                val cx = size.width / 2f
                                val cy = size.height / 2f
                                // JARVIS degree ticks
                                for (deg in 0 until 360 step 20) {
                                    val rad = ((deg + radarSpin.value * 0.3f) * PI / 180.0).toFloat()
                                    drawLine(
                                        color = Color(0xFF7DD3FC).copy(alpha = 0.45f),
                                        start = Offset(cx + (rOuter - 5f) * cos(rad), cy + (rOuter - 5f) * sin(rad)),
                                        end = Offset(cx + rOuter * cos(rad), cy + rOuter * sin(rad)),
                                        strokeWidth = 2f
                                    )
                                }
                                drawArc(
                                    color = Color.White.copy(alpha = 0.20f),
                                    startAngle = -90f,
                                    sweepAngle = 360f,
                                    useCenter = false,
                                    style = Stroke(width = 16f, cap = StrokeCap.Round)
                                )
                                // Counter-rotating cyan JARVIS HUD arc
                                drawArc(
                                    color = Color(0xFF38BDF8).copy(alpha = 0.78f),
                                    startAngle = -radarSpin.value * 1.4f,
                                    sweepAngle = 110f,
                                    useCenter = false,
                                    style = Stroke(width = 5f, cap = StrokeCap.Round)
                                )
                                // Clockwise outer JARVIS arc
                                drawArc(
                                    color = Color(0xFFBAE6FD).copy(alpha = 0.8f),
                                    startAngle = radarSpin.value,
                                    sweepAngle = 70f,
                                    useCenter = false,
                                    style = Stroke(width = 4f, cap = StrokeCap.Round)
                                )
                                drawArc(
                                    color = Color.White,
                                    startAngle = -90f,
                                    sweepAngle = 360f * (scorePts / 100f),
                                    useCenter = false,
                                    style = Stroke(width = 16f, cap = StrokeCap.Round)
                                )
                            }
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text("$scorePts", fontWeight = FontWeight.ExtraBold, fontSize = 27.sp, color = Color.White)
                                Text("HUD", fontSize = 10.sp, color = Color(0xFF7DD3FC), fontWeight = FontWeight.ExtraBold)
                            }
                        }
                        Spacer(Modifier.width(16.dp))
                        Column(Modifier.weight(1f)) {
                            Text(
                                if (scorePts >= 80) "System in Good Condition" else "Cleanup Recommended",
                                color = Color.White,
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 16.sp
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(
                                "${formatHardwareTotalStorage(deviceSpace.totalBytes)} Total • ${formatBytes(deviceSpace.usedBytes)} / ${formatBytes(deviceSpace.totalBytes)}",
                                color = Color.White.copy(alpha = 0.94f),
                                fontSize = 12.5.sp,
                                fontWeight = FontWeight.SemiBold
                            )
                            Text(
                                "${formatBytes(deviceSpace.freeBytes)} Free",
                                color = Color(0xFFD1FAE5),
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }

                    Spacer(Modifier.height(10.dp))

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                        Button(
                            onClick = onOptimise,
                            colors = ButtonDefaults.buttonColors(containerColor = Color.White, contentColor = DeepBlue),
                            shape = RoundedCornerShape(24.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            Text(if (optimising) "Optimising..." else "Optimise", fontWeight = FontWeight.ExtraBold)
                        }
                        OutlinedButton(
                            onClick = onSmartScan,
                            shape = RoundedCornerShape(24.dp),
                            border = androidx.compose.foundation.BorderStroke(1.2.dp, Color.White.copy(alpha = 0.8f)),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = Color.White),
                            modifier = Modifier.weight(1f)
                        ) {
                            Text("Smart Scan", fontWeight = FontWeight.Bold)
                        }
                    }

                    if (scanning || optimising) {
                        Spacer(Modifier.height(8.dp))
                        LinearProgressIndicator(
                            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp)),
                            color = Color.White,
                            trackColor = Color.White.copy(alpha = 0.3f)
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Text(scanStatus, fontSize = 11.5.sp, color = Color.White.copy(alpha = 0.92f))
                }
            }
        }

        // 2x2 Core Hub Cards with Pastel Icon Tiles & Micro-Badges
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            HubCard(
                title = "🧹 Storage cleanup",
                subtitle = "${formatHardwareTotalStorage(deviceSpace.totalBytes)} • ${formatBytes(deviceSpace.freeBytes)} Free",
                badge = "Fast Clean",
                icon = Icons.Rounded.CleaningServices,
                tint = BrandBlue,
                modifier = Modifier.weight(1f),
                onClick = onOpenStorage
            )
            HubCard(
                title = "🛡️ Viruses & risks",
                subtitle = "APK & Payment Shield",
                badge = "Shielded",
                icon = Icons.Rounded.GppGood,
                tint = SafeGreen,
                modifier = Modifier.weight(1f),
                onClick = onOpenViruses
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            HubCard(
                title = "🚀 System boost",
                subtitle = "Live RAM & Trinity",
                badge = "Live RAM",
                icon = Icons.Rounded.RocketLaunch,
                tint = SkyBlue,
                modifier = Modifier.weight(1f),
                onClick = onOpenBoost
            )
            HubCard(
                title = "📦 App management",
                subtitle = "Sources & App Cloner",
                badge = "Control",
                icon = Icons.Rounded.Apps,
                tint = Color(0xFF6366F1),
                modifier = Modifier.weight(1f),
                onClick = onOpenApps
            )
        }

        // Quick Media & Social Cleaners strip (Phone Manager reference parity)
        Text("Media & Social Cleaners", fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, color = Color.White)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
            listOf(
                Triple("🖼️ Photos", "Photos", Icons.Rounded.Image),
                Triple("🎬 Videos", "Videos", Icons.Rounded.PlayCircle),
                Triple("📦 APKs", "APKs", Icons.Rounded.Android),
                Triple("💬 Social", "WhatsApp", Icons.Rounded.Chat)
            ).forEach { (title, filter, icon) ->
                Surface(
                    color = GlassWhite,
                    shape = RoundedCornerShape(14.dp),
                    modifier = Modifier
                        .weight(1f)
                        .border(1.dp, BorderBlue, RoundedCornerShape(14.dp))
                        .clickable { onOpenStorageFilter(filter) }
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.padding(vertical = 8.dp, horizontal = 4.dp)) {
                        Icon(icon, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.height(3.dp))
                        Text(title, fontWeight = FontWeight.Bold, fontSize = 10.5.sp, color = DeepBlue, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }

        // Tools Section + Edit Button
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
            Text("Tools & Protectors (UPI • Backup • Security)", fontWeight = FontWeight.ExtraBold, fontSize = 14.5.sp, color = Color.White)
            Spacer(Modifier.weight(1f))
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .clickable { onEditTools() }
                    .padding(horizontal = 8.dp, vertical = 4.dp)
            ) {
                Text("Edit", color = Color(0xFFBAE6FD), fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Spacer(Modifier.width(4.dp))
                Icon(Icons.Rounded.Edit, contentDescription = "Edit tools", tint = Color(0xFFBAE6FD), modifier = Modifier.size(16.dp))
            }
        }

        pinnedTools.chunked(2).forEach { pair ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                pair.forEach { tool ->
                    ToolPillCard(tool = tool, modifier = Modifier.weight(1f), onClick = { onOpenTool(tool) })
                }
                if (pair.size == 1) Spacer(Modifier.weight(1f))
            }
        }

        if (dupGroups.isNotEmpty()) {
            Surface(
                color = SoftBlue,
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .border(1.dp, BorderBlue, RoundedCornerShape(14.dp))
                    .clickable { onOpenTool(ToolId.DEEP_CLEANUP) }
            ) {
                Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.AutoAwesomeMotion, contentDescription = null, tint = DeepBlue)
                    Spacer(Modifier.width(10.dp))
                    Text(
                        "${dupGroups.size} duplicate group(s) found • Can free ${formatBytes(totalReclaimable)}",
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.sp,
                        color = DeepBlue,
                        modifier = Modifier.weight(1f)
                    )
                    Icon(Icons.Rounded.ChevronRight, contentDescription = null, tint = DeepBlue)
                }
            }
        }
    }
}

@Composable
private fun HubCard(
    title: String,
    subtitle: String,
    badge: String,
    icon: ImageVector,
    tint: Color,
    modifier: Modifier,
    onClick: () -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.96f)),
        elevation = CardDefaults.cardElevation(defaultElevation = 4.dp),
        shape = RoundedCornerShape(20.dp),
        modifier = modifier
            .border(1.dp, BorderBlue, RoundedCornerShape(20.dp))
            .clickable { onClick() }
    ) {
        Column(Modifier.padding(14.dp)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Top) {
                Box(
                    modifier = Modifier
                        .size(44.dp)
                        .clip(RoundedCornerShape(13.dp))
                        .background(tint.copy(alpha = 0.14f)),
                    contentAlignment = Alignment.Center
                ) {
                    Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(24.dp))
                }
                Surface(color = tint.copy(alpha = 0.12f), shape = RoundedCornerShape(999.dp)) {
                    Text(
                        badge,
                        fontSize = 9.5.sp,
                        fontWeight = FontWeight.ExtraBold,
                        color = tint,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                    )
                }
            }
            Spacer(Modifier.height(10.dp))
            Text(title, fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = Color(0xFF0F172A), maxLines = 1)
            Text(subtitle, fontSize = 11.sp, color = Color(0xFF64748B), maxLines = 2, overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.height(8.dp))
            Surface(color = SoftBlue, shape = RoundedCornerShape(999.dp)) {
                Text("Open →", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = DeepBlue, modifier = Modifier.padding(horizontal = 10.dp, vertical = 3.dp))
            }
        }
    }
}

@Composable
fun ToolIconFor(tool: ToolId): ImageVector {
    return when (tool) {
        ToolId.DATA_USAGE -> Icons.Rounded.DataUsage
        ToolId.BATTERY -> Icons.Rounded.BatteryChargingFull
        ToolId.DEEP_CLEANUP -> Icons.Rounded.CleaningServices
        ToolId.RECENT_DELETED -> Icons.Rounded.RestoreFromTrash
        ToolId.THEFT_PROTECTION -> Icons.Rounded.Security
        ToolId.SD_ENGINE -> Icons.Rounded.Hub
        ToolId.PAYMENT_PROTECTION -> Icons.Rounded.VerifiedUser
        ToolId.APP_LOCK -> Icons.Rounded.Lock
        ToolId.PRIVATE_SAFE -> Icons.Rounded.FolderShared
        ToolId.APP_PERMISSIONS -> Icons.Rounded.AdminPanelSettings
        ToolId.EMERGENCY_SOS -> Icons.Rounded.Warning
        ToolId.MEDICAL_INFO -> Icons.Rounded.MedicalServices
        ToolId.INSTALL_SOURCES -> Icons.Rounded.Android
        ToolId.RECOVER_SYSTEM -> Icons.Rounded.Restore
        ToolId.APP_CLONER -> Icons.Rounded.ContentCopy
        ToolId.MULTIPLE_USERS -> Icons.Rounded.Group
        ToolId.KID_SPACE -> Icons.Rounded.ChildCare
        ToolId.ALL_APPS -> Icons.Rounded.Apps
    }
}

@Composable
private fun ToolPillCard(tool: ToolId, modifier: Modifier, onClick: () -> Unit) {
    Card(
        colors = CardDefaults.cardColors(containerColor = Color.White.copy(alpha = 0.96f)),
        elevation = CardDefaults.cardElevation(defaultElevation = 3.dp),
        shape = RoundedCornerShape(16.dp),
        modifier = modifier
            .border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            .clickable { onClick() }
    ) {
        Row(Modifier.padding(horizontal = 11.dp, vertical = 11.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)).background(SoftBlue),
                contentAlignment = Alignment.Center
            ) {
                Text(tool.emoji, fontSize = 18.sp)
            }
            Spacer(Modifier.width(9.dp))
            Text(tool.title, fontWeight = FontWeight.Bold, fontSize = 12.sp, color = Color(0xFF0F172A), maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
            Icon(Icons.Rounded.ChevronRight, contentDescription = null, tint = Color(0xFF94A3B8), modifier = Modifier.size(16.dp))
        }
    }
}

@Composable
private fun AllUtilitiesScreen(
    pinnedTools: List<ToolId>,
    onOpenTool: (ToolId) -> Unit,
    onEditTools: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("All Tools & Utilities", fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = Color.White, modifier = Modifier.weight(1f))
            OutlinedButton(
                onClick = onEditTools,
                shape = RoundedCornerShape(10.dp),
                border = androidx.compose.foundation.BorderStroke(1.dp, Color(0xFF7DD3FC))
            ) {
                Text("Edit Home Tools", fontSize = 12.sp, color = Color(0xFFBAE6FD), fontWeight = FontWeight.Bold)
            }
        }

        val groups = listOf("Core", "Security", "Privacy", "Apps", "Utilities")
        groups.forEach { grp ->
            val tools = ToolId.entries.filter { it.group == grp }
            Text(grp, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color(0xFFBAE6FD))
            tools.chunked(2).forEach { pair ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    pair.forEach { t ->
                        Surface(
                            color = GlassWhite,
                            shape = RoundedCornerShape(14.dp),
                            modifier = Modifier
                                .weight(1f)
                                .border(1.dp, if (t in pinnedTools) BrandBlue else BorderBlue, RoundedCornerShape(14.dp))
                                .clickable { onOpenTool(t) }
                        ) {
                            Column(Modifier.padding(12.dp)) {
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Text(t.emoji, fontSize = 19.sp)
                                    Spacer(Modifier.width(6.dp))
                                    Icon(ToolIconFor(t), contentDescription = null, tint = BrandBlue, modifier = Modifier.size(17.dp))
                                }
                                Spacer(Modifier.height(6.dp))
                                Text(t.title, fontWeight = FontWeight.Bold, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text(t.subtitle, fontSize = 10.5.sp, color = Color(0xFF64748B), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                        }
                    }
                    if (pair.size == 1) Spacer(Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
private fun DuplicatesScreen(
    dupGroups: List<DuplicateGroup>,
    totalReclaimable: Long,
    selectedUris: Set<Uri>,
    onSelectAllExtras: () -> Unit,
    onClearSelection: () -> Unit,
    onPreview: (PhoneItem) -> Unit,
    onToggle: (Uri, Boolean) -> Unit
) {
    Column(Modifier.fillMaxSize().padding(14.dp)) {
        Card(
            colors = CardDefaults.cardColors(containerColor = GlassWhite),
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
        ) {
            Column(Modifier.padding(14.dp)) {
                Text(
                    if (dupGroups.isEmpty()) "No duplicates detected yet"
                    else "${dupGroups.size} Duplicate Group(s) • Can Free ${formatBytes(totalReclaimable)}",
                    fontWeight = FontWeight.ExtraBold,
                    color = DeepBlue,
                    fontSize = 15.sp
                )
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = onSelectAllExtras,
                        enabled = dupGroups.isNotEmpty(),
                        colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                        shape = RoundedCornerShape(10.dp)
                    ) { Text("Select Extra Copies", fontSize = 12.sp) }
                    OutlinedButton(
                        onClick = onClearSelection,
                        enabled = selectedUris.isNotEmpty(),
                        shape = RoundedCornerShape(10.dp)
                    ) { Text("Clear", fontSize = 12.sp, color = DeepBlue) }
                }
            }
        }
        Spacer(Modifier.height(10.dp))
        if (dupGroups.isEmpty()) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Surface(color = GlassWhite, shape = RoundedCornerShape(14.dp)) {
                    Text("Run Smart Scan from Home to detect exact & similar photos/files.", color = Color(0xFF475569), modifier = Modifier.padding(16.dp))
                }
            }
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
                items(dupGroups, key = { it.id }) { grp ->
                    Card(
                        colors = CardDefaults.cardColors(containerColor = GlassWhite),
                        shape = RoundedCornerShape(16.dp),
                        modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
                    ) {
                        Column(Modifier.padding(12.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Surface(color = SoftBlue, shape = RoundedCornerShape(8.dp)) {
                                    Text(
                                        grp.matchLabel,
                                        color = DeepBlue,
                                        fontWeight = FontWeight.Bold,
                                        fontSize = 11.sp,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
                                    )
                                }
                                Spacer(Modifier.width(8.dp))
                                Text(
                                    "${grp.items.size} copies • Free ${formatBytes(grp.reclaimableBytes)}",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 12.sp,
                                    color = Color(0xFF334155)
                                )
                            }
                            Spacer(Modifier.height(8.dp))
                            grp.items.forEachIndexed { idx, item ->
                                FileRowCard(
                                    item = item,
                                    checked = item.uri in selectedUris,
                                    tagText = if (idx == 0) "Keep Best" else "Duplicate",
                                    onPreview = { onPreview(item) },
                                    onToggle = { onToggle(item.uri, it) }
                                )
                                if (idx < grp.items.lastIndex) Spacer(Modifier.height(6.dp))
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ToolsEditorDialog(
    currentPinned: List<ToolId>,
    onDismiss: () -> Unit,
    onSave: (List<ToolId>) -> Unit
) {
    var selected by remember { mutableStateOf(currentPinned.toMutableList()) }

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Color.White,
        title = { Text("Add / Edit Home Tools", fontWeight = FontWeight.ExtraBold, color = DeepBlue) },
        text = {
            Column(modifier = Modifier.heightIn(max = 420.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Tap a tool to pin or remove it from Home:", fontSize = 12.sp, color = Color(0xFF475569))
                ToolId.entries.forEach { tool ->
                    val isPinned = tool in selected
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(if (isPinned) SoftBlue else Color(0xFFF8FAFC))
                            .border(1.dp, if (isPinned) BrandBlue else Color(0xFFE2E8F0), RoundedCornerShape(10.dp))
                            .clickable {
                                val next = selected.toMutableList()
                                if (isPinned) next.remove(tool) else next.add(tool)
                                selected = next
                            }
                            .padding(10.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(tool.emoji, fontSize = 18.sp)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text(tool.title, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                            Text(tool.subtitle, fontSize = 11.sp, color = Color.Gray)
                        }
                        Icon(
                            if (isPinned) Icons.Rounded.RemoveCircle else Icons.Rounded.AddCircle,
                            contentDescription = null,
                            tint = if (isPinned) DangerRed else BrandBlue
                        )
                    }
                }
            }
        },
        confirmButton = {
            Button(onClick = { onSave(selected.ifEmpty { DEFAULT_PINNED_TOOLS }) }, colors = ButtonDefaults.buttonColors(containerColor = BrandBlue)) {
                Text("Save Tools")
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } }
    )
}

@Composable
private fun MedicalCardDialog(context: Context, onDismiss: () -> Unit) {
    val existing = remember { loadMedicalCard(context) }
    var name by remember { mutableStateOf(existing.name) }
    var blood by remember { mutableStateOf(existing.bloodGroup) }
    var contact by remember { mutableStateOf(existing.emergencyContact) }
    var notes by remember { mutableStateOf(existing.notes) }

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Color.White,
        title = { Text("Emergency Medical Info", fontWeight = FontWeight.ExtraBold, color = DeepBlue) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedTextField(value = name, onValueChange = { name = it }, label = { Text("Full Name") }, singleLine = true)
                OutlinedTextField(value = blood, onValueChange = { blood = it }, label = { Text("Blood Group (e.g. O+)") }, singleLine = true)
                OutlinedTextField(value = contact, onValueChange = { contact = it }, label = { Text("Emergency Phone") }, singleLine = true)
                OutlinedTextField(value = notes, onValueChange = { notes = it }, label = { Text("Allergies / Conditions") })
                TextButton(onClick = { openSystemSettings(context, "android.settings.MEDICAL_INFO_SETTINGS", Settings.ACTION_SECURITY_SETTINGS) }) {
                    Text("Open Android System Medical Info >", fontSize = 12.sp, color = BrandBlue)
                }
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    saveMedicalCard(context, MedicalCardData(name, blood, contact, notes))
                    onDismiss()
                },
                colors = ButtonDefaults.buttonColors(containerColor = BrandBlue)
            ) { Text("Save Card") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Close") } }
    )
}

@Composable
private fun AppLockDialog(context: Context, onDismiss: () -> Unit) {
    var pin by remember { mutableStateOf(loadVaultPin(context)) }
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Color.White,
        title = { Text("App Lock & Privacy", fontWeight = FontWeight.ExtraBold, color = DeepBlue) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Set a 4-digit PIN for S.D.PHONE CLEANER or open your phone's system App Lock settings:", fontSize = 12.sp, color = Color(0xFF334155))
                OutlinedTextField(value = pin, onValueChange = { if (it.length <= 6) pin = it }, label = { Text("Vault PIN") }, singleLine = true)
                TextButton(onClick = { openSystemSettings(context, "com.oplus.safe.permission.APP_LOCK", Settings.ACTION_SECURITY_SETTINGS) }) {
                    Text("Open System App Lock Settings >", fontSize = 12.sp, color = BrandBlue)
                }
            }
        },
        confirmButton = {
            Button(onClick = { saveVaultPin(context, pin); onDismiss() }, colors = ButtonDefaults.buttonColors(containerColor = BrandBlue)) {
                Text("Save PIN")
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Close") } }
    )
}

@Composable
private fun RecentDeletedBackupDialog(
    context: Context,
    items: List<BackupDeletedItem>,
    onRestore: (BackupDeletedItem) -> Unit,
    onErase: (BackupDeletedItem) -> Unit,
    onClearAll: () -> Unit,
    onDismiss: () -> Unit
) {
    val totalBytes = remember(items) { items.sumOf { it.sizeBytes } }
    val fmt = remember { SimpleDateFormat("dd MMM, hh:mm a", Locale.getDefault()) }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            color = Color.White,
            shape = RoundedCornerShape(22.dp),
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .heightIn(max = 580.dp)
                .border(1.5.dp, BorderBlue, RoundedCornerShape(22.dp))
        ) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("♻️ Recent Deleted & Backup Vault", fontWeight = FontWeight.ExtraBold, color = DeepBlue, fontSize = 15.5.sp, modifier = Modifier.weight(1f))
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Rounded.Close, contentDescription = "Close", tint = DeepBlue)
                    }
                }
                Surface(color = SoftBlue, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                    Text(
                        "${items.size} backed-up item(s) • ${formatBytes(totalBytes)} recoverable\nFiles deleted inside S.D.PHONE CLEANER are saved here so you can restore photos, videos, or documents anytime.",
                        fontSize = 11.5.sp,
                        color = DeepBlue,
                        modifier = Modifier.padding(10.dp)
                    )
                }
                if (items.isEmpty()) {
                    Box(Modifier.fillMaxWidth().height(140.dp), contentAlignment = Alignment.Center) {
                        Text("No recently deleted backups yet.\nDeleted photos, videos, or files appear here automatically.", fontSize = 12.sp, color = Color(0xFF64748B))
                    }
                } else {
                    LazyColumn(modifier = Modifier.weight(1f, fill = false).heightIn(max = 330.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        items(items = items, key = { it.id }) { entry ->
                            Surface(
                                color = Color(0xFFF8FAFC),
                                shape = RoundedCornerShape(12.dp),
                                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(12.dp))
                            ) {
                                Row(Modifier.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                                    if (entry.category == "Photos") {
                                        val bmp = remember(entry.backupFilePath) {
                                            try {
                                                val opts = BitmapFactory.Options().apply { inSampleSize = 4 }
                                                BitmapFactory.decodeFile(entry.backupFilePath, opts)
                                            } catch (_: Exception) { null }
                                        }
                                        if (bmp != null) {
                                            Image(
                                                bitmap = bmp.asImageBitmap(),
                                                contentDescription = entry.name,
                                                contentScale = ContentScale.Crop,
                                                modifier = Modifier.size(44.dp).clip(RoundedCornerShape(8.dp))
                                            )
                                        } else {
                                            Text("🖼️", fontSize = 22.sp)
                                        }
                                    } else {
                                        Text(
                                            when (entry.category) {
                                                "Videos" -> "🎬"
                                                "Audio" -> "🎵"
                                                else -> "📄"
                                            },
                                            fontSize = 22.sp
                                        )
                                    }
                                    Spacer(Modifier.width(10.dp))
                                    Column(Modifier.weight(1f)) {
                                        Text(entry.name, fontWeight = FontWeight.Bold, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, color = Color(0xFF0F172A))
                                        Text("${entry.category} • ${formatBytes(entry.sizeBytes)} • ${fmt.format(Date(entry.deletedAtMs))}", fontSize = 10.5.sp, color = Color(0xFF64748B))
                                    }
                                    TextButton(onClick = { onRestore(entry) }) {
                                        Text("Restore", fontWeight = FontWeight.ExtraBold, fontSize = 11.5.sp, color = SafeGreen)
                                    }
                                    IconButton(onClick = { onErase(entry) }, modifier = Modifier.size(28.dp)) {
                                        Icon(Icons.Rounded.DeleteForever, contentDescription = "Erase permanently", tint = DangerRed, modifier = Modifier.size(18.dp))
                                    }
                                }
                            }
                        }
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (items.isNotEmpty()) {
                        OutlinedButton(onClick = onClearAll, modifier = Modifier.weight(1f), shape = RoundedCornerShape(10.dp)) {
                            Text("Clear Vault", color = DangerRed, fontWeight = FontWeight.Bold)
                        }
                    }
                    Button(onClick = onDismiss, modifier = Modifier.weight(1f), colors = ButtonDefaults.buttonColors(containerColor = BrandBlue), shape = RoundedCornerShape(10.dp)) {
                        Text("Close")
                    }
                }
            }
        }
    }
}

@Composable
private fun FilePreviewDialog(
    item: PhoneItem,
    previewPool: List<PhoneItem> = emptyList(),
    onNavigateItem: (PhoneItem) -> Unit = {},
    onDismiss: () -> Unit
) {
    val context = LocalContext.current
    val curIdx = previewPool.indexOfFirst { it.uri == item.uri }.takeIf { it >= 0 } ?: 0
    val canStep = previewPool.size > 1
    val lower = item.name.lowercase()
    val isVideo = item.category == "Videos"
    val isAudio = item.category == "Audio"
    val isPhoto = item.category == "Photos"
    val isPdf = lower.endsWith(".pdf")
    val isText = lower.endsWith(".txt") || lower.endsWith(".csv") || lower.endsWith(".json") ||
        lower.endsWith(".xml") || lower.endsWith(".log") || lower.endsWith(".md") ||
        lower.endsWith(".html") || lower.endsWith(".py") || lower.endsWith(".kt") || lower.endsWith(".js")

    fun openExternally() {
        try {
            val mime = context.contentResolver.getType(item.uri) ?: when {
                isVideo -> "video/*"
                isAudio -> "audio/*"
                isPhoto -> "image/*"
                isPdf -> "application/pdf"
                isText -> "text/plain"
                else -> "*/*"
            }
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(item.uri, mime)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            context.startActivity(Intent.createChooser(intent, "Open with"))
        } catch (_: Exception) {
            Toast.makeText(context, "No viewer app found for ${item.name}", Toast.LENGTH_SHORT).show()
        }
    }

    var fullscreenPhoto by remember { mutableStateOf(false) }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            color = Color.White,
            shape = RoundedCornerShape(22.dp),
            modifier = Modifier
                .fillMaxWidth(0.94f)
                .border(1.5.dp, BorderBlue, RoundedCornerShape(22.dp))
        ) {
            Column(
                modifier = Modifier
                    .padding(16.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        item.name,
                        fontWeight = FontWeight.ExtraBold,
                        color = DeepBlue,
                        fontSize = 15.sp,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f)
                    )
                    if (canStep) {
                        Surface(color = SoftBlue, shape = RoundedCornerShape(999.dp)) {
                            Text(
                                "${curIdx + 1} / ${previewPool.size}",
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                color = DeepBlue,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
                            )
                        }
                    }
                    IconButton(onClick = onDismiss) {
                        Icon(Icons.Rounded.Close, contentDescription = "Close", tint = DeepBlue)
                    }
                }

                Box(modifier = Modifier.fillMaxWidth()) {
                    key(item.uri) {
                        when {
                            isPhoto -> {
                                Box(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(290.dp)
                                        .clip(RoundedCornerShape(14.dp))
                                        .clickable { fullscreenPhoto = true }
                                ) {
                                    ThumbnailPreview(
                                        uri = item.uri,
                                        sizePx = 720,
                                        modifier = Modifier.fillMaxSize()
                                    )
                                    Surface(
                                        color = Color(0xFF061A40).copy(alpha = 0.72f),
                                        shape = RoundedCornerShape(999.dp),
                                        modifier = Modifier
                                            .align(Alignment.BottomCenter)
                                            .padding(bottom = 8.dp)
                                    ) {
                                        Text(
                                            "🔍 Tap photo to view fullscreen",
                                            color = Color.White,
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.Bold,
                                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                                        )
                                    }
                                }
                            }

                            isVideo -> {
                                Box(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(260.dp)
                                        .clip(RoundedCornerShape(14.dp))
                                        .background(Color.Black)
                                ) {
                                    AndroidView(
                                        modifier = Modifier.fillMaxSize(),
                                        factory = { ctx ->
                                            VideoView(ctx).apply {
                                                val controller = MediaController(ctx)
                                                controller.setAnchorView(this)
                                                setMediaController(controller)
                                                setVideoURI(item.uri)
                                                setOnPreparedListener { mp ->
                                                    mp.isLooping = true
                                                    mp.setVolume(1f, 1f)
                                                    start()
                                                }
                                            }
                                        }
                                    )
                                }
                            }

                    isAudio -> {
                        var isPlaying by remember(item.uri) { mutableStateOf(false) }
                        var durationMs by remember(item.uri) { mutableStateOf(1) }
                        var positionMs by remember(item.uri) { mutableStateOf(0) }
                        var audioError by remember(item.uri) { mutableStateOf<String?>(null) }

                        val player = remember(item.uri) {
                            try {
                                MediaPlayer().apply {
                                    setDataSource(context, item.uri)
                                    prepare()
                                    durationMs = duration.coerceAtLeast(1)
                                    start()
                                    isPlaying = true
                                    setOnCompletionListener { isPlaying = false }
                                }
                            } catch (e: Exception) {
                                audioError = "Preview blocked by codec — tap Open File below"
                                null
                            }
                        }

                        DisposableEffect(item.uri) {
                            onDispose {
                                try {
                                    player?.stop()
                                    player?.release()
                                } catch (_: Exception) {
                                }
                            }
                        }

                        LaunchedEffect(isPlaying, player) {
                            while (isPlaying && player != null) {
                                try {
                                    positionMs = player.currentPosition
                                    if (!player.isPlaying) isPlaying = false
                                } catch (_: Exception) {
                                    break
                                }
                                delay(250)
                            }
                        }

                        Surface(color = SoftBlue, shape = RoundedCornerShape(14.dp), modifier = Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(14.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                                Icon(Icons.Rounded.GraphicEq, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(42.dp))
                                Spacer(Modifier.height(6.dp))
                                if (audioError != null) {
                                    Text(audioError!!, fontSize = 12.sp, color = DangerRed)
                                } else {
                                    Slider(
                                        value = positionMs.toFloat().coerceIn(0f, durationMs.toFloat()),
                                        onValueChange = { pos ->
                                            positionMs = pos.toInt()
                                            try { player?.seekTo(positionMs) } catch (_: Exception) {}
                                        },
                                        valueRange = 0f..durationMs.toFloat()
                                    )
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                        Text("${positionMs / 1000}s", fontSize = 11.sp, color = DeepBlue)
                                        Text("${durationMs / 1000}s", fontSize = 11.sp, color = DeepBlue)
                                    }
                                    Spacer(Modifier.height(6.dp))
                                    Button(
                                        onClick = {
                                            if (player != null) {
                                                if (player.isPlaying) {
                                                    player.pause()
                                                    isPlaying = false
                                                } else {
                                                    player.start()
                                                    isPlaying = true
                                                }
                                            }
                                        },
                                        colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                                        shape = RoundedCornerShape(10.dp)
                                    ) {
                                        Icon(if (isPlaying) Icons.Rounded.Pause else Icons.Rounded.PlayArrow, contentDescription = null)
                                        Spacer(Modifier.width(6.dp))
                                        Text(if (isPlaying) "Pause Audio" else "Play Audio")
                                    }
                                }
                            }
                        }
                    }

                    isPdf -> {
                        var pageIndex by remember(item.uri) { mutableStateOf(0) }
                        var pageCount by remember(item.uri) { mutableStateOf(0) }
                        var pdfBitmap by remember(item.uri, pageIndex) { mutableStateOf<Bitmap?>(null) }

                        LaunchedEffect(item.uri, pageIndex) {
                            withContext(Dispatchers.IO) {
                                try {
                                    context.contentResolver.openFileDescriptor(item.uri, "r")?.use { pfd ->
                                        PdfRenderer(pfd).use { renderer ->
                                            pageCount = renderer.pageCount
                                            if (pageCount > 0) {
                                                val safeIdx = pageIndex.coerceIn(0, pageCount - 1)
                                                renderer.openPage(safeIdx).use { page ->
                                                    val bmp = Bitmap.createBitmap(
                                                        page.width.coerceAtLeast(1) * 2,
                                                        page.height.coerceAtLeast(1) * 2,
                                                        Bitmap.Config.ARGB_8888
                                                    )
                                                    bmp.eraseColor(android.graphics.Color.WHITE)
                                                    page.render(bmp, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                                                    pdfBitmap = bmp
                                                }
                                            }
                                        }
                                    }
                                } catch (_: Exception) {
                                    pdfBitmap = null
                                }
                            }
                        }

                        if (pdfBitmap != null) {
                            Image(
                                bitmap = pdfBitmap!!.asImageBitmap(),
                                contentDescription = "PDF Page",
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(320.dp)
                                    .clip(RoundedCornerShape(12.dp))
                                    .border(1.dp, BorderBlue, RoundedCornerShape(12.dp))
                            )
                            if (pageCount > 1) {
                                Row(
                                    Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    OutlinedButton(onClick = { if (pageIndex > 0) pageIndex-- }, enabled = pageIndex > 0) {
                                        Text("Prev")
                                    }
                                    Text("Page ${pageIndex + 1} / $pageCount", fontWeight = FontWeight.Bold, fontSize = 12.sp, color = DeepBlue)
                                    OutlinedButton(onClick = { if (pageIndex < pageCount - 1) pageIndex++ }, enabled = pageIndex < pageCount - 1) {
                                        Text("Next")
                                    }
                                }
                            }
                        } else {
                            Surface(color = SoftBlue, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                                Text("Tap Open File below to view this PDF document.", Modifier.padding(14.dp), fontSize = 12.sp, color = DeepBlue)
                            }
                        }
                    }

                    isText -> {
                        val content by produceState(initialValue = "Loading document...", key1 = item.uri) {
                            value = withContext(Dispatchers.IO) {
                                try {
                                    context.contentResolver.openInputStream(item.uri)?.use { stream ->
                                        val buf = ByteArray(16384)
                                        val read = stream.read(buf)
                                        if (read > 0) String(buf, 0, read, Charsets.UTF_8) else "(Empty document)"
                                    } ?: "Unable to read document"
                                } catch (_: Exception) {
                                    "Preview unavailable — tap Open File below"
                                }
                            }
                        }
                        Surface(
                            color = Color(0xFFF8FAFC),
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth().heightIn(min = 120.dp, max = 260.dp).border(1.dp, BorderBlue, RoundedCornerShape(12.dp))
                        ) {
                            Text(
                                content,
                                fontSize = 11.sp,
                                fontFamily = FontFamily.Monospace,
                                color = Color(0xFF0F172A),
                                modifier = Modifier.padding(10.dp).verticalScroll(rememberScrollState())
                            )
                        }
                    }

                    else -> {
                        Surface(color = SoftBlue, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                            Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Rounded.Description, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(34.dp))
                                Spacer(Modifier.width(10.dp))
                                Text("Tap Open File below to open with your phone's document or APK viewer.", fontSize = 12.sp, color = DeepBlue)
                            }
                        }
                    }
                }
                    }
                    if (canStep) {
                        IconButton(
                            onClick = {
                                val prev = (curIdx - 1 + previewPool.size) % previewPool.size
                                onNavigateItem(previewPool[prev])
                            },
                            modifier = Modifier
                                .align(Alignment.CenterStart)
                                .padding(start = 6.dp)
                                .size(38.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF061A40).copy(alpha = 0.70f))
                                .border(1.dp, Color(0xFF7DD3FC), CircleShape)
                        ) {
                            Icon(Icons.Rounded.ChevronLeft, contentDescription = "Previous", tint = Color.White, modifier = Modifier.size(24.dp))
                        }
                        IconButton(
                            onClick = {
                                val next = (curIdx + 1) % previewPool.size
                                onNavigateItem(previewPool[next])
                            },
                            modifier = Modifier
                                .align(Alignment.CenterEnd)
                                .padding(end = 6.dp)
                                .size(38.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF061A40).copy(alpha = 0.70f))
                                .border(1.dp, Color(0xFF7DD3FC), CircleShape)
                        ) {
                            Icon(Icons.Rounded.ChevronRight, contentDescription = "Next", tint = Color.White, modifier = Modifier.size(24.dp))
                        }
                    }
                }

                Surface(color = SoftBlue, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(10.dp)) {
                        Text("Category: ${item.category}${if (item.socialSource.isNotEmpty()) " (${item.socialSource})" else ""}", fontSize = 12.sp, color = DeepBlue, fontWeight = FontWeight.SemiBold)
                        Text("Size: ${formatBytes(item.sizeBytes)}", fontSize = 12.sp, color = Color(0xFF1E293B))
                        if (item.relPath.isNotBlank()) {
                            Text("Folder: ${item.relPath}", fontSize = 11.sp, color = Color(0xFF475569))
                        }
                    }
                }

                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { openExternally() }, modifier = Modifier.weight(1f), shape = RoundedCornerShape(10.dp)) {
                        Text("Open File", color = DeepBlue, fontWeight = FontWeight.Bold)
                    }
                    Button(onClick = onDismiss, modifier = Modifier.weight(1f), colors = ButtonDefaults.buttonColors(containerColor = BrandBlue), shape = RoundedCornerShape(10.dp)) {
                        Text("Close")
                    }
                }
            }
        }
    }

    if (fullscreenPhoto && isPhoto) {
        var zoomScale by remember(item.uri) { mutableStateOf(1f) }
        var zoomOffset by remember(item.uri) { mutableStateOf(Offset.Zero) }
        Dialog(
            onDismissRequest = { fullscreenPhoto = false },
            properties = DialogProperties(usePlatformDefaultWidth = false)
        ) {
            Surface(
                color = Color.Black.copy(alpha = 0.97f),
                modifier = Modifier.fillMaxSize()
            ) {
                Box(modifier = Modifier.fillMaxSize()) {
                    key(item.uri) {
                        ThumbnailPreview(
                            uri = item.uri,
                            sizePx = 1600,
                            contentScale = ContentScale.Fit,
                            highRes = true,
                            modifier = Modifier
                                .fillMaxSize()
                                .pointerInput(item.uri) {
                                    detectTransformGestures { _, pan, zoom, _ ->
                                        val nextScale = (zoomScale * zoom).coerceIn(1f, 4f)
                                        zoomScale = nextScale
                                        zoomOffset = if (nextScale > 1f) {
                                            Offset(zoomOffset.x + pan.x, zoomOffset.y + pan.y)
                                        } else {
                                            Offset.Zero
                                        }
                                    }
                                }
                                .clickable {
                                    if (zoomScale > 1.2f) {
                                        zoomScale = 1f
                                        zoomOffset = Offset.Zero
                                    } else {
                                        zoomScale = 2.2f
                                    }
                                }
                                .graphicsLayer {
                                    scaleX = zoomScale
                                    scaleY = zoomScale
                                    translationX = zoomOffset.x
                                    translationY = zoomOffset.y
                                }
                        )
                    }
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier
                            .align(Alignment.TopCenter)
                            .fillMaxWidth()
                            .statusBarsPadding()
                            .background(Color.Black.copy(alpha = 0.55f))
                            .padding(horizontal = 12.dp, vertical = 10.dp)
                    ) {
                        Text(
                            item.name,
                            color = Color.White,
                            fontWeight = FontWeight.Bold,
                            fontSize = 13.sp,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f)
                        )
                        if (canStep) {
                            Text(
                                "${curIdx + 1}/${previewPool.size}",
                                color = Color(0xFF7DD3FC),
                                fontWeight = FontWeight.Bold,
                                fontSize = 12.sp,
                                modifier = Modifier.padding(end = 8.dp)
                            )
                        }
                        TextButton(onClick = {
                            if (zoomScale > 1.2f) { zoomScale = 1f; zoomOffset = Offset.Zero }
                            else zoomScale = 2.2f
                        }) {
                            Text(if (zoomScale > 1.2f) "1x" else "2.2x", color = Color(0xFF38BDF8), fontWeight = FontWeight.ExtraBold)
                        }
                        IconButton(onClick = { fullscreenPhoto = false }) {
                            Icon(Icons.Rounded.Close, contentDescription = "Exit Fullscreen", tint = Color.White)
                        }
                    }
                    if (canStep) {
                        IconButton(
                            onClick = { onNavigateItem(previewPool[(curIdx - 1 + previewPool.size) % previewPool.size]) },
                            modifier = Modifier
                                .align(Alignment.CenterStart)
                                .padding(start = 10.dp)
                                .size(44.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF061A40).copy(alpha = 0.78f))
                                .border(1.dp, Color(0xFF7DD3FC), CircleShape)
                        ) {
                            Icon(Icons.Rounded.ChevronLeft, contentDescription = "Previous", tint = Color.White, modifier = Modifier.size(28.dp))
                        }
                        IconButton(
                            onClick = { onNavigateItem(previewPool[(curIdx + 1) % previewPool.size]) },
                            modifier = Modifier
                                .align(Alignment.CenterEnd)
                                .padding(end = 10.dp)
                                .size(44.dp)
                                .clip(CircleShape)
                                .background(Color(0xFF061A40).copy(alpha = 0.78f))
                                .border(1.dp, Color(0xFF7DD3FC), CircleShape)
                        ) {
                            Icon(Icons.Rounded.ChevronRight, contentDescription = "Next", tint = Color.White, modifier = Modifier.size(28.dp))
                        }
                    }
                }
            }
        }
    }
}

private fun buildAndroidScreenAdvice(
    subRoute: ActiveRoute,
    bottomTab: Int,
    itemCount: Int,
    dupGroupCount: Int,
    reclaimBytes: Long,
    aiState: AiBrainState
): String {
    val lang = aiState.languageCode
    val memNote = if (aiState.sessionCount > 0) " (${formatBytes(aiState.lifetimeFreedBytes)} freed history)" else ""
    if (itemCount == 0 && subRoute == ActiveRoute.Home && bottomTab == 0) {
        return when (lang) {
            "bn" -> "আমি শুধু এই অ্যাপের স্ক্রিন দেখছি$memNote — শুরু করতে Optimise বা Smart Scan-এ ট্যাপ করুন।"
            "hi" -> "मैं केवल ऐप स्क्रीन देख रहा हूँ$memNote — शुरू करने के लिए Optimise दबाएँ।"
            else -> "AI Screen Copilot ready$memNote — tap Optimise or Smart Scan to inspect duplicates."
        }
    }
    return when {
        subRoute == ActiveRoute.Home && bottomTab == 2 -> when (lang) {
            "bn" -> "${dupGroupCount}টি ডুপ্লিকেট গ্রুপ পাওয়া গেছে (${formatBytes(reclaimBytes)})। আসল ফটো সুরক্ষিত রেখে বাড়তি কপি ডিলিট করুন।"
            else -> "$dupGroupCount duplicate groups (${formatBytes(reclaimBytes)}). Keep best originals & delete extra copies with permission."
        }
        subRoute == ActiveRoute.Home && bottomTab == 1 || subRoute is ActiveRoute.Storage -> when (lang) {
            "bn" -> "${itemCount}টি ফাইল দেখা যাচ্ছে। যেকোনো ভিডিও, অডিও বা PDF-এ ট্যাপ করলে এখানেই চালু হবে।"
            else -> "Inspecting $itemCount files. Tap any video, audio, or PDF to play/read before deleting."
        }
        subRoute == ActiveRoute.Battery -> when (lang) {
            "bn" -> "ব্যাটারির আসল mAh ও বর্তমান হেলথ দেখা হচ্ছে।"
            else -> "Comparing Original design mAh against live effective capacity."
        }
        else -> when (lang) {
            "bn" -> "মোট ${itemCount}টি ফাইল ও ${dupGroupCount}টি ডুপ্লিকেট পাওয়া গেছে (${formatBytes(reclaimBytes)})।"
            else -> "Analyzed $itemCount items • $dupGroupCount duplicate groups (${formatBytes(reclaimBytes)} reclaimable)."
        }
    }
}

@Composable
private fun AiCopilotBanner(
    advice: String,
    aiEnabled: Boolean,
    liveMicOn: Boolean,
    onSpeak: () -> Unit,
    onToggleMute: () -> Unit,
    onMic: () -> Unit,
    onAskText: () -> Unit,
    onConfig: () -> Unit
) {
    Surface(
        color = Color(0xFF0A2D6E).copy(alpha = 0.56f),
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 6.dp)
            .clip(RoundedCornerShape(14.dp))
            .border(1.dp, Color(0xFF7DD3FC).copy(alpha = 0.65f), RoundedCornerShape(14.dp))
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 7.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            IconButton(onClick = onConfig, modifier = Modifier.size(30.dp)) {
                Icon(Icons.Rounded.AutoAwesome, contentDescription = "AI Brain", tint = Color(0xFF7DD3FC), modifier = Modifier.size(18.dp))
            }
            Text(
                advice,
                color = Color.White,
                fontSize = 11.sp,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f).clickable { if (aiEnabled) onSpeak() else onToggleMute() }
            )
            IconButton(onClick = onToggleMute, modifier = Modifier.size(32.dp)) {
                Icon(
                    if (aiEnabled) Icons.Rounded.VolumeUp else Icons.Rounded.VolumeOff,
                    contentDescription = if (aiEnabled) "Mute AI Voice" else "Unmute AI Voice",
                    tint = if (aiEnabled) Color(0xFF38BDF8) else Color(0xFFFCA5A5),
                    modifier = Modifier.size(19.dp)
                )
            }
            IconButton(onClick = onAskText, modifier = Modifier.size(30.dp)) {
                Icon(Icons.Rounded.ChatBubbleOutline, contentDescription = "Ask AI Text", tint = Color(0xFFBAE6FD), modifier = Modifier.size(17.dp))
            }
            if (aiEnabled) {
                IconButton(
                    onClick = onMic,
                    modifier = Modifier
                        .size(32.dp)
                        .clip(CircleShape)
                        .background(if (liveMicOn) Color(0xFFEF4444).copy(alpha = 0.85f) else Color.Transparent)
                ) {
                    Icon(
                        if (liveMicOn) Icons.Rounded.GraphicEq else Icons.Rounded.Mic,
                        contentDescription = if (liveMicOn) "Stop Live Mic" else "Start Live Mic",
                        tint = Color.White,
                        modifier = Modifier.size(19.dp)
                    )
                }
            }
        }
    }
}

@Composable
private fun AiOnboardingDialog(
    context: Context,
    current: AiBrainState,
    onDismiss: () -> Unit,
    onTestVoice: (AiBrainState) -> Unit,
    onSave: (AiBrainState) -> Unit
) {
    var userName by remember { mutableStateOf(current.userName) }
    var userEmail by remember { mutableStateOf(current.userEmail) }
    var selectedLang by remember { mutableStateOf(current.languageCode) }
    var selectedVoice by remember { mutableStateOf(current.voiceId) }
    var aiOn by remember { mutableStateOf(current.aiEnabled) }

    val deviceGoogleEmails = remember {
        try {
            AccountManager.get(context).accounts
                .filter { it.type.contains("google", ignoreCase = true) || it.name.contains("@") }
                .map { it.name }
                .distinct()
        } catch (_: Exception) {
            emptyList()
        }
    }

    val googlePickerLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { res ->
        val picked = res.data?.getStringExtra(AccountManager.KEY_ACCOUNT_NAME)
        if (!picked.isNullOrBlank()) {
            userEmail = picked
            if (userName.isBlank()) userName = picked.substringBefore("@").replaceFirstChar { it.uppercase() }
        }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Color.White,
        title = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.RecordVoiceOver, contentDescription = null, tint = BrandBlue)
                Spacer(Modifier.width(8.dp))
                Text("AI Voice & Sign-In", fontWeight = FontWeight.ExtraBold, color = DeepBlue, fontSize = 17.sp)
            }
        },
        text = {
            Column(modifier = Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "Sign in with your Google Account, choose any language & Male/Female voice. AI sees only screens inside this app and remembers past cleanups.",
                    fontSize = 11.5.sp,
                    color = Color(0xFF475569)
                )
                OutlinedButton(
                    onClick = {
                        try {
                            val intent = if (Build.VERSION.SDK_INT >= 23) {
                                AccountManager.newChooseAccountIntent(null, null, arrayOf("com.google"), null, null, null, null)
                            } else {
                                @Suppress("DEPRECATION")
                                AccountManager.newChooseAccountIntent(null, null, arrayOf("com.google"), false, null, null, null, null)
                            }
                            googlePickerLauncher.launch(intent)
                        } catch (_: Exception) {
                            if (deviceGoogleEmails.isNotEmpty()) {
                                userEmail = deviceGoogleEmails.first()
                                if (userName.isBlank()) userName = userEmail.substringBefore("@")
                            }
                        }
                    },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(10.dp)
                ) {
                    Text(if (userEmail.isBlank()) "G  Continue with Google Account" else "Signed in: $userEmail", fontWeight = FontWeight.Bold, color = DeepBlue)
                }
                OutlinedTextField(value = userName, onValueChange = { userName = it }, label = { Text("Display Name") }, singleLine = true)
                Text("Language:", fontWeight = FontWeight.Bold, fontSize = 12.sp, color = DeepBlue)
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    AI_LANGUAGES.take(3).forEach { (code, lbl) ->
                        FilterChip(selected = selectedLang == code, onClick = { selectedLang = code }, label = { Text(lbl.substringBefore(" "), fontSize = 11.sp) })
                    }
                }
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    AI_LANGUAGES.drop(3).forEach { (code, lbl) ->
                        FilterChip(selected = selectedLang == code, onClick = { selectedLang = code }, label = { Text(lbl.substringBefore(" "), fontSize = 11.sp) })
                    }
                }
                Text("Voice Persona (Male / Female):", fontWeight = FontWeight.Bold, fontSize = 12.sp, color = DeepBlue)
                AI_VOICE_PERSONAS.forEach { vp ->
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(8.dp))
                            .background(if (selectedVoice == vp.id) SoftBlue else Color(0xFFF8FAFC))
                            .clickable { selectedVoice = vp.id }
                            .padding(horizontal = 8.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        RadioButton(selected = selectedVoice == vp.id, onClick = { selectedVoice = vp.id })
                        Text(vp.label, fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = Color(0xFF0F172A))
                    }
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Switch(checked = aiOn, onCheckedChange = { aiOn = it })
                    Spacer(Modifier.width(8.dp))
                    Text("Enable AI Voice + Brain Memory", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                }
                OutlinedButton(
                    onClick = {
                        onTestVoice(
                            current.copy(
                                userName = userName,
                                userEmail = userEmail,
                                languageCode = selectedLang,
                                voiceId = selectedVoice,
                                aiEnabled = true
                            )
                        )
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("🔊 Test Selected Voice & Greeting") }
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    onSave(
                        current.copy(
                            signedIn = true,
                            userName = userName.trim(),
                            userEmail = userEmail.trim(),
                            languageCode = selectedLang,
                            voiceId = selectedVoice,
                            aiEnabled = aiOn
                        )
                    )
                },
                colors = ButtonDefaults.buttonColors(containerColor = BrandBlue)
            ) { Text("Save & Start") }
        },
        dismissButton = {
            TextButton(onClick = {
                onSave(current.copy(signedIn = true, aiEnabled = aiOn))
            }) { Text("Skip / Guest") }
        }
    )
}
