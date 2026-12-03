@echo off
setlocal
cd /d "%~dp0"
title PixelForge Studio - Local Server

echo.
echo ==========================================
echo        PIXELFORGE STUDIO - LOCAL
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [SETUP] Creating Python virtual environment...
    where py >nul 2>nul
    if not errorlevel 1 (
        py -3.12 -m venv .venv 2>nul
        if errorlevel 1 py -3 -m venv .venv
    ) else (
        python -m venv .venv
    )
    if errorlevel 1 (
        echo [ERROR] Python 3.10-3.12 is required. Install Python and enable Add to PATH.
        pause
        exit /b 1
    )
)

echo [SETUP] Checking web dependencies...
".venv\Scripts\python.exe" -m pip install -r web_requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Check internet and Python version.
    pause
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [INFO] Created local .env configuration file.
    )
)

echo.
echo [READY] Starting PixelForge Studio...
echo [URL] http://127.0.0.1:8000
echo [INFO] Keep this terminal open. Press Ctrl+C to stop.
echo.

start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn web_app:app --host 127.0.0.1 --port 8000 --reload

echo.
echo PixelForge local server stopped.
pause
