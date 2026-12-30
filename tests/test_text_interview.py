import io
from unittest.mock import AsyncMock, MagicMock

import pymupdf
from fastapi.testclient import TestClient

from app.database import connection
from app.main import app
from app.models.follow_up import FollowUpDecision
from app.models.resume import InterviewQuestion, InterviewQuestionSet
from app.routes import candidate as candidate_route
from app.routes import interview as interview_route
from app.routes import resume as resume_route


def fake_database():
    database = MagicMock()
    database.collections = {
        "interviews": MagicMock(),
        "resumes": MagicMock(),
        "turns": MagicMock(),
        "candidates": MagicMock(),
    }

    database.__getitem__.side_effect = (
        lambda name: database.collections[name]
    )
    database.collections["interviews"].find_one = AsyncMock()
    database.collections["interviews"].update_one = AsyncMock()
    database.collections["resumes"].find_one = AsyncMock()
    database.collections["candidates"].find_one = AsyncMock(
        return_value={
            "candidate_id": "candidate-1",
            "name": "Test Candidate",
        }
    )
    database.collections["turns"].find_one = AsyncMock(return_value=None)
    database.collections["turns"].insert_one = AsyncMock()
    return database


def no_op_lifespan(monkeypatch):
    async def no_op_connect():
        return None

    async def no_op_close():
        return None

    monkeypatch.setattr(connection, "connect_to_mongodb", no_op_connect)
    monkeypatch.setattr(connection, "close_mongodb_connection", no_op_close)


