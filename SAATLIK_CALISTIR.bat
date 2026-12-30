@echo off
chcp 65001 >nul
cd /d "%~dp0"
"C:\Users\Onur\AppData\Local\Programs\Python\Python315\python.exe" saatlik_guncelleme.py >> saatlik_cikti.txt 2>&1
