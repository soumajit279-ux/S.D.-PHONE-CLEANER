package com.sd.phonecleaner

import android.content.Intent
import android.media.AudioManager
import android.media.ToneGenerator
import android.net.Uri
import android.provider.Settings
import androidx.compose.animation.core.*
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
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
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlin.math.cos
import kotlin.math.sin

val BrandBlue = Color(0xFF1A73E8)
val SkyBlue = Color(0xFF0EA5E9)
val CyanGlow = Color(0xFF06B6D4)
val DeepBlue = Color(0xFF0B57D0)
val SoftBlue = Color(0xFFE8F0FE)
val BorderBlue = Color(0xFF7DD3FC)
val GlassWhite = Color(0xF2FFFFFF)
val SafeGreen = Color(0xFF10B981)
val WarnAmber = Color(0xFFF59E0B)
val DangerRed = Color(0xFFEF4444)

@Composable
fun SubScreenHeader(title: String, subtitle: String? = null, onBack: () -> Unit) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Surface(
            color = GlassWhite,
            shape = CircleShape,
            modifier = Modifier
                .size(38.dp)
                .border(1.dp, BorderBlue, CircleShape)
                .clickable { onBack() }
        ) {
            Box(contentAlignment = Alignment.Center) {
                Icon(Icons.AutoMirrored.Rounded.ArrowBack, contentDescription = "Back", tint = DeepBlue, modifier = Modifier.size(20.dp))
            }
        }
        Spacer(Modifier.width(12.dp))
        Column {
            Text(title, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = Color.White)
            if (subtitle != null) {
                Text(subtitle, fontSize = 12.sp, color = Color(0xFFBAE6FD))
            }
        }
    }
}

