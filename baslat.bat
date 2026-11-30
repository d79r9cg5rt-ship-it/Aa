@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Forex demo botu
:dongu
if exist STOP (
  echo STOP dosyasi var, bot baslatilmiyor. Yeniden baslatmak icin STOP dosyasini sil.
  pause
  exit /b 0
)
python -m forexbot calistir
if "%errorlevel%"=="2" (
  echo.
  echo Hesap DEMO degil ya da demo kontrolu basarisiz. Bot guvenlik icin durduruldu.
  pause
  exit /b 2
)
if exist STOP (
  echo STOP dosyasi bulundu, bot kapatildi.
  pause
  exit /b 0
)
echo Bot kapandi. 60 saniye sonra yeniden baslatilacak (iptal: Ctrl+C)...
timeout /t 60 /nobreak >nul
goto dongu
