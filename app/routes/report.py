from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter

from app.core.errors import APIError
from app.database.connection import get_database
from app.models.evaluation import ReportResponse
from app.services.evaluation_service import EvaluationService

QUESTION_LIMIT = 8

router = APIRouter(prefix="/api/interviews", tags=["reports"])


@router.get("/{interview_id}/report", response_model=ReportResponse)
async def get_report(interview_id: str) -> ReportResponse:
    try:
        database = get_database()
        interview = await database["interviews"].find_one(
            {"interview_id": interview_id}
        )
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

    if interview is None:
        raise APIError(
            code="INTERVIEW_NOT_FOUND",
            message="The interview reference was not found.",
            status_code=404,
        )

    if interview.get("status") != "completed":
        raise APIError(
            code="INTERVIEW_INCOMPLETE",
            message="Complete the interview before requesting a report.",
            status_code=409,
        )

    if evaluation is None:
        raise APIError(
            code="EVALUATION_NOT_FOUND",
            message="Evaluate the interview before requesting a report.",
            status_code=409,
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

    try:
        existing_report = await database["reports"].find_one(
            {"interview_id": interview_id}
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc
    result = evaluation["result"]
    answer_evaluations = result["answer_evaluations"]
    answer_scores = [
        item["score"]
        if item.get("score") is not None
        else EvaluationService.calculate_answer_score(item)
        for item in answer_evaluations
    ]
    final_score = round(
        (sum(answer_scores) / len(answer_scores) / 10) * 100,
        2,
    ) if answer_scores else 0
    questions_asked = interview.get("questions_asked")
    current_question_number = interview.get("current_question_number", 0)
    if isinstance(questions_asked, int) and questions_asked > 0:
        total_questions = questions_asked
    elif isinstance(current_question_number, int) and current_question_number > 0:
        total_questions = min(
            current_question_number,
            interview.get("question_limit", QUESTION_LIMIT),
        )
    else:
        total_questions = len(interview.get("questions", []))

    answered_question_ids = {
        turn.get("question_id")
        for turn in turns
        if turn.get("question_id")
    }
    answered_questions = len(answered_question_ids)
    skipped_questions = max(total_questions - answered_questions, 0)

    report_id = (
        existing_report["report_id"]
        if existing_report is not None
        else str(uuid4())
    )
    generated_at = (
        existing_report.get("generated_at")
        if existing_report is not None
        else datetime.now(UTC)
    )
    report = {
        "_id": report_id,
        "report_id": report_id,
        "interview_id": interview_id,
        "final_score": final_score,
        "total_questions": total_questions,
        "answered_questions": answered_questions,
        "skipped_questions": skipped_questions,
        "category_scores": result["category_scores"],
        "strengths": result["strengths"],
        "improvement_areas": result["improvement_areas"],
        "recommended_topics": result["recommended_topics"],
        "question_feedback": answer_evaluations,
        "ai_generated_notice": (
            "This score is AI-generated practice feedback and is not a hiring result."
        ),
        "generated_at": generated_at,
    }

    try:
        if existing_report is not None:
            update_values = dict(report)
            update_values.pop("_id", None)
            await database["reports"].update_one(
                {"interview_id": interview_id},
                {"$set": update_values},
            )
        else:
            await database["reports"].insert_one(report)
    except Exception as exc:
        existing_report = await database["reports"].find_one(
            {"interview_id": interview_id}
        )
        if existing_report is not None:
            return ReportResponse.model_validate(existing_report)
        raise APIError(
            code="REPORT_SAVE_FAILED",
            message="The final report could not be saved.",
            status_code=503,
            retryable=True,
        ) from exc

    return ReportResponse.model_validate(report)
