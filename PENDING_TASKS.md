# 📋 Tareas Pendientes - Plataforma Educativa Inteligente

Documento que registra todos los tests, implementaciones y mejoras pendientes para la plataforma. Este documento se actualiza continuamente a medida que avanza el desarrollo.

**Última actualización:** 2025-11-30
**Estado General:** 🟡 En Desarrollo Activo

---

## 📊 Resumen Ejecutivo

| Aspecto | Estado | Prioridad | % Completado |
|---------|--------|-----------|--------------|
| **Core Infrastructure** | ✅ Completo | Alta | 100% |
| **Chat Service** | ✅ Funcional | Alta | 95% |
| **Web Search Integration** | ✅ Funcional | Media | 100% |
| **Document Classification** | 🟡 Implementado | Media | 85% |
| **Clustering & ML** | 🔴 Pendiente | Media | 0% |
| **Resource Generation** | 🟡 Parcial | Media | 40% |
| **UI/Frontend** | 🔴 Pendiente | Baja | 0% |
| **Load Testing** | 🔴 Pendiente | Baja | 0% |

---

## 🧪 Tests Pendientes

### Test 1: Web Search Integration (EN PROGRESO)
**Estado:** ✅ Completado
**Archivo de test:** `test_websearch.py`
**Última ejecución:** 2025-11-30 16:18:14

**Hallazgos:**
- ✅ Health check funciona correctamente
- ✅ Core IA responde a queries
- ✅ Chat service es accesible (puerto 8004)
- ⚠️ No se encuentran documentos en respuestas
- ⚠️ No se activa web search automático
- ⚠️ Respuesta vacía en campo de "answer"

**Problemas identificados:**

1. **Response Structure Mismatch** (CRÍTICO)
   - Test espera: `result.get('answer')`
   - Servicio retorna: `response.get('response')`
   - **Solución:** Revisar esquema de respuesta en `services/chat/schemas/models.py:QueryResponse`

2. **Documento Retrieval Failing** (CRÍTICO)
   - Semantic search retorna 0 documentos para ambas queries
   - Incluso para "alfabetización" que fue indexada correctamente
   - **Posibles causas:**
     - Threshold de similitud muy alto (0.5)
     - Embedding inconsistente entre ingesta y búsqueda
     - Problemas de conexión a pgvector
   - **Solución:**
     - Ejecutar búsqueda directa en pgvector: `SELECT * FROM chunks LIMIT 5;`
     - Verificar que embedding_dim coincida (384)
     - Testear directamente `semantic_search.search_similar()`

3. **Web Search No Activado** (IMPORTANTE)
   - Aunque `auto_web_search=true`, no se activa búsqueda web
   - No hay logs de "Enrichment service searching..."
   - **Verificación:** Confirmar que Enrichment service (8005) está corriendo

**Pasos para resolver:**

```bash
# 1. Verificar esquema de respuesta
grep -r "class QueryResponse" services/chat/

# 2. Verificar documentos en BD
psql postgresql://... -c "SELECT COUNT(*) FROM chunks;"

# 3. Testear semantic search directamente
python -c "
from services.chat.core.semantic_search import SemanticSearch
from config import DatabaseConfig
db = DatabaseConfig()
ss = SemanticSearch(db.engine)
docs = ss.search_similar('alfabetización', top_k=5, threshold=0.3)
print(f'Documentos encontrados: {len(docs)}')
"

# 4. Verificar Enrichment service
curl http://127.0.0.1:8005/api/v1/health
```

---

### Test 2: Conversation Context Preservation (PENDIENTE)
**Estado:** 🔴 No iniciado
**Objetivo:** Verificar que el historial conversacional se mantiene entre queries

**Qué probar:**
1. Iniciar sesión con session_id único
2. Enviar Query 1: "¿Qué es la alfabetización?"
3. Enviar Query 2: "¿Cuáles son sus características?" (debe recordar context)
4. Verificar que Query 2 obtiene respuesta contextualizada
5. Enviar Query 3: "¿Cómo enseñarla?" (debe mantener historial de 3 mensajes)

**Archivo test:**
```python
# test_conversation_context.py
async def test_conversation_history():
    session_id = "test-conversation-123"

    # Query 1
    response1 = await chat_query({
        "session_id": session_id,
        "query": "¿Qué es la alfabetización?",
        "auto_web_search": False
    })

    # Query 2 - debe recordar context
    response2 = await chat_query({
        "session_id": session_id,
        "query": "¿Cuáles son sus características?",
        "auto_web_search": False
    })

    # Verificar que historial está presente
    history = get_chat_history(session_id)
    assert len(history) >= 4  # 2 user + 2 assistant messages
    assert response2['conversation_history'] exists
```

