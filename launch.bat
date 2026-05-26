@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel% equ 0 (
    start "SSH Tunnel & File Transfer Launcher" py -3 main.py
    exit /b
)

where python >nul 2>nul
if %errorlevel% equ 0 (
    start "SSH Tunnel & File Transfer Launcher" python main.py
    exit /b
)

echo Python was not found.
echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
echo Make sure "Add python.exe to PATH" is enabled during install.
pause

