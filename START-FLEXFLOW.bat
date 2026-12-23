@echo off
title FlexFlow
echo ============================================
echo   FlexFlow is starting. Please wait...
echo ============================================
start "FlexFlow Backend" "%~dp0start-backend.bat"
start "FlexFlow Frontend" "%~dp0start-frontend.bat"
echo Waiting for servers, browser will open automatically...
timeout /t 35 /nobreak >nul
start http://localhost:5173
echo.
echo FlexFlow is running at http://localhost:5173
echo Keep the two black windows open while using it.
echo Close them (or press Ctrl+C in each) to stop.
pause
