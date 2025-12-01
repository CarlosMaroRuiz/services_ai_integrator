import aiohttp
import logging
import os
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

class ContentDownloader:
    """Descargador de contenido con límites."""
    
    MAX_SIZE_MB = 50
    MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024
    
    @classmethod
    async def download(cls, url: str, destination_path: str) -> Tuple[bool, str]:
        """
        Descarga contenido de una URL.
        
        Args:
            url: URL a descargar
            destination_path: Ruta local donde guardar
            
        Returns:
            (success, message)
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        return False, f"HTTP Error {response.status}"
                    
                    # Verificar Content-Length si existe
                    content_length = response.headers.get('Content-Length')
                    if content_length and int(content_length) > cls.MAX_SIZE_BYTES:
                        return False, f"File too large ({int(content_length)} bytes)"
                    
                    # Descargar con streaming para verificar tamaño real
                    downloaded_size = 0
                    os.makedirs(os.path.dirname(destination_path), exist_ok=True)
                    
                    with open(destination_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            downloaded_size += len(chunk)
                            if downloaded_size > cls.MAX_SIZE_BYTES:
                                return False, "File exceeded max size during download"
                            f.write(chunk)
                            
                    return True, "Download complete"
                    
        except Exception as e:
            logger.error(f"Download error for {url}: {str(e)}")
            return False, str(e)
