import fitz # PyMuPDF
import re
from typing import List, Dict, Any


class PDFProcessingError(ValueError):
    pass


class PDFProcessor:
    @staticmethod
    def extract_text_and_metadata(pdf_bytes: bytes) -> dict:
        """
        Extracts raw text and metadata from PDF bytes.
        """
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            text = "".join(page.get_text() for page in doc)
            title = doc.metadata.get("title", "")
        
        # Clean text
        text_clean = re.sub(r'\s+', ' ', text).strip()
        
        # Simple word count and statistics
        words = text_clean.split()
        word_count = len(words)
        char_count = len(text_clean)
        
        # Try to parse title & abstract
        if not title and len(words) > 5:
            # Fallback to first few words
            title = " ".join(words[:6]) + "..."
            
        abstract = ""
        abstract_match = re.search(r'(?i)abstract[\s\S]{1,1500}?(?=(introduction|keywords|1\s+\w+))', text_clean)
        if abstract_match:
            abstract = abstract_match.group(0).strip()
        else:
            abstract = " ".join(words[20:150]) + "..."

        return {
            "text": text_clean,
            "title": title,
            "abstract": abstract,
            "word_count": word_count,
            "char_count": char_count
        }

    @staticmethod
    def extract_reference_section(pdf_bytes: bytes) -> str:
        """Return the document's bibliography text without inventing entries."""
        try:
            with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
                text = "\n".join(page.get_text("text") for page in doc)
        except (fitz.FileDataError, RuntimeError, ValueError) as exc:
            raise PDFProcessingError("Unable to read PDF reference text.") from exc

        start = re.search(
            r"(?im)^\s*(?:references|bibliography|works cited)\s*:?\s*$",
            text,
        )
        if not start:
            return ""

        section = text[start.end():]
        end = re.search(
            r"(?im)^\s*(?:appendix(?:es)?|acknowledg(?:e)?ments|author contributions|funding|conflict of interest|supplementary material)\s*:?\s*$",
            section,
        )
        if end:
            section = section[:end.start()]
        return section.strip()

    @staticmethod
    def chunk_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[Dict[str, Any]]:
        """
        Splits text into chunks of chunk_size with overlap.
        """
        if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("chunk_size must be positive and chunk_overlap must be smaller than chunk_size.")

        chunks = []
        start = 0
        text_len = len(text)
        
        chunk_idx = 0
        while start < text_len:
            end = min(start + chunk_size, text_len)
            chunk_text = text[start:end]
            
            chunks.append({
                "chunk_id": chunk_idx,
                "text": chunk_text
            })
            
            start += (chunk_size - chunk_overlap)
            chunk_idx += 1
            
        return chunks