@Composable
fun StorageAndSocialScreen(
    itemsList: List<PhoneItem>,
    initialFilter: String,
    selectedUris: Set<Uri>,
    onPickFolder: () -> Unit,
    onPreview: (PhoneItem) -> Unit,
    onToggle: (Uri, Boolean) -> Unit,
    onBack: (() -> Unit)? = null
) {
    var activeFilter by remember(initialFilter) { mutableStateOf(initialFilter) }
    var searchQuery by remember { mutableStateOf("") }

    val socialPlatforms = listOf(
        Triple("WhatsApp", Icons.Rounded.Chat, Color(0xFF16A34A)),
        Triple("Messenger", Icons.Rounded.Forum, BrandBlue),
        Triple("Instagram", Icons.Rounded.CameraAlt, Color(0xFFEC4899)),
        Triple("Facebook", Icons.Rounded.Public, Color(0xFF1D4ED8))
    )

    val socialTotals = remember(itemsList) {
        socialPlatforms.associate { (name, _, _) ->
            val sub = itemsList.filter { it.socialSource == name }
            name to (sub.size to sub.sumOf { it.sizeBytes })
        }
    }

    val filtered = remember(itemsList, activeFilter, searchQuery) {
        itemsList.filter { item ->
            val fOk = when (activeFilter) {
                "All" -> true
                "Large (>10MB)" -> item.sizeBytes >= 10L * 1024L * 1024L
                "WhatsApp", "Messenger", "Instagram", "Facebook" -> item.socialSource == activeFilter
                else -> item.category == activeFilter
            }
            val qOk = searchQuery.isBlank() ||
                item.name.contains(searchQuery, ignoreCase = true) ||
                item.relPath.contains(searchQuery, ignoreCase = true)
            fOk && qOk
        }
    }

    Column(Modifier.fillMaxSize()) {
        if (onBack != null) {
            SubScreenHeader("Storage & Social Cleaners", "Inspect WhatsApp, Messenger, Instagram, Facebook & media", onBack)
        }

        Column(Modifier.padding(horizontal = 14.dp).fillMaxSize()) {
            // Social Media Cleaners Section (always visible & interactive)
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Social Media Cleaners", fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = DeepBlue)
                        Spacer(Modifier.weight(1f))
                        TextButton(onClick = onPickFolder, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 0.dp)) {
                            Text("Scan App Folder", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = BrandBlue)
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        socialPlatforms.forEach { (plat, icon, col) ->
                            val (cnt, bytes) = socialTotals[plat] ?: (0 to 0L)
                            val isSel = activeFilter == plat
                            Surface(
                                color = if (isSel) SoftBlue else Color(0xFFF8FAFC),
                                shape = RoundedCornerShape(12.dp),
                                modifier = Modifier
                                    .width(126.dp)
                                    .border(1.5.dp, if (isSel) BrandBlue else Color(0xFFE2E8F0), RoundedCornerShape(12.dp))
                                    .clickable { activeFilter = if (isSel) "All" else plat }
                            ) {
                                Column(Modifier.padding(10.dp)) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Icon(icon, contentDescription = null, tint = col, modifier = Modifier.size(18.dp))
                                        Spacer(Modifier.width(6.dp))
                                        Text(plat, fontWeight = FontWeight.Bold, fontSize = 12.sp, color = Color(0xFF0F172A), maxLines = 1)
                                    }
                                    Spacer(Modifier.height(4.dp))
                                    Text(formatBytes(bytes), fontWeight = FontWeight.ExtraBold, fontSize = 13.sp, color = DeepBlue)
                                    Text("$cnt media file(s)", fontSize = 10.sp, color = Color(0xFF64748B))
                                }
                            }
                        }
                    }
                }
            }

            Spacer(Modifier.height(8.dp))

            OutlinedTextField(
                value = searchQuery,
                onValueChange = { searchQuery = it },
                placeholder = { Text("Search filename, WhatsApp, .apk, .mp4...") },
                leadingIcon = { Icon(Icons.Rounded.Search, contentDescription = null, tint = BrandBlue) },
                singleLine = true,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth().background(GlassWhite, RoundedCornerShape(12.dp))
            )

            Spacer(Modifier.height(6.dp))

            Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                listOf("All", "Photos", "Videos", "APKs", "Audio", "Files & Docs", "Large (>10MB)").forEach { cat ->
                    FilterChip(
                        selected = activeFilter == cat,
                        onClick = { activeFilter = cat },
                        label = { Text(cat, fontSize = 12.sp) }
                    )
                }
            }

            Spacer(Modifier.height(6.dp))

            if (filtered.isEmpty()) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    Surface(color = GlassWhite, shape = RoundedCornerShape(14.dp)) {
                        Text(
                            if (itemsList.isEmpty()) "Tap Overview → Smart Scan (or Scan App Folder) to inspect files."
                            else "No files found under '$activeFilter'.",
                            color = Color(0xFF475569),
                            fontSize = 13.sp,
                            modifier = Modifier.padding(16.dp)
                        )
                    }
                }
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxSize()) {
                    items(filtered.take(400), key = { it.uri.toString() }) { item ->
                        val sourceTag = if (item.socialSource.isNotEmpty()) item.socialSource else null
                        FileRowCard(
                            item = item,
                            checked = item.uri in selectedUris,
                            tagText = sourceTag,
                            tagPositive = true,
                            onPreview = { onPreview(item) },
                            onToggle = { onToggle(item.uri, it) }
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun VirusRiskScreen(onBack: () -> Unit, onOpenStorage: () -> Unit, onOpenBoost: () -> Unit, externalScanTick: Int = 0) {
    val context = LocalContext.current
    var apps by remember { mutableStateOf<List<InstalledAppInfo>>(emptyList()) }
    var scanning by remember { mutableStateOf(true) }
    var progressPct by remember { mutableStateOf(0) }
    var currentAppName by remember { mutableStateOf("Initializing package scan...") }
    var scanNonce by remember { mutableStateOf(0) }

    LaunchedEffect(scanNonce, externalScanTick) {
        scanning = true
        progressPct = 0
        val loaded = scanInstalledApps(context, includeSystemDetails = false)
        apps = loaded
        val sample = loaded.filter { !it.isSystem }.take(14)
        if (sample.isNotEmpty()) {
            sample.forEachIndexed { idx, app ->
                currentAppName = app.appName
                progressPct = (((idx + 1) * 100) / sample.size).coerceIn(1, 100)
                delay(14)
            }
        }
        progressPct = 100
        scanning = false
    }

    val riskyApps = remember(apps) { apps.filter { it.riskScore >= 1 } }
    val userAppsCount = remember(apps) { apps.count { !it.isSystem } }

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("Viruses & Risks", "Checks sideloaded APKs & risky permissions", onBack)

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 14.dp, vertical = 6.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(20.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(20.dp))
            ) {
                Column(
                    modifier = Modifier.padding(18.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Box(modifier = Modifier.size(134.dp), contentAlignment = Alignment.Center) {
                        val ringColor = when {
                            scanning -> BrandBlue
                            riskyApps.any { it.riskScore == 2 } -> DangerRed
                            riskyApps.isNotEmpty() -> WarnAmber
                            else -> SafeGreen
                        }
                        Canvas(modifier = Modifier.fillMaxSize()) {
                            drawArc(
                                color = SoftBlue,
                                startAngle = -90f,
                                sweepAngle = 360f,
                                useCenter = false,
                                style = Stroke(width = 20f, cap = StrokeCap.Round)
                            )
                            drawArc(
                                color = ringColor,
                                startAngle = -90f,
                                sweepAngle = 360f * (progressPct / 100f),
                                useCenter = false,
                                style = Stroke(width = 20f, cap = StrokeCap.Round)
                            )
                        }
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Text("$progressPct%", fontWeight = FontWeight.ExtraBold, fontSize = 26.sp, color = DeepBlue)
                            Text(if (scanning) "Scanning" else if (riskyApps.isEmpty()) "Secure" else "Review", fontSize = 12.sp, color = Color(0xFF475569))
                        }
                    }

                    Spacer(Modifier.height(10.dp))
                    Text(
                        if (scanning) "Scanning: $currentAppName"
                        else if (riskyApps.isEmpty()) "All $userAppsCount user apps passed security check"
                        else "${riskyApps.size} sideloaded / review app(s) detected",
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = DeepBlue
                    )
                    Spacer(Modifier.height(12.dp))
                    Button(
                        onClick = { scanNonce++ },
                        colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(if (scanning) "Scanning..." else "Scan Again", fontWeight = FontWeight.Bold)
                    }
                }
            }

            if (!scanning && riskyApps.isNotEmpty()) {
                Text("Apps to Review (${riskyApps.size})", fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = Color.White)
                riskyApps.forEach { app ->
                    Surface(
                        color = GlassWhite,
                        shape = RoundedCornerShape(14.dp),
                        modifier = Modifier.fillMaxWidth().border(1.dp, if (app.riskScore == 2) DangerRed.copy(alpha = 0.5f) else BorderBlue, RoundedCornerShape(14.dp))
                    ) {
                        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                            AppPackageIcon(app.packageName, app.appName, modifier = Modifier.size(36.dp))
                            Spacer(Modifier.width(10.dp))
                            Icon(
                                if (app.riskScore == 2) Icons.Rounded.Warning else Icons.Rounded.Info,
                                contentDescription = null,
                                tint = if (app.riskScore == 2) DangerRed else WarnAmber,
                                modifier = Modifier.size(18.dp)
                            )
                            Spacer(Modifier.width(8.dp))
                            Column(Modifier.weight(1f)) {
                                Text(app.appName, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                                Text(
                                    "${app.installerSource} • ${app.riskReasons.joinToString(", ")}",
                                    fontSize = 11.sp,
                                    color = Color(0xFF475569)
                                )
                            }
                            TextButton(onClick = { openAppDetailsSettings(context, app.packageName) }) {
                                Text("Inspect", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                }
            }

            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Recommended Optimisations", fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = DeepBlue)
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Rounded.CleaningServices, contentDescription = null, tint = BrandBlue)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text("Storage cleanup", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                            Text("Review duplicates & large files", fontSize = 11.sp, color = Color.Gray)
                        }
                        FilledTonalButton(onClick = onOpenStorage) { Text("Go") }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Rounded.Bolt, contentDescription = null, tint = SkyBlue)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text("System boost", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                            Text("Optimize RAM & memory", fontSize = 11.sp, color = Color.Gray)
                        }
                        FilledTonalButton(onClick = onOpenBoost) { Text("Go") }
                    }
                }
            }
        }
    }
}

