# Instrucciones para GitHub Copilot

## Contexto del Proyecto

Estás desarrollando un Servicio de Enriquecimiento Web para una plataforma educativa inteligente. Este es un microservicio independiente que busca, evalúa y procesa recursos educativos desde internet.

## Stack Tecnológico

- FastAPI 0.104+
- LangChain v0.1+
- DeepSeek API (OpenAI-compatible)
- TCP directo para comunicación inter-microservicios
- Storage en memoria local
- Totalmente async con asyncio

## Reglas Críticas de Código

### 1. NO USAR EMOJIS EN COMENTARIOS
Todos los comentarios deben estar limpios de caracteres especiales, emojis o símbolos.

CORRECTO:
```python
# Valida que el documento sea PDF o DOCX válido
# Escanea de forma básica para detectar malware
```

INCORRECTO:
```python
# Valida que el documento sea PDF o DOCX válido
# Escanea de forma básica para detectar malware
```

### 2. ASYNC-FIRST
Todas las operaciones I/O deben ser asincrónicas.
```python
# CORRECTO
async def download_document(url: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        return response

# INCORRECTO
def download_document(url: str) -> dict:
    response = requests.get(url)
    return response
```

### 3. TYPE HINTS EN TODO
Todas las funciones deben tener type hints.
```python
# CORRECTO
async def calculate_score(
    domain: str,
    authority: str,
    recency: int,
    license: str
) -> int:
    score = 0
    score += evaluate_domain(domain)
    return score

# INCORRECTO
async def calculate_score(domain, authority, recency, license):
    score = 0
    score += evaluate_domain(domain)
    return score
```

### 4. ERROR HANDLING SIN LOGGER
Manejar errores explícitamente sin usar logger.
```python
# CORRECTO
try:
    document = await download_document(url)
    return {"status": "success", "document": document}
except requests.Timeout:
    return {"status": "failed", "error": "Download timeout"}
except requests.ConnectionError:
    return {"status": "failed", "error": "Connection refused"}
except Exception as e:
    return {"status": "failed", "error": str(e)}

# INCORRECTO
try:
    document = await download_document(url)
except Exception as e:
    logger.error(f"Error descargando documento: {e}")
```

### 5. FACTORY PATTERN PARA TOOLS Y MEMORY
Usar factory pattern para crear instancias.
```python
# CORRECTO
class MemoryFactory:
    @staticmethod
    def create_memory(memory_type: str, **kwargs) -> MemoryAdapter:
        mapping = {
            "buffer": "...buffer_memory.BufferMemory",
            "summary": "...summary_memory.SummaryMemory",
            "vector": "...vector_memory.VectorMemory",
        }
        class_path = mapping[memory_type]
        module_name, class_name = class_path.rsplit(".", 1)
        module = __import__(module_name, fromlist=[class_name])
        memory_class = getattr(module, class_name)
        return memory_class(**kwargs)
```

### 6. COMENTARIOS DESCRIPTIVOS Y CONCISOS
Comentarios claros en español, máximo 80 caracteres por línea.
```python
# CORRECTO
# Ejecuta búsquedas en paralelo en DuckDuckGo, SearXNG e ERIC
# Deduplica resultados por URL
# Retorna lista de candidatos ordenada por relevancia

# INCORRECTO
# busca
# filtra
# retorna
```

## Arquitectura de Capas

### Capa 1: API REST (FastAPI)
- Endpoints HTTP
- Validación de requests con Pydantic
- Manejo de respuestas
- Status codes apropiados (202 para async, 429 para rate limit)

### Capa 2: Middleware
- RateLimiterMiddleware (5 búsquedas/día, cooldown 5 min)
- Autenticación y autorización
- Validación de esquemas

### Capa 3: Services
- EnrichmentService (orquestador principal)
- SearchTools (búsquedas en motores)
- SourceEvaluator (scoring de confiabilidad 0-100)
- DocumentHandler (descarga y validación)
- ReingestionQueue (envío via TCP)

### Capa 4: Core IA
- Agent LangChain v0.1+ ReAct
- Tools con decorador tool
- Memory (Buffer, Summary, Vector, Hybrid)
- System Prompts
- DeepSeek API integration

## Especificaciones de DeepSeek Integration
```python
# DeepSeek es compatible con OpenAI
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    api_key=settings.DEEPSEEK_API_KEY,
    base_url="https://api.deepseek.com/v1",
    model_name="deepseek-chat",
    temperature=0.7,
    max_tokens=2000
)
```

## Scoring de Confiabilidad

Tabla de puntuación (total 100 puntos, umbral 60):

