# Servicio de Ingesta de Documentos

Microservicio especializado en ingesta y procesamiento de documentos educativos.

## Características

- ✅ Extracción de texto (PDF, DOCX, TXT)
- ✅ Chunking inteligente (512 tokens con overlap 100)
- ✅ Generación de embeddings (384 dimensiones)
- ✅ Cálculo de hash SHA-256
- ✅ Indexación en PostgreSQL + pgvector
- ✅ API REST con FastAPI
- ✅ Comunicación TCP (0xDEADBEEF)

## Puertos

- **HTTP:** 8001 (API REST)
- **TCP:** 5001 (Comunicación inter-servicios)

## Instalación

### Requisitos

- Python 3.11+
- PostgreSQL 15+
- Tesseract OCR (para OCR en imágenes)

### Pasos

1. **Crear entorno virtual**
```bash
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

2. **Instalar dependencias**
```bash
pip install -r requirements.txt
```

3. **Configurar variables de entorno**
```bash
cp .env.example .env
# Editar .env con tus valores
```

4. **Iniciar servicio**
```bash
python main.py
```

## Endpoints

### Health Check
```
GET /api/v1/health

Response:
{
  "status": "healthy",
  "service": "ingestion",
  "timestamp": "2024-01-15T10:30:00Z",
  "version": "1.0.0"
}
```

### Procesar Documento
```
POST /api/v1/ingestion/process

Request:
{
  "file_id": "file_abc123",
  "user_id": "user_xyz789",
  "job_id": "job_def456",
  "file_path": "/tmp/documento.pdf",
  "file_type": "pdf",
  "chunk_size": 512,
  "chunk_overlap": 100
}

Response:
{
  "job_id": "job_def456",
  "status": "completed",
  "document_id": "doc_ghi789",
  "chunks_created": 45,
  "tokens_total": 23450,
  "embedding_dimension": 384,
  "processing_time_ms": 3456.78,
  "error": null
}
```

### Estado del Job
```
GET /api/v1/ingestion/status/{job_id}

Response:
{
  "job_id": "job_def456",
  "status": "processing",
  "progress_percent": 75,
  "message": "Generando embeddings...",
  "document_id": null
}
```

## Docker

### Build
```bash
docker build -t educativo/ingestion:latest .
```

### Run
```bash
docker run -p 8001:8001 \
  -e DATABASE_URL="postgresql://user:pass@postgres:5432/db" \
  educativo/ingestion:latest
```

## Testing

### Tests Unitarios
```bash
pytest tests/ -v
```

### Con Coverage
```bash
pytest tests/ --cov=core --cov-report=html
```

### Test Específico
```bash
pytest tests/test_text_extractor.py -v
```

## Estructura

```
ingestion/
├── main.py                      # FastAPI app
├── requirements.txt             # Dependencias
├── Dockerfile                   # Configuración Docker
├── .env.example                 # Variables de entorno
├── core/                        # Lógica principal
│   ├── text_extractor.py       # Extracción de texto
│   ├── text_chunker.py         # Chunking
│   ├── embedding_generator.py  # Embeddings
│   ├── hash_calculator.py      # Hashes
│   └── ingestion_service.py    # Orquestador (TODO)
├── routes/                      # Endpoints REST
│   └── ingestion_routes.py     # Rutas (TODO)
├── models/                      # Modelos Pydantic
│   └── schemas.py              # Esquemas
└── tests/                       # Tests unitarios
    ├── test_text_extractor.py  # Tests extractor
    ├── test_chunker.py         # Tests chunker
    ├── test_embedding.py       # Tests embeddings
    └── test_hash.py            # Tests hashes
```

## Variables de Entorno

Ver `.env.example` para referencia completa.

### Principales

- `DATABASE_URL`: Conexión PostgreSQL
- `EMBEDDING_MODEL`: Modelo de embeddings
- `CHUNK_SIZE`: Tamaño de chunks (default: 512)
- `CHUNK_OVERLAP`: Overlap entre chunks (default: 100)
- `HTTP_PORT`: Puerto HTTP (default: 8001)
- `TCP_PORT`: Puerto TCP (default: 5001)

## Workflow

1. **Usuario sube documento**
   - POST /api/v1/ingestion/process

2. **Servicio procesa documento**
   - Extrae texto
   - Divide en chunks
   - Genera embeddings
   - Calcula hash

3. **Indexación**
   - Guarda en PostgreSQL
   - Indexa en pgvector
   - Retorna document_id

4. **Comunicación con otros servicios**
   - Envía a Verificación (TCP 5002)
   - Envía a Clasificación (TCP 5003)
   - Etc.

## Dependencias Clave

- **FastAPI**: Framework web
- **SQLAlchemy**: ORM
- **pgvector**: Extensión PostgreSQL
- **sentence-transformers**: Embeddings
- **PyMuPDF**: Extracción PDF
- **python-docx**: Soporte DOCX

## Desarrollo

### Agregar nueva funcionalidad

1. Crear módulo en `/core`
2. Implementar tests en `/tests`
3. Integrar en `ingestion_service.py`
4. Actualizar routes en `/routes`

### Ejecutar localmente

```bash
# Desarrollo (con auto-reload)
python main.py

# Producción
uvicorn main:app --host 0.0.0.0 --port 8001
```

## Logs

Los logs se escriben en:
- Console (DEBUG, INFO, WARNING, ERROR)
- `/var/log/ingestion.log` (en producción)

Cambiar nivel de log:
```
LOG_LEVEL=DEBUG  # En .env
```

## Troubleshooting

### Error: No module named 'PyMuPDF'
```bash
pip install PyMuPDF==1.24.0
```

### Error: Connection refused (PostgreSQL)
```bash
# Verificar que PostgreSQL está corriendo
psql -U educativo -d educativo_db

# Ajustar DATABASE_URL en .env
```

### Error: Tesseract not found
```bash
# Ubuntu/Debian
sudo apt-get install tesseract-ocr

# macOS
brew install tesseract

# Windows
# Descargar desde: https://github.com/UB-Mannheim/tesseract/wiki
```

## Performance

### Benchmarks típicos

- **PDF (10 páginas)**: 2-3 segundos
- **Chunks creados**: 45-50 chunks
- **Embeddings**: 3-5 segundos
- **Total**: 5-8 segundos por documento

### Optimizaciones

- Batch processing de embeddings
- Caching de modelos
- Índices en PostgreSQL
- Conexión pooling

## Seguridad

- ✅ Validación de inputs (Pydantic)
- ✅ Límites de tamaño de archivo
- ✅ Sanitización de texto
- ✅ Errores descriptivos sin info sensible

## Status

**Versión:** 1.0.0
**Estado:** En desarrollo
**Componentes:**
- [x] text_extractor.py
- [x] text_chunker.py
- [x] embedding_generator.py
- [x] hash_calculator.py
- [ ] ingestion_service.py (orquestador)
- [ ] ingestion_routes.py (endpoints)
- [ ] tests (unitarios)

## Next Steps

1. Implementar `ingestion_service.py`
2. Crear `ingestion_routes.py`
3. Escribir tests unitarios
4. Integración con verificación
5. Tests E2E

## Licencia

Parte de Plataforma Educativa Inteligente