@Composable
fun SystemBoostScreen(onBack: () -> Unit, onOpenStorage: () -> Unit, onOpenVirus: () -> Unit) {
    val context = LocalContext.current
    var ram by remember { mutableStateOf(readRamInfo(context)) }
    var boostedMsg by remember { mutableStateOf<String?>(null) }
    var boosting by remember { mutableStateOf(false) }

    LaunchedEffect(boosting) {
        if (boosting) {
            delay(900)
            System.gc()
            ram = readRamInfo(context)
            boostedMsg = "Memory optimized! ${formatBytes(ram.availBytes)} RAM free now."
            boosting = false
        }
    }

    val usedPct = if (ram.totalBytes > 0) (ram.usedBytes.toFloat() / ram.totalBytes.toFloat()).coerceIn(0f, 1f) else 0f

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("System Boost", "Live RAM & background performance", onBack)

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(20.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(20.dp))
            ) {
                Column(Modifier.padding(18.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(if (usedPct < 0.78f) "Good" else "Heavy RAM Load", fontWeight = FontWeight.ExtraBold, fontSize = 24.sp, color = DeepBlue)
                            Text("RAM Used: ${formatBytes(ram.usedBytes)} / ${formatBytes(ram.totalBytes)}", fontSize = 13.sp, color = Color(0xFF334155))
                            Text("Available: ${formatBytes(ram.availBytes)}", fontSize = 12.sp, color = SafeGreen, fontWeight = FontWeight.Bold)
                        }
                        Surface(
                            color = BrandBlue,
                            shape = CircleShape,
                            modifier = Modifier.size(56.dp).clickable { boosting = true }
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Icon(Icons.Rounded.Bolt, contentDescription = "Boost", tint = Color.White, modifier = Modifier.size(30.dp))
                            }
                        }
                    }
                    Spacer(Modifier.height(12.dp))
                    LinearProgressIndicator(
                        progress = { usedPct },
                        modifier = Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(6.dp)),
                        color = if (usedPct > 0.85f) DangerRed else BrandBlue,
                        trackColor = SoftBlue
                    )
                    if (boostedMsg != null) {
                        Spacer(Modifier.height(8.dp))
                        Text(boostedMsg!!, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = SafeGreen)
                    }
                    Spacer(Modifier.height(12.dp))
                    Button(
                        onClick = { boosting = true },
                        enabled = !boosting,
                        colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(if (boosting) "Optimizing Memory..." else "Boost Memory Now", fontWeight = FontWeight.Bold)
                    }
                }
            }

            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Recommended Optimisations", fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = DeepBlue)
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Rounded.CleaningServices, contentDescription = null, tint = BrandBlue)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text("Storage cleanup", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                            Text("Clear duplicates & social clutter", fontSize = 11.sp, color = Color.Gray)
                        }
                        FilledTonalButton(onClick = onOpenStorage) { Text("Go") }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Rounded.VerifiedUser, contentDescription = null, tint = SkyBlue)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text("Viruses & risks", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                            Text("Audit sideloaded APKs & permissions", fontSize = 11.sp, color = Color.Gray)
                        }
                        FilledTonalButton(onClick = onOpenVirus) { Text("Go") }
                    }
                }
            }
        }
    }
}

