"""Servicio de Clasificación y Extracción de Tópicos.

Implementa pipeline de machine learning que combina tres técnicas:
1. KMeans Clustering - Agrupa documentos por similitud semántica
2. BERTopic - Detección automática de tópicos latentes
3. KeyBERT - Extracción de keywords más relevantes
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, calinski_harabasz_score

# Lazy loading for optional dependencies
BERTOPIC_AVAILABLE = False
KEYBERT_AVAILABLE = False
BERTopic = None
KeyBERT = None

def _init_bertopic():
    """Lazy initialization of BERTopic"""
    global BERTOPIC_AVAILABLE, BERTopic
    if BERTopic is None and not BERTOPIC_AVAILABLE:
        try:
            from bertopic import BERTopic as BT
            BERTopic = BT
            BERTOPIC_AVAILABLE = True
        except ImportError:
            BERTOPIC_AVAILABLE = False

def _init_keybert():
    """Lazy initialization of KeyBERT"""
    global KEYBERT_AVAILABLE, KeyBERT
    if KeyBERT is None and not KEYBERT_AVAILABLE:
        try:
            from keybert import KeyBERT as KB
            KeyBERT = KB
            KEYBERT_AVAILABLE = True
        except ImportError:
            KEYBERT_AVAILABLE = False

logger = logging.getLogger(__name__)


class ClassificationServiceError(Exception):
    """Excepción base para errores de clasificación."""
    pass


class ClassificationService:
    """Servicio de clasificación y detección de tópicos.

    Utiliza machine learning para:
    - Clustering con KMeans
    - Detección de tópicos con BERTopic
    - Extracción de keywords con KeyBERT
    """

    def __init__(
        self,
        n_clusters: int = 10,
        kmeans_max_iter: int = 300,
        kmeans_n_init: int = 10,
        embedding_model: str = "sentence-transformers/paraphrase-MiniLM-L6-v2"
    ):
        """Inicializar el servicio de clasificación.

        Args:
            n_clusters: Número de clusters para KMeans
            kmeans_max_iter: Máximo número de iteraciones
            kmeans_n_init: Número de inicializaciones
            embedding_model: Modelo para embeddings/keywords
        """
        self.n_clusters = n_clusters
        self.kmeans_max_iter = kmeans_max_iter
        self.kmeans_n_init = kmeans_n_init

        self.kmeans_model: Optional[KMeans] = None
        self.embeddings_cache: Dict[str, np.ndarray] = {}
        self.classifications_cache: Dict[str, Dict] = {}
        self.document_texts: List[str] = []  # Para BERTopic
        self.trained_embeddings: List[np.ndarray] = []  # Para silhouette

        # Inicializar KeyBERT (lazy loading)
        self.keybert_model = None
        try:
            _init_keybert()
            if KEYBERT_AVAILABLE:
                logger.info(f"Inicializando KeyBERT con modelo: {embedding_model}")
                self.keybert_model = KeyBERT(model=embedding_model)
        except Exception as e:
            logger.warning(f"No se pudo inicializar KeyBERT: {e}")

        # Inicializar BERTopic (lazy loading)
        self.bertopic_model = None
        try:
            _init_bertopic()
            if BERTOPIC_AVAILABLE:
                logger.info("Inicializando BERTopic")
                self.bertopic_model = BERTopic(
                    language="spanish",
                    nr_topics=n_clusters,
                    min_topic_size=2,
                    calculate_probabilities=True,
                    verbose=False
                )
        except Exception as e:
            logger.warning(f"No se pudo inicializar BERTopic: {e}")

        logger.info("ClassificationService inicializado")
        logger.info(
            f"Configuración: n_clusters={n_clusters}, "
            f"max_iter={kmeans_max_iter}, "
            f"BERTopic={'✅' if BERTOPIC_AVAILABLE else '❌'}, "
            f"KeyBERT={'✅' if KEYBERT_AVAILABLE else '❌'}"
        )

    def classify_document(
        self,
        document_id: str,
        embedding: List[float],
        text_sample: str,
        keywords: Optional[List[str]] = None
    ) -> Dict:
        """Clasificar un documento utilizando múltiples técnicas.

        Pipeline de clasificación:
        1. KMeans clustering - Asignar a cluster
        2. Keyword Extraction - Usar KeyBERT real
        3. Topic Analysis - Usar BERTopic real

        Args:
            document_id: ID del documento
            embedding: Vector de embedding (384 dimensiones)
            text_sample: Muestra de texto del documento
            keywords: Keywords pre-extraídos (opcional)

        Returns:
            Dict con clasificación completa
        """
        try:
            logger.info(f"Clasificando documento: {document_id}")

            embedding_array = np.array(embedding)

            # 1. KMeans Clustering
            kmeans_result = self._kmeans_clustering(document_id, embedding_array)

            # 2. Keyword Extraction (usando KeyBERT real)
            extracted_keywords = self._extract_keywords(
                text_sample,
                keywords
            )

            # 3. Topic Analysis (usando BERTopic real)
            topic_analysis = self._analyze_topics(
                embedding_array,
                extracted_keywords,
                text_sample
            )

            # 4. Categorización
            categories = self._categorize(
                kmeans_result,
                extracted_keywords,
                topic_analysis
            )

            # 5. Calcular silhouette score para este documento
            silhouette_score_doc = self._calculate_document_silhouette(embedding_array)

            # Compilar resultado
            result = {
                "document_id": document_id,
                "primary_category": categories["primary"],
                "primary_confidence": categories["primary_confidence"],
                "secondary_categories": categories["secondary"],
                "keywords": extracted_keywords,
                "topics": topic_analysis["topics"],
                "clustering": {
                    "cluster_id": kmeans_result["cluster_id"],
                    "cluster_size": kmeans_result.get("cluster_size", 0),
                    "distance_to_centroid": kmeans_result["distance"],
                    "cluster_coherence": self._estimate_cluster_coherence(
                        embedding_array,
                        kmeans_result["cluster_id"]
                    )
                },
                "silhouette_score": silhouette_score_doc,
                "processing_time_ms": 0,
                "timestamp": datetime.now().isoformat()
            }

            # Guardar en cache
            self.classifications_cache[document_id] = result
            self.document_texts.append(text_sample)
            self.trained_embeddings.append(embedding_array)

            # Re-entrenar BERTopic si hay suficientes documentos
            if BERTOPIC_AVAILABLE and self.bertopic_model and len(self.document_texts) >= 3:
                try:
                    self.bertopic_model.fit_transform(self.document_texts)
                    logger.debug(f"BERTopic re-entrenado con {len(self.document_texts)} documentos")
                except Exception as e:
                    logger.warning(f"Error re-entrenando BERTopic: {e}")

            logger.info(
                f"Clasificación completada: {document_id} "
                f"({result['primary_category']}, "
                f"confianza: {result['primary_confidence']:.0%})"
            )

            return result

        except Exception as e:
            logger.error(f"Error clasificando documento: {str(e)}", exc_info=True)
            raise ClassificationServiceError(f"Error clasificando: {str(e)}")

    def batch_classify(
        self,
        documents: List[Dict]
    ) -> Dict:
        """Clasificar múltiples documentos en batch.

        Args:
            documents: Lista de documentos con {id, embedding, text}

        Returns:
            Dict con resultados y estadísticas
        """
        logger.info(f"Clasificando {len(documents)} documentos en batch")

        results = []
        errors = 0

        for doc in documents:
            try:
                result = self.classify_document(
                    document_id=doc["id"],
                    embedding=doc["embedding"],
                    text_sample=doc.get("text", ""),
                    keywords=doc.get("keywords")
                )
                results.append(result)
            except Exception as e:
                logger.error(f"Error clasificando {doc.get('id')}: {str(e)}")
                errors += 1

        # Calcular métricas globales
        silhouette = None
        calinski_harabasz = None

        if results and self.kmeans_model is not None:
            try:
                embeddings_array = np.array([doc["embedding"] for doc in documents])
                labels = self.kmeans_model.predict(embeddings_array)

                silhouette = float(silhouette_score(embeddings_array, labels))
                calinski_harabasz = float(calinski_harabasz_score(embeddings_array, labels))

                logger.info(
                    f"Métricas batch: Silhouette={silhouette:.4f}, "
                    f"Calinski-Harabasz={calinski_harabasz:.2f}"
                )
            except Exception as e:
                logger.warning(f"Error calculando métricas: {e}")

        return {
            "total_documents": len(documents),
            "classified": len(results),
            "errors": errors,
            "results": results,
            "metrics": {
                "silhouette_score": silhouette,
                "calinski_harabasz_score": calinski_harabasz
            },
            "timestamp": datetime.now().isoformat()
        }

    def _kmeans_clustering(
        self,
        document_id: str,
        embedding: np.ndarray
    ) -> Dict:
        """Realizar clustering con KMeans.

        Args:
            document_id: ID del documento
            embedding: Vector de embedding

        Returns:
            Dict con resultado de clustering
        """
        try:
            # Crear modelo si no existe
            if self.kmeans_model is None:
                self.kmeans_model = KMeans(
                    n_clusters=self.n_clusters,
                    max_iter=self.kmeans_max_iter,
                    n_init=self.kmeans_n_init,
                    random_state=42
                )
                logger.debug("Modelo KMeans creado")

            # Reshapear embedding si es necesario
            embedding_reshaped = embedding.reshape(1, -1)

            # Siempre entrena el modelo antes de predecir (garantiza que esté ajustado)
            all_embeddings = self.trained_embeddings + [embedding]

            if len(all_embeddings) >= self.n_clusters:
                # Tenemos suficientes muestras
                X_train = np.array(all_embeddings)
            else:
                # No hay suficientes, replicar hasta tener n_clusters
                X_single = np.array(all_embeddings)
                num_repeats = (self.n_clusters // len(all_embeddings)) + 1
                X_train = np.vstack([X_single for _ in range(num_repeats)])[:self.n_clusters]

            # Entrenar el modelo
            self.kmeans_model.fit(X_train)

            # Predecir cluster para el documento actual
            cluster_id = int(self.kmeans_model.predict(embedding_reshaped)[0])

            # Calcular distancia al centroide
            centroid = self.kmeans_model.cluster_centers_[cluster_id]
            distance = float(np.linalg.norm(embedding - centroid))

            result = {
                "document_id": document_id,
                "cluster_id": cluster_id,
                "distance": distance,
                "cluster_size": 0,
                "silhouette_score": None
            }

            logger.debug(f"KMeans: cluster={cluster_id}, distance={distance:.4f}")

            return result

        except Exception as e:
            logger.error(f"Error en KMeans clustering: {str(e)}", exc_info=True)
            raise ClassificationServiceError(f"Error en clustering: {str(e)}")

    def _extract_keywords(
        self,
        text: str,
        provided_keywords: Optional[List[str]] = None
    ) -> List[Dict]:
        """Extraer keywords del texto usando KeyBERT.

        Args:
            text: Texto del documento
            provided_keywords: Keywords pre-extraídos

        Returns:
            Lista de keywords con scores
        """
        try:
            # Si se proporcionan keywords, validarlos con KeyBERT
            if provided_keywords and KEYBERT_AVAILABLE and self.keybert_model:
                try:
                    # Extraer keywords semánticamente relevantes
                    keywords = self.keybert_model.extract_keywords(
                        text,
                        candidates=provided_keywords,
                        top_n=8,
                        language="spanish"
                    )
                    return [
                        {"keyword": kw, "score": round(float(score), 4)}
                        for kw, score in keywords
                    ]
                except Exception as e:
                    logger.warning(f"Error en KeyBERT con keywords proporcionados: {e}")
                    # Fallback a keywords proporcionados con scores fijos
                    return [
                        {"keyword": kw, "score": 0.8 + (i * 0.02)}
                        for i, kw in enumerate(provided_keywords[:8])
                    ]

            # Extraer keywords de todo el texto usando KeyBERT
            if KEYBERT_AVAILABLE and self.keybert_model:
                try:
                    keywords = self.keybert_model.extract_keywords(
                        text,
                        language="spanish",
                        top_n=8,
                        min_df=1,
                        use_mmr=True
                    )
                    return [
                        {"keyword": kw, "score": round(float(score), 4)}
                        for kw, score in keywords
                    ]
                except Exception as e:
                    logger.warning(f"Error en KeyBERT: {e}")
                    # Fallback a heurística simple
                    return self._extract_keywords_heuristic(text)
            else:
                # KeyBERT no disponible, usar heurística
                return self._extract_keywords_heuristic(text)

        except Exception as e:
            logger.error(f"Error en extracción de keywords: {str(e)}")
            raise ClassificationServiceError(f"Error en extracción de keywords: {str(e)}")

    def _extract_keywords_heuristic(self, text: str) -> List[Dict]:
        """Extraer keywords usando heurística simple (fallback).

        Args:
            text: Texto del documento

        Returns:
            Lista de keywords con scores
        """
        try:
            words = text.lower().split()
            word_freq = {}

            for word in words:
                # Limpiar palabra
                word = word.strip('.,!?;:()[]{}')
                if len(word) > 4 and len(word) < 30:  # Palabras razonables
                    word_freq[word] = word_freq.get(word, 0) + 1

            # Ordenar por frecuencia
            sorted_words = sorted(
                word_freq.items(),
                key=lambda x: x[1],
                reverse=True
            )

            # Convertir a formato de scores basado en frecuencia
            keywords = []
            max_freq = sorted_words[0][1] if sorted_words else 1

            for i, (word, freq) in enumerate(sorted_words[:8]):
                score = max(0.3, (freq / max_freq) * 0.9)
                keywords.append({
                    "keyword": word,
                    "score": round(score, 4)
                })

            return keywords

        except Exception as e:
            logger.warning(f"Error en heurística de keywords: {e}")
            return []

    def _analyze_topics(
        self,
        embedding: np.ndarray,
        keywords: List[Dict],
        text: str
    ) -> Dict:
        """Analizar tópicos del documento usando BERTopic.

        Args:
            embedding: Embedding del documento
            keywords: Keywords extraídos
            text: Texto del documento

        Returns:
            Dict con análisis de tópicos
        """
        try:
            topics = []
            confidence = 0.0

            # Usar BERTopic si está disponible y entrenado
            if BERTOPIC_AVAILABLE and self.bertopic_model and len(self.document_texts) >= 3:
                try:
                    # Obtener tópicos del modelo entrenado
                    topic_info = self.bertopic_model.get_topic_info()

                    # Encontrar tópicos más relevantes basados en keywords
                    top_keywords = [kw["keyword"] for kw in keywords[:5]]

                    for idx, topic_row in topic_info.iterrows():
                        if idx == -1:  # Skip noise topic
                            continue

                        topic_id = topic_row['Topic']
                        topic_keywords_str = topic_row['Name']

                        # Contar coincidencias de keywords
                        matches = sum(
                            1 for kw in top_keywords
                            if kw.lower() in topic_keywords_str.lower()
                        )

                        if matches > 0:
                            probability = 0.5 + (matches * 0.15)  # 0.5 a 0.95
                            topics.append({
                                "id": int(topic_id),
                                "name": topic_keywords_str.replace("_", " ").title(),
                                "probability": min(0.95, probability)
                            })

                    # Ordenar por probabilidad
                    topics = sorted(topics, key=lambda x: x["probability"], reverse=True)[:3]

                    if topics:
                        confidence = topics[0]["probability"]
                        logger.debug(f"BERTopic encontró {len(topics)} tópicos relevantes")

                except Exception as e:
                    logger.warning(f"Error en BERTopic análisis: {e}")
                    topics = self._analyze_topics_heuristic(keywords)

            else:
                # BERTopic no disponible, usar heurística
                topics = self._analyze_topics_heuristic(keywords)

            return {
                "topics": topics,
                "keywords": [kw["keyword"] for kw in keywords[:3]],
                "confidence": confidence if topics else 0.5
            }

        except Exception as e:
            logger.error(f"Error en análisis de tópicos: {str(e)}")
            raise ClassificationServiceError(f"Error en análisis de tópicos: {str(e)}")

    def _analyze_topics_heuristic(self, keywords: List[Dict]) -> List[Dict]:
        """Analizar tópicos usando heurística simple (fallback).

        Args:
            keywords: Keywords extraídos

        Returns:
            Lista de tópicos inferidos
        """
        try:
            topic_mappings = {
                "math": "Matemáticas",
                "ciencia": "Ciencias",
                "física": "Ciencias",
                "química": "Ciencias",
                "biología": "Ciencias",
                "lengua": "Lenguaje",
                "español": "Lenguaje",
                "idioma": "Lenguaje",
                "historia": "Historia",
                "arte": "Arte",
                "deporte": "Educación Física",
                "tecnolog": "Tecnología",
                "programa": "Tecnología",
                "evalua": "Evaluación",
                "prueba": "Evaluación",
                "pedagog": "Pedagogía",
                "educaci": "Educación General"
            }

            topics = []
            seen_names = set()

            for keyword_obj in keywords[:5]:
                keyword = keyword_obj["keyword"].lower()

                for key_part, topic_name in topic_mappings.items():
                    if key_part in keyword and topic_name not in seen_names:
                        probability = 0.5 + (len(topics) * 0.15)
                        topics.append({
                            "id": len(topics),
                            "name": topic_name,
                            "probability": min(0.9, probability)
                        })
                        seen_names.add(topic_name)
                        break

            # Si no encontró tópicos específicos, usar genérico
            if not topics:
                topics.append({
                    "id": 0,
                    "name": "Educación General",
                    "probability": 0.7
                })

            return topics[:3]

        except Exception as e:
            logger.warning(f"Error en heurística de tópicos: {e}")
            return [{
                "id": 0,
                "name": "Educación General",
                "probability": 0.5
            }]

    def _calculate_document_silhouette(self, embedding: np.ndarray) -> Optional[float]:
        """Calcular silhouette score para un documento individual.

        Args:
            embedding: Embedding del documento

        Returns:
            Score de silhouette (-1 a 1) o None
        """
        try:
            if self.kmeans_model is None or len(self.trained_embeddings) < 2:
                return None

            # Necesitamos al menos 2 documentos en clusters diferentes
            if len(set(self.kmeans_model.labels_)) < 2:
                return None

            # Calcular silhouette para este documento específico
            embedding_reshaped = embedding.reshape(1, -1)

            # Usar todos los embeddings entrenados para el cálculo
            all_embeddings = np.array(self.trained_embeddings + [embedding])
            all_labels = list(self.kmeans_model.labels_) + [
                int(self.kmeans_model.predict(embedding_reshaped)[0])
            ]

            silhouette = silhouette_score(all_embeddings, all_labels)
            return round(float(silhouette), 4)

        except Exception as e:
            logger.debug(f"Error calculando silhouette por documento: {e}")
            return None

    def _categorize(
        self,
        kmeans_result: Dict,
        keywords: List[Dict],
        topic_analysis: Dict
    ) -> Dict:
        """Asignar categorías principales y secundarias.

        Args:
            kmeans_result: Resultado del clustering
            keywords: Keywords extraídos
            topic_analysis: Análisis de tópicos

        Returns:
            Dict con categorías
        """
        try:
            # Usar tópicos como categorías principales
            primary_category = "Educación General"
            primary_confidence = 0.5

            if topic_analysis["topics"]:
                primary = topic_analysis["topics"][0]
                primary_category = primary["name"]
                primary_confidence = primary["probability"]

            # Categorías secundarias del resto de tópicos
            secondary_categories = []
            for topic in topic_analysis["topics"][1:]:
                secondary_categories.append({
                    "name": topic["name"],
                    "confidence": topic["probability"] * 0.9  # Ligeramente menor
                })

            # Si no hay suficientes secundarias, agregar basadas en keywords
            if len(secondary_categories) < 2:
                keyword_topics = {
                    "Pedagogía": 0.7,
                    "Evaluación": 0.65,
                    "Recursos": 0.6
                }
                for name, conf in keyword_topics.items():
                    if name not in [c["name"] for c in secondary_categories]:
                        secondary_categories.append({
                            "name": name,
                            "confidence": conf
                        })
                        if len(secondary_categories) >= 3:
                            break

            return {
                "primary": primary_category,
                "primary_confidence": primary_confidence,
                "secondary": secondary_categories[:3]
            }

        except Exception as e:
            logger.error(f"Error en categorización: {str(e)}")
            return {
                "primary": "Educación General",
                "primary_confidence": 0.5,
                "secondary": []
            }

    def _estimate_cluster_coherence(
        self,
        embedding: np.ndarray,
        cluster_id: int
    ) -> float:
        """Estimar coherencia del cluster.

        Args:
            embedding: Embedding del documento
            cluster_id: ID del cluster

        Returns:
            Score de coherencia (0-1)
        """
        if self.kmeans_model is None:
            return 0.0

        try:
            centroid = self.kmeans_model.cluster_centers_[cluster_id]
            distance = np.linalg.norm(embedding - centroid)

            # Normalizar distancia (asumiendo max_distance = 10)
            coherence = max(0.0, 1.0 - (distance / 10.0))

            return round(float(coherence), 4)

        except Exception as e:
            logger.warning(f"Error estimando coherencia: {e}")
            return 0.0

    def get_statistics(self) -> Dict:
        """Obtener estadísticas del servicio.

        Returns:
            Dict con estadísticas
        """
        return {
            "cached_classifications": len(self.classifications_cache),
            "n_clusters": self.n_clusters,
            "kmeans_initialized": self.kmeans_model is not None,
            "documents_processed": len(self.document_texts),
            "bertopic_available": BERTOPIC_AVAILABLE,
            "keybert_available": KEYBERT_AVAILABLE,
            "timestamp": datetime.now().isoformat()
        }
