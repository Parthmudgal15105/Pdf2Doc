@echo off
title Pdf2Doc Launcher

REM Set project root to the folder where this .bat file is placed
set "ROOT=%~dp0"

echo Project root: %ROOT%

REM Check backend folder
if not exist "%ROOT%backend" (
    echo ERROR: backend folder not found.
    pause
    exit /b
)

REM Check frontend folder
if not exist "%ROOT%frontend" (
    echo ERROR: frontend folder not found.
    pause
    exit /b
)

echo Starting backend...
start "Pdf2Doc Backend" cmd /k "cd /d "%ROOT%backend" && python -m uvicorn main:app --host 127.0.0.1 --port 8000"

echo Starting frontend...
start "Pdf2Doc Frontend" cmd /k "cd /d "%ROOT%frontend" && npm run dev"

echo Waiting for servers to start...
timeout /t 6 >nul

echo Opening app...
start "" "http://localhost:3000"

exit