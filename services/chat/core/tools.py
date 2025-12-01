import logging
import os
import httpx
import json
from typing import Optional, List, Dict, Any
from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from .semantic_search import SemanticSearch

logger = logging.getLogger(__name__)

class SearchKnowledgeBaseTool(BaseTool):
    name: str = "search_knowledge_base"
    description: str = "Usa esta herramienta para buscar información en los documentos subidos por el usuario. Úsala SIEMPRE primero antes de buscar en la web."
    semantic_search: SemanticSearch = Field(exclude=True)

    def _run(self, query: str) -> str:
        try:
            results = self.semantic_search.search_similar(query, top_k=5, threshold=0.4)
            if not results:
                return "No se encontraron documentos relevantes en la base de conocimientos."
            
            context = ""
            for i, doc in enumerate(results, 1):
                metadata = doc.metadata or {}
                filename = metadata.get('filename', 'Desconocido')
                context += f"[{i}] Documento: {filename}\nContenido: {doc.content}\n\n"
            
            return context
        except Exception as e:
            return f"Error buscando en la base de conocimientos: {str(e)}"

    async def _arun(self, query: str) -> str:
        # For now, synchronous search is fine as it uses DB connection
        return self._run(query)

class WebSearchTool(BaseTool):
    name: str = "web_search"
    description: str = "Usa esta herramienta para buscar información en internet cuando no encuentres suficiente información en la base de conocimientos. Es útil para temas de actualidad o conceptos generales."
    enrichment_url: str = Field(default_factory=lambda: f"http://{os.getenv('ENRICHMENT_HOST', '127.0.0.1')}:{os.getenv('ENRICHMENT_PORT', '8005')}")

    def _run(self, query: str) -> str:
        raise NotImplementedError("Use async version _arun")

    async def _arun(self, query: str) -> str:
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                # Primero intenta búsqueda normal
                response = await client.post(
                    f"{self.enrichment_url}/search",
                    json={"query": query}
                )

                if response.status_code == 200:
                    data = response.json()

                    # Verificar si hay error de cooldown
                    if "error" in data and "Cooldown" in data["error"]:
                        # Intenta búsqueda en caché sin cooldown
                        import json
                        cache_response = await client.post(
                            f"{self.enrichment_url}/search",
                            json={"query": query, "use_cache_only": True}
                        )

                        if cache_response.status_code == 200:
                            cache_data = cache_response.json()
                            if "results" in cache_data and cache_data["results"]:
                                results_text = f"Búsqueda en caché para '{query}' (hay cooldown activo, espera 5 minutos para búsqueda web completa):\n\n"
                                for item in cache_data["results"][:3]:
                                    title = item.get("title", "Sin título")
                                    snippet = item.get("snippet", "Sin descripción")
                                    link = item.get("link", "")
                                    results_text += f"- {title}: {snippet} ({link})\n"
                                return results_text

                        # Si no hay resultados en caché, informar al usuario
                        return f"⏳ Búsqueda web en cooldown (espera 5 minutos). Sin resultados en caché disponibles. Basaré mi respuesta en conocimiento disponible."

                    # Formato normal de resultados
                    results_text = f"Resultados de búsqueda web para '{query}':\n\n"

                    if "results" in data:
                        for item in data["results"][:3]: # Limit to top 3
                            title = item.get("title", "Sin título")
                            snippet = item.get("snippet", "Sin descripción")
                            link = item.get("link", "")
                            results_text += f"- {title}: {snippet} ({link})\n"
                    elif "pdf_urls" in data:
                         results_text += f"Se encontraron {len(data['pdf_urls'])} PDFs relacionados y se han enviado a procesar.\n"
                    else:
                        results_text += str(data)

                    return results_text
                else:
                    return f"Error en búsqueda web: HTTP {response.status_code}"
        except Exception as e:
            return f"Error conectando con servicio de búsqueda: {str(e)}"

class GenerateMaterialTool(BaseTool):
    name: str = "generate_material"
    description: str = "Usa esta herramienta para crear guías de estudio o planes de clase. Input debe ser un JSON string con 'type' (study_guide o lesson_plan) y 'topic'."
    generation_url: str = Field(default_factory=lambda: f"http://{os.getenv('GENERATION_HOST', '127.0.0.1')}:{os.getenv('GENERATION_PORT', '8006')}")

    def _run(self, query: str) -> str:
        raise NotImplementedError("Use async version _arun")

    async def _arun(self, query: str) -> str:
        try:
            # Parse query to extract parameters
            # Expected format: "type: study_guide, topic: ..." or JSON
            # Simple parsing logic or expect JSON
            
            generation_type = "study_guide"
            topic = query
            
            if "lesson_plan" in query.lower() or "plan de clase" in query.lower():
                generation_type = "lesson_plan"
            
            endpoint = "/study-guide" if generation_type == "study_guide" else "/lesson-plan"
            
            payload = {
                "topic": topic,
                "level": "university", # Default
                "language": "es"
            }

            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.generation_url}{endpoint}",
                    json=payload
                )
                
                if response.status_code == 200:
                    data = response.json()
                    job_id = data.get("job_id")
                    return f"Solicitud de generación iniciada. Job ID: {job_id}. Dile al usuario que su material se está generando y estará listo pronto."
                else:
                    return f"Error solicitando generación: HTTP {response.status_code}"
        except Exception as e:
            return f"Error conectando con servicio de generación: {str(e)}"
