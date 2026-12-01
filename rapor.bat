@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Bot raporu
python -m forexbot rapor --gun 7
echo.
pause
