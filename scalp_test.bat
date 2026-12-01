@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Altin scalp - backtest
echo Altin 1 dakikalik strateji son 30 gunun verisiyle olculuyor...
echo (MT5 acik olmali)
echo.
python -m forexbot scalp --backtest
echo.
pause
