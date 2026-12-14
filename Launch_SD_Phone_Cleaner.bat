@echo off
title S.D.PHONE CLEANER - Windows 11
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw app.py
) else (
    python app.py
)
