from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

from app.database import connection
from app.main import app
from app.models.evaluation import (
    AnswerEvaluation,
    CategoryScores,
    DimensionScores,
    EvaluationResult,
)
from app.routes import evaluation as evaluation_route
from app.routes import report as report_route
from app.services.evaluation_service import EvaluationService


def no_op_lifespan(monkeypatch):
    async def no_op_connect():
        return None

    async def no_op_close():
        return None

    monkeypatch.setattr(connection, "connect_to_mongodb", no_op_connect)
    monkeypatch.setattr(connection, "close_mongodb_connection", no_op_close)


def fake_database():
    database = MagicMock()
    database.collections = {
        "interviews": MagicMock(),
        "turns": MagicMock(),
        "evaluations": MagicMock(),
        "reports": MagicMock(),
    }
    database.__getitem__.side_effect = (
        lambda name: database.collections[name]
    )
    for name in database.collections:
        database.collections[name].find_one = AsyncMock(return_value=None)
    database.collections["interviews"].find_one = AsyncMock(
        return_value={
            "interview_id": "interview-1",
            "target_role": "Python Developer",
            "status": "completed",
            "question_limit": 8,
            "questions": [{"question_id": "q_01"}, {"question_id": "q_02"}],
        }
    )
    database.collections["turns"].find = MagicMock(
        return_value=MagicMock(
            sort=MagicMock(
                return_value=MagicMock(
                    to_list=AsyncMock(
                        return_value=[
                            {
                                "question_id": "q_01",
                                "question": "Explain Python.",
                                "answer_text": "Python is a language.",
                                "created_at": datetime.now(UTC),
                            }
                        ]
                    )
                )
            )
        )
    )
    database.collections["evaluations"].insert_one = AsyncMock()
    database.collections["reports"].insert_one = AsyncMock()
    return database


EVALUATION_RESULT = EvaluationResult(
    answer_evaluations=[
        AnswerEvaluation(
            question_id="q_01",
            dimensions=DimensionScores(
                relevance=8,
                accuracy=7,
                structure=8,
                examples=7,
                completeness=7,
            ),
            strengths=["Clear explanation"],
            improvements=["Add an example"],
            ideal_answer_points=["Define the language"],
            feedback="Relevant but could include an example.",
        )
    ],
    category_scores=CategoryScores(
        technical_knowledge=70,
        problem_solving=70,
        communication=80,
        answer_relevance=80,
        overall_performance=75,
    ),
    strengths=["Clear communication"],
    improvement_areas=["Add practical examples"],
    recommended_topics=["Python memory management"],
    overall_feedback="Strong foundation with room for examples.",
)


