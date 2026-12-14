package com.sd.phonecleaner

import android.Manifest
import android.app.Activity
import android.app.usage.StorageStatsManager
import android.content.ContentUris
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.StatFs
import android.os.storage.StorageManager
import android.provider.MediaStore
import android.util.Size
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.documentfile.provider.DocumentFile
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

data class PhoneItem(
    val uri: Uri,
    val name: String,
    val category: String,
    val sizeBytes: Long,
    val modifiedSec: Long = 0L,
    val relPath: String = ""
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

data class UpdateInfo(
    val latestBuild: Int,
    val title: String,
    val downloadUrl: String
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            SDPhoneCleanerApp()
        }
    }
}

private val BrandBlue = Color(0xFF1A73E8)
private val SkyBlue = Color(0xFF0EA5E9)
private val CyanGlow = Color(0xFF06B6D4)
private val DeepBlue = Color(0xFF0B57D0)
private val SoftBlue = Color(0xFFE8F0FE)
private val BorderBlue = Color(0xFFBFDBFE)
private val GlassWhite = Color(0xEBFFFFFF)
private val SafeGreen = Color(0xFF10B981)
private val DangerRed = Color(0xFFEF4444)

private const val GITHUB_LATEST_RELEASE_API =
    "https://api.github.com/repos/soumajit279-ux/S.D.-PHONE-CLEANER/releases/latest"

