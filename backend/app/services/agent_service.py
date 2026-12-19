import logging
import requests
import json
import re
from app.config import settings
from typing import Dict, Any, List

logger = logging.getLogger(__name__)
GEMINI_UNAVAILABLE_MESSAGE = "AI analysis is temporarily unavailable. Please try again later."

class BaseAgent:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
        self.headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

    def _call_gemini(self, system_instruction: str, user_prompt: str) -> str:
        if not self.api_key:
            return GEMINI_UNAVAILABLE_MESSAGE
            
        data = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}]
        }
        
        try:
            res = requests.post(self.url, headers=self.headers, json=data, timeout=30)
            res.raise_for_status()
            res_json = res.json()
        except requests.RequestException as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            logger.warning(
                "Gemini analysis request failed (%s, HTTP %s).",
                type(exc).__name__,
                status_code,
            )
            return GEMINI_UNAVAILABLE_MESSAGE

        candidates = res_json.get("candidates") if isinstance(res_json, dict) else None
        candidate = candidates[0] if isinstance(candidates, list) and candidates else None
        content = candidate.get("content") if isinstance(candidate, dict) else None
        parts = content.get("parts") if isinstance(content, dict) else None
        generated_text = (
            parts[0].get("text")
            if isinstance(parts, list) and parts and isinstance(parts[0], dict)
            else None
        )
        return generated_text if isinstance(generated_text, str) and generated_text else GEMINI_UNAVAILABLE_MESSAGE

class SummarizationAgent(BaseAgent):
    def run(self, text_sample: str) -> str:
        sys_inst = "You are an expert academic Summarization Agent."
        prompt = (
            "Analyze the following research paper text and generate a structured summary including:\n"
            "1. Introduction & Objectives\n"
            "2. Proposed Methodology\n"
            "3. Key Contributions & Results\n"
            "4. Main Conclusions\n\n"
            "Use clear headings and professional academic tone.\n\n"
            f"Paper text sample:\n{text_sample[:8000]}"
        )
        return self._call_gemini(sys_inst, prompt)

class ResearchGapAgent(BaseAgent):
    def run(self, text_sample: str) -> str:
        sys_inst = "You are a critical Peer Reviewer / Research Gap Agent."
        prompt = (
            "Analyze the following research paper text and identify 3-5 concrete research gaps or limitations.\n"
            "For each gap, explain:\n"
            "- What the paper missed or did not solve.\n"
            "- Why it is an important gap.\n"
            "- Suggested future work to address this gap.\n\n"
            f"Paper text sample:\n{text_sample[:8000]}"
        )
        return self._call_gemini(sys_inst, prompt)

class LiteratureReviewAgent(BaseAgent):
    def run(self, text_sample: str) -> str:
        sys_inst = "You are an Academic Historian / Literature Review Agent."
        prompt = (
            "Analyze the following paper and write a concise, professional literature review section.\n"
            "Synthesize how the paper relates to prior research, where it sits in the state of the art, "
            "and what historical background supports this field of study.\n\n"
            f"Paper text sample:\n{text_sample[:8000]}"
        )
        return self._call_gemini(sys_inst, prompt)

class RecommendationsAgent(BaseAgent):
    def run(self, text_sample: str) -> List[Dict[str, Any]]:
        sys_inst = "You are a Research recommender agent."
        prompt = (
            "Analyze the paper details and recommend 3 related research titles or follow-up project suggestions.\n"
            "Format the output strictly as a JSON list of objects, each having 'title' (string) and 'reason' (string).\n"
            "Do not output markdown codeblocks around the JSON, return ONLY the raw JSON string.\n\n"
            f"Paper text sample:\n{text_sample[:8000]}"
        )
        response = self._call_gemini(sys_inst, prompt)
        
        try:
            content = response.strip()
            if content.startswith("```"):
                content = re.sub(r'^```json\s*|```$', '', content, flags=re.MULTILINE)
            recommendations = json.loads(content)
            if not isinstance(recommendations, list) or any(
                not isinstance(item, dict)
                or not isinstance(item.get("title"), str)
                or not isinstance(item.get("reason"), str)
                for item in recommendations
            ):
                logger.warning("Recommendations response did not match the expected schema.")
                return []
            return recommendations
        except (json.JSONDecodeError, TypeError):
            logger.warning("Recommendations response was not valid JSON.")
            return []

class OrchestratorAgent:
    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        self.summarizer = SummarizationAgent(self.api_key)
        self.gap_analyzer = ResearchGapAgent(self.api_key)
        self.lit_reviewer = LiteratureReviewAgent(self.api_key)
        self.recommender = RecommendationsAgent(self.api_key)

    def analyze_paper(self, paper_text: str) -> dict:
        """
        Orchestrates the multi-agent system to analyze the paper.
        """
        if not self.api_key:
            logger.warning("Gemini analysis skipped because the API key is not configured.")
            return {
                "summary": GEMINI_UNAVAILABLE_MESSAGE,
                "research_gaps": GEMINI_UNAVAILABLE_MESSAGE,
                "literature_review": GEMINI_UNAVAILABLE_MESSAGE,
                "recommendations": []
            }

        # Run agents
        summary = self.summarizer.run(paper_text)
        gaps = self.gap_analyzer.run(paper_text)
        lit_review = self.lit_reviewer.run(paper_text)
        recs = self.recommender.run(paper_text)

        return {
            "summary": summary,
            "research_gaps": gaps,
            "literature_review": lit_review,
            "recommendations": recs
        }

orchestrator_agent = OrchestratorAgent()