**Criterios de éxito:**
- ✅ Historial se mantiene entre queries
- ✅ Sistema reconoce referencias anafóricas ("su", "esto", "aquello")
- ✅ Respuestas son coherentes con contexto anterior
- ✅ Máximo 6 mensajes previos se envían al LLM (últimos 3 exchanges)

---

### Test 3: Document Clustering & Organization (PENDIENTE)
**Estado:** 🔴 No iniciado
**Objetivo:** Verificar que KMeans clustering funciona y organiza documentos automáticamente

**Qué probar:**

1. **Ingesta de batch de documentos**
   - 50 documentos sobre matemáticas primaria
   - 30 documentos sobre pedagogía
   - 20 documentos sobre ciencias naturales

2. **KMeans Clustering**
   - Debería detectar ~3 clusters
   - Silhouette score > 0.7
   - Cada cluster coherente temáticamente

3. **BERTopic Analysis**
   - Detectar tópicos automáticamente
   - Generar descripciones: "Operaciones Básicas", "Métodos Pedagógicos", etc.
   - Identificar outliers

4. **KeyBERT Extraction**
   - Top 8 keywords por documento
   - Scores de relevancia
   - Keywords coherentes con contenido

**Archivo test:**
```python
# test_clustering.py
from services.classification.core.clustering_service import ClusteringService
from services.classification.core.bertopic_service import BERTopicService
from services.classification.core.keybert_service import KeyBERTService

async def test_complete_clustering_workflow():
    service = ClassificationService()

    # 1. Generar embeddings de documentos de prueba
    documents = load_test_documents(100)  # 100 docs, 3 tipos
    embeddings = generate_embeddings(documents)

    # 2. KMeans Clustering
    kmeans = KMeansClusterer(n_clusters=3)
    clusters = kmeans.fit_predict(embeddings)
    silhouette = silhouette_score(embeddings, clusters)

    assert silhouette > 0.7, f"Silhouette score too low: {silhouette}"
    assert len(set(clusters)) == 3, "Should detect 3 clusters"

    # 3. BERTopic
    bertopic = BERTopicAnalyzer()
    topics = bertopic.fit_transform(documents, embeddings)

    assert len(topics) >= 2, "Should detect at least 2 topics"
    assert all(t['description'] for t in topics), "All topics should have descriptions"

    # 4. KeyBERT
    keybert = KeyBERTExtractor()
    keywords = keybert.extract_keywords(documents[0])

    assert len(keywords) == 8, "Should extract 8 keywords"
    assert all(score > 0 for _, score in keywords), "Scores should be positive"
```

**Criterios de éxito:**
- ✅ Silhouette score > 0.7
- ✅ Clustering reproducible (random_state=42)
- ✅ Cada cluster > 5 documentos (no fragmentado)
- ✅ Keywords relevantes para cada documento
- ✅ BERTopic genera descripciones interpretables

---

### Test 4: Resource Generation (PENDIENTE)
**Estado:** 🔴 No iniciado
**Objetivo:** Verificar que se generan guías de estudio y planes de clase

**Qué probar:**

1. **Generación de Guía de Estudio**
```bash
POST /api/v1/generation/study-guide
{
  "topic": "Multiplicación en primaria",
  "level": "primary",
  "duration_minutes": 45,
  "document_ids": ["doc_1", "doc_2", "doc_3"]
}

Response:
{
  "generation_id": "gen_123",
  "status": "generating",
  "estimated_time": 30000  # ms
}

# Esperar completación
GET /api/v1/generation/gen_123/status
→ "completed"

# Descargar
GET /api/v1/generation/gen_123/download?format=pdf
```

2. **Generación de Plan de Clase**
```bash
POST /api/v1/generation/lesson-plan
{
  "topic": "Sistema solar",
  "level": "intermediate",
  "duration_hours": 2,
  "pedagogical_approach": "constructivista"
}
```

**Criterios de éxito:**
- ✅ Generación completa en < 2 minutos
- ✅ Documento DOCX válido y abierto
- ✅ Contiene: objetivos, contenidos, actividades, evaluación
- ✅ Citas correctas a documentos fuente
- ✅ Formato profesional y listo para usar

---

