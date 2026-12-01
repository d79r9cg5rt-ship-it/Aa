@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Altin scalp - CANLI (demo)
echo Altin 1 dakikalik strateji CANLI calisiyor (sadece demo hesap).
echo Islem basina risk %%5, toplam %%20 kayipta durur. Durdurmak icin Ctrl+C.
echo.
python -m forexbot scalp
echo.
pause
