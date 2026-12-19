@echo off
chcp 65001 >nul
title Yargitay Hukum Tahmini (birlesik)
cd /d "%~dp0"
set "KONTROL=import sys, importlib.util as u; sys.exit(any(u.find_spec(m) is None for m in ('torch','transformers','sklearn','pandas','lime','shap','fastapi','uvicorn','pypdf')))"

set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto paketler
rem Bu klasorde sanal ortam yoksa yandaki projelerden butun paketleri iceren bir ortam aranir (o ortam degistirilmez)
for /d %%d in ("..\Yargitay*") do call :dene "%%d"
if exist "%PY%" goto baslat

echo Ilk acilis: gerekli paketler bu klasordeki .venv icine kurulacak.
echo Internet gerekir, birkac dakika surer. Bu yalnizca bir kez yapilir.
pause
py -3 -m venv .venv 2>nul
if not exist "%PY%" python -m venv .venv
if not exist "%PY%" goto hata

:paketler
"%PY%" -c "%KONTROL%"
if not errorlevel 1 goto baslat
"%PY%" -m pip install -r requirements-arayuz.txt
if errorlevel 1 goto hata

:baslat
"%PY%" -X utf8 src\sunucu.py %*
pause
exit /b

:hata
echo.
echo Kurulum tamamlanamadi. Internet baglantisini ve Python surumunu (3.11 - 3.14) kontrol edin.
pause
exit /b 1

:dene
if exist "%PY%" exit /b 0
if not exist "%~1\.venv\Scripts\python.exe" exit /b 0
"%~1\.venv\Scripts\python.exe" -c "%KONTROL%" >nul 2>nul
if not errorlevel 1 set "PY=%~1\.venv\Scripts\python.exe"
exit /b 0