def test_start_generates_questions_and_persists_progress(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "candidate_id": "candidate-1",
        "target_role": "Python Developer",
        "status": "created",
    }
    database.collections["resumes"].find_one.return_value = {
        "text": "Python FastAPI project",
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    monkeypatch.setattr(
        interview_route.QuestionGenerator,
        "generate",
        lambda *_args, **_kwargs: InterviewQuestionSet(
            questions=[
                InterviewQuestion(
                    question_id="q_01",
                    question="Explain your FastAPI project.",
                    category="resume",
                    difficulty="medium",
                )
            ]
        ),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/start")

    assert response.status_code == 200
    assert response.json()["current_question"]["question_id"] == "q_01"
    update = database.collections["interviews"].update_one.await_args.args[1]
    assert update["$set"]["status"] == "in_progress"
    assert update["$set"]["questions"][0]["question_id"] == "q_01"


def test_start_uses_server_owned_question_ids(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "candidate_id": "candidate-1",
        "target_role": "Python Developer",
        "status": "created",
    }
    database.collections["resumes"].find_one.return_value = {
        "text": "Python FastAPI project",
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    monkeypatch.setattr(
        interview_route.QuestionGenerator,
        "generate",
        lambda *_args, **_kwargs: InterviewQuestionSet(
            questions=[
                InterviewQuestion(
                    question_id="Q1",
                    question="Explain FastAPI.",
                    category="technical",
                    difficulty="medium",
                ),
                InterviewQuestion(
                    question_id="Q2",
                    question="Explain MongoDB.",
                    category="technical",
                    difficulty="medium",
                ),
            ]
        ),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/start")

    assert response.status_code == 200
    assert response.json()["current_question"]["question_id"] == "q_01"
    update = database.collections["interviews"].update_one.await_args.args[1]
    assert [
        question["question_id"]
        for question in update["$set"]["questions"]
    ] == ["q_01", "q_02"]


def test_refresh_restores_in_progress_question(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "candidate_id": "candidate-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 2,
        "questions_asked": 2,
        "questions": [
            {
                "question_id": "q_01",
                "question": "Question 1",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
            {
                "question_id": "q_02",
                "question": "Question 2",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
        ],
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/start")

    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"
    assert response.json()["current_question"]["question_id"] == "q_02"
    assert response.json()["current_question_number"] == 2
    assert response.json()["questions_asked"] == 2


def test_answer_rejects_empty_answer(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_01", "answer_text": "   "},
        )

    assert response.status_code == 422


def test_answer_saves_turn_and_adds_follow_up(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 1,
        "questions": [
            {
                "question_id": "q_01",
                "question": "Explain FastAPI.",
                "category": "resume",
                "difficulty": "medium",
                "is_follow_up": False,
            }
        ],
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    async def decide_follow_up(*_args, **_kwargs):
        return FollowUpDecision(
            should_ask=True,
            question="How did you test the API?",
            reason="Clarify implementation.",
        )

    monkeypatch.setattr(
        interview_route.InterviewOrchestrator,
        "decide_follow_up",
        decide_follow_up,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_01", "answer_text": "I built a REST API."},
        )

    assert response.status_code == 200
    assert response.json()["next_question_id"] == "q_01-followup"
    turn = database.collections["turns"].insert_one.await_args.args[0]
    assert turn["answer_text"] == "I built a REST API."
    update = database.collections["interviews"].update_one.await_args.args[1]
    assert update["$set"]["questions"][1]["is_follow_up"] is True


def test_follow_up_answer_uses_follow_up_question_id(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 2,
        "questions_asked": 2,
        "questions": [
            {
                "question_id": "q_01",
                "question": "Question 1",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
            {
                "question_id": "q_01-followup",
                "question": "Follow-up question",
                "category": "follow_up",
                "difficulty": "medium",
                "is_follow_up": True,
            },
        ],
    }
    database.collections["turns"].find_one.return_value = None
    async def decide_follow_up(*_args, **_kwargs):
        return FollowUpDecision(
            should_ask=False,
            question="",
            reason="No further follow-up.",
        )

    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    monkeypatch.setattr(
        interview_route.InterviewOrchestrator,
        "decide_follow_up",
        decide_follow_up,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={
                "question_id": "q_01-followup",
                "answer_text": "Follow-up answer.",
            },
        )

    assert response.status_code == 200
    turn = database.collections["turns"].insert_one.await_args.args[0]
    assert turn["question_id"] == "q_01-followup"
    assert turn["is_follow_up"] is True


def test_consecutive_answers_use_the_backend_current_question_id(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 1,
        "questions_asked": 1,
        "questions": [
            {
                "question_id": "q_01",
                "question": "Question 1",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
            {
                "question_id": "q_02",
                "question": "Question 2",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
        ],
    }
    database.collections["turns"].find_one.return_value = None
    async def decide_follow_up(*_args, **_kwargs):
        return FollowUpDecision(
            should_ask=False,
            question="",
            reason="No follow-up.",
        )

    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    monkeypatch.setattr(
        interview_route.InterviewOrchestrator,
        "decide_follow_up",
        decide_follow_up,
    )

    with TestClient(app) as client:
        first = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_01", "answer_text": "Answer 1"},
        )
        assert first.status_code == 200
        assert first.json()["next_question_id"] == "q_02"

        database.collections["interviews"].find_one.return_value = {
            "interview_id": "interview-1",
            "target_role": "Python Developer",
            "status": "in_progress",
            "current_question_number": 2,
            "questions_asked": 2,
            "questions": [
                {
                    "question_id": "q_01",
                    "question": "Question 1",
                    "category": "technical",
                    "difficulty": "medium",
                    "is_follow_up": False,
                },
                {
                    "question_id": "q_02",
                    "question": "Question 2",
                    "category": "technical",
                    "difficulty": "medium",
                    "is_follow_up": False,
                },
            ],
        }
        second = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_02", "answer_text": "Answer 2"},
        )

    assert second.status_code == 200
    assert second.json()["next_question_id"] is None
    assert database.collections["turns"].insert_one.await_count == 2


def test_old_question_id_is_rejected(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 2,
        "questions_asked": 2,
        "questions": [
            {
                "question_id": "q_01",
                "question": "Question 1",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
            {
                "question_id": "q_02",
                "question": "Question 2",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            },
        ],
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_01", "answer_text": "Old answer."},
        )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_QUESTION"
    assert response.json()["error"]["message"] == (
        "The submitted answer does not match the current question."
    )


def test_follow_up_at_question_limit_does_not_add_another_question(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    questions = [
        {
            "question_id": f"q_{number:02}",
            "question": f"Question {number}",
            "category": "technical",
            "difficulty": "medium",
            "is_follow_up": False,
        }
        for number in range(1, 9)
    ]
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 8,
        "questions_asked": 8,
        "questions": questions,
    }
    database.collections["turns"].find_one.return_value = None
    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    async def decide_follow_up(*_args, **_kwargs):
        raise AssertionError("follow-up generation must not occur at the limit")

    monkeypatch.setattr(
        interview_route.InterviewOrchestrator,
        "decide_follow_up",
        decide_follow_up,
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_08", "answer_text": "Final answer."},
        )

    assert response.status_code == 200
    assert response.json()["interview_status"] == "completed"
    assert response.json()["next_question_id"] is None
    assert response.json()["questions_asked"] == 8
    update = database.collections["interviews"].update_one.await_args.args[1]
    assert update["$set"]["status"] == "completed"
    assert update["$set"]["questions_asked"] == 8
    assert "completed_at" in update["$set"]


def test_duplicate_answer_does_not_advance_or_bypass_limit(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "in_progress",
        "current_question_number": 1,
        "questions_asked": 1,
        "questions": [
            {
                "question_id": "q_01",
                "question": "Question 1",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            }
        ],
    }
    database.collections["turns"].find_one.return_value = {
        "turn_id": "existing-turn",
        "question_id": "q_01",
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_01", "answer_text": "Duplicate."},
        )

    assert response.status_code == 200
    assert response.json()["message"] == "This answer was already saved."
    assert response.json()["interview_status"] == "in_progress"
    database.collections["turns"].insert_one.assert_not_awaited()


def test_completed_duplicate_answer_is_idempotent(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "completed",
        "current_question_number": 8,
        "questions_asked": 8,
        "questions": [
            {
                "question_id": f"q_{number:02}",
                "question": f"Question {number}",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            }
            for number in range(1, 9)
        ],
    }
    database.collections["turns"].find_one.return_value = {
        "turn_id": "existing-turn",
        "question_id": "q_08",
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_08", "answer_text": "Duplicate final answer."},
        )

    assert response.status_code == 200
    assert response.json()["message"] == "This answer was already saved."
    assert response.json()["interview_status"] == "completed"
    assert response.json()["next_question_id"] is None
    database.collections["turns"].insert_one.assert_not_awaited()


def test_non_duplicate_answer_to_completed_interview_returns_exact_409(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "completed",
        "current_question_number": 8,
        "questions_asked": 8,
        "questions": [
            {
                "question_id": f"q_{number:02}",
                "question": f"Question {number}",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            }
            for number in range(1, 9)
        ],
    }
    database.collections["turns"].find_one.return_value = None
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post(
            "/api/interviews/interview-1/answer",
            json={"question_id": "q_08", "answer_text": "Late answer."},
        )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INTERVIEW_NOT_IN_PROGRESS"
    assert response.json()["error"]["message"] == "The interview is not accepting answers."


def test_duplicate_generated_questions_are_removed(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "candidate_id": "candidate-1",
        "target_role": "Python Developer",
        "status": "created",
    }
    database.collections["resumes"].find_one.return_value = {
        "text": "Python FastAPI project",
    }
    monkeypatch.setattr(interview_route, "get_database", lambda: database)
    duplicate_questions = [
        InterviewQuestion(
            question_id="q_01",
            question="Explain FastAPI.",
            category="technical",
            difficulty="medium",
        ),
        InterviewQuestion(
            question_id="q_01",
            question="Explain FastAPI.",
            category="technical",
            difficulty="medium",
        ),
        InterviewQuestion(
            question_id="q_02",
            question="Explain MongoDB.",
            category="technical",
            difficulty="medium",
        ),
    ]
    monkeypatch.setattr(
        interview_route.QuestionGenerator,
        "generate",
        lambda *_args, **_kwargs: InterviewQuestionSet(
            questions=duplicate_questions
        ),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/start")

    assert response.status_code == 200
    update = database.collections["interviews"].update_one.await_args.args[1]
    persisted_questions = update["$set"]["questions"]
    assert [question["question_id"] for question in persisted_questions] == [
        "q_01",
        "q_02",
    ]


def test_invalid_interview_id_has_standard_error(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = None
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post("/api/interviews/missing/start")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INTERVIEW_NOT_FOUND"


def test_transcript_returns_candidate_role_and_answer_counts(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "candidate_id": "candidate-1",
        "target_role": "Python Developer",
        "status": "completed",
        "question_limit": 8,
        "questions": [
            {
                "question_id": f"q_{number:02}",
                "question": f"Question {number}",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            }
            for number in range(1, 9)
        ],
    }
    database.collections["turns"].find = MagicMock(
        return_value=FakeCursor(
            [
                {
                    "turn_id": "turn-1",
                    "question_id": "q_01",
                    "question": "Question 1",
                    "answer_text": "Answer 1",
                    "answer_source": "text",
                    "is_follow_up": False,
                    "created_at": "2026-01-01T00:00:00Z",
                }
            ]
        )
    )
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/transcript")

    assert response.status_code == 200
    payload = response.json()
    assert payload["candidate_name"] == "Test Candidate"
    assert payload["target_role"] == "Python Developer"
    assert payload["total_questions"] == 8
    assert payload["answered_questions"] == 1
    assert payload["skipped_questions"] == 7
    assert payload["questions"][0]["question_id"] == "q_01"
    assert payload["questions"][0]["question"] == "Question 1"


def test_transcript_counts_only_questions_actually_asked(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "candidate_id": "candidate-1",
        "target_role": "Python Developer",
        "status": "completed",
        "question_limit": 8,
        "questions_asked": 8,
        "questions": [
            {
                "question_id": f"q_{number:02}",
                "question": f"Question {number}",
                "category": "technical",
                "difficulty": "medium",
                "is_follow_up": False,
            }
            for number in range(1, 9)
        ],
    }
    database.collections["turns"].find = MagicMock(
        return_value=FakeCursor(
            [
                {
                    "turn_id": f"turn-{number}",
                    "question_id": f"q_{number:02}",
                    "question": f"Question {number}",
                    "answer_text": f"Answer {number}",
                    "answer_source": "text",
                    "is_follow_up": False,
                    "created_at": "2026-01-01T00:00:00Z",
                }
                for number in range(1, 9)
            ]
        )
    )
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/transcript")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_questions"] == 8
    assert payload["answered_questions"] == 8
    assert payload["skipped_questions"] == 0
    assert payload["turns"][0]["question_id"] == "q_01"


class FakeCursor:
    def __init__(self, documents):
        self.documents = list(documents)

    def sort(self, field, direction):
        self.documents.sort(
            key=lambda document: document.get(field),
            reverse=direction == -1,
        )
        return self

    async def to_list(self, length=None):
        if length is None:
            return self.documents
        return self.documents[:length]


class FakeCollection:
    def __init__(self):
        self.documents = []

    async def insert_one(self, document):
        self.documents.append(document.copy())

    async def find_one(self, query, sort=None):
        matches = [
            document
            for document in self.documents
            if all(document.get(key) == value for key, value in query.items())
        ]
        if sort:
            matches.sort(
                key=lambda document: document.get(sort[0][0]),
                reverse=sort[0][1] == -1,
            )
        return matches[0].copy() if matches else None

    async def update_one(self, query, update):
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                document.update(update.get("$set", {}))
                return

    def find(self, query):
        return FakeCursor(
            [
                document.copy()
                for document in self.documents
                if all(document.get(key) == value for key, value in query.items())
            ]
        )


class FakeDatabase:
    def __init__(self):
        self.collections = {
            "candidates": FakeCollection(),
            "resumes": FakeCollection(),
            "interviews": FakeCollection(),
            "turns": FakeCollection(),
        }

    def __getitem__(self, name):
        return self.collections[name]


def test_complete_text_interview_flow_with_mocked_groq(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = FakeDatabase()
    monkeypatch.setattr(candidate_route, "get_database", lambda: database)
    monkeypatch.setattr(resume_route, "get_database", lambda: database)
    monkeypatch.setattr(interview_route, "get_database", lambda: database)

    from app.models.resume import ResumeAnalysis

    analysis = ResumeAnalysis(
        candidate_summary="Python developer candidate.",
        skills=["Python", "FastAPI"],
        projects=[],
        education=["B.Tech Computer Science"],
        experience=[],
        certifications=[],
        role_relevance={
            "matching_skills": ["Python"],
            "not_found_in_resume": [],
            "summary": "Role-related skills found.",
        },
    )

    monkeypatch.setattr(
        resume_route.ResumeAnalyzer,
        "analyze",
        lambda *_args, **_kwargs: analysis,
    )
    monkeypatch.setattr(
        interview_route.QuestionGenerator,
        "generate",
        lambda *_args, **_kwargs: InterviewQuestionSet(
            questions=[
                InterviewQuestion(
                    question_id="q_01",
                    question="Explain your FastAPI project.",
                    category="resume",
                    difficulty="medium",
                )
            ]
        ),
    )

    decisions = iter(
        [
            FollowUpDecision(
                should_ask=True,
                question="How did you test the API?",
                reason="Clarify implementation.",
            ),
            FollowUpDecision(
                should_ask=False,
                question="",
                reason="No further follow-up needed.",
            ),
        ]
    )

    async def decide_follow_up(*_args, **_kwargs):
        return next(decisions)

    monkeypatch.setattr(
        interview_route.InterviewOrchestrator,
        "decide_follow_up",
        decide_follow_up,
    )

    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Python FastAPI project.")
    pdf_bytes = bytes(pdf.tobytes())
    pdf.close()

    with TestClient(app) as client:
        candidate_response = client.post(
            "/api/candidates",
            json={
                "name": "Asha",
                "target_role": "Python Developer",
            },
        )
        assert candidate_response.status_code == 201
        interview_id = candidate_response.json()["interview_id"]

        resume_response = client.post(
            f"/api/interviews/{interview_id}/resume",
            files={
                "file": (
                    "resume.pdf",
                    io.BytesIO(pdf_bytes),
                    "application/pdf",
                )
            },
        )
        assert resume_response.status_code == 200

        analysis_response = client.get(
            f"/api/interviews/{interview_id}/resume-analysis"
        )
        assert analysis_response.status_code == 200

        start_response = client.post(
            f"/api/interviews/{interview_id}/start"
        )
        assert start_response.status_code == 200

        answer_response = client.post(
            f"/api/interviews/{interview_id}/answer",
            json={
                "question_id": "q_01",
                "answer_text": "I built a FastAPI application.",
            },
        )
        assert answer_response.status_code == 200
        follow_up_id = answer_response.json()["next_question_id"]

        follow_up_answer = client.post(
            f"/api/interviews/{interview_id}/answer",
            json={
                "question_id": follow_up_id,
                "answer_text": "I used pytest for API tests.",
            },
        )
        assert follow_up_answer.status_code == 200

        finish_response = client.post(
            f"/api/interviews/{interview_id}/finish"
        )
        assert finish_response.status_code == 200

        transcript_response = client.get(
            f"/api/interviews/{interview_id}/transcript"
        )
        assert transcript_response.status_code == 200

    transcript = transcript_response.json()
    assert transcript["status"] == "completed"
    assert len(transcript["turns"]) == 2
    assert transcript["turns"][0]["is_follow_up"] is False
    assert transcript["turns"][1]["is_follow_up"] is True
