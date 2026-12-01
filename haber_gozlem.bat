@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Kripto haber botu - GOZLEM
echo Kripto haberleri okunuyor. ISLEM ACMAZ; haberden sonra fiyatin ne yaptigini kaydeder.
echo Birkac gun calissin, sonra haber_rapor ile sonuca bakin. Durdurmak icin Ctrl+C.
echo.
python -m forexbot haber
echo.
pause
