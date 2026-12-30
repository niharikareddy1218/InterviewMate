from dataclasses import dataclass
import os

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "InterviewMate AI")
    app_env: str = os.getenv("APP_ENV", "development")
    mongo_uri: str | None = os.getenv("MONGO_URI")
    mongo_db_name: str | None = os.getenv("MONGO_DB_NAME")
    groq_api_key: str | None = os.getenv("GROQ_API_KEY")
    groq_model: str | None = os.getenv("GROQ_MODEL")
    beyond_presence_api_key: str | None = os.getenv(
        "BEYOND_PRESENCE_API_KEY"
    )
    beyond_presence_avatar_id: str | None = os.getenv("BEY_AVATAR_ID")
    beyond_presence_agent_id: str | None = os.getenv("BEY_AGENT_ID")
    max_resume_size_mb: int = int(os.getenv("MAX_RESUME_SIZE_MB", "5"))


settings = Settings()
