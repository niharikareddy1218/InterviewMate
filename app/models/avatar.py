from pydantic import BaseModel


class AvatarSessionResponse(BaseModel):
    interview_id: str
    status: str
    mode: str
    fallback_to_text: bool
    message: str
    livekit_url: str | None = None
    livekit_token: str | None = None
    conversation_id: str | None = None