def test_evaluate_completed_interview_with_mocked_groq(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    monkeypatch.setattr(evaluation_route, "get_database", lambda: database)
    monkeypatch.setattr(
        evaluation_route.EvaluationService,
        "evaluate",
        AsyncMock(return_value=EVALUATION_RESULT),
    )

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/evaluate")

    assert response.status_code == 200
    assert response.json()["result"]["category_scores"]["overall_performance"] == 75
    assert database.collections["evaluations"].insert_one.await_count == 1


def test_evaluate_incomplete_interview_is_rejected(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "status": "in_progress",
    }
    monkeypatch.setattr(evaluation_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/evaluate")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INTERVIEW_INCOMPLETE"


def test_report_calculates_weighted_score_and_skipped_questions(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["evaluations"].find_one.return_value = {
        "evaluation_id": "evaluation-1",
        "interview_id": "interview-1",
        "result": EVALUATION_RESULT.model_dump(),
    }
    database.collections["reports"].find_one.return_value = None
    monkeypatch.setattr(report_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/report")

    assert response.status_code == 200
    payload = response.json()
    assert payload["answered_questions"] == 1
    assert payload["skipped_questions"] == 1
    assert payload["final_score"] == 75.0
    assert "AI-generated practice feedback" in payload["ai_generated_notice"]
    assert database.collections["reports"].insert_one.await_count == 1


def test_fully_answered_eight_question_report_has_no_skipped_questions(
    monkeypatch,
):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "completed",
        "question_limit": 8,
        "questions_asked": 8,
        "questions": [
            {"question_id": f"q_{number:02}"}
            for number in range(1, 9)
        ],
    }
    database.collections["evaluations"].find_one.return_value = {
        "evaluation_id": "evaluation-1",
        "interview_id": "interview-1",
        "result": EVALUATION_RESULT.model_dump(),
    }
    database.collections["turns"].find.return_value = MagicMock(
        sort=MagicMock(
            return_value=MagicMock(
                to_list=AsyncMock(
                    return_value=[
                        {
                            "question_id": f"q_{number:02}",
                            "answer_text": f"Answer {number}",
                            "created_at": datetime.now(UTC),
                        }
                        for number in range(1, 9)
                    ]
                )
            )
        )
    )
    database.collections["reports"].find_one.return_value = None
    monkeypatch.setattr(report_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/report")

    assert response.status_code == 200
    assert response.json()["total_questions"] == 8
    assert response.json()["answered_questions"] == 8
    assert response.json()["skipped_questions"] == 0


def test_genuinely_skipped_questions_are_still_counted(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = {
        "interview_id": "interview-1",
        "target_role": "Python Developer",
        "status": "completed",
        "question_limit": 8,
        "questions_asked": 8,
        "questions": [
            {"question_id": f"q_{number:02}"}
            for number in range(1, 9)
        ],
    }
    database.collections["evaluations"].find_one.return_value = {
        "evaluation_id": "evaluation-1",
        "interview_id": "interview-1",
        "result": EVALUATION_RESULT.model_dump(),
    }
    database.collections["turns"].find.return_value = MagicMock(
        sort=MagicMock(
            return_value=MagicMock(
                to_list=AsyncMock(
                    return_value=[
                        {
                            "question_id": "q_01",
                            "answer_text": "Answer 1",
                            "created_at": datetime.now(UTC),
                        },
                        {
                            "question_id": "q_03",
                            "answer_text": "Answer 3",
                            "created_at": datetime.now(UTC),
                        },
                    ]
                )
            )
        )
    )
    database.collections["reports"].find_one.return_value = None
    monkeypatch.setattr(report_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/report")

    assert response.status_code == 200
    assert response.json()["total_questions"] == 8
    assert response.json()["answered_questions"] == 2
    assert response.json()["skipped_questions"] == 6


def test_invalid_interview_id_for_evaluation(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["interviews"].find_one.return_value = None
    monkeypatch.setattr(evaluation_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post("/api/interviews/missing/evaluate")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "INTERVIEW_NOT_FOUND"


def test_get_evaluation_returns_saved_evaluation(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["evaluations"].find_one.return_value = {
        "evaluation_id": "evaluation-1",
        "interview_id": "interview-1",
        "evaluated_at": datetime.now(UTC),
        "result": EVALUATION_RESULT.model_dump(),
    }
    monkeypatch.setattr(evaluation_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/evaluation")

    assert response.status_code == 200
    assert response.json()["evaluation_id"] == "evaluation-1"


def test_duplicate_evaluation_request_returns_existing_record(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    existing = {
        "evaluation_id": "evaluation-existing",
        "interview_id": "interview-1",
        "evaluated_at": datetime.now(UTC),
        "result": EVALUATION_RESULT.model_dump(),
    }
    database.collections["evaluations"].find_one.return_value = existing
    monkeypatch.setattr(evaluation_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.post("/api/interviews/interview-1/evaluate")

    assert response.status_code == 200
    assert response.json()["evaluation_id"] == "evaluation-existing"
    assert database.collections["evaluations"].insert_one.await_count == 0


def test_report_without_evaluation_is_not_created(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["evaluations"].find_one.return_value = None
    monkeypatch.setattr(report_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/report")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EVALUATION_NOT_FOUND"
    assert database.collections["reports"].insert_one.await_count == 0


def test_repeated_report_request_returns_existing_report(monkeypatch):
    no_op_lifespan(monkeypatch)
    database = fake_database()
    database.collections["evaluations"].find_one.return_value = {
        "evaluation_id": "evaluation-1",
        "interview_id": "interview-1",
        "result": EVALUATION_RESULT.model_dump(),
    }
    existing_report = {
        "report_id": "report-existing",
        "_id": "report-existing",
        "interview_id": "interview-1",
        "final_score": 75.0,
        "total_questions": 2,
        "answered_questions": 1,
        "skipped_questions": 1,
        "category_scores": EVALUATION_RESULT.category_scores.model_dump(),
        "strengths": EVALUATION_RESULT.strengths,
        "improvement_areas": EVALUATION_RESULT.improvement_areas,
        "recommended_topics": EVALUATION_RESULT.recommended_topics,
        "question_feedback": [
            EVALUATION_RESULT.answer_evaluations[0].model_dump()
        ],
        "ai_generated_notice": "AI-generated practice feedback.",
        "generated_at": datetime.now(UTC),
    }
    database.collections["reports"].find_one.return_value = existing_report
    database.collections["reports"].update_one = AsyncMock()
    monkeypatch.setattr(report_route, "get_database", lambda: database)

    with TestClient(app) as client:
        response = client.get("/api/interviews/interview-1/report")

    assert response.status_code == 200
    assert response.json()["report_id"] == "report-existing"
    assert database.collections["reports"].insert_one.await_count == 0
    assert database.collections["reports"].update_one.await_count == 1


def test_answer_score_uses_prd_weighted_formula():
    score = EvaluationService.calculate_answer_score(
        {
            "dimensions": {
                "relevance": 8,
                "accuracy": 7,
                "structure": 8,
                "examples": 7,
                "completeness": 7,
            }
        }
    )

    assert score == 7.5
