@echo off
chcp 65001 >nul
title Gorev Zamanlayici - Gunluk Otomatik Calistirma

echo ========================================
echo  GOREV ZAMANLAYICISI KURULUMU
echo ========================================
echo.
echo Bu dosya, Borsa Analizci Ajan Ordusunu HER GUN
echo sabah 09:30'da otomatik calistirir.
echo.

set "SCRIPT_DIR=%~dp0"
set "BAT_FILE=%SCRIPT_DIR%HER_GUN_CALISTIR.bat"

echo [1/2] Gunluk calistirma dosyasi olusturuluyor...
echo @echo off > "%BAT_FILE%"
echo chcp 65001 ^>nul >> "%BAT_FILE%"
echo cd /d "%SCRIPT_DIR%" >> "%BAT_FILE%"
echo python main.py >> "%BAT_FILE%"
echo Dosya olusturuldu: %BAT_FILE%

echo.
echo [2/2] Gorev Zamanlayici'ye ekleniyor (Her gun 09:30)...
schtasks /create /tn "BorsaAnalizciOrdusu" /tr "\"%BAT_FILE%\"" /sc daily /st 09:30 /f
if errorlevel 1 (
    echo HATA: Gorev olusturulamadi. Yonetici yetkisi ile calistiriniz.
    pause
    exit /b 1
)
echo.
echo BASARILI: 'BorsaAnalizciOrdusu' gorevi her gun 09:30'da calacak.
echo.
echo Gorevi durdurmak icin: schtasks /delete /tn "BorsaAnalizciOrdusu" /f
echo.
pause