@Composable
fun LiveTechBackground(modifier: Modifier = Modifier) {
    val transition = rememberInfiniteTransition(label = "techBg")
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = (2f * PI).toFloat(),
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 14000, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "phase"
    )

    Canvas(modifier = modifier.fillMaxSize()) {
        val w = size.width
        val h = size.height

        // Base clean sky-tech gradient
        drawRect(
            brush = Brush.verticalGradient(
                colors = listOf(Color(0xFFE8F1FF), Color(0xFFF3F8FF), Color(0xFFE0F2FE))
            )
        )

        // Subtle tech dot matrix grid
        val step = 52f
        var gx = step * 0.5f
        while (gx < w) {
            var gy = step * 0.5f
            while (gy < h) {
                drawCircle(
                    color = BrandBlue.copy(alpha = 0.06f),
                    radius = 2.2f,
                    center = Offset(gx, gy)
                )
                gy += step
            }
            gx += step
        }

        // Animated floating aurora orbs (live website feel)
        val orb1 = Offset(w * (0.22f + 0.14f * cos(phase)), h * (0.18f + 0.08f * sin(phase)))
        drawCircle(
            brush = Brush.radialGradient(
                colors = listOf(BrandBlue.copy(alpha = 0.22f), Color.Transparent),
                center = orb1,
                radius = w * 0.65f
            ),
            radius = w * 0.65f,
            center = orb1
        )

        val orb2 = Offset(w * (0.82f + 0.12f * sin(phase * 1.2f)), h * (0.48f + 0.10f * cos(phase)))
        drawCircle(
            brush = Brush.radialGradient(
                colors = listOf(CyanGlow.copy(alpha = 0.20f), Color.Transparent),
                center = orb2,
                radius = w * 0.58f
            ),
            radius = w * 0.58f,
            center = orb2
        )

        val orb3 = Offset(w * (0.35f + 0.15f * sin(phase * 0.8f)), h * (0.84f + 0.07f * cos(phase * 1.3f)))
        drawCircle(
            brush = Brush.radialGradient(
                colors = listOf(SkyBlue.copy(alpha = 0.18f), Color.Transparent),
                center = orb3,
                radius = w * 0.52f
            ),
            radius = w * 0.52f,
            center = orb3
        )

        // Soft geometric circuit rings
        drawCircle(
            color = BrandBlue.copy(alpha = 0.08f),
            radius = w * 0.44f,
            center = Offset(w * 0.92f, h * 0.15f),
            style = Stroke(width = 2.5f)
        )
        drawCircle(
            color = CyanGlow.copy(alpha = 0.09f),
            radius = w * 0.36f,
            center = Offset(w * 0.08f, h * 0.72f),
            style = Stroke(width = 2.5f)
        )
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

    var currentNav by remember { mutableStateOf(0) } // 0=Overview, 1=All Data, 2=Duplicates
    var categoryFilter by remember { mutableStateOf("All") }
    var searchQuery by remember { mutableStateOf("") }
    var previewItem by remember { mutableStateOf<PhoneItem?>(null) }

    var scanning by remember { mutableStateOf(false) }
    var scanStatus by remember { mutableStateOf("Tap Smart Scan to unlock insights & clean duplicates") }
    var totalFreedSession by remember { mutableStateOf(0L) }

    var showPermissionDialog by remember { mutableStateOf(false) }
    var permissionChecked by remember { mutableStateOf(false) }

    var availableUpdate by remember { mutableStateOf<UpdateInfo?>(null) }
    var showUpdateDialog by remember { mutableStateOf(false) }
    var updateCheckMessage by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        val upd = checkLatestRelease(BuildConfig.CI_BUILD_NUMBER)
        if (upd != null) {
            availableUpdate = upd
            showUpdateDialog = true
        }
    }

    val deleteLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartIntentSenderForResult()
    ) { res ->
        if (res.resultCode == Activity.RESULT_OK) {
            val removedBytes = itemsList.filter { it.uri in selectedUris }.sumOf { it.sizeBytes }
            totalFreedSession += removedBytes
            itemsList = itemsList.filterNot { it.uri in selectedUris }
            dupGroups = rebuildDupGroupsAfterDelete(dupGroups, selectedUris)
            selectedUris = emptySet()
            deviceSpace = readDeviceSpace(context)
            scanStatus = "Cleaned ${formatBytes(removedBytes)} safely!"
        }
    }

    val folderPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree()
    ) { treeUri ->
        if (treeUri != null) {
            scope.launch {
                scanning = true
                scanStatus = "Deep scanning folder..."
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
                                        relPath = pathStr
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
                scanStatus = "Analyzing exact & visual duplicates..."
                dupGroups = findAllDuplicates(context, merged)
                deviceSpace = readDeviceSpace(context)
                scanning = false
                scanStatus = "Analyzed ${merged.size} files • ${dupGroups.size} duplicate group(s)"
            }
        }
    }

    val mediaPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {
        scope.launch {
            scanning = true
            scanStatus = "Scanning Photos, Videos, APKs, Audio & Social Clutter..."
            val media = scanMediaStore(context)
            val merged = (itemsList + media).distinctBy { it.uri.toString() }.sortedByDescending { it.sizeBytes }
            itemsList = merged
            scanStatus = "Running AI-free exact & perceptual photo matching..."
            dupGroups = findAllDuplicates(context, merged)
            deviceSpace = readDeviceSpace(context)
            scanning = false
            scanStatus = "Analyzed ${merged.size} files • ${dupGroups.size} duplicate group(s)"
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
        mediaPermLauncher.launch(perms)
    }

    val catStats = remember(itemsList) {
        val cats = listOf("Photos", "Videos", "APKs", "Audio", "Files & Docs")
        cats.associateWith { c ->
            val sub = itemsList.filter { it.category == c }
            sub.size to sub.sumOf { it.sizeBytes }
        }
    }
    val totalReclaimable = remember(dupGroups) { dupGroups.sumOf { it.reclaimableBytes } }
    val largeItems = remember(itemsList) { itemsList.filter { it.sizeBytes >= 10L * 1024L * 1024L } }
    val socialItems = remember(itemsList) {
        itemsList.filter { isSocialOrScreenshot(it) }
    }

    val filteredItems = remember(itemsList, categoryFilter, searchQuery) {
        itemsList.filter { item ->
            val catOk = when (categoryFilter) {
                "All" -> true
                "Large (>10MB)" -> item.sizeBytes >= 10L * 1024L * 1024L
                "Social/Screenshots" -> isSocialOrScreenshot(item)
                else -> item.category == categoryFilter
            }
            val queryOk = searchQuery.isBlank() ||
                item.name.contains(searchQuery, ignoreCase = true) ||
                item.relPath.contains(searchQuery, ignoreCase = true)
            catOk && queryOk
        }
    }

    Box(modifier = Modifier.fillMaxSize()) {
        // Live animated tech background behind entire app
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
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Image(
                            painter = painterResource(id = R.drawable.sd_logo),
                            contentDescription = "S.D.PHONE CLEANER Logo",
                            modifier = Modifier
                                .size(44.dp)
                                .clip(RoundedCornerShape(12.dp))
                                .border(1.5.dp, Color.White.copy(alpha = 0.7f), RoundedCornerShape(12.dp))
                        )
                        Spacer(Modifier.width(12.dp))
                        Column(Modifier.weight(1f)) {
                            Text("S.D.PHONE CLEANER", color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 18.sp)
                            Text(
                                if (totalFreedSession > 0L) "Freed ${formatBytes(totalFreedSession)} • Zero Ads"
                                else "Smart Shield • Zero Ads • v${BuildConfig.VERSION_NAME}",
                                color = Color.White.copy(alpha = 0.90f),
                                fontSize = 11.sp
                            )
                        }
                        IconButton(
                            onClick = {
                                scope.launch {
                                    updateCheckMessage = "Checking for updates..."
                                    val upd = checkLatestRelease(BuildConfig.CI_BUILD_NUMBER)
                                    if (upd != null) {
                                        availableUpdate = upd
                                        updateCheckMessage = null
                                        showUpdateDialog = true
                                    } else {
                                        updateCheckMessage = "You're on the latest ad-free version (v${BuildConfig.VERSION_NAME})."
                                    }
                                }
                            }
                        ) {
                            BadgedBox(
                                badge = {
                                    if (availableUpdate != null) Badge(containerColor = SafeGreen)
                                }
                            ) {
                                Icon(Icons.Rounded.SystemUpdate, contentDescription = "Check Updates", tint = Color.White)
                            }
                        }
                    }
                }
            },
            bottomBar = {
                NavigationBar(containerColor = Color.White.copy(alpha = 0.96f), tonalElevation = 8.dp) {
                    NavigationBarItem(
                        selected = currentNav == 0,
                        onClick = { currentNav = 0 },
                        icon = { Icon(Icons.Rounded.Dashboard, contentDescription = null) },
                        label = { Text("Overview") },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = BrandBlue, selectedTextColor = DeepBlue, indicatorColor = SoftBlue)
                    )
                    NavigationBarItem(
                        selected = currentNav == 1,
                        onClick = { currentNav = 1 },
                        icon = { Icon(Icons.Rounded.FolderOpen, contentDescription = null) },
                        label = { Text("All Data (${itemsList.size})") },
                        colors = NavigationBarItemDefaults.colors(selectedIconColor = BrandBlue, selectedTextColor = DeepBlue, indicatorColor = SoftBlue)
                    )
                    NavigationBarItem(
                        selected = currentNav == 2,
                        onClick = { currentNav = 2 },
                        icon = { Icon(Icons.Rounded.AutoAwesomeMotion, contentDescription = null) },
                        label = { Text("Duplicates (${dupGroups.size})") },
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
            Box(modifier = Modifier.padding(pad).fillMaxSize()) {
                when (currentNav) {
                    0 -> DashboardTab(
                        deviceSpace = deviceSpace,
                        itemsList = itemsList,
                        catStats = catStats,
                        dupGroups = dupGroups,
                        totalReclaimable = totalReclaimable,
                        largeCount = largeItems.size,
                        largeBytes = largeItems.sumOf { it.sizeBytes },
                        socialCount = socialItems.size,
                        socialBytes = socialItems.sumOf { it.sizeBytes },
                        scanning = scanning,
                        scanStatus = scanStatus,
                        availableUpdate = availableUpdate,
                        updateCheckMessage = updateCheckMessage,
                        onOpenUpdate = { showUpdateDialog = true },
                        onSmartScan = { triggerSmartScan() },
                        onDeepFolder = { folderPicker.launch(null) },
                        onOpenCategory = { cat ->
                            categoryFilter = cat
                            currentNav = 1
                        },
                        onOpenDuplicates = { currentNav = 2 }
                    )
                    1 -> AllDataTab(
                        items = filteredItems,
                        categoryFilter = categoryFilter,
                        searchQuery = searchQuery,
                        selectedUris = selectedUris,
                        onSelectCategory = { categoryFilter = it },
                        onSearchChange = { searchQuery = it },
                        onPreview = { previewItem = it },
                        onToggle = { uri, checked ->
                            selectedUris = if (checked) selectedUris + uri else selectedUris - uri
                        }
                    )
                    2 -> DuplicatesTab(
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
                }
            }
        }
    }

    if (showUpdateDialog && availableUpdate != null) {
        val upd = availableUpdate!!
        AlertDialog(
            onDismissRequest = { showUpdateDialog = false },
            containerColor = Color.White,
            icon = { Icon(Icons.Rounded.SystemUpdate, contentDescription = null, tint = BrandBlue, modifier = Modifier.size(34.dp)) },
            title = { Text("New Update Available!", color = DeepBlue, fontWeight = FontWeight.ExtraBold) },
            text = {
                Text(
                    "${upd.title}\n\nTap below to download the latest ad-free S.D.PHONE CLEANER update directly.",
                    fontSize = 13.sp,
                    color = Color(0xFF334155)
                )
            },
            confirmButton = {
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
            },
            dismissButton = {
                TextButton(onClick = { showUpdateDialog = false }) { Text("Later") }
            }
        )
    }

    previewItem?.let { item ->
        AlertDialog(
            onDismissRequest = { previewItem = null },
            containerColor = Color.White,
            title = { Text(item.name, fontWeight = FontWeight.Bold, color = DeepBlue, maxLines = 2, overflow = TextOverflow.Ellipsis) },
            text = {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                    if (item.category == "Photos" || item.category == "Videos") {
                        ThumbnailPreview(
                            uri = item.uri,
                            sizePx = 560,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(240.dp)
                                .clip(RoundedCornerShape(14.dp))
                        )
                        Spacer(Modifier.height(12.dp))
                    }
                    Surface(color = SoftBlue, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(12.dp)) {
                            Text("Category: ${item.category}", fontSize = 13.sp, color = DeepBlue, fontWeight = FontWeight.SemiBold)
                            Text("Size: ${formatBytes(item.sizeBytes)}", fontSize = 13.sp, color = Color(0xFF1E293B))
                            if (item.relPath.isNotBlank()) {
                                Text("Location: ${item.relPath}", fontSize = 11.sp, color = Color(0xFF475569))
                            }
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { previewItem = null }) { Text("Close", color = BrandBlue, fontWeight = FontWeight.Bold) }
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
                        "S.D.PHONE CLEANER never deletes files automatically.\n\nSelected: ${selectedUris.size} file(s) • Total ${formatBytes(selectedTotal)}",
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
                        val mediaUris = targets.filter { it.authority == MediaStore.AUTHORITY }
                        val docUris = targets.filterNot { it.authority == MediaStore.AUTHORITY }

                        if (docUris.isNotEmpty()) {
                            scope.launch {
                                val deletedDocs = withContext(Dispatchers.IO) {
                                    docUris.filter { u ->
                                        DocumentFile.fromSingleUri(context, u)?.delete() == true
                                    }.toSet()
                                }
                                if (deletedDocs.isNotEmpty()) {
                                    val freed = itemsList.filter { it.uri in deletedDocs }.sumOf { it.sizeBytes }
                                    totalFreedSession += freed
                                    itemsList = itemsList.filterNot { it.uri in deletedDocs }
                                    dupGroups = rebuildDupGroupsAfterDelete(dupGroups, deletedDocs)
                                    selectedUris = selectedUris - deletedDocs
                                    deviceSpace = readDeviceSpace(context)
                                }
                            }
                        }

                        if (mediaUris.isNotEmpty()) {
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                                val pi = MediaStore.createDeleteRequest(context.contentResolver, mediaUris)
                                deleteLauncher.launch(IntentSenderRequest.Builder(pi.intentSender).build())
                            } else {
                                scope.launch {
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
                                        val freed = itemsList.filter { it.uri in deletedMedia }.sumOf { it.sizeBytes }
                                        totalFreedSession += freed
                                        itemsList = itemsList.filterNot { it.uri in deletedMedia }
                                        dupGroups = rebuildDupGroupsAfterDelete(dupGroups, deletedMedia)
                                        selectedUris = selectedUris - deletedMedia
                                        deviceSpace = readDeviceSpace(context)
                                    }
                                }
                            }
                        }
                    }
                ) { Text("Grant Permission & Delete") }
            },
            dismissButton = {
                TextButton(onClick = { showPermissionDialog = false }) { Text("Cancel") }
            }
        )
    }
}