| Criterio | Puntos | Evaluación |
|----------|--------|-----------|
| Domain | 30 | .edu=30, .org=25, .gov=20, .com=5 |
| Authority | 20 | Institución=20, Universidad=20, Profesor=15, Anónimo=0 |
| Recency | 20 | menos 1 año=20, 1-2 años=15, 2-5 años=10, mayor 5=5 |
| License | 15 | Creative Commons o Open Access=15, Restrictivo=0 |
| Metrics | 15 | mayor 100 citas=15, 10-100=10, 1-10=5, ninguna=2 |

## Rate Limiting

- Máximo 5 búsquedas por usuario por día
- Cooldown de 5 minutos entre búsquedas
- Storage en memoria local (RateLimiterStore)
- Reset automático cada 24 horas

## TCP Communication

Formato de mensaje:
```
[4 bytes: longitud][JSON data]
```

Reintentos:
- Intento 1: esperar 1 segundo
- Intento 2: esperar 2 segundos
- Intento 3: esperar 4 segundos
- Si falla: registrar en ErrorLog

## Endpoints Requeridos
```
POST   /api/v1/enrichment/search-external
GET    /api/v1/enrichment/status/{job_id}
GET    /api/v1/enrichment/history/{user_id}
GET    /api/v1/health
```

## Herramientas a Implementar

Búsqueda:
- search_duckduckgo
- search_searxng
- search_eric
- parallel_search

Evaluación:
- evaluate_domain
- evaluate_authority
- evaluate_recency
- evaluate_license
- calculate_confidence_score

Documentos:
- validate_format
- scan_for_malicious
- download_document
- estimate_size

Reingesta:
- enqueue_for_reingestion
- send_via_tcp
- track_job

## Dependencias
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
pydantic==2.5.0
langchain==0.1.0
langchain-community==0.0.16
langchain-openai==0.1.0
openai==1.3.2
sentence-transformers==2.2.2
scikit-learn==1.3.2
httpx==0.25.1
beautifulsoup4==4.12.2
python-dotenv==1.0.0
```

## Convenciones de Nombres

- Funciones y variables: snake_case
- Clases: PascalCase
- Constantes: UPPER_CASE
- Métodos privados: _snake_case
- Parámetros de función: snake_case

## Estructura de Archivos
```
core/
├── agent/
│   ├── orchestrator.py
│   ├── tools/
│   │   ├── base_tool.py
│   │   ├── search_tools.py
│   │   ├── evaluation_tools.py
│   │   ├── document_tools.py
│   │   ├── ingestion_tools.py
│   │   └── tool_registry.py
│   ├── system_prompt/
│   │   ├── base_prompt.py
│   │   ├── prompt_templates.py
│   │   └── prompt_manager.py
│   └── memory/
│       ├── memory_adapter.py
│       ├── implementations/
│       ├── memory_factory.py
│       └── memory_manager.py
├── middleware/
│   ├── rate_limiter_middleware.py
│   └── middleware_config.py
├── tcp_client.py
└── langchain_config.py

services/
├── enrichment_service.py
├── search_tools.py
├── source_evaluator.py
├── document_handler.py
└── reingestion_queue.py

controllers/
└── enrichment_controller.py

routes/
└── enrichment_routes.py

config/
├── settings.py
└── langchain_config.py

storage/
├── job_tracker.py
├── rate_limiter_store.py
└── error_log.py

utils/
├── validators.py
├── tcp_serializer.py
└── error_handlers.py
```

## Cuando Generes Código

Cumple con:
1. Async-first: usar async def para I/O
2. Type hints: especificar tipos de entrada y salida
3. Documentación: docstrings en funciones públicas
4. Sin emojis: comentarios limpios
5. Error handling: try-except explícito
6. Modularidad: componentes independientes
7. Factory pattern: para tools y memory

## Cuando Revises Código

Verifica:
1. ¿Todas las funciones I/O son async?
2. ¿Todos tienen type hints?
3. ¿Hay comentarios claros sin emojis?
4. ¿El error handling es explícito?
5. ¿Sigue el patrón de capas (API/Middleware/Services/Core)?
6. ¿Las herramientas están registradas en ToolRegistry?
7. ¿Se usa LangChain v0.1+?

## NO Hacer

- No incluir tests
- No usar logger
- No usar emojis
- No usar síncronas para I/O
- No omitir type hints
- No crear archivos de configuración sin .env
- No mezclar responsabilidades en una clase
- No usar print() para debugging

## Hacer

- Usar async/await
- Usar type hints
- Usar factory pattern
- Usar interfaces abstractas
- Usar composición
- Usar valores por defecto en .env
- Usar docstrings descriptivos
- Usar nombres claros y descriptivos