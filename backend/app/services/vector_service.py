import logging
import requests
# pyrefly: ignore [missing-import]
from pinecone import Pinecone
from app.config import settings
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class VectorServiceUnavailableError(RuntimeError):
    pass


class VectorService:
    def __init__(self):
        self.pc = None
        self.index = None
        self.gemini_key = settings.GEMINI_API_KEY
        self.vector_configured = bool(settings.PINECONE_API_KEY and settings.PINECONE_INDEX_NAME)

        if self.vector_configured:
            try:
                self.pc = Pinecone(api_key=settings.PINECONE_API_KEY)
                self.index = self.pc.Index(settings.PINECONE_INDEX_NAME)
            except Exception as exc:
                logger.error("Pinecone client initialization failed (%s).", type(exc).__name__)

    def _get_embedding(self, text: str) -> Optional[List[float]]:
        """
        Generates embedding using Gemini API.
        """
        if not self.gemini_key:
            logger.warning("Gemini embedding skipped because the API key is not configured.")
            return None
        
        url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.gemini_key,
        }
        data = {
            "content": {
                "parts": [{"text": text}]
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            res_json = response.json()
            embedding = res_json.get("embedding") if isinstance(res_json, dict) else None
            values = embedding.get("values") if isinstance(embedding, dict) else None
            if isinstance(values, list) and values:
                return values
            logger.warning("Gemini embedding response did not contain embedding values.")
            return None
        except requests.RequestException as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            logger.warning(
                "Gemini embedding request failed (%s, HTTP %s).",
                type(exc).__name__,
                status_code,
            )
            return None

    def upsert_paper_chunks(self, paper_id: str, chunks: List[Dict[str, Any]], user_id: str) -> bool:
        """
        Generates embeddings for chunks and upserts them to Pinecone under a specific paper namespace.
        """
        if not self.pc or not self.index:
            logger.warning("Pinecone upsert skipped because the client is not configured.")
            return False

        vectors = []
        for chunk in chunks:
            text = chunk["text"]
            chunk_id = chunk["chunk_id"]
            
            embedding = self._get_embedding(text)
            if embedding is None:
                return False
            
            vectors.append({
                "id": f"{paper_id}_chunk_{chunk_id}",
                "values": embedding,
                "metadata": {
                    "paper_id": paper_id,
                    "chunk_id": chunk_id,
                    "text": text,
                    "user_id": user_id
                }
            })

        # Upsert in batches of 100
        batch_size = 100
        try:
            for i in range(0, len(vectors), batch_size):
                batch = vectors[i:i + batch_size]
                self.index.upsert(vectors=batch, namespace=paper_id)
        except Exception as exc:
            logger.error("Pinecone upsert failed for paper %s (%s).", paper_id, type(exc).__name__)
            return False
            
        return True

    def query_similar_chunks(self, paper_id: str, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
        """
        Queries Pinecone to find the most similar chunks for a paper.
        """
        if not self.pc or not self.index:
            logger.warning("Pinecone query skipped because the client is not configured.")
            return []

        query_vector = self._get_embedding(query)
        if query_vector is None:
            return []
        
        try:
            response = self.index.query(
                namespace=paper_id,
                vector=query_vector,
                top_k=top_k,
                include_metadata=True
            )
        except Exception as exc:
            logger.error("Pinecone query failed for paper %s (%s).", paper_id, type(exc).__name__)
            return []
        
        results = []
        for match in response.get("matches", []):
            results.append({
                "chunk_id": match["metadata"].get("chunk_id"),
                "text": match["metadata"].get("text"),
                "score": match.get("score")
            })
            
        return results

    def query_papers_similar_chunks(
        self,
        paper_ids: List[str],
        query: str,
        user_id: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Search selected paper namespaces and rank up to top_k matches per paper."""
        if not self.pc or not self.index:
            raise VectorServiceUnavailableError("Vector search is not configured.")

        query_vector = self._get_embedding(query)
        if query_vector is None:
            raise VectorServiceUnavailableError("Query embedding is unavailable.")

        results = []
        for paper_id in paper_ids:
            try:
                response = self.index.query(
                    namespace=paper_id,
                    vector=query_vector,
                    top_k=top_k,
                    include_metadata=True,
                    filter={"paper_id": paper_id, "user_id": user_id},
                )
            except Exception as exc:
                logger.error(
                    "Pinecone multi-paper query failed (%s).",
                    type(exc).__name__,
                )
                raise VectorServiceUnavailableError("Vector search failed.") from None

            matches = response.get("matches", []) if isinstance(response, dict) else []
            for match in matches:
                if not isinstance(match, dict):
                    continue
                metadata = match.get("metadata")
                score = match.get("score")
                if (
                    not isinstance(metadata, dict)
                    or not isinstance(metadata.get("text"), str)
                    or not isinstance(score, (int, float))
                ):
                    continue
                results.append(
                    {
                        "paper_id": paper_id,
                        "chunk_id": metadata.get("chunk_id"),
                        "text": metadata["text"],
                        "score": float(score),
                    }
                )

        results.sort(key=lambda result: result["score"], reverse=True)
        return results

    def delete_paper_vectors(self, paper_id: str) -> bool:
        """
        Deletes all vectors in a paper's namespace.
        """
        if not self.vector_configured:
            return True
        if not self.pc or not self.index:
            return False
        try:
            self.index.delete(delete_all=True, namespace=paper_id)
            return True
        except Exception as exc:
            logger.error("Pinecone deletion failed for paper %s (%s).", paper_id, type(exc).__name__)
            return False

vector_service = VectorService()