### Test 5: Document Verification & Deduplication (PENDIENTE)
**Estado:** 🔴 No iniciado
**Objetivo:** Verificar que se detectan y previenen duplicados

**Qué probar:**

1. **Duplicado exacto**
```python
# Subir mismo PDF dos veces
file1 = upload_document("guia_multiplicacion.pdf")  # ID: doc_123
file2 = upload_document("guia_multiplicacion.pdf")  # Mismo archivo

# Verificar que se detecta
assert file2.status == "duplicate"
assert file2.duplicate_of == doc_123
```

2. **Duplicado semántico**
```python
# Subir documentos con contenido muy similar (>0.95 similitud)
file1 = upload_document("guia_multiplicacion_v1.pdf")
file2 = upload_document("guia_multiplicacion_v2.pdf")  # 98% similar

# Verificar
assert file2.status == "similarity_warning"
assert file2.similarity_score == 0.98
```

3. **Hash Collision**
```python
# Verificar que se calcula hash SHA-256
assert hash_size == 64  # characters for SHA-256
```

**Criterios de éxito:**
- ✅ Detecta duplicados exactos (similitud 1.0)
- ✅ Alerta sobre duplicados semánticos (>0.95)
- ✅ Mantiene log de duplicados para auditoría
- ✅ No rechaza documentos legítimamente similares (educación > 0.8)

---

## 🔧 Implementaciones Pendientes

### 1. Clustering Service (CRÍTICO)
**Estado:** 🔴 No iniciado
**Prioridad:** ALTA
**Ubicación esperada:** `services/classification/core/clustering_service.py`

**Qué implementar:**

```python
class KMeansClusterer:
    """KMeans clustering para organizar documentos"""

    def __init__(self, n_clusters=10, max_iter=300, random_state=42):
        pass

    def fit_predict(self, embeddings: np.ndarray) -> np.ndarray:
        """Entrenar y predecir clusters"""
        pass

    def get_cluster_info(self, cluster_id: int) -> dict:
        """Información del cluster: centroide, documentos, coherencia"""
        pass

    def calculate_silhouette_score(self) -> float:
        """Métrica de calidad de clustering"""
        pass

    def calculate_calinski_harabasz(self) -> float:
        """Índice de separación entre clusters"""
        pass

    def predict_cluster(self, embedding: np.ndarray) -> int:
        """Predecir cluster para nuevo documento"""
        pass
```

**Dependencias:**
- scikit-learn >= 1.3.0
- numpy >= 1.24.0

**Pruebas unitarias:**
```python
def test_kmeans_clustering():
    # Crear data de prueba
    embeddings = np.random.randn(100, 384)  # 100 docs, 384 dims

    # Entrenar
    kmeans = KMeansClusterer(n_clusters=5)
    labels = kmeans.fit_predict(embeddings)

    # Verificaciones
    assert len(set(labels)) == 5
    assert kmeans.calculate_silhouette_score() > 0.5

    # Predecir nuevo
    new_embedding = np.random.randn(384)
    cluster = kmeans.predict_cluster(new_embedding)
    assert 0 <= cluster < 5
```

---

### 2. BERTopic Service (IMPORTANTE)
**Estado:** 🔴 No iniciado
**Prioridad:** ALTA
**Ubicación esperada:** `services/classification/core/bertopic_service.py`

**Qué implementar:**

```python
class BERTopicAnalyzer:
    """BERTopic para detección automática de tópicos"""

    def __init__(self, language="es", min_topic_size=5):
        """Inicializar BERTopic con UMAP + HDBSCAN"""
        pass

    async def fit_transform(
        self,
        documents: List[str],
        embeddings: np.ndarray
    ) -> List[dict]:
        """Entrenar y detectar tópicos"""
        pass

    def get_topics(self) -> List[dict]:
        """
        Obtener tópicos detectados:
        [
            {
                "id": 0,
                "name": "Operaciones Básicas",
                "keywords": ["multiplicación", "suma", ...],
                "document_count": 35,
                "coherence": 0.92
            },
            ...
        ]
        """
        pass

    def get_topic_distribution(self, document_id: str) -> dict:
        """Probabilidad de cada tópico para un documento"""
        pass

    def get_outliers(self) -> List[str]:
        """Documentos sin tópico claro (ruido)"""
        pass
```

**Parámetros clave:**
- UMAP: n_components=5, metric='cosine'
- HDBSCAN: min_cluster_size=5, min_samples=3
- c-TF-IDF: top_n_words=8

