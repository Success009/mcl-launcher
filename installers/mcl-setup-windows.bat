@echo off
title MCL Setup
echo Installing MCL Launcher...
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; irm https://raw.githubusercontent.com/Success009/mcl-launcher/main/install.ps1 | iex"
set "CODE=%errorlevel%"
echo.
if "%CODE%"=="0" (
    echo Done. Open "Minecraft Launcher" on your desktop.
) else (
    echo Installation failed. Check your internet connection and run this file again.
)
pause
exit /b %CODE%
