import aiohttp
import logging
import os
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class IngestionClient:
    """Cliente para interactuar con el Servicio de Ingesta (8001)."""
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.base_url = base_url.rstrip("/")

    async def ingest_file(self, file_path: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """
        Envía un archivo al servicio de ingesta.
        
        Args:
            file_path: Ruta absoluta del archivo
            metadata: Metadatos opcionales
            
        Returns:
            True si fue exitoso
        """
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            return False
            
        url = f"{self.base_url}/api/v1/ingest"
        
        try:
            data = aiohttp.FormData()
            data.add_field('file',
                           open(file_path, 'rb'),
                           filename=os.path.basename(file_path))
            
            if metadata:
                import json
                data.add_field('metadata', json.dumps(metadata))
                
            async with aiohttp.ClientSession() as session:
                async with session.post(url, data=data) as response:
                    if response.status == 200:
                        logger.info(f"Successfully ingested {file_path}")
                        return True
                    else:
                        logger.error(f"Ingestion failed with status {response.status}: {await response.text()}")
                        return False
                        
        except Exception as e:
            logger.error(f"Error connecting to Ingestion Service: {str(e)}")
            return False