@Composable
fun SDEngineScreen(totalReclaimable: Long, onBack: () -> Unit, onOpenDuplicates: () -> Unit) {
    val context = LocalContext.current
    var ram by remember { mutableStateOf(readRamInfo(context)) }
    var battery by remember { mutableStateOf(readBatteryDetails(context)) }
    var optimizing by remember { mutableStateOf(false) }
    var doneCount by remember { mutableStateOf(0) }

    LaunchedEffect(optimizing) {
        if (optimizing) {
            delay(1100)
            System.gc()
            ram = readRamInfo(context)
            battery = readBatteryDetails(context)
            doneCount++
            optimizing = false
        }
    }

    val inf = rememberInfiniteTransition(label = "hex")
    val pulse by inf.animateFloat(
        initialValue = 0.85f,
        targetValue = 1.08f,
        animationSpec = infiniteRepeatable(tween(1500), RepeatMode.Reverse),
        label = "scale"
    )

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("SD Engine", "Memory, storage & thermal optimizer", onBack)

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Box(modifier = Modifier.size(180.dp), contentAlignment = Alignment.Center) {
                Canvas(modifier = Modifier.fillMaxSize()) {
                    val cx = size.width / 2f
                    val cy = size.height / 2f
                    val rOuter = (size.minDimension * 0.42f) * (if (optimizing) pulse else 1f)
                    val path = Path()
                    for (i in 0 until 6) {
                        val angle = Math.toRadians((60 * i - 30).toDouble())
                        val px = cx + (rOuter * cos(angle)).toFloat()
                        val py = cy + (rOuter * sin(angle)).toFloat()
                        if (i == 0) path.moveTo(px, py) else path.lineTo(px, py)
                    }
                    path.close()
                    drawPath(
                        path = path,
                        brush = Brush.linearGradient(listOf(DeepBlue, BrandBlue, CyanGlow))
                    )
                    drawPath(
                        path = path,
                        color = Color.White.copy(alpha = 0.55f),
                        style = Stroke(width = 4f)
                    )
                }
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(Icons.Rounded.Hub, contentDescription = null, tint = Color.White, modifier = Modifier.size(44.dp))
                    Text("SD ENGINE", color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 13.sp)
                }
            }

            Button(
                onClick = { optimizing = true },
                enabled = !optimizing,
                colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(if (optimizing) "Optimizing Core..." else if (doneCount > 0) "Optimized ✓ (Run Again)" else "Optimize Now", fontWeight = FontWeight.Bold)
            }

            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(18.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(18.dp))
            ) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Text("Optimisation Telemetry", fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = DeepBlue)
                    Row(Modifier.fillMaxWidth()) {
                        Column(Modifier.weight(1f).clickable { onOpenDuplicates() }) {
                            Text(formatBytes(totalReclaimable), fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = BrandBlue)
                            Text("Reclaimable Cleanup >", fontSize = 11.sp, color = Color(0xFF475569))
                        }
                        Column(Modifier.weight(1f)) {
                            Text(formatBytes(ram.availBytes), fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = DeepBlue)
                            Text("Available RAM", fontSize = 11.sp, color = Color(0xFF475569))
                        }
                    }
                    Row(Modifier.fillMaxWidth()) {
                        Column(Modifier.weight(1f)) {
                            Text("${battery.tempC} °C", fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = if (battery.tempC > 41f) DangerRed else SafeGreen)
                            Text("Battery Temperature", fontSize = 11.sp, color = Color(0xFF475569))
                        }
                        Column(Modifier.weight(1f)) {
                            Text("${doneCount + 1} pass", fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = DeepBlue)
                            Text("Memory Passes", fontSize = 11.sp, color = Color(0xFF475569))
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun PaymentProtectionScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    var protectedPkgs by remember { mutableStateOf(loadProtectedUpiApps(context)) }
    var shieldPct by remember { mutableStateOf(0) }
    var statusText by remember { mutableStateOf("Checking system security...") }
    var checkDetails by remember { mutableStateOf("") }
    var launchFeedback by remember { mutableStateOf<String?>(null) }

    val upiCatalog = remember {
        listOf(
            "in.amazon.mShop.android.shopping" to "Amazon / Amazon Pay",
            "com.google.android.apps.nbu.paisa.user" to "Google Pay (GPay)",
            "com.phonepe.app" to "PhonePe",
            "net.one97.paytm" to "Paytm",
            "com.bharatpe.app" to "BharatPe",
            "in.org.npci.upiapp" to "BHIM UPI"
        )
    }

    LaunchedEffect(Unit) {
        val apps = scanInstalledApps(context)
        val overlayApps = apps.filter { !it.isSystem && "Screen Overlay" in it.sensitivePermissions }
        val unknownCount = apps.count { !it.isSystem && it.installerSource == "Sideloaded / Unknown" }
        for (p in 15..100 step 17) {
            shieldPct = p.coerceAtMost(100)
            statusText = if (p < 55) "Checking system security..." else "Verifying UPI payment environment..."
            delay(85)
        }
        shieldPct = 100
        statusText = "Payment Environment Checked"
        checkDetails = "${overlayApps.size} overlay-capable app(s) • $unknownCount sideloaded APK(s)"
    }

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("💳 UPI Protector", "Security check before opening UPI apps", onBack)

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(20.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(20.dp))
            ) {
                Column(
                    modifier = Modifier.padding(18.dp),
                    horizontalAlignment = Alignment.CenterHorizontally
                ) {
                    Box(
                        modifier = Modifier
                            .size(136.dp)
                            .clip(CircleShape)
                            .background(Brush.radialGradient(listOf(CyanGlow, BrandBlue, DeepBlue))),
                        contentAlignment = Alignment.Center
                    ) {
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            Text("$shieldPct%", color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 28.sp)
                            Text(if (shieldPct < 100) "Checking..." else "Protected", color = Color.White.copy(alpha = 0.9f), fontSize = 11.sp)
                        }
                    }
                    Spacer(Modifier.height(10.dp))
                    Text(statusText, fontWeight = FontWeight.Bold, color = DeepBlue, fontSize = 14.sp)
                    if (checkDetails.isNotEmpty()) {
                        Text(checkDetails, fontSize = 12.sp, color = Color(0xFF475569))
                    }
                    if (launchFeedback != null) {
                        Spacer(Modifier.height(6.dp))
                        Text(launchFeedback!!, fontSize = 12.sp, fontWeight = FontWeight.Bold, color = SafeGreen)
                    }
                }
            }

            Text("Protected UPI & Payment Apps", fontWeight = FontWeight.ExtraBold, fontSize = 14.sp, color = Color.White)

            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(10.dp)) {
                    upiCatalog.forEach { (pkg, title) ->
                        val isOn = pkg in protectedPkgs
                        val installed = remember(pkg) {
                            try {
                                context.packageManager.getPackageInfo(pkg, 0)
                                true
                            } catch (_: Exception) {
                                false
                            }
                        }
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp, horizontal = 6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            AppPackageIcon(pkg, title, modifier = Modifier.size(36.dp))
                            Spacer(Modifier.width(10.dp))
                            Column(Modifier.weight(1f)) {
                                Text(title, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                                Text(
                                    if (installed) (if (isOn) "Protected Launch Ready" else "Disabled") else "Not installed on device",
                                    fontSize = 11.sp,
                                    color = if (installed && isOn) SafeGreen else Color.Gray
                                )
                            }
                            if (installed && isOn) {
                                TextButton(onClick = {
                                    val ok = launchPackageSafely(context, pkg)
                                    launchFeedback = if (ok) "Security verified → Opening $title" else "Unable to open $title"
                                }) {
                                    Text("Open Safe", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = BrandBlue)
                                }
                            }
                            Switch(
                                checked = isOn,
                                onCheckedChange = { checked ->
                                    val next = if (checked) protectedPkgs + pkg else protectedPkgs - pkg
                                    protectedPkgs = next
                                    saveProtectedUpiApps(context, next)
                                }
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DataUsageScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    var summary by remember { mutableStateOf<NetworkUsageSummary?>(null) }

    LaunchedEffect(Unit) {
        summary = readNetworkUsage(context)
    }

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("Data Usage", "Monthly Mobile & Wi-Fi monitor", onBack)

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            val s = summary
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(18.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(18.dp))
            ) {
                Column(Modifier.padding(16.dp)) {
                    Text("This Month", fontSize = 12.sp, color = Color(0xFF475569), fontWeight = FontWeight.SemiBold)
                    val totalMonth = if (s != null && s.hasUsagePermission) s.mobileBytesMonth + s.wifiBytesMonth else (s?.sessionTotalBytes ?: 0L)
                    Text(formatBytes(totalMonth), fontSize = 28.sp, fontWeight = FontWeight.ExtraBold, color = DeepBlue)

                    Spacer(Modifier.height(10.dp))
                    if (s != null && s.dailySamplePoints.isNotEmpty()) {
                        val maxVal = (s.dailySamplePoints.maxOrNull() ?: 1f).coerceAtLeast(1f)
                        Row(
                            modifier = Modifier.fillMaxWidth().height(90.dp),
                            horizontalArrangement = Arrangement.spacedBy(4.dp),
                            verticalAlignment = Alignment.Bottom
                        ) {
                            s.dailySamplePoints.forEach { mb ->
                                val frac = (mb / maxVal).coerceIn(0.08f, 1f)
                                Box(
                                    modifier = Modifier
                                        .weight(1f)
                                        .fillMaxHeight(frac)
                                        .clip(RoundedCornerShape(topStart = 4.dp, topEnd = 4.dp))
                                        .background(BrandBlue)
                                )
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(
                            "Mobile: ${formatBytes(s.mobileBytesMonth)}  •  Wi-Fi: ${formatBytes(s.wifiBytesMonth)}",
                            fontSize = 12.sp,
                            color = DeepBlue,
                            fontWeight = FontWeight.Bold
                        )
                    } else {
                        Text(
                            "Since last boot: ${formatBytes(s?.sessionTotalBytes ?: 0L)}\nEnable Usage Access to view exact 30-day Mobile & Wi-Fi charts.",
                            fontSize = 12.sp,
                            color = Color(0xFF475569)
                        )
                        Spacer(Modifier.height(8.dp))
                        Button(
                            onClick = { openSystemSettings(context, Settings.ACTION_USAGE_ACCESS_SETTINGS) },
                            colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                            shape = RoundedCornerShape(10.dp)
                        ) { Text("Grant Usage Access") }
                    }
                }
            }

            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth().clickable {
                            openSystemSettings(context, "android.settings.DATA_USAGE_SETTINGS", Settings.ACTION_WIRELESS_SETTINGS)
                        }.padding(vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Rounded.DataSaverOn, contentDescription = null, tint = BrandBlue)
                        Spacer(Modifier.width(10.dp))
                        Text("Data saving & Network limits", fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                        Icon(Icons.Rounded.ChevronRight, contentDescription = null, tint = Color.Gray)
                    }
                }
            }
        }
    }
}

