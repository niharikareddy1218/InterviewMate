from pydantic import BaseModel, ConfigDict, Field


class FollowUpDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    should_ask: bool
    question: str = ""
    reason: str = ""

