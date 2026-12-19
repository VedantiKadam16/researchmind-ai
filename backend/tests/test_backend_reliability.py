import asyncio
import importlib
import io
import os
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
import requests
from starlette.datastructures import UploadFile

import app.database as database
import app.main as main_module
import app.config as config_module
from app.routers import pdf as pdf_router
from app.services.pdf_processor import PDFProcessor
from app.services.vector_service import VectorService


class DatabaseLifecycleTests(unittest.TestCase):
    def test_cors_origins_are_configurable_without_changing_defaults(self):
        with patch.dict(
            os.environ,
            {"CORS_ORIGINS": "https://app.example, https://admin.example, "},
        ):
            with patch("dotenv.load_dotenv"):
                config = importlib.reload(config_module)

        self.assertEqual(
            config.settings.CORS_ORIGINS,
            ["https://app.example", "https://admin.example"],
        )

    def test_database_schema_setup_is_scoped_to_app_lifespan(self):
        async def run_lifespan():
            async with main_module.app.router.lifespan_context(main_module.app):
                pass

        with patch.object(main_module.Base.metadata, "create_all") as create_all:
            with patch.object(main_module.engine, "dispose") as dispose:
                asyncio.run(run_lifespan())

        create_all.assert_called_once_with(bind=main_module.engine)
        dispose.assert_called_once_with()

    def test_database_session_rolls_back_and_closes_after_error(self):
        session = Mock()
        with patch.object(database, "SessionLocal", return_value=session):
            dependency = database.get_db()
            next(dependency)
            with self.assertRaisesRegex(RuntimeError, "request failed"):
                dependency.throw(RuntimeError("request failed"))

        session.rollback.assert_called_once_with()
        session.close.assert_called_once_with()


class UploadReliabilityTests(unittest.TestCase):
    class FakeDatabase:
        def __init__(self):
            self.paper = None

        def add(self, item):
            self.paper = item

        def commit(self):
            if self.paper.id is None:
                self.paper.id = "paper-test-id"

        def refresh(self, _item):
            pass

    def test_upload_handler_runs_synchronously_and_schedules_background_work(self):
        upload = UploadFile(filename="paper.PDF", file=io.BytesIO(b"pdf bytes"))
        db = self.FakeDatabase()
        background_tasks = Mock()
        extracted = {
            "text": "paper text",
            "title": "Paper",
            "abstract": "Abstract",
            "word_count": 2,
            "char_count": 10,
        }

        with patch.object(PDFProcessor, "extract_text_and_metadata", return_value=extracted):
            with patch.object(PDFProcessor, "chunk_text", return_value=[]):
                with patch("app.database.SessionLocal", return_value=Mock()):
                    result = pdf_router.upload_paper(
                        background_tasks,
                        upload,
                        db,
                        "user-test",
                    )

        self.assertEqual(result.id, "paper-test-id")
        self.assertEqual(result.user_id, "user-test")
        self.assertEqual(db.paper.file_data, b"pdf bytes")
        self.assertEqual(background_tasks.add_task.call_count, 2)

    def test_pdf_parse_failure_returns_safe_client_error(self):
        upload = UploadFile(filename="paper.pdf", file=io.BytesIO(b"invalid"))
        with patch.object(
            PDFProcessor,
            "extract_text_and_metadata",
            side_effect=ValueError("private parser detail"),
        ):
            with self.assertLogs("app.routers.pdf", level="WARNING") as captured:
                with self.assertRaises(HTTPException) as raised:
                    pdf_router.upload_paper(
                        Mock(),
                        upload,
                        self.FakeDatabase(),
                        "user-test",
                    )

        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(raised.exception.detail, "Unable to process the uploaded PDF.")
        self.assertNotIn("private parser detail", str(captured.output))

    def test_upload_rejects_files_over_size_limit_before_processing(self):
        upload = UploadFile(filename="large.pdf", file=io.BytesIO(b"123456789"))
        db = self.FakeDatabase()
        with patch.object(pdf_router, "MAX_PDF_UPLOAD_BYTES", 8):
            with patch.object(PDFProcessor, "extract_text_and_metadata") as extract:
                with self.assertRaises(HTTPException) as raised:
                    pdf_router.upload_paper(Mock(), upload, db, "user-test")

        self.assertEqual(raised.exception.status_code, 413)
        self.assertEqual(
            raised.exception.detail,
            "PDF exceeds the maximum upload size of 25 MiB.",
        )
        extract.assert_not_called()
        self.assertIsNone(db.paper)

    def test_background_analysis_failure_is_logged_and_session_rolled_back(self):
        session = Mock()
        with patch("app.routers.pdf.orchestrator_agent.analyze_paper", side_effect=RuntimeError("private")):
            with self.assertLogs("app.routers.pdf", level="ERROR") as captured:
                pdf_router.run_agent_analysis_in_background("paper-id", "text", Mock(return_value=session))

        session.rollback.assert_called_once_with()
        session.close.assert_called_once_with()
        self.assertNotIn("private", str(captured.output))

    def test_vector_cleanup_failure_preserves_paper_record(self):
        db = Mock()
        paper = Mock(id="paper-id")
        db.query.return_value.filter.return_value.first.return_value = paper

        with patch.object(pdf_router.vector_service, "delete_paper_vectors", return_value=False):
            with self.assertRaises(HTTPException) as raised:
                pdf_router.delete_paper("paper-id", db, "user-test")

        self.assertEqual(raised.exception.status_code, 503)
        db.delete.assert_not_called()
        db.commit.assert_not_called()


