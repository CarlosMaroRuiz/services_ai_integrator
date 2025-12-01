"""Servicio de Ingesta de Documentos.

Responsabilidades:
- Extracción de texto (PDF, DOCX, TXT)
- Chunking inteligente (512 tokens)
- Generación de embeddings (384 dimensiones)
- Indexación en PostgreSQL + pgvector
- Cálculo de hash SHA-256
"""
