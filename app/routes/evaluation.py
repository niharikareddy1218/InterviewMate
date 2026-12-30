from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter

from app.core.errors import APIError
from app.database.connection import get_database
from app.models.evaluation import EvaluationResponse
from app.services.evaluation_service import EvaluationService
from app.services.groq_service import GroqProviderError

router = APIRouter(prefix="/api/interviews", tags=["evaluation"])


def groq_error(exc: GroqProviderError) -> APIError:
    status_code = 429 if exc.code == "GROQ_RATE_LIMIT" else 503
    return APIError(
        code=exc.code,
        message=exc.message,
        status_code=status_code,
        retryable=exc.retryable,
    )


@router.get("/{interview_id}/evaluation", response_model=EvaluationResponse)
async def get_evaluation(interview_id: str) -> EvaluationResponse:
    try:
        database = get_database()
        evaluation = await database["evaluations"].find_one(
            {"interview_id": interview_id}
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if evaluation is None:
        raise APIError(
            code="EVALUATION_NOT_FOUND",
            message="Evaluation was not found for this interview.",
            status_code=404,
        )

    try:
        return EvaluationResponse(
            interview_id=interview_id,
            evaluation_id=evaluation["evaluation_id"],
            evaluated_at=evaluation["evaluated_at"],
            result=evaluation["result"],
        )
    except Exception as exc:
        raise APIError(
            code="INVALID_EVALUATION",
            message="The stored evaluation is invalid.",
            status_code=500,
        ) from exc


@router.post("/{interview_id}/evaluate", response_model=EvaluationResponse)
async def evaluate_interview(interview_id: str) -> EvaluationResponse:
    try:
        database = get_database()
        interview = await database["interviews"].find_one(
            {"interview_id": interview_id}
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if interview is None:
        raise APIError(
            code="INTERVIEW_NOT_FOUND",
            message="The interview reference was not found.",
            status_code=404,
        )

    if interview.get("status") != "completed":
        raise APIError(
            code="INTERVIEW_INCOMPLETE",
            message="Complete the interview before requesting evaluation.",
            status_code=409,
        )

    try:
        existing = await database["evaluations"].find_one(
            {"interview_id": interview_id}
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if existing is not None:
        return EvaluationResponse(
            interview_id=interview_id,
            evaluation_id=existing["evaluation_id"],
            evaluated_at=existing["evaluated_at"],
            result=existing["result"],
        )

    try:
        turns = await database["turns"].find(
            {"interview_id": interview_id}
        ).sort("created_at", 1).to_list(length=None)
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if not turns:
        raise APIError(
            code="NO_ANSWERED_QUESTIONS",
            message="The interview has no answers to evaluate.",
            status_code=409,
        )

    try:
        result = await EvaluationService().evaluate(
            interview["target_role"],
            turns,
        )
    except GroqProviderError as exc:
        raise groq_error(exc) from exc

    evaluation_id = str(uuid4())
    evaluated_at = datetime.now(UTC)
    evaluation = {
        "_id": evaluation_id,
        "evaluation_id": evaluation_id,
        "interview_id": interview_id,
        "result": result.model_dump(),
        "evaluated_at": evaluated_at,
    }

    try:
        await database["evaluations"].insert_one(evaluation)
    except Exception as exc:
        existing = await database["evaluations"].find_one(
            {"interview_id": interview_id}
        )
        if existing is not None:
            return EvaluationResponse(
                interview_id=interview_id,
                evaluation_id=existing["evaluation_id"],
                evaluated_at=existing["evaluated_at"],
                result=existing["result"],
            )
        raise APIError(
            code="EVALUATION_SAVE_FAILED",
            message="The evaluation could not be saved.",
            status_code=503,
            retryable=True,
        ) from exc

    return EvaluationResponse(
        interview_id=interview_id,
        evaluation_id=evaluation_id,
        evaluated_at=evaluated_at,
        result=result,
    )
