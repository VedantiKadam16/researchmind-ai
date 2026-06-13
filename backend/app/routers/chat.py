from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.services.rag_service import rag_service
from typing import List

router = APIRouter(prefix="/chats", tags=["chats"])

@router.post("/", response_model=schemas.ChatOut)
def create_chat_session(
    payload: schemas.ChatCreate,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    # Verify paper ownership
    paper = db.query(models.Paper).filter(
        models.Paper.id == payload.paper_id,
        models.Paper.user_id == current_user_id
    ).first()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found or unauthorized access.")

    chat = models.Chat(
        paper_id=payload.paper_id,
        user_id=current_user_id,
        title=payload.title or f"Chat - {paper.filename[:30]}"
    )
    db.add(chat)
    db.commit()
    db.refresh(chat)
    return chat


@router.get("/{chat_id}", response_model=schemas.ChatOut)
def get_chat_session(
    chat_id: str,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    chat = db.query(models.Chat).filter(
        models.Chat.id == chat_id,
        models.Chat.user_id == current_user_id
    ).first()
    
    if not chat:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return chat


@router.post("/{chat_id}/query", response_model=schemas.ChatResponse)
def query_chat_session(
    chat_id: str,
    payload: schemas.ChatQuery,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    # Verify chat session exists and belongs to the user
    chat = db.query(models.Chat).filter(
        models.Chat.id == chat_id,
        models.Chat.user_id == current_user_id
    ).first()
    
    if not chat:
        raise HTTPException(status_code=404, detail="Chat session not found.")

    res = rag_service.generate_chat_response(
        db=db,
        chat_id=chat_id,
        query=payload.message,
        paper_id=chat.paper_id,
        user_id=current_user_id
    )
    return res


@router.get("/paper/{paper_id}", response_model=List[schemas.ChatOut])
def get_chats_by_paper(
    paper_id: str,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    """
    Get all chat sessions associated with a specific paper.
    """
    # Verify paper ownership
    paper = db.query(models.Paper).filter(
        models.Paper.id == paper_id,
        models.Paper.user_id == current_user_id
    ).first()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found or unauthorized.")
        
    return db.query(models.Chat).filter(
        models.Chat.paper_id == paper_id,
        models.Chat.user_id == current_user_id
    ).order_by(models.Chat.created_at.desc()).all()
