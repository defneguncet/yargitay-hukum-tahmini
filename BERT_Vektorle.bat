@echo off
chcp 65001 >nul
title Emsal arama - BERT vektorleri (hizli) - pencereyi kapatmayin
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Python ortami bulunamadi. Once Baslat.bat dosyasini bir kez calistirin.
  pause
  exit /b 1
)
rem Daha once baslatilmis (yavas ayarli) emsal_bert.py islemi varsa kapat; iki islem birbirini yavaslatmasin
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*emsal_bert.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo Emsal karar havuzu BERTurk cumle modeliyle vektorlestiriliyor.
echo Ekran karti yoksa hizli ayar kullanilir; yaklasik 1-1,5 saat surer.
echo Pencereyi kapatmayin, bilgisayari uyku moduna almayin.
echo Ilerleme: colab\emsal_cikti\gunluk.txt
echo.
"%PY%" -m pip install -q "sentence-transformers>=5,<6"
"%PY%" -X utf8 -u src\emsal_bert.py --paket colab\emsal_yerel --cikti colab\emsal_cikti --modeller otomatik --hizli --proje . --gunluk colab\emsal_cikti\gunluk.txt
if errorlevel 1 (
  echo.
  echo HATA olustu. colab\emsal_cikti\gunluk.txt dosyasini kontrol edin.
) else (
  echo.
  echo Bitti. Uygulamayi Baslat.bat ile yeniden acin.
)
pause