@Composable
private fun DashboardTab(
    deviceSpace: DeviceSpaceInfo,
    itemsList: List<PhoneItem>,
    catStats: Map<String, Pair<Int, Long>>,
    dupGroups: List<DuplicateGroup>,
    totalReclaimable: Long,
    largeCount: Int,
    largeBytes: Long,
    socialCount: Int,
    socialBytes: Long,
    scanning: Boolean,
    scanStatus: String,
    availableUpdate: UpdateInfo?,
    updateCheckMessage: String?,
    onOpenUpdate: () -> Unit,
    onSmartScan: () -> Unit,
    onDeepFolder: () -> Unit,
    onOpenCategory: (String) -> Unit,
    onOpenDuplicates: () -> Unit
) {
    val usedPct = if (deviceSpace.totalBytes > 0) (deviceSpace.usedBytes.toFloat() / deviceSpace.totalBytes.toFloat()).coerceIn(0f, 1f) else 0f
    val healthScore = (100 - (usedPct * 55).toInt() - (dupGroups.size * 3).coerceAtMost(25)).coerceIn(25, 99)

    val pulseInf = rememberInfiniteTransition(label = "radar")
    val radarAlpha by pulseInf.animateFloat(
        initialValue = 0.25f,
        targetValue = 0.90f,
        animationSpec = infiniteRepeatable(tween(800), RepeatMode.Reverse),
        label = "alpha"
    )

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
                        Text("Tap to download latest ad-free version", fontSize = 11.sp, color = Color(0xFF047857))
                    }
                    Icon(Icons.Rounded.ChevronRight, contentDescription = null, tint = SafeGreen)
                }
            }
        } else if (updateCheckMessage != null) {
            Surface(color = GlassWhite, shape = RoundedCornerShape(12.dp)) {
                Text(updateCheckMessage, fontSize = 12.sp, color = DeepBlue, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(10.dp))
            }
        }

        // Futuristic Blue Hero Card
        Card(
            shape = RoundedCornerShape(22.dp),
            elevation = CardDefaults.cardElevation(defaultElevation = 6.dp),
            modifier = Modifier.fillMaxWidth()
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(Brush.linearGradient(listOf(DeepBlue, BrandBlue, CyanGlow)))
                    .padding(18.dp)
            ) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(modifier = Modifier.size(98.dp), contentAlignment = Alignment.Center) {
                            Canvas(modifier = Modifier.fillMaxSize()) {
                                if (scanning) {
                                    drawCircle(
                                        color = Color.White.copy(alpha = radarAlpha * 0.4f),
                                        radius = size.minDimension * 0.52f,
                                        style = Stroke(width = 6f)
                                    )
                                }
                                drawArc(
                                    color = Color.White.copy(alpha = 0.25f),
                                    startAngle = -90f,
                                    sweepAngle = 360f,
                                    useCenter = false,
                                    style = Stroke(width = 18f, cap = StrokeCap.Round)
                                )
                                drawArc(
                                    color = Color.White,
                                    startAngle = -90f,
                                    sweepAngle = 360f * usedPct,
                                    useCenter = false,
                                    style = Stroke(width = 18f, cap = StrokeCap.Round)
                                )
                            }
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                Text("${(usedPct * 100).toInt()}%", fontWeight = FontWeight.ExtraBold, fontSize = 21.sp, color = Color.White)
                                Text("USED", fontSize = 10.sp, color = Color.White.copy(alpha = 0.85f), fontWeight = FontWeight.Bold)
                            }
                        }
                        Spacer(Modifier.width(16.dp))
                        Column(Modifier.weight(1f)) {
                            Surface(color = Color.White.copy(alpha = 0.20f), shape = RoundedCornerShape(20.dp)) {
                                Text(
                                    "Health Score: $healthScore/100",
                                    color = Color.White,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 3.dp)
                                )
                            }
                            Spacer(Modifier.height(6.dp))
                            Text("Total Storage: ${formatBytes(deviceSpace.totalBytes)}", color = Color.White, fontWeight = FontWeight.ExtraBold, fontSize = 20.sp)
                            Text("Used: ${formatBytes(deviceSpace.usedBytes)}", color = Color.White.copy(alpha = 0.92f), fontSize = 12.sp)
                            Text("Free: ${formatBytes(deviceSpace.freeBytes)}", color = Color(0xFFD1FAE5), fontSize = 13.sp, fontWeight = FontWeight.Bold)
                        }
                    }

                    Spacer(Modifier.height(14.dp))

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                        Button(
                            onClick = onSmartScan,
                            colors = ButtonDefaults.buttonColors(containerColor = Color.White, contentColor = DeepBlue),
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Rounded.AutoAwesome, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Smart Scan", fontWeight = FontWeight.ExtraBold)
                        }
                        OutlinedButton(
                            onClick = onDeepFolder,
                            shape = RoundedCornerShape(12.dp),
                            border = BorderStroke(1.2.dp, Color.White.copy(alpha = 0.8f)),
                            colors = ButtonDefaults.outlinedButtonColors(contentColor = Color.White),
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Rounded.Folder, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Pick Folder", fontWeight = FontWeight.Bold)
                        }
                    }

                    if (scanning) {
                        Spacer(Modifier.height(10.dp))
                        LinearProgressIndicator(
                            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp)),
                            color = Color.White,
                            trackColor = Color.White.copy(alpha = 0.3f)
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(scanStatus, fontSize = 12.sp, color = Color.White.copy(alpha = 0.95f))
                }
            }
        }

        if (itemsList.isNotEmpty()) {
            Card(
                colors = CardDefaults.cardColors(containerColor = GlassWhite),
                shape = RoundedCornerShape(16.dp),
                modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            ) {
                Column(Modifier.padding(14.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Live Storage Breakdown", fontWeight = FontWeight.ExtraBold, color = DeepBlue, fontSize = 14.sp)
                        Spacer(Modifier.weight(1f))
                        Text("${formatBytes(itemsList.sumOf { it.sizeBytes })} • ${itemsList.size} files", fontSize = 12.sp, color = Color(0xFF475569), fontWeight = FontWeight.SemiBold)
                    }
                    Spacer(Modifier.height(8.dp))
                    CategoryBar(catStats)
                }
            }
        }

        Text("Smart Quick Wins (Better Than Phone Manager)", fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, color = Color(0xFF0F172A))

        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            QuickWinCard(
                title = "Duplicates",
                subtitle = if (dupGroups.isEmpty()) "Exact + Similar" else "${dupGroups.size} grp • ${formatBytes(totalReclaimable)}",
                icon = Icons.Rounded.PhotoLibrary,
                accent = BrandBlue,
                highlight = true,
                modifier = Modifier.weight(1f),
                onClick = onOpenDuplicates
            )
            QuickWinCard(
                title = "Social / WA",
                subtitle = "$socialCount item(s) • ${formatBytes(socialBytes)}",
                icon = Icons.Rounded.ChatBubbleOutline,
                accent = CyanGlow,
                highlight = false,
                modifier = Modifier.weight(1f),
                onClick = { onOpenCategory("Social/Screenshots") }
            )
        }

        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
            QuickWinCard(
                title = "Large >10MB",
                subtitle = "$largeCount item(s) • ${formatBytes(largeBytes)}",
                icon = Icons.Rounded.Storage,
                accent = SkyBlue,
                highlight = false,
                modifier = Modifier.weight(1f),
                onClick = { onOpenCategory("Large (>10MB)") }
            )
            val (apkCnt, apkBytes) = catStats["APKs"] ?: (0 to 0L)
            QuickWinCard(
                title = "APK Installers",
                subtitle = "$apkCnt file(s) • ${formatBytes(apkBytes)}",
                icon = Icons.Rounded.Android,
                accent = Color(0xFF6366F1),
                highlight = false,
                modifier = Modifier.weight(1f),
                onClick = { onOpenCategory("APKs") }
            )
        }

        Text("All Categories", fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, color = Color(0xFF0F172A))

        val cardSpecs = listOf(
            Triple("Photos", Icons.Rounded.Image, BrandBlue),
            Triple("Videos", Icons.Rounded.Videocam, SkyBlue),
            Triple("APKs", Icons.Rounded.Android, Color(0xFF6366F1)),
            Triple("Audio", Icons.Rounded.MusicNote, Color(0xFF14B8A6)),
            Triple("Files & Docs", Icons.Rounded.Description, Color(0xFF64748B))
        )

        cardSpecs.chunked(2).forEach { pair ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                pair.forEach { (cat, icon, tint) ->
                    val (cnt, bytes) = catStats[cat] ?: (0 to 0L)
                    CategoryStatCard(
                        title = cat,
                        sizeText = formatBytes(bytes),
                        countText = "$cnt file(s)",
                        icon = icon,
                        tint = tint,
                        modifier = Modifier.weight(1f),
                        onClick = { onOpenCategory(cat) }
                    )
                }
                if (pair.size == 1) Spacer(Modifier.weight(1f))
            }
        }

        Surface(
            color = GlassWhite,
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.fillMaxWidth().border(1.dp, BorderBlue, RoundedCornerShape(14.dp))
        ) {
            Row(Modifier.padding(14.dp), verticalAlignment = Alignment.Top) {
                Icon(Icons.Rounded.Shield, contentDescription = null, tint = SafeGreen)
                Spacer(Modifier.width(10.dp))
                Text(
                    "100% Ad-Free & Permission-Safe: Zero trackers, zero forced ads, and never deletes any file without your explicit permission.",
                    fontSize = 12.sp,
                    color = Color(0xFF334155)
                )
            }
        }
    }
}

