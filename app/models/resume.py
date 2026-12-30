from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    description: str = ""
    technologies: list[str] = Field(default_factory=list)


class RoleRelevance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matching_skills: list[str] = Field(default_factory=list)
    not_found_in_resume: list[str] = Field(default_factory=list)
    summary: str = ""


class ResumeAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate_summary: str = ""
    skills: list[str] = Field(default_factory=list)
    projects: list[ProjectInfo] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    role_relevance: RoleRelevance = Field(default_factory=RoleRelevance)


class InterviewQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    category: str = Field(min_length=1)
    difficulty: str = Field(min_length=1)


class InterviewQuestionSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[InterviewQuestion] = Field(min_length=1)


class ResumeUploadResponse(BaseModel):
    resume_id: str
    interview_id: str
    candidate_id: str
    filename: str
    content_type: str
    file_size_bytes: int
    page_count: int
    character_count: int
    extracted_text_preview: str
    uploaded_at: datetime


class ResumeAnalysisResponse(BaseModel):
    interview_id: str
    resume_id: str
    analysis: ResumeAnalysis
