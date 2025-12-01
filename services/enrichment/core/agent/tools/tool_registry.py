"""
Registro central de herramientas del agente.

Factory pattern para crear instancias de herramientas y registrarlas
en formato compatible con LangChain v0.1+.

Centraliza todas las herramientas disponibles para el agente.
"""

from typing import List, Dict, Optional
from .base_tool import BaseTool

# Importar herramientas de busqueda
from .search_tools import (
    DuckDuckGoSearchTool,
    SearXNGSearchTool,
    ERICSearchTool,
    ParallelSearchTool,
)
from .real_search import RealDuckDuckGoSearchTool, RealParallelSearchTool

# Importar herramientas de evaluacion
from .evaluation_tools import (
    DomainEvaluatorTool,
    AuthorityEvaluatorTool,
    RecencyEvaluatorTool,
    LicenseEvaluatorTool,
    MetricsEvaluatorTool,
    ConfidenceScoringTool,
)

# Importar herramientas de documentos
from .document_tools import (
    DocumentDownloaderTool,
    DocumentValidatorTool,
    MalwareScannerTool,
    FileSizeEstimatorTool,
)

# Importar herramientas de reingesta
from .ingestion_tools import (
    ReingestionEnqueuerTool,
    TCPSenderTool,
    JobTrackerTool,
)


class ToolRegistry:
    """
    Registro centralizado de todas las herramientas del agente.

    Categorias:
    1. Busqueda (4 herramientas)
    2. Evaluacion (6 herramientas)
    3. Documentos (4 herramientas)
    4. Reingesta (3 herramientas)

    Total: 17 herramientas
    """

    TOOLS_CATALOG = {
        "search": {
            "search_duckduckgo": RealDuckDuckGoSearchTool,  # REAL search
            "search_searxng": SearXNGSearchTool,
            "search_eric": ERICSearchTool,
            "parallel_search": RealParallelSearchTool,  # REAL parallel search
        },
        "evaluation": {
            "evaluate_domain": DomainEvaluatorTool,
            "evaluate_authority": AuthorityEvaluatorTool,
            "evaluate_recency": RecencyEvaluatorTool,
            "evaluate_license": LicenseEvaluatorTool,
            "evaluate_metrics": MetricsEvaluatorTool,
            "calculate_confidence_score": ConfidenceScoringTool,
        },
        "documents": {
            "download_document": DocumentDownloaderTool,
            "validate_format": DocumentValidatorTool,
            "scan_for_malicious": MalwareScannerTool,
            "estimate_size": FileSizeEstimatorTool,
        },
        "ingestion": {
            "enqueue_for_reingestion": ReingestionEnqueuerTool,
            "send_via_tcp": TCPSenderTool,
            "track_job": JobTrackerTool,
        },
    }

    def __init__(self):
        """Inicializa el registro de herramientas."""
        self.tools: Dict[str, BaseTool] = {}
        self.tools_by_category: Dict[str, List[str]] = {
            category: [] for category in self.TOOLS_CATALOG.keys()
        }
        self._load_all_tools()

    def _load_all_tools(self) -> None:
        """Instancia todas las herramientas y las registra."""
        for category, tools_dict in self.TOOLS_CATALOG.items():
            for tool_name, tool_class in tools_dict.items():
                try:
                    instance = tool_class()
                    self.tools[tool_name] = instance
                    self.tools_by_category[category].append(tool_name)
                except Exception as e:
                    print(f"Error cargando herramienta {tool_name}: {e}")

    def get_tool(self, tool_name: str) -> Optional[BaseTool]:
        """Devuelve una herramienta por nombre."""
        return self.tools.get(tool_name)

    def get_all_tools(self) -> List[BaseTool]:
        """Devuelve todas las herramientas registradas."""
        return list(self.tools.values())

    def get_tools_by_category(self, category: str) -> List[BaseTool]:
        """Devuelve herramientas de una categoria."""
        names = self.tools_by_category.get(category, [])
        return [self.tools[n] for n in names if n in self.tools]

    def get_tools_for_agent(self) -> List[BaseTool]:
        """Devuelve herramientas en formato usable por LangChain."""
        return self.get_all_tools()

    def get_tools_subset(self, tool_names: List[str]) -> List[BaseTool]:
        """Devuelve solo las herramientas requeridas."""
        output = []
        for name in tool_names:
            if name in self.tools:
                output.append(self.tools[name])
        return output

    def list_all_tools(self) -> Dict[str, Dict]:
        """Devuelve informacion detallada de todas las herramientas."""
        output = {}
        for category, names in self.tools_by_category.items():
            for name in names:
                tool = self.tools.get(name)
                if tool:
                    output[name] = {
                        "name": tool.name,
                        "description": tool.description,
                        "category": category,
                        "input_schema": tool.input_schema.__name__,
                    }
        return output

    def print_tools_summary(self) -> None:
        """Imprime un resumen formateado de todas las herramientas."""
        print("\n" + "=" * 80)
        print("HERRAMIENTAS DISPONIBLES DEL AGENTE")
        print("=" * 80)

        for category, names in self.tools_by_category.items():
            print(f"\n{category.upper()} ({len(names)} herramientas):")
            print("-" * 80)
            for name in names:
                tool = self.tools.get(name)
                if tool:
                    print(f"  {tool.name}")
                    print(f"    {tool.description}\n")

        print("=" * 80)
        print(f"TOTAL: {len(self.tools)} herramientas disponibles")
        print("=" * 80 + "\n")


# Singleton global
_registry: Optional[ToolRegistry] = None


def get_registry() -> ToolRegistry:
    """Devuelve instancia global (singleton)."""
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry


def get_all_tools() -> List[BaseTool]:
    """Acceso rapido a todas las herramientas."""
    return get_registry().get_all_tools()


def get_tool(name: str) -> Optional[BaseTool]:
    """Acceso rapido a una herramienta especifica."""
    return get_registry().get_tool(name)


def list_available_tools() -> Dict[str, Dict]:
    """Lista toda la informacion disponible de herramientas."""
    return get_registry().list_all_tools()
