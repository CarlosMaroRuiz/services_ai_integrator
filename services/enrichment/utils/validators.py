"""
Validadores para entrada de datos.

Proporciona funciones para validar solicitudes y parámetros.
"""

import re
from typing import Optional
from urllib.parse import urlparse


def validate_query(query: str, min_length: int = 2, max_length: int = 500) -> bool:
    """Valida una consulta de búsqueda."""
    if not query or not isinstance(query, str):
        return False

    query = query.strip()

    if len(query) < min_length or len(query) > max_length:
        return False

    if not query.replace(" ", ""):
        return False

    return True


def validate_user_id(user_id: str) -> bool:
    """Valida un ID de usuario."""
    if not user_id or not isinstance(user_id, str):
        return False

    pattern = r"^[a-zA-Z0-9_-]+$"
    return bool(re.match(pattern, user_id))


def validate_url(url: str) -> bool:
    """Valida una URL."""
    if not url or not isinstance(url, str):
        return False

    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def validate_similarity_score(score: float) -> bool:
    """Valida un score de similitud (0-1)."""
    if not isinstance(score, (int, float)):
        return False

    return 0 <= score <= 1


def validate_educational_level(level: str) -> bool:
    """Valida nivel educativo."""
    valid_levels = ["primary", "secondary", "university", "general"]
    return level.lower() in valid_levels


def validate_language(language: str) -> bool:
    """Valida código de idioma."""
    valid_languages = [
        "es", "english", "spanish", "en", "fr", "de", "pt", "it"
    ]
    return language.lower() in valid_languages


def validate_confidence_score(score: float) -> bool:
    """Valida un score de confianza (0-100)."""
    if not isinstance(score, (int, float)):
        return False

    return 0 <= score <= 100


def sanitize_filename(filename: str, max_length: int = 255) -> str:
    """Sanitiza un nombre de archivo."""
    dangerous_chars = r'[<>:"/\\|?*\x00-\x1f]'
    sanitized = re.sub(dangerous_chars, "_", filename)

    if len(sanitized) > max_length:
        name, ext = sanitized.rsplit(".", 1) if "." in sanitized else (sanitized, "")
        max_name = max_length - len(ext) - 1
        sanitized = name[:max_name] + "." + ext if ext else name[:max_length]

    return sanitized


def extract_domain(url: str) -> Optional[str]:
    """Extrae dominio de una URL."""
    try:
        parsed = urlparse(url)
        return parsed.netloc
    except Exception:
        return None


def extract_tld(url: str) -> Optional[str]:
    """Extrae extensión de dominio (TLD) de una URL."""
    domain = extract_domain(url)
    if not domain:
        return None

    parts = domain.split(".")
    return parts[-1] if parts else None
