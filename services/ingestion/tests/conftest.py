"""Configuración de pytest y fixtures compartidas."""

import pytest
import tempfile
import os
from pathlib import Path


@pytest.fixture(scope="session")
def temp_dir():
    """Directorio temporal para toda la sesión de tests."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    # Cleanup
    import shutil
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir)


@pytest.fixture
def sample_txt_file(tmp_path):
    """Archivo TXT de ejemplo."""
    file = tmp_path / "sample.txt"
    content = """
    Lección de Multiplicación

    La multiplicación es una operación fundamental en matemáticas.

    Definición:
    Multiplicar a × b significa sumar 'a' veces el número 'b'.

    Ejemplos:
    3 × 4 = 12
    5 × 6 = 30
    7 × 8 = 56

    Propiedades:
    1. Conmutativa: a × b = b × a
    2. Asociativa: (a × b) × c = a × (b × c)
    3. Distributiva: a × (b + c) = (a × b) + (a × c)

    Práctica:
    Resuelve estos problemas:
    - 9 × 7
    - 12 × 8
    - 15 × 4
    """
    file.write_text(content * 10, encoding="utf-8")
    return file


@pytest.fixture
def sample_large_txt_file(tmp_path):
    """Archivo TXT grande de ejemplo."""
    file = tmp_path / "large.txt"
    content = "Esta es una línea de prueba. " * 1000
    file.write_text(content, encoding="utf-8")
    return file


@pytest.fixture
def sample_empty_file(tmp_path):
    """Archivo vacío para pruebas."""
    file = tmp_path / "empty.txt"
    file.write_text("", encoding="utf-8")
    return file


@pytest.fixture
def sample_special_chars_file(tmp_path):
    """Archivo con caracteres especiales."""
    file = tmp_path / "special.txt"
    content = """
    Texto con ñ, á, é, í, ó, ú.
    Caracteres especiales: @, #, $, %, &, *
    Emojis: 😀 🎉 📚 ✨
    Múltiples   espacios   normalizados
    Comillas: "texto" 'texto' `texto`
    """
    file.write_text(content, encoding="utf-8")
    return file
