from pydantic import BaseModel, Field, field_validator
from typing import List, Dict, Any, Literal, Optional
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


class SelectedPaperIds(BaseModel):
    paper_ids: List[str] = Field(min_length=1, max_length=20)

    @field_validator("paper_ids")
    @classmethod
    def require_distinct_paper_ids(cls, value: List[str]) -> List[str]:
        if any(not paper_id.strip() for paper_id in value):
            raise ValueError("Paper IDs must not be empty.")
        if len(set(value)) != len(value):
            raise ValueError("Paper IDs must be unique.")
        return value


class SelectedPaperQuery(SelectedPaperIds):
    query: str = Field(min_length=1, max_length=1000)

    @field_validator("query")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Search query must contain non-whitespace characters.")
        return normalized


class PaperSearchRequest(SelectedPaperQuery):
    top_k: int = Field(default=5, ge=1, le=10)


class MultiPaperQuestionRequest(SelectedPaperQuery):
    pass


class PaperComparisonRequest(SelectedPaperIds):
    paper_ids: List[str] = Field(min_length=2, max_length=5)


class CitationFormattingRequest(BaseModel):
    style: Literal["apa", "mla", "ieee", "chicago"] = "apa"


class FormattedCitation(BaseModel):
    raw_reference: str
    formatted_citation: str


class CitationFormattingResponse(BaseModel):
    style: Literal["apa", "mla", "ieee", "chicago"]
    citations: List[FormattedCitation]


class PaperSearchResult(BaseModel):
    paper_id: str
    title: str | None
    filename: str
    chunk_id: int | None
    text: str
    score: float


class PaperSearchResponse(BaseModel):
    results: List[PaperSearchResult]


class MultiPaperAnswerResponse(BaseModel):
    response: str
    sources: List[PaperSearchResult]
