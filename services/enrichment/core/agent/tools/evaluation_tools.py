"""
Herramientas para evaluar confiabilidad de fuentes educativas.

Implementa el sistema de scoring (0-100) basado en:
- Dominio (.edu, .org, .gov, etc)
- Autoridad (instituci�n, universidad, profesor)
- Recencia (antig�edad del documento)
- Licencia (Creative Commons, Open Access)
- M�tricas (citas, popularidad)
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
from urllib.parse import urlparse
from datetime import datetime, timedelta
from .base_tool import BaseTool, ToolInput


class SourceInput(ToolInput):
  

    url: str = Field(..., description="URL del recurso a evaluar")
    title: str = Field(..., description="T�tulo del recurso")
    snippet: str = Field(..., description="Fragmento de contenido")
    publication_date: Optional[str] = Field(None, description="Fecha de publicaci�n (YYYY-MM-DD)")
    author: Optional[str] = Field(None, description="Autor o instituci�n")
    citations: Optional[int] = Field(None, description="N�mero de citas")


class ScoreCriteriaInput(ToolInput):
    """Par�metros para calcular score combinado."""

    domain_score: int = Field(..., description="Puntos de dominio (0-30)")
    authority_score: int = Field(..., description="Puntos de autoridad (0-20)")
    recency_score: int = Field(..., description="Puntos de recencia (0-20)")
    license_score: int = Field(..., description="Puntos de licencia (0-15)")
    metrics_score: int = Field(..., description="Puntos de m�tricas (0-15)")


class DomainEvaluatorTool(BaseTool):
    """
    Eval�a la confiabilidad del dominio.

    Dominio educativo confiable:
    - .edu = 30 puntos (universidades)
    - .org = 25 puntos (NGOs educativas)
    - .gov = 20 puntos (instituciones p�blicas)
    - .com = 5 puntos (bajo valor educativo)
    """

    @property
    def name(self) -> str:
        return "evaluate_domain"

    @property
    def description(self) -> str:
        return (
            "Eval�a la confiabilidad del dominio de una URL. "
            "Retorna puntos (0-30): .edu=30, .org=25, .gov=20, .com=5. "
            "Dominios educativos obtienen m�s puntos."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return SourceInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Analiza el dominio de la URL.

        Extrae extensi�n de dominio y aplica scoring.
        """
        url = kwargs.get("url", "")

        if not url:
            return {
                "success": False,
                "result": None,
                "error": "URL vac�a",
                "metadata": {},
            }

        try:
            # Parsear URL
            parsed_url = urlparse(url)
            domain = parsed_url.netloc.lower()

            # Extraer extensi�n de dominio (TLD)
            tld = domain.split(".")[-1] if "." in domain else ""

            # Aplicar scoring seg�n TLD
            score_map = {
                "edu": 30,
                "ac": 28,  # Academic
                "gov": 20,
                "org": 25,
                "net": 10,
                "com": 5,
                "es": 15,  # Pa�s-espec�fico (ejemplo Espa�a)
            }

            score = score_map.get(tld, 5)

            # Bonificaci�n si es subdominio de instituci�n conocida
            known_institutions = ["edu.es", "universidad", "instituto", "escuela"]
            if any(inst in domain for inst in known_institutions):
                score = min(30, score + 5)

            return {
                "success": True,
                "result": {
                    "domain": domain,
                    "tld": tld,
                    "score": score,
                    "category": "educational" if score >= 20 else "general",
                },
                "error": None,
                "metadata": {"domain_analysis": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error evaluando dominio: {str(e)}",
                "metadata": {},
            }


class AuthorityEvaluatorTool(BaseTool):
    """
    Eval�a la autoridad del autor o instituci�n.

    Autoridad:
    - Instituci�n reconocida = 20 puntos
    - Universidad = 20 puntos
    - Profesor/Doctor = 15 puntos
    - An�nimo = 0 puntos
    """

    @property
    def name(self) -> str:
        return "evaluate_authority"

    @property
    def description(self) -> str:
        return (
            "Evalua la autoridad del autor o institucion. "
            "Retorna puntos (0-20): Institucion=20, Universidad=20, Profesor=15, Anonimo=0. "
            "Autores identificados y reconocidos obtienen mas puntos."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return SourceInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Analiza autor e instituci�n.

        Busca indicadores de autoridad en nombre y afiliaci�n.
        """
        author = kwargs.get("author", "")
        url = kwargs.get("url", "")
        title = kwargs.get("title", "")

        try:
            score = 0
            authority_type = "unknown"

            # Convertir a min�sculas para b�squeda
            combined_text = f"{author} {url} {title}".lower()

            # Buscar patrones de autoridad
            institution_keywords = [
                "universidad", "instituto", "ministerio", "educaci�n",
                "escuela", "colegio", "academia", "research center",
            ]

            government_keywords = [
                "gobierno", "state", "federal", "public", "ministry",
            ]

            academic_keywords = [
                "professor", "dr.", "dr ", "ph.d", "phd",
                "investigador", "researcher", "acad�mico",
            ]

            # Evaluar seg�n palabras clave
            if any(kw in combined_text for kw in institution_keywords):
                score = 20
                authority_type = "institution"
            elif any(kw in combined_text for kw in government_keywords):
                score = 20
                authority_type = "government"
            elif any(kw in combined_text for kw in academic_keywords):
                score = 15
                authority_type = "academic"
            elif author and author.strip():
                score = 10
                authority_type = "identified_author"
            else:
                score = 0
                authority_type = "anonymous"

            return {
                "success": True,
                "result": {
                    "author": author,
                    "authority_type": authority_type,
                    "score": score,
                },
                "error": None,
                "metadata": {"authority_analysis": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error evaluando autoridad: {str(e)}",
                "metadata": {},
            }


class RecencyEvaluatorTool(BaseTool):
    """
    Eval�a la recencia del documento.

    Recencia (antig�edad desde hoy):
    - < 1 a�o = 20 puntos
    - 1-2 a�os = 15 puntos
    - 2-5 a�os = 10 puntos
    - > 5 a�os = 5 puntos
    - Sin fecha = 2 puntos
    """

    @property
    def name(self) -> str:
        return "evaluate_recency"

    @property
    def description(self) -> str:
        return (
            "Eval�a la recencia (antig�edad) del documento. "
            "Retorna puntos (0-20): <1a�o=20, 1-2a�os=15, 2-5a�os=10, >5a�os=5. "
            "Documentos m�s recientes obtienen m�s puntos."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return SourceInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Calcula antig�edad del documento.

        Compara fecha de publicaci�n con la fecha actual.
        """
        publication_date = kwargs.get("publication_date")

        try:
            if not publication_date:
                # Sin fecha: asignar 2 puntos
                return {
                    "success": True,
                    "result": {
                        "date": None,
                        "age_months": None,
                        "score": 2,
                        "category": "unknown_date",
                    },
                    "error": None,
                    "metadata": {"recency_analysis": True},
                }

            # Parsear fecha (formato esperado: YYYY-MM-DD)
            try:
                pub_date = datetime.strptime(publication_date, "%Y-%m-%d")
            except ValueError:
                # Formato incorrecto: asignar 2 puntos
                return {
                    "success": True,
                    "result": {
                        "date": publication_date,
                        "age_months": None,
                        "score": 2,
                        "category": "invalid_date",
                    },
                    "error": None,
                    "metadata": {"recency_analysis": True},
                }

            # Calcular antig�edad
            today = datetime.now()
            age = today - pub_date
            age_months = age.days // 30

            # Aplicar scoring segun antig�edad
            if age_months < 12:
                score = 20
                category = "very_recent"
            elif age_months < 24:
                score = 15
                category = "recent"
            elif age_months < 60:
                score = 10
                category = "moderate"
            else:
                score = 5
                category = "old"

            return {
                "success": True,
                "result": {
                    "date": publication_date,
                    "age_months": age_months,
                    "age_years": age_months // 12,
                    "score": score,
                    "category": category,
                },
                "error": None,
                "metadata": {"recency_analysis": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error evaluando recencia: {str(e)}",
                "metadata": {},
            }


class LicenseEvaluatorTool(BaseTool):
    """
    Eval�a el tipo de licencia del documento.

    Licencia:
    - Creative Commons = 15 puntos
    - Open Access = 15 puntos
    - Copyright restrictivo = 0 puntos
    - Desconocida = 5 puntos
    """

    @property
    def name(self) -> str:
        return "evaluate_license"

    @property
    def description(self) -> str:
        return (
            "Eval�a el tipo de licencia del documento. "
            "Retorna puntos (0-15): CC=15, OpenAccess=15, Restrictivo=0. "
            "Documentos con licencia abierta obtienen m�s puntos."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return SourceInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Determina tipo de licencia del documento.

        Busca patrones de licencia en URL y metadatos.
        """
        url = kwargs.get("url", "")
        title = kwargs.get("title", "")

        try:
            combined_text = f"{url} {title}".lower()
            score = 5  # Default: desconocida

            # Patrones de licencia abierta
            open_patterns = [
                "creative commons",
                "cc-by",
                "cc by",
                "open access",
                "openaccess",
                "libre",
                "public domain",
                "dominio p�blico",
            ]

            # Patrones de licencia restrictiva
            restricted_patterns = [
                "copyright",
                "todos los derechos",
                "all rights reserved",
                "proprietary",
                "restricted",
            ]

            # Evaluar patrones
            if any(pattern in combined_text for pattern in open_patterns):
                score = 15
                license_type = "open"
            elif any(pattern in combined_text for pattern in restricted_patterns):
                score = 0
                license_type = "restricted"
            else:
                score = 5
                license_type = "unknown"

            return {
                "success": True,
                "result": {
                    "license_type": license_type,
                    "score": score,
                    "is_open_access": license_type == "open",
                },
                "error": None,
                "metadata": {"license_analysis": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error evaluando licencia: {str(e)}",
                "metadata": {},
            }


class MetricsEvaluatorTool(BaseTool):
    """
    Eval�a m�tricas de importancia del documento.

    M�tricas:
    - > 100 citas = 15 puntos
    - 10-100 citas = 10 puntos
    - 1-10 citas = 5 puntos
    - Sin citas = 2 puntos
    """

    @property
    def name(self) -> str:
        return "evaluate_metrics"

    @property
    def description(self) -> str:
        return (
            "Eval�a m�tricas de importancia (citas, referencias). "
            "Retorna puntos (0-15): >100=15, 10-100=10, 1-10=5, none=2. "
            "Documentos frecuentemente citados obtienen m�s puntos."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return SourceInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Analiza m�tricas del documento.

        Principalmente basado en n�mero de citas.
        """
        citations = kwargs.get("citations", 0)

        try:
            if citations is None:
                citations = 0

            # Aplicar scoring seg�n citas
            if citations > 100:
                score = 15
                category = "highly_cited"
            elif 10 <= citations <= 100:
                score = 10
                category = "well_cited"
            elif 1 <= citations < 10:
                score = 5
                category = "cited"
            else:
                score = 2
                category = "not_cited"

            return {
                "success": True,
                "result": {
                    "citations": citations,
                    "score": score,
                    "category": category,
                },
                "error": None,
                "metadata": {"metrics_analysis": True},
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error evaluando m�tricas: {str(e)}",
                "metadata": {},
            }


class ConfidenceScoringTool(BaseTool):
    """
    Calcula score final de confiabilidad (0-100).

    Combina:
    - Dominio (0-30)
    - Autoridad (0-20)
    - Recencia (0-20)
    - Licencia (0-15)
    - M�tricas (0-15)

    Umbral m�nimo: 60 puntos para aceptar documento.
    """

    @property
    def name(self) -> str:
        return "calculate_confidence_score"

    @property
    def description(self) -> str:
        return (
            "Calcula score final de confiabilidad (0-100) combinando: "
            "dominio (30), autoridad (20), recencia (20), licencia (15), m�tricas (15). "
            "Threshold: >= 60 para aceptar. Retorna score y recomendaci�n."
        )

    @property
    def input_schema(self) -> type[ToolInput]:
        return ScoreCriteriaInput

    async def _execute(self, **kwargs) -> Dict[str, Any]:
        """
        Combina todos los criterios en un score final.

        Suma scores individuales y determina aceptaci�n.
        """
        try:
            domain_score = kwargs.get("domain_score", 0)
            authority_score = kwargs.get("authority_score", 0)
            recency_score = kwargs.get("recency_score", 0)
            license_score = kwargs.get("license_score", 0)
            metrics_score = kwargs.get("metrics_score", 0)

            # Validar que est�n en rangos correctos
            scores = {
                "domain": min(30, max(0, domain_score)),
                "authority": min(20, max(0, authority_score)),
                "recency": min(20, max(0, recency_score)),
                "license": min(15, max(0, license_score)),
                "metrics": min(15, max(0, metrics_score)),
            }

            # Calcular total
            total_score = sum(scores.values())

            # Determinar aceptaci�n
            threshold = 60
            is_accepted = total_score >= threshold

            # Determinar categor�a de confianza
            if total_score >= 85:
                confidence_category = "very_high"
            elif total_score >= 70:
                confidence_category = "high"
            elif total_score >= 60:
                confidence_category = "moderate"
            else:
                confidence_category = "low"

            return {
                "success": True,
                "result": {
                    "total_score": total_score,
                    "score_breakdown": scores,
                    "threshold": threshold,
                    "is_accepted": is_accepted,
                    "confidence_category": confidence_category,
                    "recommendation": "ACCEPT" if is_accepted else "REJECT",
                },
                "error": None,
                "metadata": {
                    "scoring_analysis": True,
                    "weights": {
                        "domain": 30,
                        "authority": 20,
                        "recency": 20,
                        "license": 15,
                        "metrics": 15,
                    },
                },
            }

        except Exception as e:
            return {
                "success": False,
                "result": None,
                "error": f"Error calculando score: {str(e)}",
                "metadata": {},
            }
