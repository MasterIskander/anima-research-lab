import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.domain.registry import HypothesisStatus
from app.infrastructure.models import ResearchHypothesis, ResearchQuestion


def _seeded_question_id(session) -> uuid.UUID:
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    assert question_id is not None
    return question_id


def _add_hypothesis(session, question_id: uuid.UUID, *, slug: str, status: HypothesisStatus):
    hypothesis = ResearchHypothesis(
        question_id=question_id,
        slug=slug,
        title="A test proposition",
        statement="This row exists only inside the isolated test database.",
        rationale="Used to exercise the registry.",
        scope="Test scope.",
        status=status,
    )
    session.add(hypothesis)
    session.commit()
    return hypothesis


def test_hypotheses_are_not_seeded(client, session):
    response = client.get("/api/v1/hypotheses")
    count = session.scalar(select(func.count()).select_from(ResearchHypothesis))

    assert response.status_code == 200
    assert response.json() == {"items": []}
    assert count == 0


def test_list_filter_and_detail(client, session):
    question_id = _seeded_question_id(session)
    hypothesis = _add_hypothesis(
        session,
        question_id,
        slug="test-competing-account",
        status=HypothesisStatus.PROPOSED,
    )
    try:
        listed = client.get("/api/v1/hypotheses")
        by_question = client.get("/api/v1/hypotheses", params={"question_id": str(question_id)})
        by_status = client.get("/api/v1/hypotheses", params={"status": "proposed"})
        other_status = client.get("/api/v1/hypotheses", params={"status": "draft"})
        other_question = client.get(
            "/api/v1/hypotheses",
            params={"question_id": str(uuid.uuid4())},
        )
        nested = client.get(f"/api/v1/questions/{question_id}/hypotheses")
        nested_status = client.get(
            f"/api/v1/questions/{question_id}/hypotheses",
            params={"status": "archived"},
        )
        detail = client.get(f"/api/v1/hypotheses/{hypothesis.id}")
        invalid = client.get("/api/v1/hypotheses", params={"status": "true"})

        assert listed.status_code == 200
        assert len(listed.json()["items"]) == 1
        assert listed.json()["items"][0]["question_id"] == str(question_id)
        assert listed.json()["items"][0]["question"]["id"] == str(question_id)
        assert by_question.status_code == 200
        assert len(by_question.json()["items"]) == 1
        assert by_status.status_code == 200
        assert by_status.json()["items"][0]["status"] == "proposed"
        assert other_status.status_code == 200
        assert other_status.json()["items"] == []
        assert other_question.status_code == 200
        assert other_question.json()["items"] == []
        assert nested.status_code == 200
        assert nested.json()["items"][0]["slug"] == "test-competing-account"
        assert nested.json()["items"][0]["statement"].startswith("This row exists")
        assert nested.json()["items"][0]["rationale"] == "Used to exercise the registry."
        assert nested.json()["items"][0]["scope"] == "Test scope."
        assert nested_status.status_code == 200
        assert nested_status.json()["items"] == []
        assert detail.status_code == 200
        assert detail.json()["id"] == str(hypothesis.id)
        assert detail.json()["question"]["slug"] == "operational-evidence-criteria"
        assert invalid.status_code == 422
    finally:
        session.delete(hypothesis)
        session.commit()


def test_unknown_hypothesis_returns_404(client):
    response = client.get(f"/api/v1/hypotheses/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research hypothesis not found"


def test_unknown_question_hypotheses_return_404(client):
    response = client.get(f"/api/v1/questions/{uuid.uuid4()}/hypotheses")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research question not found"


def test_duplicate_slug_within_a_question_is_rejected(session):
    question_id = _seeded_question_id(session)
    first = _add_hypothesis(
        session,
        question_id,
        slug="same-slug",
        status=HypothesisStatus.DRAFT,
    )
    second = ResearchHypothesis(
        question_id=question_id,
        slug="same-slug",
        title="Another account",
        statement="A competing proposition with the same slug.",
        status=HypothesisStatus.DRAFT,
    )
    session.add(second)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    session.delete(first)
    session.commit()


def test_existing_records_and_health_remain_available(client):
    programmes = client.get("/api/v1/programmes")
    projects = client.get("/api/v1/projects")
    questions = client.get("/api/v1/questions")
    health = client.get("/health")
    ready = client.get("/ready")

    assert programmes.status_code == 200
    assert programmes.json()["items"][0]["slug"] == "project-sentience"
    assert projects.status_code == 200
    assert projects.json()["items"][0]["slug"] == "ai-subjective-experience-evidence"
    assert questions.status_code == 200
    assert questions.json()["items"][0]["slug"] == "operational-evidence-criteria"
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"
