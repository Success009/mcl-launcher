@echo off
title Minecraft Launcher
cls
set "MCL_DIR=%~dp0"
set "PYTHONPATH=%MCL_DIR%;%PYTHONPATH%"
"%MCL_DIR%python-embed\python.exe" -m mcl_launcher.cli %*
if %errorlevel% neq 0 (
    echo.
    echo Press any key to close...
    pause >nul
)