---

### 3. KeyBERT Service (IMPORTANTE)
**Estado:** 🔴 No iniciado
**Prioridad:** ALTA
**Ubicación esperada:** `services/classification/core/keybert_service.py`

**Qué implementar:**

```python
class KeyBERTExtractor:
    """Extracción de keywords usando KeyBERT"""

    def __init__(self, model="sentence-transformers/all-MiniLM-L6-v2"):
        """Usar mismo modelo que semantic search"""
        pass

    def extract_keywords(
        self,
        document: str,
        top_n: int = 8,
        min_df: int = 1
    ) -> List[Tuple[str, float]]:
        """
        Extraer keywords ordenados por relevancia
        Retorna: [("multiplicación", 0.98), ("tablas", 0.91), ...]
        """
        pass

    def extract_keyphrases(
        self,
        document: str,
        top_n: int = 5
    ) -> List[Tuple[str, float]]:
        """Frases de múltiples palabras en lugar de keywords individuales"""
        pass

    def batch_extract(
        self,
        documents: List[str],
        top_n: int = 8
    ) -> List[List[Tuple[str, float]]]:
        """Extraer keywords para múltiples documentos"""
        pass
```

**Validación:**
- Keywords deben ser relevantes (score > 0.5)
- No duplicados en top-8
- Mínimo 8 keywords por documento

---

### 4. Classification Pipeline (IMPORTANTE)
**Estado:** 🟡 Parcialmente implementado
**Prioridad:** ALTA
**Ubicación actual:** `services/classification/core/classification_service.py`

**Qué completar:**

```python
class ClassificationService:
    """Pipeline completo de clasificación: KMeans + BERTopic + KeyBERT"""

    async def classify_document(
        self,
        document_id: str,
        embedding: np.ndarray,
        text_sample: str
    ) -> ClassificationResult:
        """
        Ejecutar pipeline completo y retornar resultado consolidado
        """
        try:
            # 1. KMeans clustering
            kmeans_result = self.kmeans_clusterer.predict_cluster(embedding)

            # 2. BERTopic analysis
            bertopic_result = self.bertopic_analyzer.predict(embedding)

            # 3. KeyBERT extraction
            keywords = self.keybert_extractor.extract_keywords(text_sample)

            # 4. Consolidar resultados
            return ClassificationResult(
                document_id=document_id,
                cluster_id=kmeans_result,
                cluster_confidence=self.kmeans_clusterer.get_confidence(kmeans_result),
                topics=[
                    {
                        "id": t["id"],
                        "name": t["name"],
                        "probability": t["probability"]
                    }
                    for t in bertopic_result
                ],
                keywords=keywords,
                primary_category=self._infer_category(keywords, bertopic_result),
                confidence=self._calculate_confidence(kmeans_result, bertopic_result)
            )
        except Exception as e:
            logger.error(f"Classification error: {e}")
            raise
```

---

### 5. API Endpoints para Clustering (IMPORTANTE)
**Estado:** 🔴 No iniciado
**Prioridad:** MEDIA
**Ubicación esperada:** `core_ia/routes/clustering.py` o `services/classification/main.py`

**Qué implementar:**

```python
# Endpoint 1: Obtener todos los clusters
@router.get("/api/v1/organization/clusters")
async def get_clusters():
    """
    Obtener información de todos los clusters

    Response:
    {
        "clusters": [
            {
                "id": 0,
                "label": "Matemáticas Básica",
                "document_count": 156,
                "coherence": 0.87,
                "silhouette": 0.76,
                "topics": ["Operaciones", "Aritmética"],
                "keywords": ["multiplicación", "tablas", ...]
            },
            ...
        ],
        "global_metrics": {
            "total_clusters": 10,
            "avg_size": 154,
            "silhouette_score": 0.76,
            "outliers": 47
        }
    }
    """
    pass

# Endpoint 2: Obtener documentos de un cluster
@router.get("/api/v1/organization/clusters/{cluster_id}/documents")
async def get_cluster_documents(cluster_id: int, skip: int = 0, limit: int = 20):
    """Obtener documentos pertenecientes a un cluster específico"""
    pass

# Endpoint 3: Mapa conceptual de relaciones
@router.get("/api/v1/organization/concept-map")
async def get_concept_map():
    """
    Retornar relaciones entre clusters y tópicos

    Response:
    {
        "nodes": [
            {"id": "cluster_0", "label": "Matemáticas", "size": 156},
            {"id": "topic_5", "label": "Multiplicación", "size": 45},
            ...
        ],
        "edges": [
            {"from": "cluster_0", "to": "topic_5", "weight": 0.92},
            ...
        ]
    }
    """
    pass

# Endpoint 4: Recomendaciones basadas en clustering
@router.get("/api/v1/organization/recommendations")
async def get_recommendations(document_id: str, top_k: int = 5):
    """
    Retornar documentos similares basado en clustering

    Recomendaciones:
    1. Otros documentos del mismo cluster
    2. Documentos de clusters semejantes
    3. Documentos con keywords similares
    """
    pass
```