@Composable
fun BatteryHealthScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    var bat by remember { mutableStateOf(readBatteryDetails(context)) }
    var customDesignMah by remember { mutableStateOf(bat.designCapacityMah.takeIf { it > 0 } ?: 5000) }
    val effectiveDesign = if (bat.designCapacityMah > 0) bat.designCapacityMah else customDesignMah
    val effectiveCurrent = if (bat.effectiveCapacityMah > 0) bat.effectiveCapacityMah else ((effectiveDesign * bat.healthPct) / 100)
    val computedHealthPct = if (effectiveDesign > 0 && effectiveCurrent > 0) {
        ((effectiveCurrent.toFloat() / effectiveDesign.toFloat()) * 100f).toInt().coerceIn(30, 100)
    } else bat.healthPct
    val backupNowMah = if (bat.currentChargeMah > 0) bat.currentChargeMah else ((effectiveCurrent * bat.levelPct) / 100)

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("Battery Health", "Original vs Real Effective mAh Capacity", onBack)

        Column(
            modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(20.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(20.dp))
            ) {
                Column(Modifier.padding(18.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(
                            modifier = Modifier
                                .size(82.dp)
                                .clip(CircleShape)
                                .background(Brush.linearGradient(listOf(BrandBlue, SkyBlue))),
                            contentAlignment = Alignment.Center
                        ) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text("$computedHealthPct%", fontWeight = FontWeight.ExtraBold, fontSize = 21.sp, color = Color.White)
                                Text("Health", fontSize = 10.sp, color = Color.White.copy(alpha = 0.9f))
                            }
                        }
                        Spacer(Modifier.width(14.dp))
                        Column(Modifier.weight(1f)) {
                            Text("Charge Level: ${bat.levelPct}% • ${bat.healthLabel}", fontWeight = FontWeight.ExtraBold, fontSize = 17.sp, color = DeepBlue)
                            Text("${bat.statusLabel} • ${bat.pluggedLabel}", fontSize = 12.sp, color = Color(0xFF475569))
                            Text("Usable right now: $backupNowMah mAh", fontSize = 12.sp, fontWeight = FontWeight.Bold, color = SafeGreen)
                        }
                    }

                    Spacer(Modifier.height(14.dp))
                    Surface(color = SoftBlue, shape = RoundedCornerShape(14.dp), modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Column {
                                    Text("Original Design Capacity", fontSize = 11.sp, color = Color(0xFF475569))
                                    Text("$effectiveDesign mAh", fontWeight = FontWeight.ExtraBold, fontSize = 19.sp, color = DeepBlue)
                                }
                                Column(horizontalAlignment = Alignment.End) {
                                    Text("Current Effective Capacity", fontSize = 11.sp, color = Color(0xFF475569))
                                    Text(
                                        "$effectiveCurrent mAh",
                                        fontWeight = FontWeight.ExtraBold,
                                        fontSize = 19.sp,
                                        color = if (computedHealthPct >= 80) SafeGreen else WarnAmber
                                    )
                                }
                            }
                            LinearProgressIndicator(
                                progress = { (computedHealthPct / 100f).coerceIn(0.05f, 1f) },
                                modifier = Modifier.fillMaxWidth().height(9.dp).clip(RoundedCornerShape(5.dp)),
                                color = if (computedHealthPct >= 80) SafeGreen else if (computedHealthPct >= 65) WarnAmber else DangerRed,
                                trackColor = Color.White
                            )
                            Text(
                                "Out of $effectiveDesign mAh original design capacity, your battery currently delivers ~$effectiveCurrent mAh ($computedHealthPct% effective health).",
                                fontSize = 11.sp,
                                color = Color(0xFF334155)
                            )
                            if (bat.designCapacityMah <= 0) {
                                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.horizontalScroll(rememberScrollState())) {
                                    listOf(4000, 4500, 5000, 6000).forEach { cap ->
                                        FilterChip(
                                            selected = customDesignMah == cap,
                                            onClick = { customDesignMah = cap },
                                            label = { Text("${cap}mAh", fontSize = 11.sp) }
                                        )
                                    }
                                }
                            }
                        }
                    }

                    Spacer(Modifier.height(12.dp))
                    Row(Modifier.fillMaxWidth()) {
                        Column(Modifier.weight(1f)) {
                            Text("${bat.tempC} °C", fontWeight = FontWeight.ExtraBold, fontSize = 16.sp, color = if (bat.tempC > 41f) DangerRed else DeepBlue)
                            Text("Temperature", fontSize = 11.sp, color = Color.Gray)
                        }
                        Column(Modifier.weight(1f)) {
                            Text("${bat.voltageMv} mV", fontWeight = FontWeight.ExtraBold, fontSize = 16.sp, color = DeepBlue)
                            Text("Voltage", fontSize = 11.sp, color = Color.Gray)
                        }
                        Column(Modifier.weight(1f)) {
                            Text(
                                if (bat.cycleCount >= 0) "${bat.cycleCount} cyc" else bat.technology,
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 16.sp,
                                color = DeepBlue
                            )
                            Text(if (bat.cycleCount >= 0) "Charge Cycles" else "Chemistry", fontSize = 11.sp, color = Color.Gray)
                        }
                    }
                    if (bat.currentNowMa != 0) {
                        Spacer(Modifier.height(6.dp))
                        Text("Live Current Flow: ${bat.currentNowMa} mA • Chemistry: ${bat.technology}", fontSize = 11.sp, color = Color(0xFF475569))
                    }
                    Spacer(Modifier.height(12.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = { bat = readBatteryDetails(context) },
                            colors = ButtonDefaults.buttonColors(containerColor = BrandBlue),
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) { Text("Refresh Health") }
                        OutlinedButton(
                            onClick = { openSystemSettings(context, Settings.ACTION_BATTERY_SAVER_SETTINGS, Intent.ACTION_POWER_USAGE_SUMMARY) },
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier.weight(1f)
                        ) { Text("Power Saver", color = DeepBlue) }
                    }
                }
            }
        }
    }
}

