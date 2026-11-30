@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Forex demo botu kurulumu ===
where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python bulunamadi. python.org/downloads adresinden kur,
  echo kurarken "Add python.exe to PATH" kutusunu isaretle, sonra bunu tekrar calistir.
  pause
  exit /b 1
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Paketler kurulamadi. Yukaridaki hatayi kontrol et.
  pause
  exit /b 1
)
echo.
echo --- Testler calistiriliyor ---
python -m pytest -q
if errorlevel 1 (
  echo Testlerde hata var, botu calistirma. Hata mesajini gonder.
  pause
  exit /b 1
)
if not exist ayarlar.json copy ayarlar.ornek.json ayarlar.json >nul

echo.
echo --- Windows acilisinda otomatik baslatma ekleniyor ---
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
(
  echo @echo off
  echo timeout /t 60 /nobreak ^>nul
  echo start "forexbot" "%~dp0baslat.bat"
) > "%STARTUP%\forexbot.bat"
echo Eklendi: "%STARTUP%\forexbot.bat"

echo.
echo Kurulum tamam. MT5 acik ve demo hesaba girisliyken baslat.bat'i calistir.
pause
