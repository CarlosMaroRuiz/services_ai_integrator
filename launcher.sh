#!/bin/bash

# Launcher para Linux/macOS - Plataforma Educativa Inteligente

# Colors para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Verificar Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}[ERROR] Python3 no está instalado${NC}"
    echo "Instala Python desde: https://www.python.org/"
    exit 1
fi

# Obtener directorio del script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Ejecutar launcher.py
python3 "$SCRIPT_DIR/launcher.py" "$@"