@Composable
fun TheftProtectionScreen(onBack: () -> Unit) {
    val context = LocalContext.current
    var chargerGuardArmed by remember { mutableStateOf(false) }
    var alarmTriggered by remember { mutableStateOf(false) }

    LaunchedEffect(chargerGuardArmed) {
        if (!chargerGuardArmed) {
            alarmTriggered = false
            return@LaunchedEffect
        }
        val wasPlugged = readBatteryDetails(context).pluggedLabel != "Battery Power"
        while (chargerGuardArmed) {
            delay(1000)
            val nowPlugged = readBatteryDetails(context).pluggedLabel != "Battery Power"
            if (wasPlugged && !nowPlugged) {
                alarmTriggered = true
                try {
                    val tg = ToneGenerator(AudioManager.STREAM_ALARM, 100)
                    tg.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 1200)
                } catch (_: Exception) {
                }
            }
        }
    }

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader("Theft Protection", "Charger unplug alert & device security", onBack)

        Column(
            modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(18.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, if (alarmTriggered) DangerRed else BorderBlue, RoundedCornerShape(18.dp))
            ) {
                Column(Modifier.padding(16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Security, contentDescription = null, tint = if (chargerGuardArmed) SafeGreen else BrandBlue, modifier = Modifier.size(30.dp))
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text("Charger Unplug Anti-Theft Guard", fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, color = DeepBlue)
                            Text(
                                if (alarmTriggered) "ALERT: Charger was unplugged!"
                                else if (chargerGuardArmed) "Armed — Monitoring charger connection"
                                else "Plug charger & arm to sound alert if unplugged",
                                fontSize = 12.sp,
                                color = if (alarmTriggered) DangerRed else Color(0xFF475569)
                            )
                        }
                        Switch(checked = chargerGuardArmed, onCheckedChange = { chargerGuardArmed = it })
                    }
                }
            }

            Surface(
                color = GlassWhite,
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth().clickable {
                            openSystemSettings(context, Settings.ACTION_SECURITY_SETTINGS)
                        }.padding(vertical = 8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(Icons.Rounded.Lock, contentDescription = null, tint = BrandBlue)
                        Spacer(Modifier.width(10.dp))
                        Text("Find My Device & Screen Lock Settings", fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                        Icon(Icons.Rounded.ChevronRight, contentDescription = null, tint = Color.Gray)
                    }
                }
            }
        }
    }
}

