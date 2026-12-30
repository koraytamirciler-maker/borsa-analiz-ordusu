@echo off
chcp 65001 >nul
title Gorev Zamanlayici - Bilgisayar Acilinca Otomatik Calistirma

echo ================================================================
echo  GOREV ZAMANLAYICI KURULUMU
echo ================================================================
echo.
echo Bu dosya, sistemi bilgisayar her acildiginda otomatik calistirir.
echo  - Gunluk 2 tweet uretilir (borsa + temettu)
echo  - Dosyalar x_paylasim/ klasorune kaydedilir
echo  - Windows bildirimi gonderilir
echo.

set "PROJE_KLASORU=%~dp0"
set "BAT_DOSYA=%PROJE_KLASORU%BASLANGIC_CALISTIR.bat"

echo [1/2] Gorev Zamanlayici'ye ekleniyor (Bilgisayar acilinca + Her gun 09:00)...

:: Kullanici giris yapildiginda calis
schtasks /create /tn "BorsaAjanSistemi_Giris" /tr "\"%BAT_DOSYA%\"" /sc onlogon /rl highest /f >nul 2>&1

:: Her gun 09:00'da da calis (kullanici giris yapmamissa)
schtasks /create /tn "BorsaAjanSistemi_Gunluk" /tr "\"%BAT_DOSYA%\"" /sc daily /st 09:00 /rl highest /f >nul 2>&1

if errorlevel 1 (
    echo HATA: Gorev olusturulamadi. Lutfen bu dosyayi YONETICI olarak calistirin.
    echo.
    echo Sag tik > "Yonetici olarak calistir" diyerek deneyin.
    pause
    exit /b 1
)

echo.
echo BASARILI! Iki gorev olusturuldu:
echo   1. BorsaAjanSistemi_Giris   - Bilgisayar her acildiginda calisir
echo   2. BorsaAjanSistemi_Gunluk  - Her gun 09:00'da calisir
echo.
echo Artik bilgisayari her acildiginizda:
echo   - Gunluk 2 tweet otomatik uretilir
echo   - x_paylasim/ klasorune kaydedilir
echo   - Sag koseye bildirim gelir
echo.

echo.
echo Mevcut gorevleri kontrol etmek icin: schtasks /query /tn "BorsaAjanSistemi_Giris"
echo Gorevi silmek icin: schtasks /delete /tn "BorsaAjanSistemi_Giris" /f
echo.
pause
