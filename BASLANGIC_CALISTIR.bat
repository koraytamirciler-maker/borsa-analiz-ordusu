@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo [BORSA AJAN SISTEMI] Baslatiliyor... %date% %time%

:: Gunluk 2 tweet uret ve sonuclari kaydet
python x_paylasim_generator.py > gunluk_cikti.txt 2>&1

:: Ciktiyi goster
type gunluk_cikti.txt

:: HEDEF BILDIRIMI VAR MI kontrol et
set "HEDEF_BILDIRIMI="
for /f "usebackq tokens=*" %%a in (`findstr /c:"HEDEF YAKALANDI" gunluk_cikti.txt`) do (
    set "HEDEF_BILDIRIMI=%%a"
)

:: Ciktiyi analiz et
set "TUTAN=0"
set "TUTMAYAN=0"
set "KAZANMA_ORANI=0"

for /f "tokens=*" %%a in ('findstr /c:"Tutan:" gunluk_cikti.txt') do (
    for /f "tokens=2 delims=: " %%b in ("%%a") do set "TUTAN=%%b"
)

for /f "tokens=*" %%a in ('findstr /c:"Tutmayan:" gunluk_cikti.txt') do (
    for /f "tokens=2 delims=: " %%b in ("%%a") do set "TUTMAYAN=%%b"
)

for /f "tokens=*" %%a in ('findstr /c:"GENEL KAZANMA ORANI" gunluk_cikti.txt') do (
    for /f "tokens=3 delims= " %%b in ("%%a") do set "KAZANMA_ORANI=%%b"
)

:: Bildirim goster (hedef bildirimi varsa oncelikli)
if defined HEDEF_BILDIRIMI (
    powershell -ExecutionPolicy Bypass -File "%~dp0bildirim_goster.ps1" -HedefBildirimi "%HEDEF_BILDIRIMI%" -KazanmaOrani "%KAZANMA_ORANI%" -TutanSayisi %TUTAN% -TutmayanSayisi %TUTMAYAN%
) else (
    if "%TUTAN%"=="0" if "%TUTMAYAN%"=="0" (
        powershell -ExecutionPolicy Bypass -File "%~dp0bildirim_goster.ps1"
    ) else (
        powershell -ExecutionPolicy Bypass -File "%~dp0bildirim_goster.ps1" -KazanmaOrani "%KAZANMA_ORANI%" -TutanSayisi %TUTAN% -TutmayanSayisi %TUTMAYAN%
    )
)

:: Gecici dosyayi temizle
del gunluk_cikti.txt 2>nul

exit /b 0
