import asyncio
from datetime import UTC, datetime
from uuid import uuid4

from app.models.follow_up import FollowUpDecision
from app.models.resume import InterviewQuestion
from app.services.follow_up_generator import FollowUpGenerator
from app.services.groq_service import GroqProviderError


class InterviewOrchestrator:
    def __init__(self, follow_up_generator: FollowUpGenerator | None = None) -> None:
        self.follow_up_generator = follow_up_generator or FollowUpGenerator()

    async def decide_follow_up(
        self,
        question: str,
        answer: str,
        target_role: str,
    ) -> FollowUpDecision:
        try:
            return await asyncio.to_thread(
                self.follow_up_generator.generate,
                question,
                answer,
                target_role,
            )
        except GroqProviderError:
            raise

    @staticmethod
    def create_question(
        question: InterviewQuestion,
        is_follow_up: bool = False,
    ) -> dict:
        return {
            "question_id": question.question_id,
            "question": question.question,
            "category": question.category,
            "difficulty": question.difficulty,
            "is_follow_up": is_follow_up,
            "created_at": datetime.now(UTC),
        }

    @staticmethod
    def create_turn(
        interview_id: str,
        question: dict,
        answer_text: str,
    ) -> dict:
        return {
            "_id": str(uuid4()),
            "turn_id": str(uuid4()),
            "interview_id": interview_id,
            "question_id": question["question_id"],
            "question": question["question"],
            "answer_text": answer_text,
            "answer_source": "text",
            "is_follow_up": question.get("is_follow_up", False),
            "created_at": datetime.now(UTC),
        }
