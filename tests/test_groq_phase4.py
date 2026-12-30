import json
from types import SimpleNamespace

import pytest

from app.models.resume import InterviewQuestionSet, ResumeAnalysis
from app.services.groq_service import GroqProviderError, GroqService
from app.services.question_generator import QuestionGenerator
from app.services.resume_analyzer import ResumeAnalyzer


class FakeChatCompletions:
    def __init__(self, payloads):
        self.payloads = list(payloads)
        self.calls = 0

    def create(self, **_kwargs):
        self.calls += 1
        payload = self.payloads.pop(0)
        if isinstance(payload, Exception):
            raise payload
        content = payload if isinstance(payload, str) else json.dumps(payload)
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=content),
                )
            ]
        )


class FakeGroqClient:
    def __init__(self, payloads):
        self.completions = FakeChatCompletions(payloads)
        self.chat = SimpleNamespace(completions=self.completions)


RESUME_PAYLOAD = {
    "candidate_summary": "Computer science student with Python projects.",
    "skills": ["Python", "FastAPI"],
    "projects": [
        {
            "name": "Task Manager",
            "description": "A task management application.",
            "technologies": ["Python", "FastAPI"],
        }
    ],
    "education": ["B.Tech Computer Science"],
    "experience": [],
    "certifications": [],
    "role_relevance": {
        "matching_skills": ["Python"],
        "not_found_in_resume": ["Docker"],
        "summary": "The resume contains Python experience.",
    },
}

QUESTION_PAYLOAD = {
    "questions": [
        {
            "question_id": "q_01",
            "question": "Explain how you used FastAPI in your project.",
            "category": "resume",
            "difficulty": "medium",
        }
    ]
}


def test_resume_analyzer_returns_validated_analysis():
    service = GroqService(client=FakeGroqClient([RESUME_PAYLOAD]))
    analysis = ResumeAnalyzer(service).analyze(
        "Python FastAPI project",
        "Python Developer",
    )

    assert isinstance(analysis, ResumeAnalysis)
    assert "Python" in analysis.skills
    assert analysis.projects[0].name == "Task Manager"


def test_question_generator_returns_validated_questions():
    service = GroqService(client=FakeGroqClient([QUESTION_PAYLOAD]))
    questions = QuestionGenerator(service).generate(
        "Python FastAPI project",
        "Python Developer",
    )

    assert isinstance(questions, InterviewQuestionSet)
    assert questions.questions[0].question_id == "q_01"


def test_invalid_groq_response_is_retried_once():
    invalid = dict(RESUME_PAYLOAD)
    invalid["skills"] = "Python"
    client = FakeGroqClient(
        [
            invalid,
            RESUME_PAYLOAD,
        ]
    )
    service = GroqService(client=client)

    analysis = ResumeAnalyzer(service).analyze(
        "Python FastAPI project",
        "Python Developer",
    )

    assert analysis.skills == ["Python", "FastAPI"]
    assert client.chat.completions.calls == 2


def test_invalid_groq_response_fails_safely_after_retry():
    invalid = dict(RESUME_PAYLOAD)
    invalid["skills"] = "Python"
    client = FakeGroqClient(
        [
            invalid,
            invalid,
        ]
    )
    service = GroqService(client=client)

    with pytest.raises(GroqProviderError) as error:
        ResumeAnalyzer(service).analyze(
            "Python FastAPI project",
            "Python Developer",
        )

    assert error.value.code == "INVALID_GROQ_RESPONSE"
    assert error.value.retryable is True
    assert client.chat.completions.calls == 2


def test_fenced_json_response_is_parsed():
    fenced = "```json\n" + json.dumps(RESUME_PAYLOAD) + "\n```"
    service = GroqService(client=FakeGroqClient([fenced]))

    analysis = ResumeAnalyzer(service).analyze(
        "Python FastAPI project",
        "Python Developer",
    )

    assert analysis.skills == ["Python", "FastAPI"]


def test_json_with_explanatory_text_is_parsed():
    content = "Here is the analysis:\n" + json.dumps(RESUME_PAYLOAD) + "\nDone."
    service = GroqService(client=FakeGroqClient([content]))

    analysis = ResumeAnalyzer(service).analyze(
        "Python FastAPI project",
        "Python Developer",
    )

    assert analysis.candidate_summary


def test_missing_fields_are_represented_as_empty_values():
    incomplete = {
        "candidate_summary": "Python student",
        "skills": ["Python"],
    }
    service = GroqService(client=FakeGroqClient([incomplete]))

    analysis = ResumeAnalyzer(service).analyze(
        "Python student",
        "Python Developer",
    )

    assert analysis.candidate_summary == "Python student"
    assert analysis.skills == ["Python"]
    assert analysis.projects == []
    assert analysis.education == []
    assert analysis.experience == []
    assert analysis.certifications == []
    assert analysis.role_relevance.summary == ""


def test_malformed_json_fails_safely_after_limited_retry():
    client = FakeGroqClient(["not json", "still not json"])
    service = GroqService(client=client)

    with pytest.raises(GroqProviderError) as error:
        ResumeAnalyzer(service).analyze(
            "Python project",
            "Python Developer",
        )

    assert error.value.code == "INVALID_GROQ_RESPONSE"
    assert client.chat.completions.calls == 2


def test_invalid_field_types_fail_safely_after_limited_retry():
    invalid = dict(RESUME_PAYLOAD)
    invalid["skills"] = "Python"
    client = FakeGroqClient([invalid, invalid])
    service = GroqService(client=client)

    with pytest.raises(GroqProviderError) as error:
        ResumeAnalyzer(service).analyze(
            "Python project",
            "Python Developer",
        )

    assert error.value.code == "INVALID_GROQ_RESPONSE"
