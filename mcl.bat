@echo off
title Minecraft Launcher
set "MCL_DIR=%~dp0"
"%MCL_DIR%python-embed\python.exe" "%MCL_DIR%mcl_run.py" %*
set "MCL_CODE=%errorlevel%"
if not "%MCL_CODE%"=="0" (
    echo.
    echo Press any key to close...
    pause >nul
)
exit /b %MCL_CODE%