@Composable
private fun QuickWinCard(
    title: String,
    subtitle: String,
    icon: ImageVector,
    accent: Color,
    highlight: Boolean,
    modifier: Modifier,
    onClick: () -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(containerColor = if (highlight) SoftBlue.copy(alpha = 0.94f) else GlassWhite),
        shape = RoundedCornerShape(16.dp),
        modifier = modifier
            .border(1.dp, if (highlight) Color(0xFF93C5FD) else BorderBlue, RoundedCornerShape(16.dp))
            .clickable { onClick() }
    ) {
        Column(Modifier.padding(14.dp)) {
            Icon(icon, contentDescription = null, tint = accent)
            Spacer(Modifier.height(6.dp))
            Text(title, fontWeight = FontWeight.ExtraBold, color = DeepBlue, fontSize = 14.sp)
            Text(subtitle, fontSize = 11.sp, color = Color(0xFF334155), fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun CategoryBar(catStats: Map<String, Pair<Int, Long>>) {
    val colors = listOf(
        "Photos" to BrandBlue,
        "Videos" to SkyBlue,
        "APKs" to Color(0xFF6366F1),
        "Audio" to Color(0xFF14B8A6),
        "Files & Docs" to Color(0xFF64748B)
    )
    val total = colors.sumOf { (c, _) -> catStats[c]?.second ?: 0L }
    if (total <= 0L) return

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .height(14.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(Color(0xFFE2E8F0))
    ) {
        colors.forEach { (cat, col) ->
            val bytes = catStats[cat]?.second ?: 0L
            if (bytes > 0L) {
                val weight = (bytes.toFloat() / total.toFloat()).coerceAtLeast(0.03f)
                Box(modifier = Modifier.fillMaxHeight().weight(weight).background(col))
            }
        }
    }
}

@Composable
private fun CategoryStatCard(
    title: String,
    sizeText: String,
    countText: String,
    icon: ImageVector,
    tint: Color,
    modifier: Modifier,
    onClick: () -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(containerColor = GlassWhite),
        shape = RoundedCornerShape(16.dp),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        modifier = modifier
            .border(1.dp, BorderBlue, RoundedCornerShape(16.dp))
            .clickable { onClick() }
    ) {
        Column(Modifier.padding(14.dp)) {
            Box(
                modifier = Modifier.size(34.dp).clip(RoundedCornerShape(10.dp)).background(tint.copy(alpha = 0.14f)),
                contentAlignment = Alignment.Center
            ) {
                Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(20.dp))
            }
            Spacer(Modifier.height(8.dp))
            Text(title, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = Color(0xFF334155), maxLines = 1)
            Text(sizeText, fontWeight = FontWeight.ExtraBold, fontSize = 17.sp, color = DeepBlue)
            Text(countText, fontSize = 11.sp, color = Color(0xFF64748B))
        }
    }
}

@Composable
private fun AllDataTab(
    items: List<PhoneItem>,
    categoryFilter: String,
    searchQuery: String,
    selectedUris: Set<Uri>,
    onSelectCategory: (String) -> Unit,
    onSearchChange: (String) -> Unit,
    onPreview: (PhoneItem) -> Unit,
    onToggle: (Uri, Boolean) -> Unit
) {
    Column(Modifier.fillMaxSize().padding(14.dp)) {
        OutlinedTextField(
            value = searchQuery,
            onValueChange = onSearchChange,
            placeholder = { Text("Search filename, WhatsApp, .apk, .mp4...") },
            leadingIcon = { Icon(Icons.Rounded.Search, contentDescription = null, tint = BrandBlue) },
            singleLine = true,
            shape = RoundedCornerShape(14.dp),
            modifier = Modifier.fillMaxWidth().background(GlassWhite, RoundedCornerShape(14.dp))
        )
        Spacer(Modifier.height(8.dp))
        Row(
            modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            listOf("All", "Photos", "Videos", "APKs", "Audio", "Files & Docs", "Social/Screenshots", "Large (>10MB)").forEach { cat ->
                FilterChip(
                    selected = categoryFilter == cat,
                    onClick = { onSelectCategory(cat) },
                    label = { Text(cat, fontSize = 12.sp) }
                )
            }
        }
        Spacer(Modifier.height(8.dp))
        if (items.isEmpty()) {
            Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Surface(color = GlassWhite, shape = RoundedCornerShape(14.dp)) {
                    Text("No matching files yet. Tap Overview → Smart Scan.", color = Color(0xFF475569), modifier = Modifier.padding(16.dp))
                }
            }
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxSize()) {
                items(items.take(400), key = { it.uri.toString() }) { item ->
                    FileRowCard(
                        item = item,
                        checked = item.uri in selectedUris,
                        tagText = null,
                        onPreview = { onPreview(item) },
                        onToggle = { onToggle(item.uri, it) }
                    )
                }
            }
        }
    }
}

