# Base de Datos - Servicio de Ingesta

## Descripción General

Módulo de base de datos para el servicio de ingesta con soporte completo para:
- **PostgreSQL 15** con la extensión **pgvector**
- Almacenamiento de documentos y chunks
- Búsqueda semántica por similitud de embeddings
- Deduplicación por hash SHA-256
- Rastreo de jobs de ingesta

## Estructura

```
database/
├── __init__.py           # Exports públicos
├── connection.py         # Conexión a PostgreSQL + pgvector
├── models.py             # Modelos SQLAlchemy ORM
├── service.py            # Operaciones de BD
└── README.md             # Este archivo
```

## Modelos de Datos

### 1. Document (Documentos)

Almacena información sobre documentos ingestionados.

```python
class Document(Base):
    __tablename__ = "documents"

    id: UUID                    # Identificador único
    filename: str               # Nombre del archivo
    file_type: str              # Tipo (pdf, docx, txt)
    file_size: int              # Tamaño en bytes
    original_hash: str          # SHA-256 del documento completo
    upload_date: datetime       # Fecha de ingesta
    user_id: str               # ID del usuario (opcional)
    job_id: str                # ID del job de ingesta
    source: str                # Fuente (default: "ingestion")
    metadata: dict             # Metadatos JSON
    status: str                # Estado (completed, pending, failed)

    # Relaciones
    chunks: List[DocumentChunk]    # Chunks del documento
    hashes: List[DocumentHash]     # Hashes para deduplicación
```

### 2. DocumentChunk (Chunks)

Fragmentos de documentos con embeddings.

```python
class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: UUID                    # Identificador único
    document_id: UUID           # Referencia a Document
    chunk_index: int            # Posición en el documento
    content: str                # Contenido del chunk
    tokens: int                 # Cantidad de tokens
    embedding: Vector(384)      # Vector de embedding (pgvector)
    chunk_hash: str             # SHA-256 del chunk
    created_at: datetime        # Fecha de creación

    # Índices
    Index("idx_chunks_embedding", postgresql_using="hnsw")
    Index("idx_chunks_document_id")
```

**Índice HNSW**: Búsqueda rápida de similitud por embedding (< 100ms)

### 3. DocumentHash (Deduplicación)

Hashes para detectar documentos duplicados.

```python
class DocumentHash(Base):
    __tablename__ = "document_hashes"

    id: UUID                    # Identificador único
    document_id: UUID           # Referencia a Document
    hash_value: str             # Hash SHA-256 (único)
    hash_type: str              # Tipo de hash (sha256, md5)
    created_at: datetime        # Fecha de creación

    # Índices
    Index("idx_hashes_hash_value")
    Index("idx_hashes_document_id")
```

### 4. IngestionJob (Rastreo de Jobs)

Rastreo de trabajos de ingesta.

```python
class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"

    id: str                     # Job ID (clave primaria)
    document_id: UUID           # Documento creado (si aplica)
    status: str                 # Estado del job
    progress_percent: int       # Progreso (0-100)
    chunks_count: int           # Chunks creados
    total_tokens: int           # Tokens procesados
    processing_time_ms: float   # Tiempo de procesamiento
    error_message: str          # Mensaje de error (si aplica)
    created_at: datetime        # Fecha de creación
    updated_at: datetime        # Última actualización

    # Índices
    Index("idx_jobs_status")
    Index("idx_jobs_created_at")
```

### 5. IngestionStatistics (Estadísticas)

Estadísticas agregadas del servicio.

```python
class IngestionStatistics(Base):
    __tablename__ = "ingestion_statistics"

    id: UUID                    # Identificador único
    total_documents: int        # Total de documentos
    total_chunks: int           # Total de chunks
    total_tokens: int           # Total de tokens
    total_embeddings_generated: int  # Embeddings creados
    average_processing_time_ms: float  # Tiempo promedio
    duplicates_detected: int    # Duplicados detectados
    last_updated: datetime      # Última actualización
```

## Conexión a la Base de Datos

### Variables de Entorno

```bash
DB_HOST=3.218.71.3          # Host de PostgreSQL
DB_PORT=5432                # Puerto de PostgreSQL
DB_NAME=core_ia             # Nombre de la BD
DB_USER=ia_user             # Usuario de BD
DB_PASSWORD=<password>      # Contraseña de BD
SQL_ECHO=false              # Log de SQL (debug)
```

### Inicialización

```python
from services.ingestion.database import init_db, health_check

# Inicializar tablas y extensiones
init_db()

# Verificar conectividad
if health_check():
    print("✓ Base de datos conectada")
else:
    print("✗ Error de conexión")
```

## Servicio de Base de Datos (DatabaseService)

