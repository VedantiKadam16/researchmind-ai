import datetime
import uuid
from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey, JSON, LargeBinary
from sqlalchemy.orm import relationship
from app.database import Base

class Paper(Base):
    __tablename__ = "papers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(255), nullable=False, index=True) # Clerk user ID
    filename = Column(String(255), nullable=False)
    s3_key = Column(String(512), nullable=False)
    s3_url = Column(Text, nullable=False)
    title = Column(String(512), nullable=True)
    abstract = Column(Text, nullable=True)
    word_count = Column(Integer, default=0)
    char_count = Column(Integer, default=0)
    file_data = Column(LargeBinary, nullable=True) # PDF binary data stored in DB
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    chats = relationship("Chat", back_populates="paper", cascade="all, delete-orphan")
    analysis = relationship("PaperAnalysis", uselist=False, back_populates="paper", cascade="all, delete-orphan")


class Chat(Base):
    __tablename__ = "chats"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(255), nullable=False, index=True)
    title = Column(String(255), default="Chat with Paper")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    paper = relationship("Paper", back_populates="chats")
    messages = relationship("ChatMessage", back_populates="chat", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    chat_id = Column(String(36), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(50), nullable=False) # "user" or "assistant"
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    chat = relationship("Chat", back_populates="messages")


class PaperAnalysis(Base):
    __tablename__ = "paper_analyses"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    paper_id = Column(String(36), ForeignKey("papers.id", ondelete="CASCADE"), nullable=False, unique=True)
    summary = Column(Text, nullable=True)
    research_gaps = Column(Text, nullable=True)
    literature_review = Column(Text, nullable=True)
    recommendations = Column(JSON, nullable=True) # list of recommended papers/actions
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    paper = relationship("Paper", back_populates="analysis")
