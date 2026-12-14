<div align="center">

<img src="assets/sd_phone_cleaner.png" alt="S.D.PHONE CLEANER Logo" width="120" />

# S.D.PHONE CLEANER

**Smart, Ad-Free Storage Analyzer & Duplicate Cleaner for Android & Windows 11**

![Platform](https://img.shields.io/badge/Platform-Android%208%2B%20%7C%20Windows%2011-1A73E8?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-v3.0.0-0EA5E9?style=for-the-badge)
![Ads](https://img.shields.io/badge/Ads-Zero%20Ads-10B981?style=for-the-badge)
![Safety](https://img.shields.io/badge/Deletion-Explicit%20Permission%20Gate-0B57D0?style=for-the-badge)

[**Download Android APK (v3.0.0)**](https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/download/v1.0/SD_PHONE_CLEANER.apk) • [**View Releases**](https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/tag/v1.0)

</div>

---

## Android Mobile UI Walkthrough (Markers 1–6)

<div align="center">
  <img src="docs/screenshots/android_ui_showcase.png" alt="S.D.PHONE CLEANER v3.0 Android Mobile Interface Walkthrough" width="960" />
</div>

| Marker | Feature | What It Does |
| :---: | --- | --- |
| **1** | **Total Storage & Health Score** | Reads hardware Total/Used/Free storage via `StorageStatsManager` and calculates your live Storage Health Score (`0–100`). |
| **2** | **Smart Scan / Pick Folder** | **Smart Scan** analyzes Photos, Videos, Audio, APKs & Docs; **Pick Folder** inspects specific folders like `Downloads` or `WhatsApp`. |
| **3** | **Smart Quick Wins** | One-tap filters for **Duplicates**, **Social / WA & Screenshots**, **Large >10MB**, and **APK Installers**. |
| **4** | **One-Tap Auto Select** | Keeps the best/original photo safe (`Keep Best`) and selects only extra duplicate copies for cleanup. |
| **5** | **Exact + Similar Photos** | Detects 100% identical files (`SHA-256`) and visually similar compressed copies (`dHash`) with real thumbnail previews. |
| **6** | **Explicit Permission Gate** | Deletion stays locked until you review selected files, tick explicit permission, and confirm via Android's system delete prompt. |

### Why Users Love S.D.PHONE CLEANER (Android)
- **Live Tech Blue & White Interface:** Animated aurora tech background, glass cards, and custom glossy icon—zero clutter, **100% ad-free**.
- **True Total Storage & Health Score:** Live circular storage gauge (`Used / Free / Total GB`) plus an instant Storage Health Score (`0–100`).
- **Smart Quick Wins:** One-tap detection for **Social / WhatsApp Clutter & Screenshots**, **Unused APK Installers**, and **Large Files (>10 MB)**.
- **Exact + Similar Photo Finder:** Finds both exact SHA-256 duplicates and visually similar compressed/WhatsApp photos using perceptual `dHash`, with real thumbnail previews and tap-to-enlarge view.
- **Mandatory Explicit Permission Gate:** Never auto-deletes any file—every cleanup requires reviewing selected items, ticking explicit permission, and confirming through Android's system `MediaStore` delete prompt.
- **Built-in Ad-Free Update Checker:** Automatically checks GitHub Releases for newer builds without Play Protect blocks or trackers.

---

## Windows 11 Desktop UI Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Dashboard &amp; Category Breakdown</strong><br/>
      <img src="docs/screenshots/windows_dashboard.png" alt="Windows 11 Dashboard" />
    </td>
    <td align="center" width="50%">
      <strong>All Storage Data &amp; Live File Preview</strong><br/>
      <img src="docs/screenshots/windows_all_data.png" alt="All Storage Data" />
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <strong>Duplicate &amp; Similar Photo Detection</strong><br/>
      <img src="docs/screenshots/windows_duplicates.png" alt="Duplicate Photos" />
    </td>
    <td align="center" width="50%">
      <strong>Mandatory Explicit Permission Gate</strong><br/>
      <img src="docs/screenshots/windows_permission.png" alt="Permission Dialog" />
    </td>
  </tr>
</table>

---

## Quick Start

### Android Phone
1. Tap [**SD_PHONE_CLEANER.apk**](https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/download/v1.0/SD_PHONE_CLEANER.apk) to download directly (no ZIP extraction needed).
2. Install the APK on your Android 8.0+ phone and tap **Smart Scan** (or **Pick Folder** for `Downloads` / `Documents`).

### Windows 11 PC (Portable — No Installer Needed)
1. Click **`<> Code` → `Download ZIP`** on this repository and extract the folder.
2. Double-click **`Launch_SD_Phone_Cleaner.bat`** (or run `python app.py` after `pip install -r requirements.txt`).
3. Connect your Android phone via USB **File Transfer (MTP)**, select any PC drive (`C:\`, `D:\`, SD Card), or click **Sample Phone** to test immediately.

---

## Security & Privacy Guarantee
- **Zero Cloud Uploads:** All file scanning, SHA-256 hashing, and photo similarity checks run 100% locally on your device.
- **Phone Security Safe:** Uses official Android scoped `MediaStore` & Storage Access Framework (`OpenDocumentTree`) and native Windows Portable Devices (MTP)—never uses invasive background services or `MANAGE_EXTERNAL_STORAGE`.
- **Zero Auto-Delete:** Every single deletion is blocked in code unless the user explicitly checks permission and confirms.
