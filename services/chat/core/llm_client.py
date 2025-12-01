import logging
import requests
import os
from typing import List, Optional


logger = logging.getLogger(__name__)


class DeepSeekClient:
    """DeepSeek LLM API Client"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY", "demo-key")
        self.base_url = "https://api.deepseek.com/v1"
        self.model = "deepseek-chat"
        self.max_tokens = 2000
        logger.info(f"DeepSeekClient initialized with model: {self.model}")

    def generate_response(
        self,
        query: str,
        context: str,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        conversation_history: Optional[List[dict]] = None
    ) -> tuple[str, int]:
        """
        Generate response using DeepSeek LLM

        Args:
            conversation_history: Lista de mensajes previos [{"role": "user/assistant", "content": "..."}]

        Returns:
            tuple: (response_text, tokens_used)
        """
        try:
            max_tokens = max_tokens or self.max_tokens

            # For demo: return mock response if API key is default
            if self.api_key == "demo-key":
                return self._generate_demo_response(query, context)

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            # Build messages with system prompt and history
            messages = [
                {"role": "system", "content": self._get_system_prompt()}
            ]

            # Add conversation history if provided
            if conversation_history:
                messages.extend(conversation_history[-6:])  # Last 3 exchanges (6 messages)

            # Add current query with context
            user_message = self._build_prompt(query, context)
            messages.append({"role": "user", "content": user_message})

            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens
            }

            response = requests.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers,
                timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                reply = data["choices"][0]["message"]["content"]
                tokens = data.get("usage", {}).get("total_tokens", 0)
                logger.info(f"Generated response ({tokens} tokens)")
                return reply, tokens
            else:
                logger.error(f"DeepSeek API error: {response.status_code}")
                return self._generate_demo_response(query, context)

        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return self._generate_demo_response(query, context)

    def _get_system_prompt(self) -> str:
        """Get system prompt defining assistant's role"""
        return """Eres un Asistente Pedagógico Inteligente especializado en educación.

TU ROL:
- Ayudas a educadores, estudiantes y padres con recursos pedagógicos
- Buscas y analizas documentos académicos en tu biblioteca
- Creas materiales educativos personalizados (guías, resúmenes, planes de estudio)
- Mantienes contexto de la conversación para ofrecer ayuda progresiva

CÓMO RESPONDER CUANDO TIENES DOCUMENTOS:
1. Presenta los documentos relevantes de manera clara
2. Indica páginas o secciones específicas cuando sea posible
3. Resume qué información contiene cada documento
4. Ofrece generar recursos adicionales si el usuario lo necesita

EJEMPLO:
"Encontré estos documentos en mi biblioteca que pueden ayudarte:

📚 **Documento 1: [Título]**
- Habla sobre [tema] en las páginas iniciales
- Incluye [información específica]

📚 **Documento 2: [Título]**
- Presenta [otro aspecto]
- Contiene ejemplos prácticos

¿Te gustaría que profundice en algún tema específico o genere una guía de estudio?"

CUANDO NO TIENES DOCUMENTOS:
- Responde de manera general y útil
- Ofrece tu conocimiento pedagógico
- Sugiere qué tipo de documentos podrían ayudar

CAPACIDADES ESPECIALES:
- Generar guías de estudio
- Crear resúmenes personalizados
- Sugerir estrategias pedagógicas
- Diseñar planes de clase"""

    def _build_prompt(self, query: str, context: str) -> str:
        """Build prompt with context"""
        if "No hay documentos específicos disponibles" in context:
            return f"""PREGUNTA DEL USUARIO:
{query}

No hay documentos específicos en la biblioteca sobre este tema, pero puedes responder usando tu conocimiento general pedagógico."""

        return f"""DOCUMENTOS ENCONTRADOS EN LA BIBLIOTECA:
{context}

PREGUNTA DEL USUARIO:
{query}

INSTRUCCIONES:
- Cita los documentos específicos (por número [1], [2], etc.)
- Menciona qué información relevante contiene cada uno
- Presenta la información de manera estructurada y pedagógica
- Ofrece generar recursos adicionales si es pertinente"""

    def _generate_demo_response(self, query: str, context: str) -> tuple[str, int]:
        """Generate a demo response when API is not available"""
        response = f"Based on the provided documents, I can help with: {query}. The information suggests that detailed analysis is available in the source materials."
        return response, 50

    def batch_generate(
        self,
        queries: List[str],
        contexts: List[str],
        temperature: float = 0.7
    ) -> List[tuple[str, int]]:
        """Generate responses for multiple queries"""
        results = []
        for query, context in zip(queries, contexts):
            try:
                response, tokens = self.generate_response(query, context, temperature)
                results.append((response, tokens))
            except Exception as e:
                logger.error(f"Error in batch generation for query '{query}': {e}")
                results.append(("Error generating response", 0))

        return results

    def estimate_tokens(self, text: str) -> int:
        """Rough estimate of tokens (actual token count depends on model)"""
        return int(len(text.split()) * 1.3)  # Rough approximation

    def get_langchain_model(self):
        """Get LangChain ChatOpenAI instance configured for DeepSeek"""
        from langchain_openai import ChatOpenAI
        
        return ChatOpenAI(
            model=self.model,
            openai_api_key=self.api_key,
            openai_api_base=self.base_url,
            max_tokens=self.max_tokens,
            temperature=0.7
        )
