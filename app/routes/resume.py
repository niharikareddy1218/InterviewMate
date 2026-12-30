import asyncio
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

from fastapi import APIRouter, UploadFile

from app.core.config import settings
from app.core.errors import APIError
from app.database.connection import get_database
from app.models.resume import (
    ResumeAnalysis,
    ResumeAnalysisResponse,
    ResumeUploadResponse,
)
from app.services.pdf_service import PDFValidationError, extract_pdf_text
from app.services.groq_service import GroqProviderError
from app.services.resume_analyzer import ResumeAnalyzer

router = APIRouter(prefix="/api/interviews", tags=["resumes"])

MAX_RESUME_SIZE_BYTES = settings.max_resume_size_mb * 1024 * 1024
PREVIEW_LENGTH = 500


def groq_error(exc: GroqProviderError) -> APIError:
    status_code = 429 if exc.code == "GROQ_RATE_LIMIT" else 503
    return APIError(
        code=exc.code,
        message=exc.message,
        status_code=status_code,
        retryable=exc.retryable,
    )


@router.post("/{interview_id}/resume", response_model=ResumeUploadResponse)
async def upload_resume(
    interview_id: str,
    file: UploadFile,
) -> ResumeUploadResponse:
    """Validate, extract, and save resume information for a candidate."""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise APIError(
            code="INVALID_RESUME",
            message="Only PDF resume files are supported.",
            status_code=400,
        )

    file_bytes = await file.read()
    if len(file_bytes) > MAX_RESUME_SIZE_BYTES:
        raise APIError(
            code="RESUME_TOO_LARGE",
            message=(
                f"The resume exceeds the configured "
                f"{settings.max_resume_size_mb} MB limit."
            ),
            status_code=413,
        )

    try:
        extracted_text, page_count = extract_pdf_text(file_bytes)
    except PDFValidationError as exc:
        raise APIError(
            code="INVALID_RESUME",
            message=str(exc),
            status_code=400,
        ) from exc

    try:
        database = get_database()
    except RuntimeError as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    try:
        candidate = await database["candidates"].find_one(
            {"interview_id": interview_id}
        )
    except Exception as exc:
        raise APIError(
            code="DATABASE_UNAVAILABLE",
            message="The database service is temporarily unavailable.",
            status_code=503,
            retryable=True,
        ) from exc

    if candidate is None:
        raise APIError(
            code="INTERVIEW_NOT_FOUND",
            message="The interview reference was not found.",
            status_code=404,
        )

    try:
        analysis = await asyncio.to_thread(
            ResumeAnalyzer().analyze,
            extracted_text,
            candidate["target_role"],
        )
    except GroqProviderError as exc:
        raise groq_error(exc) from exc

    resume_id = str(uuid4())
    uploaded_at = datetime.now(UTC)
    resume = {
        "_id": resume_id,
        "resume_id": resume_id,
        "candidate_id": candidate["candidate_id"],
        "interview_id": interview_id,
        "filename": file.filename,
        "content_type": file.content_type or "application/pdf",
        "file_size_bytes": len(file_bytes),
        "page_count": page_count,
        "character_count": len(extracted_text),
        "text": extracted_text,
        "sha256": sha256(file_bytes).hexdigest(),
        "analysis": analysis.model_dump(),
        "uploaded_at": uploaded_at,
    }

    try:
        await database["resumes"].insert_one(resume)
    except Exception as exc:
        raise APIError(
            code="RESUME_SAVE_FAILED",
            message="The resume could not be saved.",
            status_code=503,
            retryable=True,
        ) from exc

    try:
        await database["interviews"].update_one(
            {"interview_id": interview_id},
            {
                "$set": {
                    "resume_id": resume_id,
                    "resume_analysis": analysis.model_dump(),
                    "updated_at": uploaded_at,
                }
            },
        )
    except Exception as exc:
        raise APIError(
            code="INTERVIEW_UPDATE_FAILED",
            message="The resume analysis could not be associated with the interview.",
            status_code=503,
            retryable=True,
        ) from exc

    return ResumeUploadResponse(
        resume_id=resume_id,
        interview_id=interview_id,
        candidate_id=candidate["candidate_id"],
        filename=file.filename,
        content_type=file.content_type or "application/pdf",
        file_size_bytes=len(file_bytes),
        page_count=page_count,
        character_count=len(extracted_text),
        extracted_text_preview=extracted_text[:PREVIEW_LENGTH],
        uploaded_at=uploaded_at,
    )


@router.get(
    "/{interview_id}/resume-analysis",
    response_model=ResumeAnalysisResponse,
)
async def get_resume_analysis(interview_id: str) -> ResumeAnalysisResponse:
    """Retrieve validated resume analysis for an interview."""
    try:
        database = get_database()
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
            message="Resume analysis was not found.",
            status_code=404,
        )

    try:
        analysis = ResumeAnalysis.model_validate(resume.get("analysis"))
    except Exception as exc:
        raise APIError(
            code="INVALID_RESUME_ANALYSIS",
            message="The stored resume analysis is invalid.",
            status_code=500,
        ) from exc

    return ResumeAnalysisResponse(
        interview_id=interview_id,
        resume_id=resume["resume_id"],
        analysis=analysis,
    )
