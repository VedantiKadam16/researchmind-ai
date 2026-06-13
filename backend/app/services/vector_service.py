import requests
# pyrefly: ignore [missing-import]
from pinecone import Pinecone
from app.config import settings
from typing import List, Dict, Any
import os

class VectorService:
    def __init__(self):
        self.pc = None
        self.index = None
        self.gemini_key = os.getenv("GEMINI_API_KEY")

        if settings.PINECONE_API_KEY and settings.PINECONE_INDEX_NAME:
            try:
                self.pc = Pinecone(api_key=settings.PINECONE_API_KEY)
                self.index = self.pc.Index(settings.PINECONE_INDEX_NAME)
            except Exception as e:
                print(f"Error initializing Pinecone client: {e}")

    def _get_embedding(self, text: str) -> List[float]:
        """
        Generates embedding using Gemini API.
        """
        if not self.gemini_key:
            # Fallback mock embedding matching index dimensions (768 for Gemini)
            return [0.1] * 768
        
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent?key={self.gemini_key}"
        headers = {"Content-Type": "application/json"}
        data = {
            "content": {
                "parts": [{"text": text}]
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=data)
            response.raise_for_status()
            res_json = response.json()
            return res_json.get("embedding", {}).get("values", [0.1] * 768)
        except Exception as e:
            print(f"Error getting Gemini embedding: {e}")
            return [0.1] * 768

    def upsert_paper_chunks(self, paper_id: str, chunks: List[Dict[str, Any]], user_id: str) -> bool:
        """
        Generates embeddings for chunks and upserts them to Pinecone under a specific paper namespace.
        """
        if not self.pc or not self.index:
            print("Pinecone client not configured. Skipping vector database upsert.")
            return False

        vectors = []
        for chunk in chunks:
            text = chunk["text"]
            chunk_id = chunk["chunk_id"]
            
            embedding = self._get_embedding(text)
            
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
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self.index.upsert(vectors=batch, namespace=paper_id)
            
        return True

    def query_similar_chunks(self, paper_id: str, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
        """
        Queries Pinecone to find the most similar chunks for a paper.
        """
        if not self.pc or not self.index:
            print("Pinecone not configured. Returning empty search results.")
            return []

        query_vector = self._get_embedding(query)
        
        response = self.index.query(
            namespace=paper_id,
            vector=query_vector,
            top_k=top_k,
            include_metadata=True
        )
        
        results = []
        for match in response.get("matches", []):
            results.append({
                "chunk_id": match["metadata"].get("chunk_id"),
                "text": match["metadata"].get("text"),
                "score": match.get("score")
            })
            
        return results

    def delete_paper_vectors(self, paper_id: str):
        """
        Deletes all vectors in a paper's namespace.
        """
        if self.pc and self.index:
            try:
                self.index.delete(delete_all=True, namespace=paper_id)
            except Exception as e:
                print(f"Error deleting vectors from namespace: {e}")

vector_service = VectorService()
