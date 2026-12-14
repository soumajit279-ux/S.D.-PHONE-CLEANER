@echo off
title Build S.D.PHONE CLEANER EXE (Optional)
cd /d "%~dp0"
python assets\generate_icon.py
pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)
pyinstaller --noconfirm --windowed --onefile ^
  --name "SD_PHONE_CLEANER" ^
  --icon "assets\sd_phone_cleaner.ico" ^
  --add-data "assets;assets" ^
  app.py
echo.
echo Build finished! Check the dist\SD_PHONE_CLEANER.exe folder.
pause
