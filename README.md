<div align="center">

<img src="assets/sd_phone_cleaner.png" alt="S.D.PHONE CLEANER Logo" width="120" />

# S.D.PHONE CLEANER (v4.0.0)

**Smart Storage Analyzer, Media Player, Duplicate Cleaner & Device Security Suite for Android & Windows 11**

![Platform](https://img.shields.io/badge/Platform-Android%208%2B%20%7C%20Windows%2011-1A73E8?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-v4.0.0-0EA5E9?style=for-the-badge)
![Privacy](https://img.shields.io/badge/Processing-100%25%20On--Device-10B981?style=for-the-badge)
![Safety](https://img.shields.io/badge/Deletion-Explicit%20Permission%20Gate-0B57D0?style=for-the-badge)

[**Download Android APK (v4.0.0)**](https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/download/v1.0/SD_PHONE_CLEANER.apk) • [**View Releases**](https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/tag/v1.0)

</div>

---

## Why Choose S.D.PHONE CLEANER? (Key User Benefits)

Most cleaner apps either hide storage behind generic bars, auto-delete files recklessly, or fail to preview media before cleanup. **S.D.PHONE CLEANER v4.0** solves all of that across both your **Android phone** and **Windows 11 PC**:

| Benefit | What It Gives You |
| --- | --- |
| 🛡️ **Zero Accidental Data Loss** | **Mandatory Explicit Permission Gate** locks every Delete button until you inspect the exact list, check confirmation, and approve deletion (plus optional Windows Recycle Bin recovery). |
| 💬 **Dedicated Social Media Cleaner** | Automatically groups **WhatsApp, Messenger, Instagram, and Facebook** photos, videos, APKs, and voice clips so you know exactly which app is filling your storage. |
| 🎬 **Play & Read Before Deleting** | Built-in **Video Player, Audio Player, PDF Page Viewer (`PdfRenderer`), and UTF-8 Document Reader**—watch clips, hear voice notes, and read documents directly inside the app before deciding what to keep. |
| 🔋 **True Battery Capacity (`mAh` & Health %)** | Unlike basic tools that only say `"Good"`, v4.0 reads real hardware telemetry (`charge_counter` & `PowerProfile`) to compare **Original Design Capacity (e.g. 5000 mAh)** vs **Current Effective Backup Capacity (e.g. 3820 mAh • 76%)**. |
| 💳 **Payment & Device Protection** | Verified safe-launch shield for **Google Pay, PhonePe, Paytm, Amazon Pay, BHIM, and BharatPe**, plus **Charger-Unplug Theft Guard**, **App Lock PIN**, **Emergency SOS & Medical Card**, and **Sideload Risk Scanner**. |
| ⚡ **SD Engine & Data Monitor** | Live **RAM Trim**, thermal/battery checks, 30-day **Mobile + Wi-Fi Data Usage** bar chart, and a **17-Tool Customizable Grid** (`Edit +`) to pin your favorite utilities. |
| 🔄 **Automatic Update Notifications** | Windows 11 notifies you on startup and updates in-place with one click; Android notifies you in-app and via the top-right update icon whenever a newer build is published. |

---

## Android Mobile v4.0 Walkthrough (Markers 1–6)

<div align="center">
  <img src="docs/screenshots/android_v4_showcase.png" alt="S.D.PHONE CLEANER v4.0 Android Mobile Interface Walkthrough" width="960" />
</div>

| Marker | Feature | What It Does |
| :---: | --- | --- |
| **1** | **Health Ring, Optimise & Total Storage** | Reads hardware Used/Free/Total GB via `StorageStatsManager`, scores device health (`PTS`), and launches 1-tap `Optimise Now`. |
| **2** | **Social Media Cleaners & Custom Tools** | Filter directly by **WhatsApp, Instagram, Facebook, Messenger**, and customize your Quick Tools drawer (`Edit +`) from 17 utilities. |
| **3** | **Live Video, Audio & Document Preview** | Embedded `VideoView` playback with seekbar, `MediaPlayer` audio scrubbing, `PdfRenderer` PDF paging, and inline text document reader. |
| **4** | **True mAh Battery Health & SD Engine** | Compares Original Design `mAh` vs Current Effective `mAh`, temperature, voltage, cycles, plus live RAM & storage optimization. |
| **5** | **Payment Shield & Risk Scanner** | Verifies UPI/banking apps (**GPay, PhonePe, Paytm, Amazon Pay, BHIM, BharatPe**) and flags sideloaded or high-permission APKs. |
| **6** | **Mandatory Permission Gate** | Deletion stays strictly disabled until you review every checked file, tick explicit confirmation, and approve Android's system delete prompt. |

---

## Windows 11 Desktop v4.0 Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Storage Dashboard &amp; Category Breakdown</strong><br/>
      <img src="docs/screenshots/windows_v4_dashboard.png" alt="Windows 11 Dashboard v4.0" />
    </td>
    <td align="center" width="50%">
      <strong>Social Filters, Media Player &amp; Document Preview</strong><br/>
      <img src="docs/screenshots/windows_v4_all_data.png" alt="All Storage Data & Live Preview v4.0" />
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <strong>System Boost Telemetry, Risky APK/EXE Scanner, Auto-Update &amp; Audit Log</strong><br/>
      <img src="docs/screenshots/windows_v4_safety.png" alt="System Boost, Risk & Updates v4.0" width="720" />
    </td>
  </tr>
</table>

---

## Quick Start

### Android Phone (APK)
1. Tap [**SD_PHONE_CLEANER.apk**](https://github.com/soumajit279-ux/S.D.-PHONE-CLEANER/releases/download/v1.0/SD_PHONE_CLEANER.apk) to download and install directly on Android 8.0+.
2. Open the app, grant storage/media access, and tap **Optimise Now** or **Smart Scan** (use **Pick Folder** for `Downloads` or `Documents`).
3. To check for future updates anytime, tap the **System Update** icon in the top-right corner.

### Windows 11 PC (Portable — No Installer Needed)
1. Click **`<> Code` → `Download ZIP`** on this repository and extract it anywhere (or click the **Update Now** banner inside an existing Windows 11 copy).
2. Double-click **`Launch_SD_Phone_Cleaner.bat`** (or run `python app.py` after `pip install -r requirements.txt`).
3. Scan your **PC drives (`C:\`, `D:\`, USB)**, connect your phone via **USB File Transfer (MTP)** or **ADB**, or test safely with **Sample Phone**.

---

## Security & Privacy Architecture
- **100% Local Processing:** File scanning, `SHA-256` exact duplicate matching, perceptual `dHash` photo clustering, and battery/app diagnostics run entirely on your own device—zero files are ever uploaded.
- **Play-Protect-Clean Permissions:** Uses official Android scoped `MediaStore` + Storage Access Framework (`OpenDocumentTree`) and native Windows MTP APIs rather than invasive background daemons.
- **Auditability:** Every Windows deletion records an itemized entry in the **Permission & Deletion Audit Log**, while Android enforces confirmation through system `createDeleteRequest` prompts.
