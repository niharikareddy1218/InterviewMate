from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CandidateCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1)
    target_role: str = Field(min_length=1)

    @field_validator("name", "target_role")
    @classmethod
    def reject_blank_values(cls, value: str) -> str:
        if not value:
            raise ValueError("must not be empty")
        return value


class CandidateResponse(BaseModel):
    candidate_id: str
    interview_id: str
    name: str
    target_role: str
    created_at: datetime
