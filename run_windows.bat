@echo off
setlocal
title P2P File Distribution Swarm Launcher
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 swarm.py %*
    goto :done
)

where python >nul 2>nul
if %errorlevel%==0 (
    python swarm.py %*
    goto :done
)

where python3 >nul 2>nul
if %errorlevel%==0 (
    python3 swarm.py %*
    goto :done
)

echo ================================================================
echo [!] Python 3 was not found on this Windows machine.
echo     Please install Python 3 from: https://www.python.org/downloads/
echo     IMPORTANT: Check "Add python.exe to PATH" during installation.
echo ================================================================

:done
echo.
pause
