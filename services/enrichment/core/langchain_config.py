"""
Configuración central de LangChain con DeepSeek API.

Implementa un agente que usa DeepSeek para procesamiento de lenguaje natural
sin depender de APIs específicas que varíen entre versiones de LangChain.
"""

from typing import Optional, List, Dict, Any
from langchain_openai import ChatOpenAI
import asyncio
from pydantic_settings import BaseSettings
from .agent.tool_executor import ToolExecutor
from .tool_based_agent import ToolBasedAgent

# Importar tipos de mensajes - compatibles con la versión instalada
try:
    from langchain.messages import HumanMessage, AIMessage, SystemMessage
except ImportError:
    # Fallback para versiones antiguas de LangChain
    from langchain.schema import HumanMessage, AIMessage, SystemMessage


class LangChainSettings(BaseSettings):
    """Configuración de LangChain desde variables de entorno."""

    deepseek_api_key: str
    deepseek_api_base: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"
    llm_temperature: float = 0.7
    llm_max_tokens: int = 2000
    agent_max_iterations: int = 10
    agent_timeout_seconds: int = 60
    langchain_verbose: bool = False

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


class SimpleDeepSeekAgent:
    """
    Agente simple que usa DeepSeek para procesamiento de lenguaje natural.

    No depende de APIs complejas de LangChain, sino que utiliza directamente
    ChatOpenAI con DeepSeek como modelo de lenguaje.
    """

    def __init__(self, llm: ChatOpenAI, tools: List[Any], system_prompt: str):
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.tool_executor = ToolExecutor(tools)  # Ejecutor de herramientas

    async def invoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecuta el agente con el input proporcionado.

        Args:
            input_data: Diccionario con "messages" que contiene la conversación

        Returns:
            Resultado con los mensajes finales
        """
        messages = input_data.get("messages", [])

        if not messages:
            return {"messages": []}

        # Construir lista de mensajes para LangChain
        langchain_messages = [SystemMessage(content=self.system_prompt)]

        for msg in messages:
            if isinstance(msg, dict):
                content = msg.get('content', '')
                role = msg.get('role', 'user')
                if role == 'user':
                    langchain_messages.append(HumanMessage(content=content))
                elif role == 'assistant':
                    langchain_messages.append(AIMessage(content=content))
            else:
                langchain_messages.append(msg)

        # Llamar a DeepSeek a través de ChatOpenAI
        try:
            response = await asyncio.to_thread(
                self.llm.invoke,
                langchain_messages
            )

            # Retornar los mensajes incluyendo la respuesta
            final_messages = langchain_messages + [response]

            return {"messages": final_messages}

        except Exception as e:
            error_msg = AIMessage(content=f"Error en el agente: {str(e)}")
            return {"messages": langchain_messages + [error_msg]}


class LangChainOrchestrator:
    """
    Orquestador principal que coordina LangChain + DeepSeek + herramientas personalizadas.
    """

    def __init__(self, settings: Optional[LangChainSettings] = None):
        self.settings = settings or LangChainSettings()
        self.llm: Optional[ChatOpenAI] = None
        self.agent = None
        self.tools: List[Any] = []
        self.is_initialized = False

    async def initialize(self) -> None:
        """Inicializa el LLM y el entorno de agente."""
        try:
            await self._configure_llm()
            self.is_initialized = True
        except Exception as e:
            raise RuntimeError(f"Error inicializando LangChain: {str(e)}")

    async def _configure_llm(self) -> None:
        """Configura DeepSeek usando API compatible con OpenAI."""
        self.llm = ChatOpenAI(
            api_key=self.settings.deepseek_api_key,
            base_url=self.settings.deepseek_api_base,
            model=self.settings.deepseek_model,
            temperature=self.settings.llm_temperature,
            max_tokens=self.settings.llm_max_tokens,
            timeout=self.settings.agent_timeout_seconds,
            request_timeout=self.settings.agent_timeout_seconds,
        )

    def register_tools(self, tools: List[Any]) -> None:
        """Registra herramientas disponible para el agente."""
        self.tools = tools

    async def create_agent(
        self,
        system_prompt: str,
        tools: Optional[List[Any]] = None
    ) -> SimpleDeepSeekAgent:
        """
        Crea un agente que usa DeepSeek.

        Args:
            system_prompt: El prompt del sistema para el agente
            tools: Lista de herramientas disponibles

        Returns:
            SimpleDeepSeekAgent listo para usar
        """

        if not self.is_initialized:
            await self.initialize()

        tools = tools or self.tools

        if not tools:
            raise ValueError("No hay herramientas registradas para el agente.")

        try:
            # Crear agente que ejecuta herramientas REALES
            agent = ToolBasedAgent(tools=tools)

            self.agent = agent


            return agent

        except Exception as e:
            raise RuntimeError(f"Error creando agente: {str(e)}")

    def get_executor(self) -> Optional[SimpleDeepSeekAgent]:
        """Obtiene el agente."""
        return self.agent

    async def run_agent(
        self,
        query: str,
        executor: Optional[SimpleDeepSeekAgent] = None
    ) -> Dict[str, Any]:
        """
        Ejecuta el agente.

        Args:
            query: Input del agente
            executor: Agente personalizado (opcional)

        Returns:
            Resultado de la ejecución
        """
        agent_to_use = executor or self.agent

        if not agent_to_use:
            raise RuntimeError("Agente no inicializado")

        try:
            result = await agent_to_use.invoke(
                {"messages": [{"role": "user", "content": query}]}
            )

            # Extraer el último mensaje de la respuesta
            messages = result.get("messages", [])
            output = ""

            if messages:
                last_message = messages[-1]
                if hasattr(last_message, 'content'):
                    output = last_message.content
                else:
                    output = str(last_message)

            # Si el agente retornó tool_result, incluirlo
            tool_result = result.get("tool_result", {})

            return {
                "success": tool_result.get("success", True) if tool_result else True,
                "output": output,
                "error": tool_result.get("error") if tool_result else None,
                "full_result": result,
                "tool_result": tool_result,
            }
        except Exception as e:
            print(f"DEBUG: Excepción en run_agent: {type(e).__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "output": "",
                "error": str(e),
                "full_result": None,
            }

    async def save_agent_state(self, filepath: str) -> None:
        """Guarda el estado del agente en disco."""
        import json
        from pathlib import Path

        state = {
            "agent_initialized": self.is_initialized,
            "settings": {
                "deepseek_model": self.settings.deepseek_model,
                "llm_temperature": self.settings.llm_temperature,
                "llm_max_tokens": self.settings.llm_max_tokens,
                "agent_max_iterations": self.settings.agent_max_iterations,
            }
        }

        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
        Path(filepath).write_text(json.dumps(state, indent=2))

    async def load_agent_state(self, filepath: str) -> None:
        """Carga el estado del agente desde disco."""
        import json
        from pathlib import Path

        if Path(filepath).exists():
            state = json.loads(Path(filepath).read_text())
            # Aquí se podría restaurar estado específico si es necesario


_orchestrator: Optional[LangChainOrchestrator] = None


async def get_orchestrator() -> LangChainOrchestrator:
    """
    Obtiene la instancia global del orquestador (singleton).

    Returns:
        LangChainOrchestrator inicializado
    """
    global _orchestrator

    if _orchestrator is None:
        _orchestrator = LangChainOrchestrator()
        await _orchestrator.initialize()

    return _orchestrator
