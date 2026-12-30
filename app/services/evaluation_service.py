import asyncio
from typing import Any

from app.models.evaluation import EvaluationResult
from app.services.groq_service import GroqService


EVALUATION_SYSTEM_PROMPT = (
    "You are an interview answer evaluator. Evaluate only the candidate answer "
    "content against the question and role. Use the supplied rubric. Do not "
    "infer ability from identity, appearance, accent, or personality. "
    "Return exactly one valid JSON object and no markdown or explanatory text."
)


class EvaluationService:
    def __init__(self, groq_service: GroqService | None = None) -> None:
        self.groq_service = groq_service or GroqService()

    async def evaluate(
        self,
        target_role: str,
        turns: list[dict[str, Any]],
    ) -> EvaluationResult:
        serialized = "\n".join(
            (
                f"Question ID: {turn['question_id']}\n"
                f"Question: {turn['question']}\n"
                f"Answer: {turn['answer_text']}\n"
            )
            for turn in turns
        )
        user_prompt = (
            f"Target role: {target_role}\n"
            "Scoring rubric: relevance 30%, accuracy 30%, structure 20%, "
            "examples 10%, completeness 10%. Each dimension is 0-10.\n"
            "Return exactly these fields:\n"
            "{\n"
            '  "answer_evaluations": [\n'
            "    {\n"
            '      "question_id": "string",\n'
            '      "dimensions": {\n'
            '        "relevance": 0,\n'
            '        "accuracy": 0,\n'
            '        "structure": 0,\n'
            '        "examples": 0,\n'
            '        "completeness": 0\n'
            "      },\n"
            '      "strengths": ["string"],\n'
            '      "improvements": ["string"],\n'
            '      "ideal_answer_points": ["string"],\n'
            '      "feedback": "string"\n'
            "    }\n"
            "  ],\n"
            '  "category_scores": {\n'
            '    "technical_knowledge": 0,\n'
            '    "problem_solving": 0,\n'
            '    "communication": 0,\n'
            '    "answer_relevance": 0,\n'
            '    "overall_performance": 0\n'
            "  },\n"
            '  "strengths": ["string"],\n'
            '  "improvement_areas": ["string"],\n'
            '  "recommended_topics": ["string"],\n'
            '  "overall_feedback": "string"\n'
            "}\n"
            "Include one answer_evaluations entry for every question. "
            "Use only information supported by the candidate answers. "
            "Do not invent facts.\n\n"
            f"{serialized}"
        )
        result = await asyncio.to_thread(
            self.groq_service.validated_request,
            EvaluationResult,
            EVALUATION_SYSTEM_PROMPT,
            user_prompt,
        )
        expected_question_ids = [turn["question_id"] for turn in turns]
        actual_question_ids = [
            item.question_id for item in result.answer_evaluations
        ]
        if set(actual_question_ids) != set(expected_question_ids):
            raise ValueError("Groq evaluation did not cover every interview turn")

        enriched = [
            item.model_copy(
                update={
                    "score": self.calculate_answer_score(
                        item.model_dump()
                    )
                }
            )
            for item in result.answer_evaluations
        ]
        return result.model_copy(update={"answer_evaluations": enriched})

    @staticmethod
    def calculate_answer_score(evaluation: dict[str, Any]) -> float:
        dimensions = evaluation["dimensions"]
        return round(
            dimensions["relevance"] * 0.30
            + dimensions["accuracy"] * 0.30
            + dimensions["structure"] * 0.20
            + dimensions["examples"] * 0.10
            + dimensions["completeness"] * 0.10,
            2,
        )
