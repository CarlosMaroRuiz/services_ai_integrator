import requests
import json
import os
import re
from services.generation.schemas import GenerationRequest, GenerationType
from config import ServicesConfig

class ContentGenerator:
    def __init__(self):
        self.chat_service_url = f"http://{ServicesConfig.CHAT['host']}:{ServicesConfig.CHAT['port']}/api/v1/chat"
        # Try to import DeepSeek client from chat service
        try:
            import sys
            from pathlib import Path
            root_dir = str(Path(__file__).parent.parent.parent.parent)
            if root_dir not in sys.path:
                sys.path.insert(0, root_dir)
            from services.chat.core.llm_client import DeepSeekClient
            self.llm_client = DeepSeekClient()
            self.use_direct_llm = True
        except Exception as e:
            print(f"Warning: Could not import DeepSeek client, falling back to Chat Service: {e}")
            self.llm_client = None
            self.use_direct_llm = False

    async def generate_content(self, request: GenerationRequest, type: GenerationType) -> dict:
        # 1. Search for relevant resources via Chat Service
        resources = self._search_resources(request.topic)
        
        # 2. Build context from resources
        context = self._build_context_from_resources(resources)
        
        # 3. Build prompt
        prompt = self._build_prompt(request, type, context)
        
        # 4. Call LLM to get the content
        response_content = self._call_llm(prompt)
        
        # 5. Parse the response - try to extract JSON from the response
        content_data = self._parse_response(response_content, request, type, resources)
            
        return content_data

    def _search_resources(self, topic: str) -> list:
        """Search for relevant educational resources via Chat Service"""
        try:
            response = requests.post(
                f"{self.chat_service_url}/query",
                json={
                    "session_id": "system_generation_" + str(os.getpid()),
                    "query": f"Busca recursos educativos sobre: {topic}",
                    "top_k": 5,
                    "threshold": 0.5
                },
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("sources", [])
            return []
        except Exception as e:
            print(f"Error searching resources: {e}")
            return []

    def _build_context_from_resources(self, resources: list) -> str:
        """Build context string from resources"""
        if not resources:
            return "No hay recursos disponibles en la base de datos. Genera el contenido basándote en tu conocimiento general."
        
        context_parts = []
        for idx, r in enumerate(resources[:3], 1):  # Use top 3 resources
            content = r.get('content', '')[:300]  # First 300 chars
            source = r.get('document_name', f'Documento {idx}')
            context_parts.append(f"Recurso {idx} ({source}):\n{content}...")
        
        return "\n\n".join(context_parts)

    def _build_prompt(self, request: GenerationRequest, type: GenerationType, context: str) -> str:
        """Build detailed prompt for LLM based on generation type"""
        
        additional_instructions = request.additional_instructions or ""
        
        if type == GenerationType.STUDY_GUIDE:
            return f"""Eres un asistente pedagógico experto. Genera una guía de estudio completa y detallada.

TEMA: {request.topic}
NIVEL EDUCATIVO: {request.level}
INSTRUCCIONES ADICIONALES: {additional_instructions}

RECURSOS DISPONIBLES:
{context}

TAREA: Crea una guía de estudio estructurada con las siguientes secciones:

1. **Título**: Título descriptivo de la guía
2. **Objetivos de Aprendizaje**: Lista de 3-5 objetivos claros y medibles
3. **Conceptos Clave**: Lista de los conceptos principales a dominar
4. **Resumen de Contenido**: Explicación detallada del tema (mínimo 3 párrafos)
5. **Preguntas de Repaso**: Lista de 5-8 preguntas para evaluar comprensión
6. **Referencias**: Lista de fuentes utilizadas

FORMATO DE SALIDA (JSON):
{{
  "title": "Título de la guía",
  "objectives": ["Objetivo 1", "Objetivo 2", "Objetivo 3"],
  "concepts": ["Concepto 1", "Concepto 2", "Concepto 3"],
  "content": "Contenido detallado del resumen...",
  "questions": ["Pregunta 1?", "Pregunta 2?"],
  "references": ["Referencia 1", "Referencia 2"]
}}

Genera el contenido en español, usando un lenguaje apropiado para el nivel educativo especificado."""

        elif type == GenerationType.LESSON_PLAN:
            duration = request.duration_hours or 1
            return f"""Eres un asistente pedagógico experto. Genera un plan de clase completo y estructurado.

TEMA: {request.topic}
NIVEL EDUCATIVO: {request.level}
DURACIÓN: {duration} hora(s)
INSTRUCCIONES ADICIONALES: {additional_instructions}

RECURSOS DISPONIBLES:
{context}

TAREA: Crea un plan de clase estructurado con las siguientes secciones:

1. **Título**: Título descriptivo del plan de clase
2. **Objetivos**: Lista de 3-5 objetivos de aprendizaje específicos
3. **Materiales**: Lista de materiales y recursos necesarios
4. **Estructura de la Clase**: Desglose temporal de la clase:
   - Inicio (10-15 minutos): Activación de conocimientos previos
   - Desarrollo (60-70% del tiempo): Actividades principales
   - Cierre (10-15 minutos): Síntesis y reflexión
5. **Actividades**: Descripción detallada de 3-5 actividades
6. **Evaluación**: Método y criterios de evaluación

FORMATO DE SALIDA (JSON):
{{
  "title": "Título del plan de clase",
  "objectives": ["Objetivo 1", "Objetivo 2", "Objetivo 3"],
  "materials": ["Material 1", "Material 2"],
  "structure": {{
    "inicio": "Descripción de actividades de inicio (10 min)",
    "desarrollo": "Descripción de actividades de desarrollo (40 min)",
    "cierre": "Descripción de actividades de cierre (10 min)"
  }},
  "activities": ["Actividad 1: ...", "Actividad 2: ..."],
  "evaluation": "Descripción del método de evaluación"
}}

Genera el contenido en español, siendo específico con los tiempos y adaptando al nivel educativo."""
        
        return ""

    def _call_llm(self, prompt: str) -> str:
        """Call LLM (either directly or via Chat Service)"""
        if self.use_direct_llm and self.llm_client:
            try:
                # Use direct DeepSeek client for better quality
                response, tokens = self.llm_client.generate_response(
                    query=prompt,
                    context="",  # No retrieval context needed for generation
                    max_tokens=2000,
                    temperature=0.7
                )
                print(f"[ContentGenerator] Generated {tokens} tokens via DeepSeek")
                return response
            except Exception as e:
                print(f"Error using direct LLM client, falling back to Chat Service: {e}")
                self.use_direct_llm = False
        
        # Fallback to Chat Service
        try:
            response = requests.post(
                f"{self.chat_service_url}/query",
                json={
                    "session_id": "system_generation_" + str(os.getpid()),
                    "query": prompt,
                    "top_k": 0,  # No retrieval needed
                    "threshold": 0.0
                },
                timeout=30
            )
            if response.status_code == 200:
                return response.json().get("response", "")
            return "Error: No se pudo generar contenido."
        except Exception as e:
            print(f"Error calling LLM via Chat Service: {e}")
            return "Error: No se pudo generar contenido."

    def _parse_response(self, response_content: str, request: GenerationRequest, type: GenerationType, resources: list) -> dict:
        """Parse LLM response and extract JSON or create structured data"""
        
        # Try to extract JSON from the response
        json_match = re.search(r'\{[\s\S]*\}', response_content)
        
        if json_match:
            try:
                content_data = json.loads(json_match.group())
                # Validate structure
                if isinstance(content_data, dict) and "title" in content_data:
                    return content_data
            except json.JSONDecodeError:
                pass
        
        # Fallback: Create structured data from plain text
        print("[ContentGenerator] JSON parsing failed, creating structured fallback")
        
        if type == GenerationType.STUDY_GUIDE:
            return {
                "title": f"Guía de Estudio: {request.topic}",
                "objectives": [
                    f"Comprender los conceptos fundamentales de {request.topic}",
                    f"Aplicar conocimientos de {request.topic} en situaciones prácticas",
                    f"Analizar y reflexionar sobre {request.topic}"
                ],
                "concepts": self._extract_concepts(response_content),
                "content": response_content,
                "questions": self._extract_questions(response_content),
                "references": [r.get('document_name', 'Recurso') for r in resources[:5]]
            }
        else:  # LESSON_PLAN
            return {
                "title": f"Plan de Clase: {request.topic}",
                "objectives": [
                    f"Los estudiantes comprenderán {request.topic}",
                    f"Los estudiantes aplicarán conceptos de {request.topic}",
                    f"Los estudiantes reflexionarán sobre {request.topic}"
                ],
                "materials": ["Pizarrón", "Marcadores", "Material didáctico"],
                "structure": {
                    "inicio": "Activación de conocimientos previos mediante preguntas (10 min)",
                    "desarrollo": f"Explicación y actividades sobre {request.topic} (40 min)",
                    "cierre": "Síntesis y reflexión grupal (10 min)"
                },
                "activities": self._extract_activities(response_content),
                "evaluation": "Evaluación formativa mediante participación y ejercicios"
            }

    def _extract_concepts(self, text: str) -> list:
        """Extract key concepts from text"""
        # Simple heuristic: look for lines starting with - or numbers
        concepts = []
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('-') or line.startswith('•'):
                concepts.append(line.lstrip('- •').strip())
            elif len(concepts) < 5 and len(line) > 10 and len(line) < 100:
                concepts.append(line)
        return concepts[:8] if concepts else ["Concepto 1", "Concepto 2", "Concepto 3"]

    def _extract_questions(self, text: str) -> list:
        """Extract questions from text"""
        questions = []
        lines = text.split('\n')
        for line in lines:
            if '?' in line:
                questions.append(line.strip())
        return questions[:8] if questions else [
            "¿Cuáles son los conceptos principales?",
            "¿Cómo se aplica este conocimiento?",
            "¿Qué ejemplos ilustran mejor este tema?"
        ]

    def _extract_activities(self, text: str) -> list:
        """Extract activities from text"""
        activities = []
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if line.startswith('-') or line.startswith('•') or line.startswith('Actividad'):
                activities.append(line.lstrip('- •').strip())
        return activities[:5] if activities else [
            "Actividad 1: Lectura y análisis de material",
            "Actividad 2: Discusión en grupos pequeños",
            "Actividad 3: Ejercicios prácticos"
        ]
