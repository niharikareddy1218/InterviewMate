from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter

from app.core.errors import APIError
from app.database.connection import get_database
from app.models.candidate import CandidateCreate, CandidateResponse

router = APIRouter(prefix="/api/candidates", tags=["candidates"])


@router.post("", response_model=CandidateResponse, status_code=201)
async def register_candidate(payload: CandidateCreate) -> CandidateResponse:
    """Register candidate details and create their opaque interview reference."""
    try:
        database = get_database()
    except RuntimeError as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    candidate_id = str(uuid4())
    interview_id = str(uuid4())
    created_at = datetime.now(UTC)

    candidate = {
        "_id": candidate_id,
        "candidate_id": candidate_id,
        "interview_id": interview_id,
        "name": payload.name,
        "target_role": payload.target_role,
        "created_at": created_at,
    }
    interview = {
        "_id": interview_id,
        "interview_id": interview_id,
        "candidate_id": candidate_id,
        "target_role": payload.target_role,
        "status": "created",
        "created_at": created_at,
    }

    try:
        await database["interviews"].insert_one(interview)
        await database["candidates"].insert_one(candidate)
    except Exception as exc:
        raise APIError(
            code="CANDIDATE_CREATE_FAILED",
            message="The candidate could not be saved.",
            status_code=503,
            retryable=True,
        ) from exc

    return CandidateResponse(
        candidate_id=candidate_id,
        interview_id=interview_id,
        name=payload.name,
        target_role=payload.target_role,
        created_at=created_at,
    )
