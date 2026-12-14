package com.sd.phonecleaner

import android.Manifest
import android.app.Activity
import android.content.ContentUris
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.util.Size
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.documentfile.provider.DocumentFile
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.security.MessageDigest

data class PhoneItem(
    val uri: Uri,
    val name: String,
    val category: String,
    val sizeBytes: Long,
    val sha256: String = ""
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            SDPhoneCleanerScreen()
        }
    }
}

private val BrandBlue = Color(0xFF1A73E8)
private val DeepBlue = Color(0xFF0B57D0)
private val SoftBlue = Color(0xFFE8F0FE)
private val CanvasBg = Color(0xFFF4F8FF)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SDPhoneCleanerScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var itemsList by remember { mutableStateOf<List<PhoneItem>>(emptyList()) }
    var dupGroups by remember { mutableStateOf<List<List<PhoneItem>>>(emptyList()) }
    var selectedUris by remember { mutableStateOf<Set<Uri>>(emptySet()) }
    var activeTab by remember { mutableStateOf(0) } // 0=All, 1=Duplicates
    var categoryFilter by remember { mutableStateOf("All") }
    var previewItem by remember { mutableStateOf<PhoneItem?>(null) }
    var showPermissionDialog by remember { mutableStateOf(false) }
    var permissionChecked by remember { mutableStateOf(false) }
    var scanning by remember { mutableStateOf(false) }

    val deleteLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartIntentSenderForResult()
    ) { res ->
        if (res.resultCode == Activity.RESULT_OK) {
            itemsList = itemsList.filterNot { it.uri in selectedUris }
            selectedUris = emptySet()
        }
    }

    val folderPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocumentTree()
    ) { treeUri ->
        if (treeUri != null) {
            scope.launch {
                scanning = true
                val scanned = withContext(Dispatchers.IO) {
                    val root = DocumentFile.fromTreeUri(context, treeUri)
                    val out = mutableListOf<PhoneItem>()
                    fun walk(dir: DocumentFile?) {
                        dir?.listFiles()?.forEach { f ->
                            if (f.isDirectory) walk(f)
                            else if (f.isFile) {
                                val name = f.name ?: "file"
                                val cat = classifyName(name)
                                out.add(PhoneItem(f.uri, name, cat, f.length()))
                            }
                        }
                    }
                    walk(root)
                    out
                }
                itemsList = scanned.sortedByDescending { it.sizeBytes }
                dupGroups = findDuplicates(context, scanned)
                scanning = false
            }
        }
    }

    val mediaPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) {
        scope.launch {
            scanning = true
            val media = scanMediaStore(context)
            itemsList = media.sortedByDescending { it.sizeBytes }
            dupGroups = findDuplicates(context, media)
            scanning = false
        }
    }

    val totalBytes = remember(itemsList) { itemsList.sumOf { it.sizeBytes } }
    val photosCount = remember(itemsList) { itemsList.count { it.category == "Photos" } }
    val videosCount = remember(itemsList) { itemsList.count { it.category == "Videos" } }
    val apksCount = remember(itemsList) { itemsList.count { it.category == "APKs" } }
    val audioCount = remember(itemsList) { itemsList.count { it.category == "Audio" } }
    val filesCount = remember(itemsList) { itemsList.count { it.category == "Files & Docs" } }

    val filteredItems = remember(itemsList, categoryFilter) {
        if (categoryFilter == "All") itemsList else itemsList.filter { it.category == categoryFilter }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("S.D.PHONE CLEANER", fontWeight = FontWeight.ExtraBold, fontSize = 18.sp)
                        Text("Blue & White • Always Asks Permission", fontSize = 12.sp, color = Color.White.copy(alpha = 0.9f))
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = BrandBlue,
                    titleContentColor = Color.White
                )
            )
        },
        containerColor = CanvasBg
    ) { pad ->
        Column(modifier = Modifier.padding(pad).padding(14.dp).fillMaxSize()) {
            Card(
                colors = CardDefaults.cardColors(containerColor = Color.White),
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Text(
                        "Total Scanned: ${formatBytes(totalBytes)} (${itemsList.size} files)",
                        fontWeight = FontWeight.Bold,
                        color = DeepBlue,
                        fontSize = 15.sp
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        "Photos: $photosCount  •  Videos: $videosCount  •  APKs: $apksCount  •  Audio: $audioCount  •  Files: $filesCount",
                        fontSize = 12.sp,
                        color = Color(0xFF475569)
                    )
                    Spacer(Modifier.height(10.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = {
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
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = BrandBlue)
                        ) { Text("Scan Media") }

                        OutlinedButton(onClick = { folderPicker.launch(null) }) {
                            Text("Pick Downloads / APKs", color = DeepBlue)
                        }
                    }
                    if (scanning) {
                        Spacer(Modifier.height(8.dp))
                        LinearProgressIndicator(modifier = Modifier.fillMaxWidth(), color = BrandBlue)
                    }
                }
            }

            Spacer(Modifier.height(10.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                FilterChip(
                    selected = activeTab == 0,
                    onClick = { activeTab = 0 },
                    label = { Text("All Data (${itemsList.size})") }
                )
                FilterChip(
                    selected = activeTab == 1,
                    onClick = { activeTab = 1 },
                    label = { Text("Duplicates (${dupGroups.size})") }
                )
                Spacer(Modifier.weight(1f))
                if (selectedUris.isNotEmpty()) {
                    Button(
                        onClick = {
                            permissionChecked = false
                            showPermissionDialog = true
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFDC2626))
                    ) { Text("Delete (${selectedUris.size})") }
                }
            }

            if (activeTab == 0) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState())
                        .padding(vertical = 4.dp),
                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    listOf("All", "Photos", "Videos", "APKs", "Audio", "Files & Docs").forEach { cat ->
                        FilterChip(
                            selected = categoryFilter == cat,
                            onClick = { categoryFilter = cat },
                            label = { Text(cat, fontSize = 12.sp) }
                        )
                    }
                }
            }

            Spacer(Modifier.height(6.dp))

            LazyColumn(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                if (activeTab == 0) {
                    items(filteredItems, key = { it.uri.toString() }) { item ->
                        FileRowCard(
                            item = item,
                            checked = item.uri in selectedUris,
                            onPreview = { previewItem = item },
                            onToggle = { checked ->
                                selectedUris = if (checked) selectedUris + item.uri else selectedUris - item.uri
                            }
                        )
                    }
                } else {
                    items(dupGroups) { grp ->
                        Card(colors = CardDefaults.cardColors(containerColor = Color.White), shape = RoundedCornerShape(12.dp)) {
                            Column(Modifier.padding(10.dp)) {
                                Text("Duplicate Group (${grp.size} copies • ${formatBytes(grp.first().sizeBytes)} each)", fontWeight = FontWeight.Bold, color = DeepBlue)
                                Spacer(Modifier.height(6.dp))
                                grp.forEach { item ->
                                    FileRowCard(
                                        item = item,
                                        checked = item.uri in selectedUris,
                                        onPreview = { previewItem = item },
                                        onToggle = { checked ->
                                            selectedUris = if (checked) selectedUris + item.uri else selectedUris - item.uri
                                        }
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    previewItem?.let { item ->
        AlertDialog(
            onDismissRequest = { previewItem = null },
            title = { Text(item.name, fontWeight = FontWeight.Bold, color = DeepBlue, maxLines = 2) },
            text = {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                    if (item.category == "Photos" || item.category == "Videos") {
                        ThumbnailPreview(
                            uri = item.uri,
                            sizePx = 512,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(220.dp)
                                .clip(RoundedCornerShape(12.dp))
                        )
                        Spacer(Modifier.height(10.dp))
                    }
                    Text("Category: ${item.category}", fontSize = 13.sp)
                    Text("Size: ${formatBytes(item.sizeBytes)}", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                }
            },
            confirmButton = {
                TextButton(onClick = { previewItem = null }) { Text("Close") }
            }
        )
    }

    if (showPermissionDialog) {
        AlertDialog(
            onDismissRequest = { showPermissionDialog = false },
            title = { Text("Permission Required Before Deleting", color = DeepBlue, fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    Text("You selected ${selectedUris.size} file(s). S.D.PHONE CLEANER never deletes without your explicit permission.")
                    Spacer(Modifier.height(10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Checkbox(checked = permissionChecked, onCheckedChange = { permissionChecked = it })
                        Text("I give permission to delete these selected files.")
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = permissionChecked,
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFDC2626)),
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
                                    itemsList = itemsList.filterNot { it.uri in deletedDocs }
                                    selectedUris = selectedUris - deletedDocs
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
                                        itemsList = itemsList.filterNot { it.uri in deletedMedia }
                                        selectedUris = selectedUris - deletedMedia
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
        Box(
            modifier = modifier.background(SoftBlue),
            contentAlignment = Alignment.Center
        ) {
            Text("IMG", color = DeepBlue, fontWeight = FontWeight.Bold, fontSize = 11.sp)
        }
    }
}

@Composable
private fun FileRowCard(
    item: PhoneItem,
    checked: Boolean,
    onPreview: () -> Unit,
    onToggle: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .background(Color.White, RoundedCornerShape(10.dp))
            .clickable { onPreview() }
            .padding(10.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Checkbox(checked = checked, onCheckedChange = onToggle)
        if (item.category == "Photos" || item.category == "Videos") {
            ThumbnailPreview(
                uri = item.uri,
                sizePx = 128,
                modifier = Modifier
                    .size(48.dp)
                    .clip(RoundedCornerShape(8.dp))
            )
            Spacer(Modifier.width(10.dp))
        }
        Column(Modifier.weight(1f)) {
            Text(item.name, fontWeight = FontWeight.SemiBold, maxLines = 1)
            Text("${item.category} • ${formatBytes(item.sizeBytes)}", fontSize = 12.sp, color = Color.Gray)
        }
    }
}

private fun classifyName(name: String): String {
    val ext = name.substringAfterLast('.', "").lowercase()
    return when (ext) {
        "jpg", "jpeg", "png", "webp", "heic", "gif" -> "Photos"
        "mp4", "mkv", "mov", "avi", "3gp", "webm" -> "Videos"
        "apk", "xapk", "apks" -> "APKs"
        "mp3", "wav", "m4a", "aac", "ogg" -> "Audio"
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

private suspend fun scanMediaStore(context: android.content.Context): List<PhoneItem> = withContext(Dispatchers.IO) {
    val out = mutableListOf<PhoneItem>()
    val collections = listOf(
        MediaStore.Images.Media.EXTERNAL_CONTENT_URI to "Photos",
        MediaStore.Video.Media.EXTERNAL_CONTENT_URI to "Videos",
        MediaStore.Audio.Media.EXTERNAL_CONTENT_URI to "Audio"
    )
    for ((uri, cat) in collections) {
        val proj = arrayOf(MediaStore.MediaColumns._ID, MediaStore.MediaColumns.DISPLAY_NAME, MediaStore.MediaColumns.SIZE)
        context.contentResolver.query(uri, proj, null, null, null)?.use { c ->
            val idCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns._ID)
            val nameCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.DISPLAY_NAME)
            val sizeCol = c.getColumnIndexOrThrow(MediaStore.MediaColumns.SIZE)
            while (c.moveToNext()) {
                val itemUri = ContentUris.withAppendedId(uri, c.getLong(idCol))
                out.add(PhoneItem(itemUri, c.getString(nameCol) ?: "file", cat, c.getLong(sizeCol)))
            }
        }
    }
    out
}

private suspend fun findDuplicates(context: android.content.Context, items: List<PhoneItem>): List<List<PhoneItem>> =
    withContext(Dispatchers.IO) {
        val bySize = items.filter { it.sizeBytes > 0 }.groupBy { it.sizeBytes }.values.filter { it.size >= 2 }
        val byHash = mutableMapOf<String, MutableList<PhoneItem>>()
        for (grp in bySize) {
            for (item in grp) {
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
            }
        }
        byHash.values.filter { it.size >= 2 }.toList()
    }