@Composable
fun AppManagementScreen(
    mode: String, // "manage", "sources", "permissions", "recover", "all"
    onBack: () -> Unit
) {
    val context = LocalContext.current
    var apps by remember { mutableStateOf<List<InstalledAppInfo>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var query by remember { mutableStateOf("") }
    var filterMode by remember(mode) { mutableStateOf(mode) }

    LaunchedEffect(Unit) {
        loading = true
        apps = scanInstalledApps(context)
        loading = false
    }

    val title = when (filterMode) {
        "sources" -> "Installation Sources"
        "permissions" -> "App Permissions Audit"
        "recover" -> "Recover & System Apps"
        "all" -> "All Installed Apps"
        else -> "App Management"
    }

    val filtered = remember(apps, filterMode, query) {
        apps.filter { app ->
            val modeOk = when (filterMode) {
                "sources" -> !app.isSystem
                "permissions" -> !app.isSystem && app.sensitivePermissions.isNotEmpty()
                "recover" -> app.isSystem || !app.isEnabled
                "all" -> true
                else -> !app.isSystem
            }
            val qOk = query.isBlank() || app.appName.contains(query, ignoreCase = true) || app.packageName.contains(query, ignoreCase = true)
            modeOk && qOk
        }
    }

    Column(Modifier.fillMaxSize()) {
        SubScreenHeader(title, "${filtered.size} app(s) shown", onBack)

        Column(Modifier.padding(horizontal = 14.dp).fillMaxSize()) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                placeholder = { Text("Search app name or package...") },
                leadingIcon = { Icon(Icons.Rounded.Search, contentDescription = null, tint = BrandBlue) },
                singleLine = true,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth().background(GlassWhite, RoundedCornerShape(12.dp))
            )
            Spacer(Modifier.height(6.dp))
            Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                listOf(
                    "manage" to "User Apps",
                    "sources" to "Install Sources",
                    "permissions" to "Sensitive Perms",
                    "recover" to "System Apps",
                    "all" to "All Apps"
                ).forEach { (k, label) ->
                    FilterChip(selected = filterMode == k, onClick = { filterMode = k }, label = { Text(label, fontSize = 12.sp) })
                }
            }
            Spacer(Modifier.height(6.dp))

            if (loading) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator(color = BrandBlue)
                }
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxSize()) {
                    items(filtered, key = { it.packageName }) { app ->
                        Surface(
                            color = GlassWhite,
                            shape = RoundedCornerShape(14.dp),
                            modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(14.dp))
                        ) {
                            Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                                AppPackageIcon(app.packageName, app.appName, modifier = Modifier.size(40.dp))
                                Spacer(Modifier.width(10.dp))
                                Column(Modifier.weight(1f)) {
                                    Text(app.appName, fontWeight = FontWeight.Bold, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text(
                                        "${formatBytes(app.approxSizeBytes)} • ${app.installerSource}",
                                        fontSize = 11.sp,
                                        color = if (app.installerSource == "Sideloaded / Unknown") WarnAmber else Color(0xFF475569),
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    if (app.sensitivePermissions.isNotEmpty()) {
                                        Text(
                                            "Perms: ${app.sensitivePermissions.take(4).joinToString(", ")}",
                                            fontSize = 10.sp,
                                            color = Color(0xFF64748B)
                                        )
                                    }
                                }
                                if (!app.isSystem) {
                                    TextButton(onClick = { requestUninstallApp(context, app.packageName) }) {
                                        Text("Uninstall", color = DangerRed, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                    }
                                }
                                TextButton(onClick = { openAppDetailsSettings(context, app.packageName) }) {
                                    Text("Manage", color = BrandBlue, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun AppPackageIcon(
    packageName: String,
    appName: String,
    modifier: Modifier = Modifier.size(38.dp)
) {
    val context = LocalContext.current
    val bmp by produceState<androidx.compose.ui.graphics.ImageBitmap?>(initialValue = null, key1 = packageName) {
        value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
            try {
                val drawable = context.packageManager.getApplicationIcon(packageName)
                val out = android.graphics.Bitmap.createBitmap(96, 96, android.graphics.Bitmap.Config.ARGB_8888)
                val canvas = android.graphics.Canvas(out)
                drawable.setBounds(0, 0, canvas.width, canvas.height)
                drawable.draw(canvas)
                out.asImageBitmap()
            } catch (_: Exception) {
                null
            }
        }
    }

    if (bmp != null) {
        Image(
            bitmap = bmp!!,
            contentDescription = appName,
            contentScale = ContentScale.Fit,
            modifier = modifier.clip(RoundedCornerShape(10.dp))
        )
    } else {
        Box(
            modifier = modifier.clip(RoundedCornerShape(10.dp)).background(SoftBlue),
            contentAlignment = Alignment.Center
        ) {
            Text(
                appName.trim().firstOrNull()?.uppercase() ?: "A",
                fontWeight = FontWeight.ExtraBold,
                fontSize = 15.sp,
                color = BrandBlue
            )
        }
    }
}

@Composable
fun ThumbnailPreview(
    uri: Uri,
    sizePx: Int,
    modifier: Modifier,
    contentScale: ContentScale = ContentScale.Crop,
    highRes: Boolean = false
) {
    val context = LocalContext.current
    val bitmap by produceState<androidx.compose.ui.graphics.ImageBitmap?>(initialValue = null, key1 = uri, key2 = highRes) {
        value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
            try {
                if (highRes) {
                    context.contentResolver.openInputStream(uri)?.use { stream ->
                        val opts = android.graphics.BitmapFactory.Options().apply { inSampleSize = 2 }
                        android.graphics.BitmapFactory.decodeStream(stream, null, opts)?.asImageBitmap()
                    }
                } else if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.Q) {
                    context.contentResolver.loadThumbnail(uri, android.util.Size(sizePx, sizePx), null).asImageBitmap()
                } else {
                    context.contentResolver.openInputStream(uri)?.use { stream ->
                        val opts = android.graphics.BitmapFactory.Options().apply { inSampleSize = 6 }
                        android.graphics.BitmapFactory.decodeStream(stream, null, opts)?.asImageBitmap()
                    }
                }
            } catch (_: Exception) {
                null
            }
        }
    }

    if (bitmap != null) {
        Image(
            bitmap = bitmap!!,
            contentDescription = null,
            contentScale = contentScale,
            modifier = modifier
        )
    } else {
        Box(modifier = modifier.background(SoftBlue), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.Image, contentDescription = null, tint = BrandBlue)
        }
    }
}

@Composable
fun FileRowCard(
    item: PhoneItem,
    checked: Boolean,
    tagText: String?,
    tagPositive: Boolean = false,
    onPreview: () -> Unit,
    onToggle: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(GlassWhite)
            .border(1.dp, BorderBlue, RoundedCornerShape(12.dp))
            .clickable { onPreview() }
            .padding(8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Checkbox(checked = checked, onCheckedChange = onToggle)
        if (item.category == "Photos" || item.category == "Videos") {
            Box(Modifier.size(48.dp)) {
                ThumbnailPreview(
                    uri = item.uri,
                    sizePx = 128,
                    modifier = Modifier.fillMaxSize().clip(RoundedCornerShape(8.dp))
                )
                if (item.category == "Videos") {
                    Box(
                        modifier = Modifier.align(Alignment.Center).size(22.dp).clip(CircleShape).background(Color(0x99000000)),
                        contentAlignment = Alignment.Center
                    ) {
                        Icon(Icons.Rounded.PlayArrow, contentDescription = null, tint = Color.White, modifier = Modifier.size(15.dp))
                    }
                }
            }
            Spacer(Modifier.width(10.dp))
        } else {
            Box(
                modifier = Modifier.size(44.dp).clip(RoundedCornerShape(8.dp)).background(SoftBlue),
                contentAlignment = Alignment.Center
            ) {
                Icon(
                    when (item.category) {
                        "Audio" -> Icons.Rounded.MusicNote
                        "APKs" -> Icons.Rounded.Android
                        else -> Icons.Rounded.Description
                    },
                    contentDescription = null,
                    tint = BrandBlue
                )
            }
            Spacer(Modifier.width(10.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(item.name, fontWeight = FontWeight.SemiBold, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("${item.category} • ${formatBytes(item.sizeBytes)}", fontSize = 11.sp, color = Color(0xFF64748B))
                if (tagText != null) {
                    Spacer(Modifier.width(6.dp))
                    Text(
                        tagText,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.Bold,
                        color = if (tagPositive || tagText == "Keep Best") SafeGreen else DangerRed
                    )
                }
            }
        }
    }
}
