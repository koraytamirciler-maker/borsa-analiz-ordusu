@echo off
chcp 65001 >nul
title X Paylasim - Gunluk 2 Tweet Uretimi

echo ================================================================
echo  X PAYLASIM - GUNLUK 2 TWEET URETIMI
echo ================================================================
echo.
echo Bu program her gun 2 tweet hazirlar:
echo   Tweet 1: "2 haftada %3" konseptli borsa analizi + grafik
echo   Tweet 2: Temettu getirisi analizi + grafik
echo.
echo Tum dosyalar "x_paylasim" klasorunde olusturulur.
echo.

cd /d "%~dp0"
python x_paylasim_generator.py

echo.
echo ================================================================
echo Bitti! x_paylasim klasorunu acmayi unutmayin.
echo ================================================================
pause
