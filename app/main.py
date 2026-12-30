from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.errors import APIError, api_error_handler
from app.database.connection import mongodb_lifespan
from app.routes.candidate import router as candidate_router
from app.routes.evaluation import router as evaluation_router
from app.routes.interview import router as interview_router
from app.routes.report import router as report_router
from app.routes.resume import router as resume_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with mongodb_lifespan():
        yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_exception_handler(APIError, api_error_handler)
app.include_router(candidate_router)
app.include_router(evaluation_router)
app.include_router(interview_router)
app.include_router(report_router)
app.include_router(resume_router)
app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Report whether the application process is running."""
    return {"status": "ok"}
