@echo off
REM Script para iniciar todos los servicios de AI Integrador
REM Primero limpia los puertos y luego inicia cada servicio en una ventana separada

echo ====================================
echo  AI INTEGRADOR - INICIO DE SERVICIOS
echo ====================================
echo.

REM Paso 1: Limpiar puertos
echo [1/5] Limpiando puertos ocupados...
python kill_ports.py
echo.

REM Paso 2: Esperar un momento
echo [2/5] Esperando 2 segundos...
timeout /t 2 /nobreak > nul
echo.

REM Paso 3: Iniciar servicios en ventanas separadas
echo [3/5] Iniciando servicios...
echo.

echo  - Iniciando Core IA (8000)...
start "Core IA (8000)" cmd /k "python -m core_ia.main"
timeout /t 1 /nobreak > nul

echo  - Iniciando Ingestion (8001)...
start "Ingestion (8001)" cmd /k "python -m services.ingestion.main"
timeout /t 1 /nobreak > nul

echo  - Iniciando Chat (8004)...
start "Chat (8004)" cmd /k "python -m services.chat.main"
timeout /t 1 /nobreak > nul

echo  - Iniciando Enrichment (8005)...
start "Enrichment (8005)" cmd /k "python -m services.enrichment.main"
timeout /t 1 /nobreak > nul

echo.
echo [4/5] Esperando 10 segundos para que los servicios arranquen...
timeout /t 10 /nobreak > nul

REM Paso 4: Verificar estado
echo.
echo [5/5] Verificando estado de servicios...
echo.
netstat -ano | findstr "LISTENING" | findstr ":8000 :8001 :8004 :8005"

echo.
echo ====================================
echo  SERVICIOS INICIADOS
echo ====================================
echo.
echo Puertos activos:
echo   8000 - Core IA Orchestrator
echo   8001 - Ingestion Service
echo   8004 - Chat Service
echo   8005 - Enrichment Service
echo.
echo Abre http://localhost:8000/docs para ver la documentacion
echo Abre client.html para probar el chat
echo.
echo Presiona cualquier tecla para salir...
pause > nul
