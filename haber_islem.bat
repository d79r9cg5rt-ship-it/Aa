@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Kripto haber botu - ISLEM (demo)
echo Guclu haberde haber yonunde BTCUSD islemi acar (sadece demo). Risk %%1, en gec 60 dk'da kapatir.
echo Durdurmak icin Ctrl+C.
echo.
python -m forexbot haber --islem
echo.
pause
