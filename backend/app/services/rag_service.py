import requests
from app.config import settings
from app.services.vector_service import vector_service
from sqlalchemy.orm import Session
from app import models
from typing import List, Dict, Any
import os

class RAGService:
    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY")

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
                context_str = f"Title: {paper.title}\nAbstract: {paper.abstract}"
                sources.append({"source": "Database metadata", "text": paper.abstract[:200]})

        # 2. Retrieve conversation history
        messages_history = db.query(models.ChatMessage).filter(
            models.ChatMessage.chat_id == chat_id
        ).order_by(models.ChatMessage.created_at.asc()).all()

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
        for msg in messages_history[-10:]:
            role = "user" if msg.role == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg.content}]})
        
        contents.append({"role": "user", "parts": [{"text": query}]})

        # 3. Generate response via Gemini API
        response_text = ""
        if self.gemini_key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={self.gemini_key}"
            headers = {"Content-Type": "application/json"}
            data = {
                "systemInstruction": {
                    "parts": [{"text": system_prompt}]
                },
                "contents": contents
            }
            try:
                res = requests.post(url, headers=headers, json=data)
                res.raise_for_status()
                res_json = res.json()
                if "candidates" in res_json and len(res_json["candidates"]) > 0:
                    response_text = res_json["candidates"][0]["content"]["parts"][0]["text"]
                else:
                    response_text = "Sorry, I couldn't generate a response."
            except Exception as e:
                response_text = f"Error calling AI backend: {str(e)}\nResponse: {res.text if 'res' in locals() else ''}"
        else:
            response_text = (
                "GEMINI_API_KEY is missing. Here is a simulated response based on the paper context:\n\n"
                f"Based on the paper abstract: \"{context_str[:200]}...\", your question is addressed. "
            )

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