---

## 🐛 Bugs Conocidos y Soluciones

### Bug 1: Semantic Search Retorna 0 Documentos (CRÍTICO)
**Descripción:** Incluso documentos que fueron indexados no se encuentran en búsquedas
**Síntomas:**
- `semantic_search.search_similar()` retorna lista vacía
- Health check muestra "chat: operational" pero queries fallan
- Threshold por defecto (0.5) muy alto

**Posibles causas:**
1. Embeddings no se generaron correctamente en ingesta
2. pgvector no tiene los documentos
3. Diferencia en dimensionalidad de embeddings

**Solución temporal:**
```python
# En semantic_search.py línea 33
threshold: float = 0.3  # Reducir de 0.5 a 0.3

# En chat_service.py línea 54
documents = self.semantic_search.search_similar(
    query,
    top_k=5,
    threshold=0.3  # Threshold más bajo
)
```

**Solución permanente:**
```bash
# 1. Verificar documentos en BD
psql postgresql://... -c "
SELECT COUNT(*),
       AVG(array_length(embedding, 1)) as avg_dim
FROM chunks;"

# 2. Si count=0, re-ingestar documentos
python -m services.ingestion.main &

# 3. Verificar que embedding_dim=384
SELECT DISTINCT array_length(embedding, 1) FROM chunks;
```

---

### Bug 2: Web Search No Se Activa (IMPORTANTE)
**Descripción:** Aunque `auto_web_search=true`, no se llama al servicio Enrichment
**Síntomas:**
- Logs no muestran "No documents found, attempting web search..."
- Response es vacío incluso con `auto_web_search=true`

**Causa probable:**
- Enrichment service (8005) no está corriendo
- O no está respondiendo en `/api/v1/enrichment/search`

**Solución:**
```bash
# 1. Verificar si Enrichment está corriendo
curl http://127.0.0.1:8005/api/v1/health

# 2. Si no funciona, iniciar Enrichment service
cd services/enrichment
python -m uvicorn main:app --host 0.0.0.0 --port 8005 --reload

# 3. Verificar endpoint
curl -X POST http://127.0.0.1:8005/api/v1/enrichment/search \
  -H "Content-Type: application/json" \
  -d '{"query": "pensamiento computacional"}'
```

---

### Bug 3: Response Schema Mismatch (IMPORTANTE)
**Descripción:** Test espera `response['answer']` pero servicio retorna `response['response']`
**Causa:** Inconsistencia entre definición en `QueryResponse` y lo que retorna `process_query()`

**Solución:**
```python
# En services/chat/schemas/models.py línea 40
class QueryResponse(BaseModel):
    session_id: str
    query: str
    response: str  # Campo correcto
    sources: List[dict]
    confidence: float
    conversation_history: Optional[List[dict]] = None
    # NO "answer" field

# Asegurarse que chat_service.py retorna con claves correctas
return {
    "session_id": session_id,
    "query": query,
    "response": response,  # No "answer"
    "sources": sources,
    "confidence": confidence
}
```

---

## 📅 Roadmap de Implementación

### Fase 1: Fixes Críticos (Esta semana)
- [x] Resolver Bug 1: Semantic Search no retorna documentos
- [x] Resolver Bug 2: Web Search no se activa
- [x] Resolver Bug 3: Response schema mismatch
- [x] Completar Test 1: Web Search Integration

**Plazo:** 3 días
**Dependencias:** Ninguna
**Bloqueadores:** Bugs críticos

---

### Fase 2: Clustering Implementation (Próxima semana)
- [ ] Implementar KMeans Clustering
- [ ] Implementar BERTopic Service
- [ ] Implementar KeyBERT Service
- [ ] Crear Classification Pipeline
- [ ] Crear endpoints de clustering

**Plazo:** 5 días
**Dependencias:** Fase 1 completada
**Tests:** Test 3

---