class VectorServiceReliabilityTests(unittest.TestCase):
    def setUp(self):
        with patch.multiple(
            "app.services.vector_service.settings",
            PINECONE_API_KEY="",
            PINECONE_INDEX_NAME="",
        ):
            self.service = VectorService()
        self.service.pc = Mock()
        self.service.index = Mock()
        self.service.gemini_key = ""

    def test_missing_embedding_configuration_never_creates_fake_vectors(self):
        self.assertIsNone(self.service._get_embedding("paper text"))
        self.assertFalse(
            self.service.upsert_paper_chunks(
                "paper-id",
                [{"chunk_id": 0, "text": "paper text"}],
                "user-id",
            )
        )
        self.service.index.upsert.assert_not_called()

    def test_embedding_request_failure_skips_upsert_and_search(self):
        self.service.gemini_key = "configured-test-key"
        with patch(
            "app.services.vector_service.requests.post",
            side_effect=requests.ConnectionError("private provider detail"),
        ):
            with self.assertLogs("app.services.vector_service", level="WARNING") as captured:
                upserted = self.service.upsert_paper_chunks(
                    "paper-id",
                    [{"chunk_id": 0, "text": "paper text"}],
                    "user-id",
                )
                results = self.service.query_similar_chunks("paper-id", "query")

        self.assertFalse(upserted)
        self.assertEqual(results, [])
        self.service.index.upsert.assert_not_called()
        self.service.index.query.assert_not_called()
        self.assertNotIn("private provider detail", str(captured.output))

    def test_vector_delete_failure_is_reported_for_retry(self):
        self.service.vector_configured = True
        self.service.index.delete.side_effect = RuntimeError("private provider detail")
        with self.assertLogs("app.services.vector_service", level="ERROR") as captured:
            deleted = self.service.delete_paper_vectors("paper-id")

        self.assertFalse(deleted)
        self.assertNotIn("private provider detail", str(captured.output))

    def test_unconfigured_vector_store_does_not_block_paper_deletion(self):
        self.service.vector_configured = False
        self.service.pc = None
        self.service.index = None

        self.assertTrue(self.service.delete_paper_vectors("paper-id"))


class PdfProcessorTests(unittest.TestCase):
    def test_chunking_rejects_overlap_that_would_not_make_progress(self):
        with self.assertRaises(ValueError):
            PDFProcessor.chunk_text("text", chunk_size=10, chunk_overlap=10)

    def test_chunking_preserves_valid_overlapping_chunks(self):
        chunks = PDFProcessor.chunk_text("abcdefghijkl", chunk_size=6, chunk_overlap=2)
        self.assertEqual([chunk["text"] for chunk in chunks], ["abcdef", "efghij", "ijkl"])


if __name__ == "__main__":
    unittest.main()
