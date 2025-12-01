"""Extractor de texto de documentos PDF, DOCX, TXT."""

import fitz  # PyMuPDF
from pathlib import Path
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class TextExtractor:
    """Extrae texto de diferentes formatos de documento."""

    @staticmethod
    def extract_from_pdf(file_path: str) -> str:
        """Extrae texto de PDF usando PyMuPDF.

        Args:
            file_path: Ruta al archivo PDF

        Returns:
            Texto extraído del PDF

        Raises:
            FileNotFoundError: Si el archivo no existe
            ValueError: Si el archivo no es un PDF válido
        """
        try:
            logger.info(f"Extrayendo texto de PDF: {file_path}")

            doc = fitz.open(file_path)
            text = ""

            for page_num in range(len(doc)):
                page = doc[page_num]
                text += page.get_text()

            doc.close()

            logger.info(f"PDF procesado: {len(text)} caracteres extraídos")
            return text

        except Exception as e:
            logger.error(f"Error extrayendo PDF: {str(e)}")
            raise ValueError(f"No se pudo procesar el PDF: {str(e)}")

    @staticmethod
    def extract_from_txt(file_path: str) -> str:
        """Lee archivo de texto.

        Args:
            file_path: Ruta al archivo TXT

        Returns:
            Contenido del archivo

        Raises:
            FileNotFoundError: Si el archivo no existe
        """
        try:
            logger.info(f"Leyendo archivo TXT: {file_path}")

            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()

            logger.info(f"TXT procesado: {len(text)} caracteres extraídos")
            return text

        except Exception as e:
            logger.error(f"Error leyendo TXT: {str(e)}")
            raise ValueError(f"No se pudo procesar el TXT: {str(e)}")

    @staticmethod
    def extract_from_docx(file_path: str) -> str:
        """Extrae texto de DOCX.

        Args:
            file_path: Ruta al archivo DOCX

        Returns:
            Texto extraído del DOCX

        Raises:
            FileNotFoundError: Si el archivo no existe
            NotImplementedError: Si python-docx no está instalado
        """
        try:
            from docx import Document

            logger.info(f"Extrayendo texto de DOCX: {file_path}")

            doc = Document(file_path)
            text = "\n".join([para.text for para in doc.paragraphs])

            logger.info(f"DOCX procesado: {len(text)} caracteres extraídos")
            return text

        except ImportError:
            logger.error("python-docx no está instalado")
            raise NotImplementedError(
                "Para procesar DOCX, instala: pip install python-docx"
            )
        except Exception as e:
            logger.error(f"Error extrayendo DOCX: {str(e)}")
            raise ValueError(f"No se pudo procesar el DOCX: {str(e)}")

    @staticmethod
    def extract(
        file_path: str,
        file_type: Optional[str] = None
    ) -> str:
        """Método principal de extracción.

        Detecta automáticamente el tipo de archivo si no se proporciona.

        Args:
            file_path: Ruta del archivo
            file_type: Tipo de archivo (pdf, docx, txt). Si es None, se detecta.

        Returns:
            Texto extraído

        Raises:
            FileNotFoundError: Si el archivo no existe
            ValueError: Si el tipo no es soportado
        """
        file_path_obj = Path(file_path)

        if not file_path_obj.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {file_path}")

        # Detectar tipo si no se proporciona
        if file_type is None:
            file_type = file_path_obj.suffix.lower().lstrip('.')

        logger.info(f"Extrayendo texto de {file_type}: {file_path}")

        if file_type == "pdf":
            return TextExtractor.extract_from_pdf(file_path)
        elif file_type == "txt":
            return TextExtractor.extract_from_txt(file_path)
        elif file_type == "docx":
            return TextExtractor.extract_from_docx(file_path)
        else:
            raise ValueError(
                f"Tipo de archivo no soportado: {file_type}. "
                "Soportados: pdf, docx, txt"
            )
