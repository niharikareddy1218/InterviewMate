from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DimensionScores(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relevance: float = Field(ge=0, le=10)
    accuracy: float = Field(ge=0, le=10)
    structure: float = Field(ge=0, le=10)
    examples: float = Field(ge=0, le=10)
    completeness: float = Field(ge=0, le=10)


class AnswerEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1)
    dimensions: DimensionScores
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    ideal_answer_points: list[str] = Field(default_factory=list)
    feedback: str = Field(min_length=1)
    score: float | None = Field(default=None, ge=0, le=10)


class CategoryScores(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technical_knowledge: float = Field(ge=0, le=100)
    problem_solving: float = Field(ge=0, le=100)
    communication: float = Field(ge=0, le=100)
    answer_relevance: float = Field(ge=0, le=100)
    overall_performance: float = Field(ge=0, le=100)


class EvaluationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer_evaluations: list[AnswerEvaluation]
    category_scores: CategoryScores
    strengths: list[str] = Field(default_factory=list)
    improvement_areas: list[str] = Field(default_factory=list)
    recommended_topics: list[str] = Field(default_factory=list)
    overall_feedback: str = Field(min_length=1)


class EvaluationResponse(BaseModel):
    interview_id: str
    evaluation_id: str
    evaluated_at: datetime
    result: EvaluationResult


class ReportResponse(BaseModel):
    interview_id: str
    report_id: str
    final_score: float = Field(ge=0, le=100)
    total_questions: int = Field(ge=0)
    answered_questions: int = Field(ge=0)
    skipped_questions: int = Field(ge=0)
    category_scores: CategoryScores
    strengths: list[str]
    improvement_areas: list[str]
    recommended_topics: list[str]
    question_feedback: list[AnswerEvaluation]
    ai_generated_notice: str
    generated_at: datetime
