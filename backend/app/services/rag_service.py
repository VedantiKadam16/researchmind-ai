import logging
import requests
from app.config import settings
from app.services.vector_service import vector_service
from sqlalchemy.orm import Session
from app import models
from typing import List, Dict, Any

logger = logging.getLogger(__name__)
GEMINI_UNAVAILABLE_MESSAGE = "Sorry, the AI service is temporarily unavailable. Please try again later."

class RAGService:
    def __init__(self):
        self.gemini_key = settings.GEMINI_API_KEY

    def generate_chat_response(
        self, 
        db: Session, 
        chat_id: str, 
        query: str, 
        paper_id: str,
        user_id: str
    ) -> dict:
        """
        Runs RAG pipeline to answer user query using the paper's vectors.
        """
        # 1. Fetch relevant paper chunks
        similar_chunks = vector_service.query_similar_chunks(paper_id=paper_id, query=query, top_k=4)
        
        # Format source context
        context_str = ""
        sources = []
        if similar_chunks:
            for idx, chunk in enumerate(similar_chunks):
                context_str += f"[Source {idx+1}]: {chunk['text']}\n\n"
                sources.append({
                    "chunk_id": chunk["chunk_id"],
                    "text": chunk["text"][:200] + "...",
                    "score": chunk["score"]
                })
        else:
            # Fallback if vectors aren't configured/found
            paper = db.query(models.Paper).filter(models.Paper.id == paper_id).first()
            if paper:
                abstract = paper.abstract or ""
                context_str = f"Title: {paper.title or ''}\nAbstract: {abstract}"
                sources.append({"source": "Database metadata", "text": abstract[:200]})

        # 2. Retrieve conversation history
        messages_history = db.query(models.ChatMessage).filter(
            models.ChatMessage.chat_id == chat_id
        ).order_by(models.ChatMessage.created_at.desc()).limit(10).all()
        messages_history.reverse()

        system_prompt = (
            "You are ResearchMind AI, a helpful research assistant. "
            "You help users analyze, summarize, and understand research papers.\n"
            "Answer the user's question based strictly on the provided paper text context below. "
            "If the answer is not in the context, use your general research knowledge but indicate "
            "that it is not explicitly mentioned in the paper.\n\n"
            "--- START OF PAPER CONTEXT ---\n"
            f"{context_str}"
            "--- END OF PAPER CONTEXT ---"
        )

        contents = []
        # We append history in Gemini format
        for msg in messages_history:
            role = "user" if msg.role == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg.content}]})
        
        contents.append({"role": "user", "parts": [{"text": query}]})

        # 3. Generate response via Gemini API
        response_text = ""
        if self.gemini_key:
            url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": self.gemini_key,
            }
            data = {
                "systemInstruction": {
                    "parts": [{"text": system_prompt}]
                },
                "contents": contents
            }
            try:
                res = requests.post(url, headers=headers, json=data, timeout=30)
                res.raise_for_status()
                res_json = res.json()
            except requests.RequestException as exc:
                status_code = exc.response.status_code if exc.response is not None else None
                logger.warning(
                    "Gemini chat request failed (%s, HTTP %s).",
                    type(exc).__name__,
                    status_code,
                )
                response_text = GEMINI_UNAVAILABLE_MESSAGE
            else:
                candidates = res_json.get("candidates") if isinstance(res_json, dict) else None
                candidate = candidates[0] if isinstance(candidates, list) and candidates else None
                content = candidate.get("content") if isinstance(candidate, dict) else None
                parts = content.get("parts") if isinstance(content, dict) else None
                generated_text = (
                    parts[0].get("text")
                    if isinstance(parts, list) and parts and isinstance(parts[0], dict)
                    else None
                )
                if isinstance(generated_text, str) and generated_text:
                    response_text = generated_text
                else:
                    logger.warning("Gemini chat response did not contain generated text.")
                    response_text = GEMINI_UNAVAILABLE_MESSAGE
        else:
            logger.warning("Gemini chat request skipped because the API key is not configured.")
            response_text = GEMINI_UNAVAILABLE_MESSAGE

        # 4. Save messages to DB
        user_msg = models.ChatMessage(chat_id=chat_id, role="user", content=query)
        db.add(user_msg)
        
        assistant_msg = models.ChatMessage(chat_id=chat_id, role="assistant", content=response_text)
        db.add(assistant_msg)
        
        db.commit()

        return {
            "response": response_text,
            "sources": sources
        }

rag_service = RAGService()