@Composable
private fun DuplicatesTab(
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
                    Text("Run Smart Scan from Overview to detect exact & similar photos/files.", color = Color(0xFF475569), modifier = Modifier.padding(16.dp))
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
private fun ThumbnailPreview(uri: Uri, sizePx: Int, modifier: Modifier) {
    val context = LocalContext.current
    val bitmap by produceState<ImageBitmap?>(initialValue = null, key1 = uri) {
        value = withContext(Dispatchers.IO) {
            try {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    context.contentResolver.loadThumbnail(uri, Size(sizePx, sizePx), null).asImageBitmap()
                } else {
                    context.contentResolver.openInputStream(uri)?.use { stream ->
                        val opts = BitmapFactory.Options().apply { inSampleSize = 6 }
                        BitmapFactory.decodeStream(stream, null, opts)?.asImageBitmap()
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
            contentScale = ContentScale.Crop,
            modifier = modifier
        )
    } else {
        Box(modifier = modifier.background(SoftBlue), contentAlignment = Alignment.Center) {
            Icon(Icons.Rounded.Image, contentDescription = null, tint = BrandBlue)
        }
    }
}

@Composable
private fun FileRowCard(
    item: PhoneItem,
    checked: Boolean,
    tagText: String?,
    onPreview: () -> Unit,
    onToggle: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(Color.White.copy(alpha = 0.94f))
            .border(1.dp, Color(0xFFDCE6F5), RoundedCornerShape(12.dp))
            .clickable { onPreview() }
            .padding(8.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Checkbox(checked = checked, onCheckedChange = onToggle)
        if (item.category == "Photos" || item.category == "Videos") {
            ThumbnailPreview(
                uri = item.uri,
                sizePx = 128,
                modifier = Modifier.size(48.dp).clip(RoundedCornerShape(8.dp))
            )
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
                        color = if (tagText == "Keep Best") SafeGreen else DangerRed
                    )
                }
            }
        }
    }
}

