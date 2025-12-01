"""Calculador de hash SHA-256 para documentos."""

import hashlib
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class HashCalculator:
    """Calcula hashes criptográficos para detección de duplicados."""

    @staticmethod
    def calculate_sha256(text: str) -> str:
        """Calcula hash SHA-256 de un texto.

        Args:
            text: Texto para calcular hash

        Returns:
            Hash SHA-256 en formato hexadecimal

        Raises:
            ValueError: Si el texto está vacío
        """
        if not text or not text.strip():
            raise ValueError("El texto no puede estar vacío")

        try:
            # Normalizar el texto (eliminar espacios extras)
            normalized_text = " ".join(text.split())

            # Calcular SHA-256
            hash_object = hashlib.sha256(normalized_text.encode('utf-8'))
            hash_hex = hash_object.hexdigest()

            logger.debug(f"Hash SHA-256 calculado: {hash_hex[:16]}...")
            return hash_hex

        except Exception as e:
            logger.error(f"Error calculando SHA-256: {str(e)}")
            raise ValueError(f"No se pudo calcular hash: {str(e)}")

    @staticmethod
    def calculate_md5(text: str) -> str:
        """Calcula hash MD5 de un texto (para uso rápido, no criptográfico).

        Args:
            text: Texto para calcular hash

        Returns:
            Hash MD5 en formato hexadecimal
        """
        if not text or not text.strip():
            raise ValueError("El texto no puede estar vacío")

        try:
            hash_object = hashlib.md5(text.encode('utf-8'))
            return hash_object.hexdigest()
        except Exception as e:
            logger.error(f"Error calculando MD5: {str(e)}")
            raise ValueError(f"No se pudo calcular hash: {str(e)}")

    @staticmethod
    def verify_hash(text: str, expected_hash: str, algorithm: str = "sha256") -> bool:
        """Verifica que un texto coincida con un hash.

        Args:
            text: Texto a verificar
            expected_hash: Hash esperado
            algorithm: Algoritmo a usar (sha256 o md5)

        Returns:
            True si el hash coincide, False en otro caso
        """
        if algorithm.lower() == "sha256":
            calculated_hash = HashCalculator.calculate_sha256(text)
        elif algorithm.lower() == "md5":
            calculated_hash = HashCalculator.calculate_md5(text)
        else:
            raise ValueError(f"Algoritmo no soportado: {algorithm}")

        return calculated_hash == expected_hash

    @staticmethod
    def hash_file(file_path: str, algorithm: str = "sha256") -> str:
        """Calcula hash de un archivo.

        Args:
            file_path: Ruta del archivo
            algorithm: Algoritmo a usar

        Returns:
            Hash del archivo
        """
        try:
            if algorithm.lower() == "sha256":
                hash_object = hashlib.sha256()
            elif algorithm.lower() == "md5":
                hash_object = hashlib.md5()
            else:
                raise ValueError(f"Algoritmo no soportado: {algorithm}")

            # Leer archivo en bloques para eficiencia con archivos grandes
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b''):
                    hash_object.update(chunk)

            return hash_object.hexdigest()

        except FileNotFoundError:
            raise FileNotFoundError(f"Archivo no encontrado: {file_path}")
        except Exception as e:
            logger.error(f"Error calculando hash de archivo: {str(e)}")
            raise ValueError(f"No se pudo calcular hash del archivo: {str(e)}")
