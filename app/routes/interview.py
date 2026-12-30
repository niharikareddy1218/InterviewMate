import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter

from app.core.errors import APIError
from app.core.config import settings
from app.database.connection import get_database
from app.models.interview import (
    AnswerCreate,
    InterviewAnswerResponse,
    InterviewStartResponse,
    InterviewTranscriptResponse,
)
from app.models.avatar import AvatarSessionResponse
from app.services.groq_service import GroqProviderError
from app.services.interview_orchestrator import InterviewOrchestrator
from app.services.question_generator import QuestionGenerator
from app.services.avatar_service import BeyondPresenceService

router = APIRouter(prefix="/api/interviews", tags=["interviews"])

QUESTION_LIMIT = 8


@router.post(
    "/{interview_id}/avatar-session",
    response_model=AvatarSessionResponse,
)
async def start_avatar_session(
    interview_id: str,
) -> AvatarSessionResponse:
    """Create a supported Managed Agent LiveKit session or fall back to text."""
    try:
        database = get_database()
        interview = await get_interview(database, interview_id)
    except RuntimeError as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    api_key = settings.beyond_presence_api_key
    agent_id = settings.beyond_presence_agent_id
    if not api_key or not agent_id:
        return AvatarSessionResponse(
            interview_id=interview_id,
            status="fallback",
            mode="text",
            fallback_to_text=True,
            message="Beyond Presence live video is not configured. Continue in text interview mode.",
        )

    try:
        room = await BeyondPresenceService().create_livekit_room(
            agent_id=agent_id,
            user_name=interview.get("candidate_name", "Candidate"),
        )
    except RuntimeError as exc:
        return AvatarSessionResponse(
            interview_id=interview_id,
            status="fallback",
            mode="text",
            fallback_to_text=True,
            message=f"{exc} Continue in text interview mode.",
        )

    return AvatarSessionResponse(
        interview_id=interview_id,
        status="ready",
        mode="video",
        fallback_to_text=False,
        message="Beyond Presence LiveKit session is ready.",
        livekit_url=room["livekit_url"],
        livekit_token=room["livekit_token"],
        conversation_id=room["id"],
    )


def groq_error(exc: GroqProviderError) -> APIError:
    status_code = 429 if exc.code == "GROQ_RATE_LIMIT" else 503
    return APIError(
        code=exc.code,
        message=exc.message,
        status_code=status_code,
        retryable=exc.retryable,
    )


async def get_interview(database, interview_id: str) -> dict:
    try:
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
    return interview


@router.post("/{interview_id}/start", response_model=InterviewStartResponse)
async def start_interview(interview_id: str) -> InterviewStartResponse:
    try:
        database = get_database()
        interview = await get_interview(database, interview_id)
    except RuntimeError as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if interview.get("status") == "completed":
        raise APIError(
            code="INTERVIEW_COMPLETED",
            message="The interview has already been completed.",
            status_code=409,
        )

    if interview.get("status") == "in_progress" and interview.get("questions"):
        questions = interview["questions"]
        current_number = interview.get("current_question_number", 1)
        questions_asked = interview.get("questions_asked", current_number)
        if not 1 <= current_number <= len(questions):
            raise APIError(
                code="INTERVIEW_STATE_INVALID",
                message="The interview has an invalid current question.",
                status_code=409,
            )
    else:
        try:
            resume = await database["resumes"].find_one(
                {"interview_id": interview_id},
                sort=[("uploaded_at", -1)],
            )
        except Exception as exc:
            raise APIError(
                code="DATABASE_UNAVAILABLE",
                message="The database service is temporarily unavailable.",
                status_code=503,
                retryable=True,
            ) from exc

        if resume is None:
            raise APIError(
                code="RESUME_NOT_FOUND",
                message="Upload a resume before starting the interview.",
                status_code=409,
            )

        try:
            question_set = await asyncio.to_thread(
                QuestionGenerator().generate,
                resume["text"],
                interview["target_role"],
                QUESTION_LIMIT,
                "medium",
                resume.get("analysis"),
            )
        except GroqProviderError as exc:
            raise groq_error(exc) from exc

        unique_questions = []
        seen_question_text = set()
        for question in question_set.questions:
            normalized_text = question.question.strip().lower()
            if normalized_text in seen_question_text:
                continue
            seen_question_text.add(normalized_text)
            normalized_question = InterviewOrchestrator.create_question(
                question
            )
            normalized_question["question_id"] = (
                f"q_{len(unique_questions) + 1:02}"
            )
            unique_questions.append(normalized_question)
            if len(unique_questions) == QUESTION_LIMIT:
                break
        questions = unique_questions
        current_number = 1
        questions_asked = 1
        started_at = datetime.now(UTC)

        try:
            await database["interviews"].update_one(
                {"interview_id": interview_id},
                {
                    "$set": {
                        "status": "in_progress",
                        "mode": "text",
                        "difficulty": "medium",
                        "question_limit": QUESTION_LIMIT,
                        "questions": questions,
                        "current_question_number": current_number,
                        "questions_asked": questions_asked,
                        "started_at": started_at,
                        "updated_at": started_at,
                    }
                },
            )
        except Exception as exc:
            raise APIError(
                code="INTERVIEW_START_FAILED",
                message="The interview could not be started.",
                status_code=503,
                retryable=True,
            ) from exc

    current = questions[current_number - 1]
    if current is None:
        raise APIError(
            code="INTERVIEW_STATE_INVALID",
            message="The interview has no valid current question.",
            status_code=409,
        )
    return InterviewStartResponse(
        interview_id=interview_id,
        status="in_progress",
        current_question=current,
        current_question_number=current_number,
        questions_asked=questions_asked,
        question_limit=QUESTION_LIMIT,
        mode="text",
    )


