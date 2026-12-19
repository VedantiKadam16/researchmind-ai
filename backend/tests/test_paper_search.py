import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app import schemas
from app.routers import pdf as pdf_router
from app.services.vector_service import VectorService, VectorServiceUnavailableError


class PaperSearchRequestTests(unittest.TestCase):
    def test_query_is_trimmed_and_paper_ids_must_be_unique(self):
        request = schemas.PaperSearchRequest(
            query="  graph neural networks  ",
            paper_ids=["paper-1", "paper-2"],
        )
        self.assertEqual(request.query, "graph neural networks")

        with self.assertRaises(ValidationError):
            schemas.PaperSearchRequest(
                query="query",
                paper_ids=["paper-1", "paper-1"],
            )

    def test_query_and_selected_paper_count_are_bounded(self):
        with self.assertRaises(ValidationError):
            schemas.PaperSearchRequest(query="   ", paper_ids=["paper-1"])
        with self.assertRaises(ValidationError):
            schemas.PaperSearchRequest(
                query="query",
                paper_ids=[f"paper-{index}" for index in range(21)],
            )


class VectorPaperSearchTests(unittest.TestCase):
    def setUp(self):
        with patch.multiple(
            "app.services.vector_service.settings",
            PINECONE_API_KEY="",
            PINECONE_INDEX_NAME="",
        ):
            self.service = VectorService()
        self.service.pc = Mock()
        self.service.index = Mock()
        self.service.gemini_key = "test-gemini-key"

    def test_searches_owned_namespaces_and_ranks_matches_across_papers(self):
        self.service.index.query.side_effect = [
            {
                "matches": [
                    {"metadata": {"chunk_id": 0, "text": "first paper"}, "score": 0.4},
                ],
            },
            {
                "matches": [
                    {"metadata": {"chunk_id": 2, "text": "best match"}, "score": 0.9},
                    {"metadata": {"chunk_id": 3, "text": "invalid score"}, "score": None},
                ],
            },
        ]

        with patch.object(self.service, "_get_embedding", return_value=[0.1, 0.2]) as embed:
            results = self.service.query_papers_similar_chunks(
                ["paper-1", "paper-2"],
                "research query",
                "user-1",
                top_k=1,
            )

        embed.assert_called_once_with("research query")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["text"], "best match")
        self.assertEqual(results[0]["paper_id"], "paper-2")
        self.assertEqual(self.service.index.query.call_count, 2)
        self.service.index.query.assert_any_call(
            namespace="paper-1",
            vector=[0.1, 0.2],
            top_k=1,
            include_metadata=True,
            filter={"paper_id": "paper-1", "user_id": "user-1"},
        )

    def test_missing_embedding_fails_search_without_querying_index(self):
        with patch.object(self.service, "_get_embedding", return_value=None):
            with self.assertRaises(VectorServiceUnavailableError):
                self.service.query_papers_similar_chunks(
                    ["paper-1"],
                    "query",
                    "user-1",
                )

        self.service.index.query.assert_not_called()

    def test_provider_failure_raises_safe_service_error(self):
        self.service.index.query.side_effect = RuntimeError("sensitive provider detail")
        with patch.object(self.service, "_get_embedding", return_value=[0.1]):
            with self.assertLogs("app.services.vector_service", level="ERROR") as captured:
                with self.assertRaises(VectorServiceUnavailableError) as raised:
                    self.service.query_papers_similar_chunks(
                        ["paper-1"],
                        "query",
                        "user-1",
                    )

        self.assertEqual(str(raised.exception), "Vector search failed.")
        self.assertNotIn("sensitive provider detail", str(captured.output))


class PaperSearchEndpointTests(unittest.TestCase):
    def test_search_returns_metadata_for_only_the_owned_papers(self):
        papers = [
            Mock(id="paper-1", title="First paper", filename="first.pdf"),
            Mock(id="paper-2", title=None, filename="second.pdf"),
        ]
        db = Mock()
        db.query.return_value.filter.return_value.all.return_value = papers
        payload = schemas.PaperSearchRequest(
            query="research query",
            paper_ids=["paper-1", "paper-2"],
        )
        matches = [
            {
                "paper_id": "paper-2",
                "chunk_id": 4,
                "text": "Relevant passage",
                "score": 0.87,
            },
        ]

        with patch.object(
            pdf_router.vector_service,
            "query_papers_similar_chunks",
            return_value=matches,
        ) as search:
            response = pdf_router.search_papers(payload, db, "user-1")

        search.assert_called_once_with(
            paper_ids=["paper-1", "paper-2"],
            query="research query",
            user_id="user-1",
            top_k=5,
        )
        self.assertEqual(response["results"][0]["title"], None)
        self.assertEqual(response["results"][0]["filename"], "second.pdf")
        self.assertEqual(response["results"][0]["text"], "Relevant passage")

    def test_search_rejects_papers_the_user_does_not_own(self):
        db = Mock()
        db.query.return_value.filter.return_value.all.return_value = []
        payload = schemas.PaperSearchRequest(query="query", paper_ids=["private-paper"])

        with patch.object(pdf_router.vector_service, "query_papers_similar_chunks") as search:
            with self.assertRaises(HTTPException) as raised:
                pdf_router.search_papers(payload, db, "user-1")

        self.assertEqual(raised.exception.status_code, 404)
        search.assert_not_called()

    def test_search_returns_safe_error_when_vector_provider_is_unavailable(self):
        db = Mock()
        db.query.return_value.filter.return_value.all.return_value = [
            Mock(id="paper-1", title="First paper", filename="first.pdf"),
        ]
        payload = schemas.PaperSearchRequest(query="query", paper_ids=["paper-1"])

        with patch.object(
            pdf_router.vector_service,
            "query_papers_similar_chunks",
            side_effect=VectorServiceUnavailableError("private diagnostic"),
        ):
            with self.assertRaises(HTTPException) as raised:
                pdf_router.search_papers(payload, db, "user-1")

        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(raised.exception.detail, "Semantic search is temporarily unavailable.")


if __name__ == "__main__":
    unittest.main()