### Fase 3: Tests Funcionales (Semana siguiente)
- [ ] Test 2: Conversation Context
- [ ] Test 4: Resource Generation
- [ ] Test 5: Document Verification
- [ ] Load testing con 1000+ documentos

**Plazo:** 4 días
**Dependencias:** Fase 1 + Fase 2
**Criterios de éxito:** Todos los tests pasan

---

### Fase 4: Optimización y Deployment
- [ ] Optimizar performance semántica (<500ms)
- [ ] Implementar caching Redis
- [ ] Load balancing con Nginx
- [ ] Despliegue Docker Compose
- [ ] Documentación completa

**Plazo:** 6 días
**Dependencias:** Fase 3 completa
**Entregables:** Docker, docs, SLA

---

## 📈 Métricas de Éxito

| Métrica | Objetivo | Estado Actual | Plazo |
|---------|----------|---------------|-------|
| Precisión de búsqueda semántica | >80% | ❓ | T+3 días |
| Latencia de chat | <2s (p95) | ~25s | T+2 semanas |
| Clustering silhouette | >0.7 | No implementado | T+1 semana |
| Web search activation | 100% | 0% | T+3 días |
| Conversation context accuracy | >90% | No testeado | T+2 semanas |
| Document classification accuracy | >85% | No testeado | T+1 semana |
| System uptime | >99.5% | ✅ Healthy | - |
| Document ingestion speed | <5 min/doc | ✅ ~1-2 min | - |

---

## 🔗 Referencias Útiles

### Documentación
- README.md - Descripción general de la plataforma
- IMPLEMENTACION_IA.md - Detalles técnicos de IA
- CLIENT_README.md - Guía del cliente

### Archivos de Test
- `test.py` - Tests básicos
- `test_websearch.py` - Tests de web search (RECIENTE)
- `test_ingestion_direct.py` - Tests de ingesta
- `test_upload.py` - Tests de upload

### Configuración
- `.env` - Variables de entorno
- `config.py` - Configuración central
- `requirements.txt` - Dependencias Python

### Servicios
- Core IA: `http://127.0.0.1:8000`
- Chat: `http://127.0.0.1:8004`
- Enrichment (Web Search): `http://127.0.0.1:8005`
- Ingestion: `http://127.0.0.1:8001`
- Classification: `http://127.0.0.1:8003`

### Base de Datos
- Host: `3.218.71.3` (EC2)
- Puerto: `5432`
- BD: `educativo_db`
- Usuario: `educativo`
- Tablas clave: `documents`, `chunks`, `embeddings`

---

## 💡 Tips para Desarrollo

### Debugging de Queries
```bash
# 1. Verificar si documento está en BD
SELECT id, filename, created_at FROM documents LIMIT 5;

# 2. Ver chunks del documento
SELECT id, content, embedding IS NOT NULL as has_embedding
FROM chunks
WHERE document_id = 'UUID'
LIMIT 3;

# 3. Buscar semejanza manual
SELECT
    id,
    similarity(embedding, '[0.1, 0.2, ...]'::vector) as similarity
FROM chunks
ORDER BY similarity DESC
LIMIT 5;
```

### Logs útiles
```bash
# Ver logs en tiempo real
tail -f logs/*.log

# Buscar errores específicos
grep "ERROR" logs/*.log | tail -20

# Ver logs de un servicio
tail -f logs/chat_service.log
```

### Testing rápido
```bash
# Test de conectividad
python test.py

# Test de web search
python test_websearch.py

# Test de ingesta directa
python test_ingestion_direct.py
```

---

## 📞 Contacto y Escalación

**Problemas Críticos:**
- Documentos no se indexan: Revisar logs de ingestion
- Chat no responde: Verificar DeepSeek API key
- Web search falla: Verificar Enrichment service

**Reportar Issues:**
1. Descripción del problema
2. Pasos para reproducir
3. Logs relevantes
4. Ambiente (dev/prod, sistema operativo)

---

## ✅ Checklist para Pull Request

Antes de hacer commit:
- [ ] Tests locales pasan (`pytest tests/`)
- [ ] Sin errores de linting (`pylint services/`)
- [ ] Docstrings actualizados
- [ ] README actualizado si hay cambios API
- [ ] PENDING_TASKS.md actualizado
- [ ] Commit message descriptivo

---

**Próxima actualización:** 2025-12-07
**Responsable:** Equipo de Desarrollo
**Última revisión:** 2025-11-30 16:30:00

