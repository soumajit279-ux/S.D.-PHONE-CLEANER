@echo off
title S.D.PHONE CLEANER - Windows 11
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
    python -c "import PyQt6, psutil, PIL, send2trash, fastapi, uvicorn, qrcode, requests, sounddevice, edge_tts, speech_recognition" >nul 2>nul
    if not %errorlevel%==0 (
        echo Installing required Windows dependencies on first run...
        python -m pip install --quiet -r requirements.txt
    )
    where pythonw >nul 2>nul
    if %errorlevel%==0 (
        start "" pythonw app.py
    ) else (
        start "" python app.py
    )
) else (
    py -3 -c "import PyQt6, psutil, PIL, send2trash, fastapi, uvicorn, qrcode, requests, sounddevice, edge_tts, speech_recognition" >nul 2>nul
    if not %errorlevel%==0 (
        py -3 -m pip install --quiet -r requirements.txt
    )
    start "" pyw -3 app.py
)
