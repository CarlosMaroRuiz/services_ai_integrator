"""
Document downloader for Enrichment Service.
"""
import aiohttp
import os
import logging
from typing import Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

class DocumentDownloader:
    """Download documents from URLs."""
    
    def __init__(self, download_dir: str = "uploads/enrichment"):
        """
        Initialize downloader.
        
        Args:
            download_dir: Directory to save downloaded files
        """
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.max_size_mb = 50
        self.timeout_seconds = 30
    
    async def download(self, url: str, filename: str) -> Tuple[bool, str]:
        """
        Download a file from URL.
        
        Args:
            url: URL to download from
            filename: Filename to save as
            
        Returns:
            Tuple of (success: bool, message or filepath: str)
        """
        filepath = self.download_dir / filename
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=self.timeout_seconds)
                ) as response:
                    if response.status != 200:
                        return False, f"HTTP {response.status}"
                    
                    # Check content type
                    content_type = response.headers.get('Content-Type', '')
                    if not any(t in content_type.lower() for t in ['pdf', 'document', 'octet-stream', 'msword']):
                        logger.warning(f"Unexpected content type: {content_type}")
                    
                    # Check file size
                    content_length = response.headers.get('Content-Length')
                    if content_length:
                        size_mb = int(content_length) / (1024 * 1024)
                        if size_mb > self.max_size_mb:
                            return False, f"File too large: {size_mb:.1f}MB > {self.max_size_mb}MB"
                    
                    # Download in chunks
                    total_bytes = 0
                    max_bytes = self.max_size_mb * 1024 * 1024
                    
                    with open(filepath, 'wb') as f:
                        async for chunk in response.content.iter_chunked(8192):
                            total_bytes += len(chunk)
                            if total_bytes > max_bytes:
                                f.close()
                                filepath.unlink()  # Delete partial file
                                return False, f"File exceeded {self.max_size_mb}MB during download"
                            f.write(chunk)
                    
                    logger.info(f"Downloaded {filename}: {total_bytes / 1024:.1f} KB")
                    return True, str(filepath)
                    
        except aiohttp.ClientError as e:
            logger.error(f"Download error for {url}: {e}")
            return False, f"Network error: {str(e)}"
        except Exception as e:
            logger.error(f"Unexpected error downloading {url}: {e}")
            return False, f"Error: {str(e)}"
