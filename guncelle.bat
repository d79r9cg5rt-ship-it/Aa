@echo off
rem Kendini gecici klasore kopyalayip oradan calisir (kendi uzerine yazarken bozulmasin)
if not "%~1"=="tmp" (
  copy /y "%~f0" "%TEMP%\forexbot_guncelle.bat" >nul
  "%TEMP%\forexbot_guncelle.bat" tmp "%~dp0."
  exit /b
)
chcp 65001 >nul
set "HEDEF=%~2"
set "TMPDIR=%TEMP%\forexbot-yeni"
echo === Bot guncelleniyor ===
if not exist "%HEDEF%\STOP" (
  echo UYARI: Bot calisiyor olabilir. Guncellemeden sonra durdur.bat + baslat.bat ile yeniden baslat.
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; $z=Join-Path $env:TEMP 'forexbot.zip'; Invoke-WebRequest 'https://github.com/d79r9cg5rt-ship-it/Aa/archive/refs/heads/claude/nice-johnson-v6nw1o.zip' -OutFile $z; if (Test-Path '%TMPDIR%') { Remove-Item '%TMPDIR%' -Recurse -Force }; Expand-Archive $z '%TMPDIR%'"
if errorlevel 1 (
  echo Indirme basarisiz. Internet baglantisini kontrol et.
  pause
  exit /b 1
)
rem ayarlar.json, durum.json, bot.log, veri.csv zip'te yok; dokunulmaz
robocopy "%TMPDIR%\Aa-claude-nice-johnson-v6nw1o" "%HEDEF%" /E /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
  echo Dosyalar kopyalanamadi.
  pause
  exit /b 1
)
cd /d "%HEDEF%"
python -m pip install -q -r requirements.txt
echo.
echo --- Testler ---
python -m pytest -q
if errorlevel 1 (
  echo Testlerde hata var! Botu baslatma, ekran goruntusunu gonder.
  pause
  exit /b 1
)
echo.
echo Guncelleme tamam.
pause
