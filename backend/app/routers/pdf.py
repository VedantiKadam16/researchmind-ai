import logging
from fastapi import APIRouter, UploadFile, File, Depends, BackgroundTasks, HTTPException, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.auth import get_current_user
from app.services.pdf_processor import PDFProcessingError, PDFProcessor
from app.services.vector_service import (
    VectorServiceUnavailableError,
    vector_service,
)
from app.services.rag_service import RAGServiceUnavailableError, rag_service
from app.services.agent_service import orchestrator_agent
from typing import List

router = APIRouter(prefix="/papers", tags=["papers"])
logger = logging.getLogger(__name__)
MAX_PDF_UPLOAD_BYTES = 25 * 1024 * 1024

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
    file_bytes = file.file.read(MAX_PDF_UPLOAD_BYTES + 1)
    if len(file_bytes) > MAX_PDF_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="PDF exceeds the maximum upload size of 25 MiB.",
        )
    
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


@router.post("/search", response_model=schemas.PaperSearchResponse)
def search_papers(
    payload: schemas.PaperSearchRequest,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user),
):
    papers = db.query(models.Paper).filter(
        models.Paper.user_id == current_user_id,
        models.Paper.id.in_(payload.paper_ids),
    ).all()
    if len(papers) != len(payload.paper_ids):
        raise HTTPException(status_code=404, detail="One or more papers were not found.")

    try:
        matches = vector_service.query_papers_similar_chunks(
            paper_ids=payload.paper_ids,
            query=payload.query,
            user_id=current_user_id,
            top_k=payload.top_k,
        )
    except VectorServiceUnavailableError:
        raise HTTPException(
            status_code=503,
            detail="Semantic search is temporarily unavailable.",
        ) from None

    papers_by_id = {paper.id: paper for paper in papers}
    return {
        "results": [
            {
                **match,
                "title": papers_by_id[match["paper_id"]].title,
                "filename": papers_by_id[match["paper_id"]].filename,
            }
            for match in matches[:payload.top_k]
        ]
    }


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


@router.get("/{paper_id}/export")
def export_paper_analysis(
    paper_id: str,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user),
):
    paper = db.query(models.Paper).filter(
        models.Paper.id == paper_id,
        models.Paper.user_id == current_user_id,
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")

    analysis = db.query(models.PaperAnalysis).filter(
        models.PaperAnalysis.paper_id == paper_id,
    ).first()
    if not analysis:
        raise HTTPException(status_code=202, detail="Paper analysis is still being generated.")

    title = " ".join((paper.title or paper.filename).split())
    sections = [
        f"# {title}",
        "",
        f"Original file: {paper.filename}",
        f"Exported analysis created: {analysis.created_at.isoformat()}",
        "",
        "## Summary",
        analysis.summary or "No summary is available.",
        "",
        "## Research gaps",
        analysis.research_gaps or "No research-gap analysis is available.",
        "",
        "## Literature context",
        analysis.literature_review or "No literature context is available.",
        "",
        "## Recommendations",
    ]

    recommendations = analysis.recommendations or []
    for recommendation in recommendations:
        if not isinstance(recommendation, dict):
            continue
        recommendation_title = recommendation.get("title")
        reason = recommendation.get("reason")
        if isinstance(recommendation_title, str) and isinstance(reason, str):
            sections.extend([f"### {recommendation_title}", reason, ""])
    if not recommendations:
        sections.append("No recommendations are available.")

    return Response(
        content="\n".join(sections).rstrip() + "\n",
        media_type="text/markdown",
        headers={"Content-Disposition": 'attachment; filename="researchmind-analysis.md"'},
    )


@router.post("/{paper_id}/citations", response_model=schemas.CitationFormattingResponse)
def format_paper_citations(
    paper_id: str,
    payload: schemas.CitationFormattingRequest,
    db: Session = Depends(get_db),
    current_user_id: str = Depends(get_current_user),
):
    paper = db.query(models.Paper).filter(
        models.Paper.id == paper_id,
        models.Paper.user_id == current_user_id,
    ).first()
    if not paper or not paper.file_data:
        raise HTTPException(status_code=404, detail="Paper file not found.")

    try:
        reference_text = PDFProcessor.extract_reference_section(paper.file_data)
    except PDFProcessingError as exc:
        logger.warning("PDF reference extraction failed (%s).", type(exc).__name__)
        raise HTTPException(status_code=422, detail="Unable to extract references from this PDF.") from None

    if len(reference_text) > 20000:
        raise HTTPException(status_code=413, detail="The reference section is too long to format.")
    if not reference_text:
        return {"style": payload.style, "citations": []}

    try:
        citations = rag_service.format_citations(reference_text, payload.style)
    except RAGServiceUnavailableError:
        raise HTTPException(
            status_code=503,
            detail="Citation formatting is temporarily unavailable.",
        ) from None
    return {"style": payload.style, "citations": citations}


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
