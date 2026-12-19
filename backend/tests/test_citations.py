import json
import unittest
from unittest.mock import Mock, patch

import fitz
from fastapi import HTTPException

from app import schemas
from app.routers.pdf import format_paper_citations
from app.services.pdf_processor import PDFProcessingError, PDFProcessor
from app.services.rag_service import RAGService, RAGServiceUnavailableError


class PDFReferenceExtractionTests(unittest.TestCase):
    @staticmethod
    def make_pdf(text):
        document = fitz.open()
        page = document.new_page()
        page.insert_text((72, 72), text)
        pdf_bytes = document.tobytes()
        document.close()
        return pdf_bytes

    def test_extracts_reference_section_and_stops_before_appendix(self):
        pdf_bytes = self.make_pdf(
            "Paper body\nReferences\n"
            "[1] Ada Lovelace. Analytical Engine. 1843.\n"
            "[2] Alan Turing. Computing Machinery. 1950.\n"
            "Appendix\nExcluded material."
        )

        section = PDFProcessor.extract_reference_section(pdf_bytes)

        self.assertIn("Ada Lovelace", section)
        self.assertIn("Alan Turing", section)
        self.assertNotIn("Excluded material", section)

    def test_returns_empty_when_document_has_no_reference_heading(self):
        pdf_bytes = self.make_pdf("A short paper without a bibliography.")
        self.assertEqual(PDFProcessor.extract_reference_section(pdf_bytes), "")

    def test_invalid_pdf_raises_a_safe_processing_error(self):
        with self.assertRaises(PDFProcessingError):
            PDFProcessor.extract_reference_section(b"not a PDF")


class CitationFormattingTests(unittest.TestCase):
    def setUp(self):
        self.service = RAGService()
        self.service.gemini_key = "configured-test-key"
        self.reference_text = "References\n[1] Ada Lovelace. Analytical Engine. 1843."

    def test_formats_only_entries_present_in_source_text(self):
        citations = [
            {
                "raw_reference": "[1] Ada Lovelace. Analytical Engine. 1843.",
                "formatted_citation": "Lovelace, A. (1843). Analytical Engine.",
            },
        ]
        with patch.object(self.service, "_generate_text", return_value=json.dumps(citations)) as generate:
            result = self.service.format_citations(self.reference_text, "apa")

        self.assertEqual(result, citations)
        self.assertIn("APA", generate.call_args.args[1][0]["parts"][0]["text"])

    def test_rejects_citations_not_found_in_source_text(self):
        fabricated = [
            {
                "raw_reference": "Invented Author. Invented title. 2024.",
                "formatted_citation": "Invented Author (2024). Invented title.",
            },
        ]
        with patch.object(self.service, "_generate_text", return_value=json.dumps(fabricated)):
            with self.assertRaises(RAGServiceUnavailableError):
                self.service.format_citations(self.reference_text, "apa")

    def test_rejects_malformed_provider_output(self):
        with patch.object(self.service, "_generate_text", return_value="not json"):
            with self.assertRaises(RAGServiceUnavailableError):
                self.service.format_citations(self.reference_text, "mla")


class CitationEndpointTests(unittest.TestCase):
    def test_endpoint_returns_source_backed_formatted_citations(self):
        paper = Mock(file_data=b"pdf bytes")
        db = Mock()
        db.query.return_value.filter.return_value.first.return_value = paper
        citations = [
            {
                "raw_reference": "[1] Ada Lovelace. Analytical Engine. 1843.",
                "formatted_citation": "Lovelace, A. (1843). Analytical Engine.",
            },
        ]

        with patch(
            "app.routers.pdf.PDFProcessor.extract_reference_section",
            return_value="References\n[1] Ada Lovelace. Analytical Engine. 1843.",
        ):
            with patch("app.routers.pdf.rag_service.format_citations", return_value=citations) as format_refs:
                result = format_paper_citations(
                    "paper-1",
                    schemas.CitationFormattingRequest(style="apa"),
                    db,
                    "user-1",
                )

        format_refs.assert_called_once()
        self.assertEqual(result, {"style": "apa", "citations": citations})

    def test_endpoint_rejects_papers_the_user_does_not_own(self):
        db = Mock()
        db.query.return_value.filter.return_value.first.return_value = None

        with self.assertRaises(HTTPException) as raised:
            format_paper_citations(
                "private-paper",
                schemas.CitationFormattingRequest(),
                db,
                "user-1",
            )

        self.assertEqual(raised.exception.status_code, 404)

    def test_endpoint_returns_safe_error_when_ai_formatting_is_unavailable(self):
        paper = Mock(file_data=b"pdf bytes")
        db = Mock()
        db.query.return_value.filter.return_value.first.return_value = paper

        with patch(
            "app.routers.pdf.PDFProcessor.extract_reference_section",
            return_value="References\n[1] Ada Lovelace. Analytical Engine. 1843.",
        ):
            with patch(
                "app.routers.pdf.rag_service.format_citations",
                side_effect=RAGServiceUnavailableError("private provider detail"),
            ):
                with self.assertRaises(HTTPException) as raised:
                    format_paper_citations(
                        "paper-1",
                        schemas.CitationFormattingRequest(),
                        db,
                        "user-1",
                    )

        self.assertEqual(raised.exception.status_code, 503)
        self.assertNotIn("private", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