Clase con métodos estáticos para operaciones CRUD.

### Guardar Documentos

```python
# Guardar documento
document = DatabaseService.save_document(
    db=session,
    filename="documento.pdf",
    file_type="pdf",
    file_size=102400,
    original_hash="abc123...",
    user_id="user_123",
    job_id="job_456",
    metadata={"title": "Guía de Matemática"}
)

# Guardar chunks con embeddings
chunk = DatabaseService.save_chunk(
    db=session,
    document_id=document.id,
    chunk_index=0,
    content="Contenido del chunk...",
    tokens=127,
    embedding=[0.123, -0.456, ...],  # 384 dimensiones
    chunk_hash="def456..."
)

# Guardar hash para deduplicación
hash_record = DatabaseService.save_hash(
    db=session,
    document_id=document.id,
    hash_value="abc123...",
    hash_type="sha256"
)
```

### Buscar Documentos

```python
# Obtener por ID
document = DatabaseService.get_document_by_id(db, document_id)

# Obtener por hash (verificar duplicados)
document = DatabaseService.get_document_by_hash(db, "abc123...")

# Obtener chunks de un documento
chunks = DatabaseService.get_chunks_by_document(db, document_id)
```

### Búsqueda Semántica

```python
# Buscar chunks similares por embedding
similar = DatabaseService.search_by_similarity(
    db=session,
    embedding=[0.123, -0.456, ...],  # 384 dimensiones
    limit=10,
    threshold=0.75  # Similitud mínima
)

# Resultado:
[
    {
        "chunk_id": "uuid",
        "document_id": "uuid",
        "chunk_index": 0,
        "content": "...",
        "tokens": 127,
        "similarity": 0.92,
        "filename": "documento.pdf",
        "file_type": "pdf"
    },
    ...
]
```

### Gestión de Jobs

```python
# Crear job
job = DatabaseService.create_job(
    db=session,
    job_id="job_123",
    document_id=None  # Se asigna después
)

# Actualizar job
job = DatabaseService.update_job(
    db=session,
    job_id="job_123",
    status="completed",
    progress_percent=100,
    chunks_count=45,
    total_tokens=23450,
    processing_time_ms=3456.78
)

# Obtener job
job = DatabaseService.get_job(db, "job_123")
```

### Estadísticas

```python
# Obtener estadísticas
stats = DatabaseService.get_statistics(db)

# Resultado:
{
    "total_documents": 125,
    "total_chunks": 4530,
    "total_tokens": 1234567,
    "total_jobs": 150,
    "completed_jobs": 140,
    "failed_jobs": 5,
    "processing_jobs": 5,
    "average_processing_time_ms": 2345.67,
    "timestamp": "2024-01-15T10:30:00Z"
}

# Limpiar jobs antiguos (> 30 días)
deleted = DatabaseService.cleanup_old_jobs(db, days=30)
```

## Integración con IngestionService

El servicio automáticamente persiste datos si se proporciona una sesión de BD:

```python
from sqlalchemy.orm import Session
from services.ingestion.database import SessionLocal
from services.ingestion.core.ingestion_service import IngestionService

# Crear servicio con BD
db = SessionLocal()
service = IngestionService(db=db)

# Procesar documento (automáticamente persiste)
result = service.process_document(
    file_path="/ruta/archivo.pdf",
    file_type="pdf",
    user_id="user_123"
)

# Documento guardado en PostgreSQL + pgvector
print(f"Documento guardado: {result['document_id']}")
print(f"Chunks creados: {result['chunks_count']}")
print(f"Guardado en BD: {result['saved_to_database']}")
```

## Operaciones de Base de Datos

### Inicializar Tablas

```bash
python -c "from services.ingestion.database import init_db; init_db()"
```

### Limpiar Datos (SOLO DESARROLLO)

```python
from services.ingestion.database import drop_all_tables, init_db

# ⚠️ ADVERTENCIA: Elimina TODOS los datos
drop_all_tables()

# Recrear tablas
init_db()
```

### Verificar Conexión

```bash
python -c "from services.ingestion.database import health_check; health_check()"
```

### Consultas SQL Directas

```python
from sqlalchemy import text
from services.ingestion.database import SessionLocal

db = SessionLocal()

# Contar documentos
result = db.execute(text("SELECT COUNT(*) FROM documents"))
count = result.scalar()

# Búsqueda semántica (SQL directo)
results = db.execute(text("""
    SELECT id, chunk_index, content, embedding <-> :embedding AS distance
    FROM document_chunks
    ORDER BY embedding <-> :embedding
    LIMIT 10
"""), {"embedding": embedding_vector})
```

## Configuración para Producción

### Connection Pooling

