@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Kripto piyasa tarayicisi
echo 14 kripto borsasindan Bitcoin fiyati okunuyor (islem YAPMAZ). Dakikada bir yenilenir.
echo Sonuclar piyasa_tarama.csv dosyasina da yazilir. Durdurmak icin Ctrl+C.
python -m forexbot piyasa-tara
echo.
pause
