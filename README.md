# S.D.PHONE CLEANER

Clean, user-friendly **Blue & White** storage cleaning software for **Windows 11** and **Android Phones**.

## Key Features
- **All Storage Data Breakdown:** Scans and categorizes **Photos**, **Videos**, **APKs**, **Audio**, and **Files & Documents**.
- **Duplicate Photo Finder:** Detects both **exact duplicate photos (SHA-256)** and **visually similar photos (perceptual dHash)** with thumbnail previews.
- **Duplicate File Finder:** Finds duplicate videos, APKs, PDFs, and downloads to reclaim wasted storage.
- **Mandatory Permission Gate:** Never auto-deletes any file. Every deletion opens a review & explicit permission dialog (with Windows Recycle Bin option for local/SD files).
- **Safe Against Phone Security / Play Protect Blocks:**
  1. **Windows 11 USB File Transfer (MTP) & ADB:** Connects directly from Windows 11 to your phone without pushing shady APKs to the device.
  2. **Android Browser / PWA Mode (`Phone Link & Download`):** Runs directly in Chrome on your Android phone over local Wi-Fi—never blocked by Play Protect or OEM security scanners.
  3. **Official Android Studio Kotlin Source (`android_app/`):** Uses standard `MediaStore`, `ACTION_OPEN_DOCUMENT_TREE`, and `MediaStore.createDeleteRequest` (no `MANAGE_EXTERNAL_STORAGE`).

## Quick Start (Windows 11)
1. Double-click `Launch_SD_Phone_Cleaner.bat` (or run `python app.py`).
2. Plug in your Android phone via USB and select **File Transfer (MTP)** on the phone, OR pick an SD card / folder, OR click **Sample Phone** to test immediately.
3. Click **Scan Storage**, review categories and duplicates, and grant explicit permission before deleting.