```python
# Configurado automáticamente en connection.py
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,           # Conexiones en pool
    max_overflow=20,        # Conexiones adicionales permitidas
    pool_pre_ping=True      # Verificar conexiones antes de usar
)
```

### Índices HNSW para Búsqueda Rápida

Los índices HNSW permiten búsqueda de similitud en O(log n):

```sql
-- Crear índice HNSW manualmente (si es necesario)
CREATE INDEX idx_chunks_embedding ON document_chunks
USING hnsw (embedding vector_cosine_ops);
```

### Timeouts

```python
# Statement timeout: 30 segundos
# Connection timeout: 10 segundos
# Configurado en connection.py
```

## Ejemplos Completos

### Ejemplo 1: Ingesta con Persistencia

```python
from services.ingestion.database import SessionLocal, init_db
from services.ingestion.core.ingestion_service import IngestionService

# Inicializar
init_db()
db = SessionLocal()

try:
    # Crear servicio con BD
    service = IngestionService(db=db)

    # Procesar documento
    result = service.process_document(
        file_path="documento.pdf",
        file_type="pdf",
        user_id="user_123",
        metadata={"title": "Guía de Estudio"}
    )

    print(f"✓ Documento guardado: {result['document_id']}")
    print(f"✓ {result['chunks_count']} chunks creados")
    print(f"✓ {result['total_tokens']} tokens procesados")

finally:
    db.close()
```

### Ejemplo 2: Búsqueda Semántica

```python
from services.ingestion.database import SessionLocal, DatabaseService

db = SessionLocal()

try:
    # Buscar chunks similares
    query_embedding = [0.123, -0.456, ...]  # 384 dimensiones

    results = DatabaseService.search_by_similarity(
        db=db,
        embedding=query_embedding,
        limit=5,
        threshold=0.8
    )

    for result in results:
        print(f"Documento: {result['filename']}")
        print(f"Similitud: {result['similarity']:.2%}")
        print(f"Chunk: {result['content'][:100]}...")
        print()

finally:
    db.close()
```

### Ejemplo 3: Rastrear Jobs

```python
from services.ingestion.database import SessionLocal, DatabaseService

db = SessionLocal()

try:
    # Obtener estado del job
    job = DatabaseService.get_job(db, "job_123")

    if job:
        print(f"Job ID: {job.id}")
        print(f"Status: {job.status}")
        print(f"Progreso: {job.progress_percent}%")
        print(f"Chunks: {job.chunks_count}")
        print(f"Tiempo: {job.processing_time_ms:.2f}ms")
    else:
        print("Job no encontrado")

finally:
    db.close()
```

## Solución de Problemas

### Error: "No module named 'pgvector'"

```bash
pip install pgvector
```

### Error: "CREATE EXTENSION IF NOT EXISTS vector"

La extensión pgvector debe estar instalada en PostgreSQL:

```bash
# En EC2
python setup_postgres_ec2.py
```

### Error: "connection refused"

Verificar conectividad a PostgreSQL:

```python
from services.ingestion.database import health_check
health_check()  # Retorna True/False
```

### Rendimiento Lento en Búsqueda

Verificar que el índice HNSW existe:

```sql
SELECT indexname FROM pg_indexes
WHERE tablename = 'document_chunks'
AND indexname LIKE '%embedding%';
```

Si no existe:

```sql
CREATE INDEX idx_chunks_embedding ON document_chunks
USING hnsw (embedding vector_cosine_ops);
```

## Performance

### Benchmarks (PostgreSQL 15 + pgvector)

| Operación | Tiempo | Cantidad |
|-----------|--------|----------|
| Guardar documento | ~50ms | 1 |
| Guardar 50 chunks | ~500ms | 50 |
| Búsqueda semántica | ~100ms | 1000 documentos |
| Índice HNSW completo | ~200ms | 10000 chunks |

### Optimizaciones

1. **Batch inserts**: Usar transacciones para múltiples registros
2. **Índices**: HNSW para búsqueda semántica
3. **Connection pooling**: Reutilizar conexiones
4. **Query optimization**: Usar lazy loading cuando sea posible

## Seguridad

### Credenciales

Las credenciales se cargan de variables de entorno (NO hardcodeadas):

```python
DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
```

### Control de Acceso

- Usuario `ia_user` con permisos limitados
- Conexión encriptada recomendada (SSL en producción)

### Auditoría

Los campos `created_at` y `updated_at` permiten auditoría de cambios.

## Referencias

- [pgvector GitHub](https://github.com/pgvector/pgvector)
- [SQLAlchemy Docs](https://docs.sqlalchemy.org/)
- [PostgreSQL HNSW](https://pgvector.org/)
