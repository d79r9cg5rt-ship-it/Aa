@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Haber botu - ISLEM (demo): Bitcoin, Altin, EURUSD
echo Kripto ve dunya haberlerini okur; guclu haberde haber yonunde islem acar (sadece demo).
echo Islem basina risk %%1, en gec 60 dk'da kapatir. Haberleri haber_kayit.csv'ye de yazar.
echo Durdurmak icin Ctrl+C.
echo.
python -m forexbot haber --islem
echo.
pause
