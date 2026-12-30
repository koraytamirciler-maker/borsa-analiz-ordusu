@echo off
chcp 65001 >nul
title Temettu Getirisi Ajan Takimi - Baslat

echo ========================================
echo  TEMETTU GETIRISI AJAN TAKIMI
echo ========================================
echo.

echo [1/4] Python kontrol ediliyor...
python --version >nul 2>&1
if errorlevel 1 (
    echo HATA: Python bulunamadi!
    echo Lutfen https://www.python.org adresinden Python'u yukleyip kurun.
    pause
    exit /b 1
)
echo Python bulundu.

echo.
echo [2/4] Gerekutuphaneler yukleniyor...
pip install -r requirements.txt >nul 2>&1
echo Kutuphaneler kontrol edildi.

echo.
echo [3/4] Temettu ajan takimi BASLATILIYOR...
echo.

python main.py --temettu

echo.
echo [4/4] Islem tamamlandi. Raporlar 'dividend_team/reports' klasorunde,
echo grafikler 'dividend_team/charts' klasorunde kaydedildi.
echo.
pause
