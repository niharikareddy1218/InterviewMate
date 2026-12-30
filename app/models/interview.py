from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AnswerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question_id: str = Field(min_length=1)
    answer_text: str = Field(min_length=1)

    @field_validator("answer_text")
    @classmethod
    def reject_empty_answer(cls, value: str) -> str:
        if not value:
            raise ValueError("answer_text must not be empty")
        return value


class InterviewQuestionResponse(BaseModel):
    question_id: str
    question: str
    category: str
    difficulty: str
    is_follow_up: bool = False


class InterviewStartResponse(BaseModel):
    interview_id: str
    status: str
    current_question: InterviewQuestionResponse
    current_question_number: int
    questions_asked: int
    question_limit: int
    mode: str


class InterviewAnswerResponse(BaseModel):
    message: str
    next_question_id: str | None
    next_question: InterviewQuestionResponse | None = None
    interview_status: str
    current_question_number: int
    questions_asked: int
    question_limit: int


class InterviewTurnResponse(BaseModel):
    turn_id: str
    question_id: str
    question: str
    answer_text: str
    answer_source: str
    is_follow_up: bool
    created_at: datetime


class InterviewTranscriptResponse(BaseModel):
    interview_id: str
    status: str
    candidate_name: str | None = None
    target_role: str | None = None
    question_limit: int = 8
    total_questions: int = 0
    answered_questions: int = 0
    skipped_questions: int = 0
    questions: list[InterviewQuestionResponse] = Field(default_factory=list)
    turns: list[InterviewTurnResponse]
