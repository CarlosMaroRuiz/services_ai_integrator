@echo off
REM Run Chat Service with isolated virtual environment

set CHAT_DIR=%~dp0
set VENV_DIR=%CHAT_DIR%venv_chat
set PROJECT_ROOT=%CHAT_DIR%..\..

REM Check if virtual environment exists
if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo ERROR: Virtual environment not found!
    echo Please run setup_chat.bat first to create the environment.
    pause
    exit /b 1
)

echo ========================================
echo STARTING CHAT SERVICE (Isolated Env)
echo ========================================
echo.

REM Activate virtual environment
call "%VENV_DIR%\Scripts\activate.bat"

REM Change to project root for imports
cd /d "%PROJECT_ROOT%"

echo Virtual Environment: %VENV_DIR%
echo Working Directory: %CD%
echo.

REM Start the service
echo Starting Chat Service on port 8004...
python -m services.chat.main

REM Deactivate on exit
deactivate
