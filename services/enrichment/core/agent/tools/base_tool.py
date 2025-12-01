"""
Clase base para herramientas del agente LangChain v0.1+.

Define la interfaz que todas las herramientas deben implementar.
Usa el sistema de @tool decorator de LangChain v0.1+ con Pydantic.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class ToolInput(BaseModel):
    """Clase base para esquemas de entrada de herramientas."""

    class Config:
        extra = "allow"


class BaseTool(ABC):
    """
    Clase base abstracta para herramientas del agente.

    Todas las herramientas deben heredar de esta clase e implementar:
    - name: identificador unico de la herramienta
    - description: descripcion de la funcion
    - input_schema: esquema Pydantic de parametros de entrada
    - _execute(): logica de ejecucion de la herramienta

    Compatible con agentes ReAct de LangChain v0.1+.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Nombre unico de la herramienta.

        Ejemplo:
            "search_duckduckgo", "evaluate_domain"

        Returns:
            Nombre string sin espacios, snake_case.
        """
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """
        Descripcion clara de la herramienta.

        Esta descripcion se pasa al modelo del agente para decidir
        cuando usar la herramienta.

        Returns:
            Texto legible para humanos.
        """
        pass

    @property
    @abstractmethod
    def input_schema(self) -> type[ToolInput]:
        """
        Esquema Pydantic que define los parametros que acepta la herramienta.

        Ejemplo:
        class SearchInput(ToolInput):
            query: str = Field(..., description="Consulta de busqueda")

        Returns:
            Clase Pydantic que define parametros.
        """
        pass

    @abstractmethod
    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Ejecuta la logica principal de la herramienta.

        Debe ser async para soportar I/O.

        Returns:
            {
                "success": bool,
                "result": Any,
                "error": Optional[str],
                "metadata": dict
            }
        """
        pass

    async def execute(self, **kwargs) -> Dict[str, Any]:
        """
        Ejecuta la herramienta con validacion de entrada y manejo de errores.

        Args:
            **kwargs: Parametros del usuario validados por Pydantic.

        Returns:
            Diccionario con resultado o error.
        """
        try:
            schema = self.input_schema

            # Validar parametros
            try:
                validated_input = schema(**kwargs)
            except Exception as validation_error:
                return {
                    "success": False,
                    "result": None,
                    "error": f"Error validando parametros: {validation_error}",
                    "metadata": {"validation_failed": True},
                }

            # Ejecutar logica
            result = await self._execute(**validated_input.dict())
            return result

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error ejecutando herramienta {self.name}: {str(e)}",
                "metadata": {"exception": type(e).__name__},
            }

    def to_langchain_tool(self):
        """
        Convierte esta herramienta a una herramienta LangChain v0.1+.

        Esto permite que un agente ReAct pueda usarla.
        """
        from langchain.tools import tool

        @tool(args_schema=self.input_schema)
        async def tool_wrapper(**kwargs) -> str:
            result = await self.execute(**kwargs)
            if result["success"]:
                return str(result["result"])
            else:
                return f"Error: {result['error']}"

        tool_wrapper.__name__ = self.name
        tool_wrapper.__doc__ = self.description

        return tool_wrapper


class SyncToolWrapper(BaseTool):
    """
    Permite envolver herramientas sincronas como herramientas async.

    Util si una libreria solo expone funciones tradicionales.
    """

    def __init__(self, sync_func, tool_name: str, tool_description: str):
        self._sync_func = sync_func
        self._name = tool_name
        self._description = tool_description

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def input_schema(self) -> type[ToolInput]:
        class GenericInput(ToolInput):
            """Aceptar parametros genericos."""
            pass
        return GenericInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        result = self._sync_func(**kwargs)
        return {
            "success": True,
            "result": result,
            "error": None,
            "metadata": {},
        }
