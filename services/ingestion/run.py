#!/usr/bin/env python
"""Script para ejecutar el servicio de ingesta localmente."""

import sys
from pathlib import Path

# Agregar raíz del proyecto al path
root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(root))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "services.ingestion.main:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        log_level="info"
    )
