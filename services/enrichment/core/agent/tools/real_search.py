"""
Herramientas de búsqueda REAL en DuckDuckGo (sin datos simulados).

Implementa búsquedas HTTP reales parseando HTML de DuckDuckGo.
"""

from typing import List, Dict, Any
from pydantic import BaseModel, Field
from duckduckgo_search import DDGS
from .base_tool import BaseTool, ToolInput


class SearchInput(ToolInput):
    """Parámetros de entrada para búsquedas."""
    query: str = Field(..., description="Consulta de búsqueda")
    language: str = Field(default="spanish", description="Idioma")
    limit: int = Field(default=10, description="Máximo de resultados")


class SearchResult(BaseModel):
    """Resultado de búsqueda."""
    title: str
    url: str
    snippet: str
    source: str = "duckduckgo"
    relevance_score: float = 0.85


class RealDuckDuckGoSearchTool(BaseTool):
    """Búsqueda REAL en DuckDuckGo (HTTP + parsing HTML)."""

    @property
    def name(self) -> str:
        return "search_duckduckgo"

    @property
    def description(self) -> str:
        return (
            "Busca recursos educativos en DuckDuckGo usando búsqueda HTTP real. "
            "Retorna resultados reales parseados desde DuckDuckGo HTML."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return SearchInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        query = kwargs.get("query", "")
        limit = kwargs.get("limit", 10)
        language = kwargs.get("language", "spanish")

        print(f"DEBUG: RealDuckDuckGoSearchTool._execute query='{query}', limit={limit}, language={language}")

        if not query:
            return {
                "success": False,
                "result": None,
                "error": "Query vacía",
                "metadata": {}
            }

        try:
            # Configurar región según idioma
            region = "es-es" if language in ["spanish", "es"] else "us-en"

            # Usar librería duckduckgo-search
            with DDGS() as ddgs:
                # Ejecutar búsqueda web
                print(f"DEBUG: Ejecutando ddgs.text(query='{query}', region='{region}', max_results={limit})")
                ddg_results = list(ddgs.text(query, region=region, max_results=limit))

                print(f"DEBUG: DDGS retornó {len(ddg_results)} resultados")

                # Convertir a nuestro formato
                results = []
                for result in ddg_results:
                    try:
                        results.append(
                            SearchResult(
                                title=result.get("title", ""),
                                url=result.get("href", ""),
                                snippet=result.get("body", "")[:200],
                                source="duckduckgo",
                                relevance_score=0.85
                            ).model_dump()
                        )
                    except Exception as e:
                        print(f"DEBUG: Error procesando resultado: {e}")
                        continue

                if not results:
                    return {
                        "success": False,
                        "result": [],
                        "error": "No se encontraron resultados",
                        "metadata": {"query": query}
                    }

                print(f"DEBUG: Retornando {len(results)} resultados válidos")
                return {
                    "success": True,
                    "result": results,
                    "error": None,
                    "metadata": {
                        "query": query,
                        "results_count": len(results),
                        "source": "duckduckgo_api"
                    }
                }

        except Exception as e:
            print(f"DEBUG: Exception en búsqueda: {type(e).__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "result": [],
                "error": f"Error en búsqueda: {str(e)}",
                "metadata": {"query": query}
            }


class RealParallelSearchTool(BaseTool):
    """Búsqueda paralela REAL usando DuckDuckGo real."""

    @property
    def name(self) -> str:
        return "parallel_search"

    @property
    def description(self) -> str:
        return "Ejecuta búsqueda paralela REAL en DuckDuckGo."

    @property
    def input_schema(self) -> type[ToolInput]:
        return SearchInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """Ejecuta búsqueda usando DuckDuckGo real."""
        print(f"DEBUG: RealParallelSearchTool._execute con kwargs={kwargs}")
        # Por ahora solo usa DuckDuckGo
        # En el futuro se pueden agregar más motores en paralelo
        ddg_tool = RealDuckDuckGoSearchTool()
        print(f"DEBUG: Ejecutando ddg_tool._execute...")
        result = await ddg_tool._execute(**kwargs)
        print(f"DEBUG: ddg_tool retornó success={result.get('success')}, count={len(result.get('result', []))}")
        return result
