import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import HTTPException

from app.routers.pdf import export_paper_analysis


class PaperAnalysisExportTests(unittest.TestCase):
    def setUp(self):
        self.paper = SimpleNamespace(
            id="paper-1",
            title="A Research Study",
            filename="research.pdf",
        )
        self.analysis = SimpleNamespace(
            summary="Summary text.",
            research_gaps="Gap text.",
            literature_review="Literature context.",
            recommendations=[{"title": "Follow-up", "reason": "Test the hypothesis."}],
            created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
        )

    def make_db(self, paper=None, analysis=None):
        db = Mock()
        paper_query = Mock()
        paper_query.filter.return_value.first.return_value = paper
        analysis_query = Mock()
        analysis_query.filter.return_value.first.return_value = analysis
        db.query.side_effect = [paper_query, analysis_query]
        return db

    def test_export_contains_saved_analysis_and_download_headers(self):
        response = export_paper_analysis(
            "paper-1",
            self.make_db(self.paper, self.analysis),
            "user-1",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.media_type, "text/markdown")
        self.assertEqual(
            response.headers["content-disposition"],
            'attachment; filename="researchmind-analysis.md"',
        )
        content = response.body.decode("utf-8")
        for expected in ("A Research Study", "Summary text.", "Gap text.", "Follow-up"):
            self.assertIn(expected, content)

    def test_export_rejects_papers_the_user_does_not_own(self):
        with self.assertRaises(HTTPException) as raised:
            export_paper_analysis("private-paper", self.make_db(), "user-1")

        self.assertEqual(raised.exception.status_code, 404)

    def test_export_reports_analysis_still_pending(self):
        with self.assertRaises(HTTPException) as raised:
            export_paper_analysis(
                "paper-1",
                self.make_db(self.paper, None),
                "user-1",
            )

        self.assertEqual(raised.exception.status_code, 202)


if __name__ == "__main__":
    unittest.main()
