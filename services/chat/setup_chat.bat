@echo off
REM Setup script for Chat Service with isolated dependencies
REM This creates a virtual environment specifically for the chat service

echo ========================================
echo CHAT SERVICE - SETUP
echo ========================================

set CHAT_DIR=%~dp0
set VENV_DIR=%CHAT_DIR%venv_chat

echo.
echo [1/4] Creating virtual environment...
if exist "%VENV_DIR%" (
    echo Virtual environment already exists. Removing old one...
    rmdir /s /q "%VENV_DIR%"
)

python -m venv "%VENV_DIR%"

echo.
echo [2/4] Activating virtual environment...
call "%VENV_DIR%\Scripts\activate.bat"

echo.
echo [3/4] Upgrading pip...
python -m pip install --upgrade pip

echo.
echo [4/4] Installing chat service dependencies...
pip install -r "%CHAT_DIR%requirements.txt"

echo.
echo ========================================
echo SETUP COMPLETE
echo ========================================
echo.
echo Virtual environment created at: %VENV_DIR%
echo.
echo To activate: %VENV_DIR%\Scripts\activate.bat
echo To start service: run_chat.bat
echo.
pause
