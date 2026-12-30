@echo off
chcp 65001 >nul
title Borsa Analizci & Temettu Ajan Sistemi - Kurulum

echo ================================================================
echo  BORSA ANALIZCI AJAN ORDUSU + TEMETTU GETIRISI TAKIMI
echo ================================================================
echo.

set "PROJE_KLASORU=%~dp0"

echo [ADIM 1/5] Python kontrol ediliyor...
where python >nul 2>&1
if errorlevel 1 (
    echo.
    echo !!! PYTHON KURULU DEGIL !!!
    echo Lutfen asagidaki adimlari uygulayin:
    echo 1. https://www.python.org/downloads/ sayfasina girin
    echo 2. Python'u indirin ve KURDURUN
    echo 3. Kurulum esnasinda "Add Python to PATH" isaretleyi TIKLAYIN
    echo 4. Bilgisayari yeniden baslatip bu dosyayi tekrar calistirin
    echo.
    pause
    start "" "https://www.python.org/downloads/"
    exit /b 1
)
echo Python bulundu.

echo.
echo [ADIM 2/5] Gerekli kutuphaneler yukleniyor...
cd /d "%PROJE_KLASORU%"
pip install -r requirements.txt
if errorlevel 1 (
    echo HATA: Kutuphaneler yuklenemedi.
    pause
    exit /b 1
)
echo Kutuphaneler yuklendi.

echo.
echo [ADIM 3/5] Windows baslangic gorevi ayarlaniyor...
echo Bu gorev bilgisayarin her acilisinda calisacak ve size bildirim gonderecek.

set "BAT_DOSYA=%PROJE_KLASORU%BASLANGIC_CALISTIR.bat"

:: Gorev Zamanlayici'ye gunluk 09:00'da ve baslangicta calacak sekilde ekle
schtasks /create /tn "BorsaAjanSistemi_Baslangic" /tr "\"%BAT_DOSYA%\"" /sc onlogon /rl highest /f >nul 2>&1
schtasks /create /tn "BorsaAjanSistemi_Gunluk" /tr "\"%BAT_DOSYA%\"" /sc daily /st 09:00 /rl highest /f >nul 2>&1

if errorlevel 1 (
    echo UYARI: Gorev Zamanlayici ayarlanamadi (Yonetici yetkisi gerekebilir).
    echo El ile "baslangoca ekle" yolunu kullanabilirsiniz.
) else (
    echo Gorev Zamanlayici ayarlandi: Bilgisayar acilinca calisacak.
)

echo.
echo [ADIM 4/5] Baslangic calistirma dosyasi olusturuluyor...
echo @echo off > "%BAT_DOSYA%"
echo chcp 65001 ^>nul >> "%BAT_DOSYA%"
echo cd /d "%PROJE_KLASORU%" >> "%BAT_DOSYA%"
echo python main.py --temettu >> "%BAT_DOSYA%"
echo python main.py --temettu-rapor >> "%BAT_DOSYA%"
echo powershell -ExecutionPolicy Bypass -File "%PROJE_KLASORU%bildirim_goster.ps1" >> "%BAT_DOSYA%"
echo Dosya olusturuldu: %BAT_DOSYA%

echo.
echo [ADIM 5/5] Ilk calistirma yapiliyor...
echo.
python main.py --temettu
if errorlevel 1 (
    echo UYARI: Temettu takimi calismada hata olustu (mock data ile devam ediyor).
)
python main.py --temettu-rapor

echo.
echo ================================================================
echo KURULUM TAMAMLANDI!
echo ================================================================
echo.
echo Neler yapildi:
echo - Python ve kutuphaneler kontrol edildi
echo - Gorev Zamanlayici: Bilgisayar acilinca + gunluk 09:00'da calisacak
echo - Bildirim sistemi ayarlandi
echo - Ilk rapor olusturuldu
echo.
echo Raporlar: dividend_team/reports/ klasorunde
echo Grafikler: dividend_team/charts/ klasorunde
echo.
pause
