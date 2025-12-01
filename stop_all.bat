@echo off
REM Script para detener todos los servicios de AI Integrador

echo ====================================
echo  AI INTEGRADOR - DETENER SERVICIOS
echo ====================================
echo.

echo Deteniendo todos los servicios...
python kill_ports.py

echo.
echo ====================================
echo  SERVICIOS DETENIDOS
echo ====================================
echo.
echo Presiona cualquier tecla para salir...
pause > nul
