@echo off
REM Akasbi LowerThirds — Windows launcher  ·  (c) Mouhssine Akasbi · MIT
chcp 65001 >nul
title Akasbi LowerThirds
cd /d "%~dp0"
netstat -ano | findstr /R /C:"127.0.0.1:8766 .*LISTENING" >nul && (echo Akasbi LowerThirds is already running & timeout /t 2 >nul & exit)
if not exist .venv (
  echo [1/3] Creating Python environment...
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
fc /b requirements.txt .venv\req.txt >nul 2>&1 || (echo [2/3] Installing libraries... & .venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt && copy /y requirements.txt .venv\req.txt >nul)
echo.
echo Akasbi LowerThirds: http://127.0.0.1:8766
.venv\Scripts\python app.py %*
pause
