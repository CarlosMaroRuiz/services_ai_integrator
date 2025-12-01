@echo off
REM Launcher para Windows - Plataforma Educativa Inteligente

setlocal enabledelayedexpansion

REM Verificar que Python está instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo [ERROR] Python no está instalado o no está en el PATH
    echo Instala Python desde: https://www.python.org/
    echo.
    pause
    exit /b 1
)

REM Ejecutar launcher.py con los argumentos
python launcher.py %*

endlocal