@router.post("/{interview_id}/answer", response_model=InterviewAnswerResponse)
async def submit_answer(
    interview_id: str,
    payload: AnswerCreate,
) -> InterviewAnswerResponse:
    try:
        database = get_database()
        interview = await get_interview(database, interview_id)
    except RuntimeError as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    questions = interview.get("questions", [])
    current_number = interview.get("current_question_number", 1)
    current = (
        questions[current_number - 1]
        if 0 < current_number <= len(questions)
        else None
    )
    if current is None or current["question_id"] != payload.question_id:
        raise APIError(
            code="INVALID_QUESTION",
            message="The submitted answer does not match the current question.",
            status_code=400,
        )

    try:
        duplicate = await database["turns"].find_one(
            {
                "interview_id": interview_id,
                "question_id": payload.question_id,
            }
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if duplicate is not None:
        questions_asked = interview.get("questions_asked", current_number)
        next_question = None
        next_question_id = None
        status = interview.get("status", "in_progress")
        if status == "in_progress" and current_number <= len(questions):
            next_question = questions[current_number - 1]
            next_question_id = next_question["question_id"]

        return InterviewAnswerResponse(
            message="This answer was already saved.",
            next_question_id=next_question_id,
            next_question=next_question,
            interview_status=status,
            current_question_number=current_number,
            questions_asked=questions_asked,
            question_limit=QUESTION_LIMIT,
        )

    if interview.get("status") != "in_progress":
        raise APIError(
            code="INTERVIEW_NOT_IN_PROGRESS",
            message="The interview is not accepting answers.",
            status_code=409,
        )

    turn = InterviewOrchestrator.create_turn(
        interview_id,
        current,
        payload.answer_text,
    )
    try:
        await database["turns"].insert_one(turn)
    except Exception as exc:
        raise APIError(
            code="TURN_SAVE_FAILED",
            message="The answer could not be saved.",
            status_code=503,
            retryable=True,
        ) from exc

    questions_asked = interview.get("questions_asked", current_number)
    decision = None
    if questions_asked < QUESTION_LIMIT:
        try:
            decision = await InterviewOrchestrator().decide_follow_up(
                current["question"],
                payload.answer_text,
                interview["target_role"],
            )
        except GroqProviderError as exc:
            raise groq_error(exc) from exc

    next_question_id = None
    next_question = None
    next_number = current_number
    completed = False
    if (
        decision
        and decision.should_ask
        and decision.question.strip()
        and questions_asked < QUESTION_LIMIT
    ):
        normalized_follow_up = decision.question.strip().lower()
        duplicate_question_text = any(
            question.get("question", "").strip().lower()
            == normalized_follow_up
            for question in questions
        )
        if duplicate_question_text:
            decision = None

    if (
        decision
        and decision.should_ask
        and decision.question.strip()
        and questions_asked < QUESTION_LIMIT
    ):
        follow_up_id = f"{current['question_id']}-followup"
        existing_ids = {question["question_id"] for question in questions}
        suffix = 2
        while follow_up_id in existing_ids:
            follow_up_id = f"{payload.question_id}-followup-{suffix}"
            suffix += 1
        follow_up = {
            "question_id": follow_up_id,
            "question": decision.question.strip(),
            "category": "follow_up",
            "difficulty": current.get("difficulty", "medium"),
            "is_follow_up": True,
            "created_at": datetime.now(UTC),
        }
        questions.insert(current_number, follow_up)
        next_number = current_number + 1
        questions_asked += 1
        next_question_id = follow_up["question_id"]
        next_question = follow_up
    elif (
        current_number < len(questions)
        and questions_asked < QUESTION_LIMIT
    ):
        next_number = current_number + 1
        questions_asked += 1
        next_question_id = questions[next_number - 1]["question_id"]
        next_question = questions[next_number - 1]
    else:
        completed = True

    completed_at = datetime.now(UTC) if completed else None
    update_values = {
        "questions": questions,
        "current_question_number": next_number,
        "questions_asked": questions_asked,
        "updated_at": completed_at or datetime.now(UTC),
    }
    if completed:
        update_values.update(
            {
                "status": "completed",
                "completed_at": completed_at,
            }
        )

    try:
        await database["interviews"].update_one(
            {"interview_id": interview_id},
            {"$set": update_values},
        )
    except Exception as exc:
        raise APIError(
            code="INTERVIEW_UPDATE_FAILED",
            message="The interview progress could not be saved.",
            status_code=503,
            retryable=True,
        ) from exc

    return InterviewAnswerResponse(
        message=(
            "Interview completed. All answers are saved."
            if completed
            else decision.question
            if decision and decision.should_ask
            else "Answer saved."
        ),
        next_question_id=next_question_id,
        next_question=next_question,
        interview_status="completed" if completed else "in_progress",
        current_question_number=next_number,
        questions_asked=questions_asked,
        question_limit=QUESTION_LIMIT,
    )


@router.post("/{interview_id}/finish")
async def finish_interview(interview_id: str) -> dict:
    try:
        database = get_database()
        interview = await get_interview(database, interview_id)
    except RuntimeError as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if interview.get("status") == "completed":
        return {"interview_id": interview_id, "status": "completed"}

    try:
        await database["interviews"].update_one(
            {"interview_id": interview_id},
            {
                "$set": {
                    "status": "completed",
                    "completed_at": datetime.now(UTC),
                    "updated_at": datetime.now(UTC),
                }
            },
        )
    except Exception as exc:
        raise APIError(
            code="INTERVIEW_FINISH_FAILED",
            message="The interview could not be finished.",
            status_code=503,
            retryable=True,
        ) from exc

    return {"interview_id": interview_id, "status": "completed"}


@router.get(
    "/{interview_id}/transcript",
    response_model=InterviewTranscriptResponse,
)
async def get_transcript(interview_id: str) -> InterviewTranscriptResponse:
    try:
        database = get_database()
        interview = await get_interview(database, interview_id)
        turns = await database["turns"].find(
            {"interview_id": interview_id}
        ).sort("created_at", 1).to_list(length=None)
        candidate = await database["candidates"].find_one(
            {"candidate_id": interview.get("candidate_id")}
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    question_limit = interview.get("question_limit", 8)
    questions = interview.get("questions", [])
    questions_asked = interview.get("questions_asked")
    current_question_number = interview.get("current_question_number", 0)
    if isinstance(questions_asked, int) and questions_asked > 0:
        total_questions = questions_asked
    elif isinstance(current_question_number, int) and current_question_number > 0:
        total_questions = min(current_question_number, question_limit)
    else:
        total_questions = len(questions)

    answered_question_ids = {
        turn.get("question_id")
        for turn in turns
        if turn.get("question_id")
    }
    answered_questions = len(answered_question_ids)
    skipped_questions = max(total_questions - answered_questions, 0)
    displayed_questions = questions[:total_questions]

    return InterviewTranscriptResponse(
        interview_id=interview_id,
        status=interview["status"],
        candidate_name=candidate.get("name") if candidate else None,
        target_role=interview.get("target_role"),
        question_limit=question_limit,
        total_questions=total_questions,
        answered_questions=answered_questions,
        skipped_questions=skipped_questions,
        questions=displayed_questions,
        turns=turns,
    )
