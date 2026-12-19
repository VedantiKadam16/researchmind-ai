import logging
from fastapi import APIRouter, UploadFile, File, Depends, BackgroundTasks, HTTPException, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.services.pdf_processor import PDFProcessor
from app.services.vector_service import vector_service
from app.services.agent_service import orchestrator_agent
from typing import List

router = APIRouter(prefix="/papers", tags=["papers"])
logger = logging.getLogger(__name__)

def run_agent_analysis_in_background(paper_id: str, text: str, db_session_maker):
    """
    Background worker to run multi-agent summary and reviews.
    """
    db = db_session_maker()
    try:
        # Run agents
        analysis_result = orchestrator_agent.analyze_paper(text)
        
        # Save to DB
        analysis = models.PaperAnalysis(
            paper_id=paper_id,
            summary=analysis_result["summary"],
            research_gaps=analysis_result["research_gaps"],
            literature_review=analysis_result["literature_review"],
            recommendations=analysis_result["recommendations"]
        )
        db.add(analysis)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error(
            "Background agent analysis failed for paper %s (%s).",
            paper_id,
            type(exc).__name__,
        )
    finally:
        db.close()


@router.post("/upload", response_model=schemas.PaperOut)
def upload_paper(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    # 1. Read file bytes
    file_bytes = file.file.read()
    
    # 2. Extract PDF text & metadata
    try:
        extracted = PDFProcessor.extract_text_and_metadata(file_bytes)
    except Exception as exc:
        logger.warning("PDF parsing failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=422, detail="Unable to process the uploaded PDF.") from None

    # 3. Create database record (storing PDF binary data in file_data column)
    paper = models.Paper(
        user_id=current_user_id,
        filename=file.filename,
        s3_key="",
        s3_url="",
        title=extracted["title"],
        abstract=extracted["abstract"],
        word_count=extracted["word_count"],
        char_count=extracted["char_count"],
        file_data=file_bytes
    )
    db.add(paper)
    db.commit()
    db.refresh(paper)

    # Update references to local download endpoint
    paper.s3_key = f"papers/{paper.id}/{file.filename}"
    paper.s3_url = f"/api/v1/papers/{paper.id}/download"
    db.commit()
    db.refresh(paper)

    # 4. Chunk and upsert vectors to Pinecone
    chunks = PDFProcessor.chunk_text(extracted["text"])
    background_tasks.add_task(
        vector_service.upsert_paper_chunks,
        paper_id=paper.id,
        chunks=chunks,
        user_id=current_user_id
    )

    # 5. Run multi-agent analysis asynchronously
    from app.database import SessionLocal
    background_tasks.add_task(
        run_agent_analysis_in_background,
        paper_id=paper.id,
        text=extracted["text"],
        db_session_maker=SessionLocal
    )

    return paper


@router.get("/", response_model=List[schemas.PaperOut])
def get_user_papers(
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    """
    Get all uploaded research papers for the authenticated user.
    """
    return db.query(models.Paper).filter(models.Paper.user_id == current_user_id).order_by(models.Paper.created_at.desc()).all()


@router.get("/{paper_id}", response_model=schemas.PaperOut)
def get_paper_details(
    paper_id: str,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    paper = db.query(models.Paper).filter(
        models.Paper.id == paper_id, 
        models.Paper.user_id == current_user_id
    ).first()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return paper


@router.delete("/{paper_id}")
def delete_paper(
    paper_id: str,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    paper = db.query(models.Paper).filter(
        models.Paper.id == paper_id,
        models.Paper.user_id == current_user_id
    ).first()
    
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    
    # Keep the database record if external vector cleanup fails so deletion can be retried.
    if not vector_service.delete_paper_vectors(paper.id):
        raise HTTPException(
            status_code=503,
            detail="Paper resources could not be deleted. Please retry.",
        )
    
    # Delete from DB
    db.delete(paper)
    db.commit()
    
    return {"success": True, "message": "Paper and associated data deleted."}


@router.get("/{paper_id}/download")
def download_paper(
    paper_id: str,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user)
):
    """
    Download the PDF file directly from the PostgreSQL database.
    """
    paper = db.query(models.Paper).filter(
        models.Paper.id == paper_id,
        models.Paper.user_id == current_user_id
    ).first()
    
    if not paper or not paper.file_data:
        raise HTTPException(status_code=404, detail="Paper file not found.")
        
    return Response(
        content=paper.file_data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={paper.filename}"
        }
    )