private fun isSocialOrScreenshot(item: PhoneItem): Boolean {
    val combined = "${item.name} ${item.relPath}".lowercase()
    return listOf("whatsapp", "wa0", "screenshot", "telegram", "instagram", "facebook").any { it in combined }
}

private suspend fun checkLatestRelease(currentBuild: Int): UpdateInfo? = withContext(Dispatchers.IO) {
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

private fun readDeviceSpace(context: Context): DeviceSpaceInfo {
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
    return try {
        val stat = StatFs(Environment.getDataDirectory().path)
        val total = stat.totalBytes
        val free = stat.availableBytes
        DeviceSpaceInfo(totalBytes = total, freeBytes = free, usedBytes = (total - free).coerceAtLeast(0L))
    } catch (_: Exception) {
        DeviceSpaceInfo(0L, 0L, 0L)
    }
}

private fun rebuildDupGroupsAfterDelete(groups: List<DuplicateGroup>, deleted: Set<Uri>): List<DuplicateGroup> {
    return groups.mapNotNull { g ->
        val remaining = g.items.filterNot { it.uri in deleted }
        if (remaining.size >= 2) g.copy(items = remaining) else null
    }
}

private fun classifyName(name: String): String {
    val ext = name.substringAfterLast('.', "").lowercase()
    return when (ext) {
        "jpg", "jpeg", "png", "webp", "heic", "heif", "gif", "bmp" -> "Photos"
        "mp4", "mkv", "mov", "avi", "3gp", "webm", "m4v" -> "Videos"
        "apk", "xapk", "apks" -> "APKs"
        "mp3", "wav", "m4a", "aac", "ogg", "flac", "opus" -> "Audio"
        else -> "Files & Docs"
    }
}

private fun formatBytes(b: Long): String {
    if (b < 1024) return "$b B"
    val kb = b / 1024.0
    if (kb < 1024) return "%.1f KB".format(kb)
    val mb = kb / 1024.0
    if (mb < 1024) return "%.2f MB".format(mb)
    val gb = mb / 1024.0
    return "%.2f GB".format(gb)
}

private suspend fun scanMediaStore(context: Context): List<PhoneItem> = withContext(Dispatchers.IO) {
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
        context.contentResolver.query(uri, baseProj, null, null, "${MediaStore.MediaColumns.SIZE} DESC")?.use { c ->
            val idCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns._ID)
            val nameCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DISPLAY_NAME)
            val sizeCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.SIZE)
            val modCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DATE_MODIFIED)
            val relCol = if (relColName != null) c.getColumnIndex(relColName) else -1
            while (c.moveToNext()) {
                val itemUri = ContentUris.withAppendedId(uri, c.getLong(idCol))
                val key = itemUri.toString()
                if (seen.add(key)) {
                    out.add(
                        PhoneItem(
                            uri = itemUri,
                            name = c.getString(nameCol) ?: "file",
                            category = cat,
                            sizeBytes = c.getLong(sizeCol),
                            modifiedSec = c.getLong(modCol),
                            relPath = if (relCol >= 0) (c.getString(relCol) ?: "") else ""
                        )
                    )
                }
            }
        }
    }
    try {
        val filesUri = MediaStore.Files.getContentUri("external")
        context.contentResolver.query(filesUri, baseProj, "${MediaStore.MediaColumns.SIZE} > 0", null, "${MediaStore.MediaColumns.SIZE} DESC")?.use { c ->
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
                        out.add(
                            PhoneItem(
                                uri = itemUri,
                                name = name,
                                category = cat,
                                sizeBytes = c.getLong(sizeCol),
                                modifiedSec = c.getLong(modCol),
                                relPath = if (relCol >= 0) (c.getString(relCol) ?: "") else ""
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
    return try {
        val bmp = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            context.contentResolver.loadThumbnail(uri, Size(96, 96), null)
        } else {
            context.contentResolver.openInputStream(uri)?.use { stream ->
                val opts = BitmapFactory.Options().apply { inSampleSize = 8 }
                BitmapFactory.decodeStream(stream, null, opts)
            }
        } ?: return null
        val scaled = Bitmap.createScaledBitmap(bmp, 9, 8, true)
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
    }
}

private suspend fun findAllDuplicates(context: Context, items: List<PhoneItem>): List<DuplicateGroup> =
    withContext(Dispatchers.IO) {
        val result = mutableListOf<DuplicateGroup>()
        val exactMatched = HashSet<String>()

        val bySize = items.filter { it.sizeBytes > 0 }.groupBy { it.sizeBytes }.values.filter { it.size >= 2 }
        val byHash = mutableMapOf<String, MutableList<PhoneItem>>()
        for (grp in bySize) {
            for (item in grp) {
                try {
                    val digest = MessageDigest.getInstance("SHA-256")
                    context.contentResolver.openInputStream(item.uri)?.use { stream ->
                        val buf = ByteArray(65536)
                        var read: Int
                        while (stream.read(buf).also { read = it } != -1) {
                            digest.update(buf, 0, read)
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

        val photoPool = items.filter { it.category == "Photos" && it.uri.toString() !in exactMatched }.take(250)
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
