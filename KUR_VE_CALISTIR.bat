@echo off
chcp 65001 >nul
title Borsa Analizci Ajan Ordusu - Kurulum ve Calistirma

echo ========================================
echo  BORSA ANALIZCI AJAN ORDUSU
echo ========================================
echo.

echo [1/4] Python kontrol ediliyor...
python --version >nul 2>&1
if errorlevel 1 (
    echo HATA: Python bulunamadi!
    echo Lutfen https://www.python.org adresinden Python'u yukleyip kurun.
    echo Kurulum sonrasi bu dosyayi tekrar calistirin.
    pause
    exit /b 1
)
echo Python bulundu.

echo.
echo [2/4] Gerekutuphaneler yukleniyor (pip install)...
pip install -r requirements.txt
if errorlevel 1 (
    echo HATA: Kutuphaneler yuklenemedi.
    pause
    exit /b 1
)
echo Kutuphaneler yuklendi.

echo.
echo [3/4] Borsa Analizci Ajan Ordusu baslatiliyor...
echo.

python main.py

echo.
echo [4/4] Islem tamamlandi. Raporlar 'data' klasorunde, grafikler 'reports' klasorunde kaydedildi.
echo.
pause
