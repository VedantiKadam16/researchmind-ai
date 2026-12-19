import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests

from app.services.agent_service import (
    BaseAgent,
    GEMINI_UNAVAILABLE_MESSAGE as AGENT_UNAVAILABLE_MESSAGE,
    OrchestratorAgent,
    RecommendationsAgent,
)
from app.services.rag_service import GEMINI_UNAVAILABLE_MESSAGE, RAGService
from app.services.vector_service import VectorService


class GeminiErrorHandlingTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
        self.chunks = [{"chunk_id": "chunk-1", "text": "Research context", "score": 0.9}]

    def make_http_error(self, message, status_code=502):
        response = Mock()
        response.status_code = status_code
        return requests.HTTPError(message, response=response)

    @patch("app.services.rag_service.vector_service.query_similar_chunks")
    @patch("app.services.rag_service.requests.post")
    def test_chat_error_is_safe_in_response_logs_and_persisted_messages(self, post, query_chunks):
        api_key = "gemini-sensitive-key"
        upstream_body = "provider-internal-error"
        query_chunks.return_value = self.chunks
        post.side_effect = self.make_http_error(f"{api_key} {upstream_body}")
        service = RAGService()
        service.gemini_key = api_key

        with self.assertLogs("app.services.rag_service", level="WARNING") as captured:
            result = service.generate_chat_response(self.db, "chat-1", "Question?", "paper-1", "user-1")

        self.assertEqual(result["response"], GEMINI_UNAVAILABLE_MESSAGE)
        stored_messages = [call.args[0].content for call in self.db.add.call_args_list]
        self.assertEqual(stored_messages[1], GEMINI_UNAVAILABLE_MESSAGE)
        for value in (result["response"], stored_messages[1], str(captured.output)):
            self.assertNotIn(api_key, value)
            self.assertNotIn(upstream_body, value)

        request_url = post.call_args.args[0]
        self.assertNotIn(api_key, request_url)
        self.assertNotIn("?key=", request_url)
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], api_key)

    @patch("app.services.rag_service.vector_service.query_similar_chunks")
    @patch("app.services.rag_service.requests.post")
    def test_successful_chat_response_is_preserved(self, post, query_chunks):
        query_chunks.return_value = self.chunks
        post.return_value.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Grounded answer"}]}}]
        }
        service = RAGService()
        service.gemini_key = "configured-test-key"

        result = service.generate_chat_response(self.db, "chat-1", "Question?", "paper-1", "user-1")

        self.assertEqual(result["response"], "Grounded answer")
        self.assertEqual(self.db.add.call_args_list[1].args[0].content, "Grounded answer")

    @patch("app.services.rag_service.vector_service.query_similar_chunks")
    @patch("app.services.rag_service.requests.post")
    def test_chat_history_query_is_limited_to_latest_ten_in_order(self, post, query_chunks):
        messages = [
            Mock(role="user", content=f"history-{index}")
            for index in reversed(range(2, 12))
        ]
        self.db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = messages
        query_chunks.return_value = self.chunks
        post.return_value.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Answer"}]}}]
        }
        service = RAGService()
        service.gemini_key = "configured-test-key"

        service.generate_chat_response(self.db, "chat-1", "current question", "paper-1", "user-1")

        self.db.query.return_value.filter.return_value.order_by.return_value.limit.assert_called_once_with(10)
        contents = post.call_args.kwargs["json"]["contents"]
        self.assertEqual(len(contents), 11)
        self.assertEqual(contents[0]["parts"][0]["text"], "history-2")
        self.assertEqual(contents[-1]["parts"][0]["text"], "current question")

    @patch("app.services.rag_service.vector_service.query_similar_chunks")
    def test_missing_chat_api_key_does_not_generate_simulated_answer(self, query_chunks):
        query_chunks.return_value = self.chunks
        service = RAGService()
        service.gemini_key = ""

        result = service.generate_chat_response(self.db, "chat-1", "Question?", "paper-1", "user-1")

        self.assertEqual(result["response"], GEMINI_UNAVAILABLE_MESSAGE)
        self.assertNotIn("simulated", result["response"].lower())
        self.assertEqual(self.db.add.call_args_list[1].args[0].content, GEMINI_UNAVAILABLE_MESSAGE)

    @patch("app.services.rag_service.vector_service.query_similar_chunks", return_value=[])
    def test_metadata_fallback_handles_missing_abstract(self, query_chunks):
        paper_query = Mock()
        paper_query.filter.return_value.first.return_value = SimpleNamespace(
            title=None,
            abstract=None,
        )
        message_query = Mock()
        message_query.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
        self.db.query.side_effect = [paper_query, message_query]
        service = RAGService()
        service.gemini_key = ""

        result = service.generate_chat_response(
            self.db,
            "chat-1",
            "Question?",
            "paper-1",
            "user-1",
        )

        self.assertEqual(result["sources"], [{"source": "Database metadata", "text": ""}])

    @patch("app.services.agent_service.requests.post")
    def test_agent_error_does_not_expose_key_or_upstream_details(self, post):
        api_key = "gemini-agent-sensitive-key"
        upstream_body = "private-upstream-detail"
        post.side_effect = self.make_http_error(f"{api_key} {upstream_body}")
        agent = BaseAgent(api_key)

        with self.assertLogs("app.services.agent_service", level="WARNING") as captured:
            result = agent._call_gemini("system", "prompt")

        self.assertEqual(result, AGENT_UNAVAILABLE_MESSAGE)
        self.assertNotIn(api_key, result + str(captured.output))
        self.assertNotIn(upstream_body, result + str(captured.output))
        self.assertNotIn(api_key, post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], api_key)

    def test_missing_agent_api_key_does_not_return_simulated_analysis(self):
        agent = OrchestratorAgent()
        agent.api_key = ""

        result = agent.analyze_paper("Paper content")

        self.assertEqual(result["summary"], AGENT_UNAVAILABLE_MESSAGE)
        self.assertEqual(result["recommendations"], [])
        self.assertNotIn("simulated", result["summary"].lower())

    def test_invalid_recommendation_json_does_not_return_fabricated_papers(self):
        agent = RecommendationsAgent("configured-test-key")
        with patch.object(agent, "_call_gemini", return_value=AGENT_UNAVAILABLE_MESSAGE):
            self.assertEqual(agent.run("Paper content"), [])

    def test_recommendation_json_must_match_response_schema(self):
        agent = RecommendationsAgent("configured-test-key")
        with patch.object(agent, "_call_gemini", return_value='{"title": "not a list"}'):
            self.assertEqual(agent.run("Paper content"), [])

    @patch("app.services.vector_service.requests.post")
    def test_embedding_error_does_not_log_key_or_include_it_in_url(self, post):
        api_key = "gemini-vector-sensitive-key"
        upstream_body = "private-vector-provider-detail"
        post.side_effect = self.make_http_error(f"{api_key} {upstream_body}")
        service = VectorService()
        service.gemini_key = api_key

        with self.assertLogs("app.services.vector_service", level="WARNING") as captured:
            embedding = service._get_embedding("query")

        self.assertIsNone(embedding)
        self.assertNotIn(api_key, str(captured.output))
        self.assertNotIn(upstream_body, str(captured.output))
        self.assertNotIn(api_key, post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], api_key)


if __name__ == "__main__":
    unittest.main()
