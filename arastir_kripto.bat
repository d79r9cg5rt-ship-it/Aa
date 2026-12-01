@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Kripto arastirmasi
echo Bitcoin ve Ethereum, 3 strateji x H1/H4, gorulmemis veri testiyle olculuyor...
echo (MT5 acik olmali. Ayarlara DOKUNMAZ, sadece sonucu gosterir.)
echo.
python -m forexbot arastir --semboller BTCUSD,ETHUSD --zamanlar H1,H4
echo.
pause
