from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime

# Chat Message schemas
class ChatMessageBase(BaseModel):
    role: str
    content: str

class ChatMessageCreate(ChatMessageBase):
    pass

class ChatMessageOut(ChatMessageBase):
    id: str
    chat_id: str
    created_at: datetime

    class Config:
        from_attributes = True

# Chat Session schemas
class ChatBase(BaseModel):
    title: str

class ChatCreate(BaseModel):
    paper_id: str
    title: Optional[str] = "Chat with Paper"

class ChatOut(BaseModel):
    id: str
    paper_id: str
    user_id: str
    title: str
    created_at: datetime
    messages: List[ChatMessageOut] = Field(default_factory=list)

    class Config:
        from_attributes = True

# Paper schemas
class PaperBase(BaseModel):
    filename: str
    s3_url: str
    title: Optional[str] = None
    abstract: Optional[str] = None

class PaperCreate(PaperBase):
    s3_key: str
    user_id: str
    word_count: int
    char_count: int

class PaperOut(PaperBase):
    id: str
    user_id: str
    word_count: int
    char_count: int
    created_at: datetime

    class Config:
        from_attributes = True

# Analysis schemas
class PaperAnalysisBase(BaseModel):
    summary: Optional[str] = None
    research_gaps: Optional[str] = None
    literature_review: Optional[str] = None
    recommendations: Optional[List[Dict[str, Any]]] = None

class PaperAnalysisOut(PaperAnalysisBase):
    id: str
    paper_id: str
    created_at: datetime

    class Config:
        from_attributes = True

# RAG schemas
class ChatQuery(BaseModel):
    message: str

class ChatResponse(BaseModel):
    response: str
    sources: List[Dict[str, Any]]
