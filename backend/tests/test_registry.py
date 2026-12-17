import uuid

from sqlalchemy import func, select, text

from app.domain.registry import ProgrammeStatus
from app.infrastructure.models import ResearchProgramme


SENTIENCE_DESCRIPTION = (
    "Investigating the evidence, theories and limits of attributing "
    "subjective experience to artificial systems."
)


def test_initial_programme_is_registered(session):
    programmes = session.scalars(select(ResearchProgramme)).all()

    assert len(programmes) == 1
    programme = programmes[0]
    assert programme.slug == "project-sentience"
    assert programme.title == "PROJECT SENTIENCE"
    assert programme.description == SENTIENCE_DESCRIPTION
    assert programme.status is ProgrammeStatus.PREPARING
    assert programme.created_at.tzinfo is not None
    assert programme.updated_at.tzinfo is not None


def test_seed_does_not_duplicate_the_programme(session):
    original_id = session.scalar(
        select(ResearchProgramme.id).where(ResearchProgramme.slug == "project-sentience")
    )

    session.execute(
        text(
            """
            INSERT INTO research_programmes (id, slug, title, description, status)
            VALUES (
                CAST(:id AS uuid),
                :slug,
                :title,
                :description,
                CAST(:status AS programme_status)
            )
            ON CONFLICT (slug) DO NOTHING
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "slug": "project-sentience",
            "title": "PROJECT SENTIENCE",
            "description": SENTIENCE_DESCRIPTION,
            "status": "preparing",
        },
    )
    session.commit()

    count = session.scalar(select(func.count()).select_from(ResearchProgramme))
    current_id = session.scalar(
        select(ResearchProgramme.id).where(ResearchProgramme.slug == "project-sentience")
    )

    assert count == 1
    assert current_id == original_id


def test_list_programmes(client):
    response = client.get("/api/v1/programmes")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["slug"] == "project-sentience"
    assert items[0]["title"] == "PROJECT SENTIENCE"
    assert items[0]["description"] == SENTIENCE_DESCRIPTION
    assert items[0]["status"] == "preparing"
    assert items[0]["created_at"]
    assert items[0]["updated_at"]


def test_get_programme(client):
    programme_id = client.get("/api/v1/programmes").json()["items"][0]["id"]

    response = client.get(f"/api/v1/programmes/{programme_id}")

    assert response.status_code == 200
    assert response.json()["id"] == programme_id
    assert response.json()["slug"] == "project-sentience"


def test_unknown_programme_returns_404(client):
    response = client.get(f"/api/v1/programmes/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research programme not found"


def test_invalid_programme_id_is_rejected(client):
    response = client.get("/api/v1/programmes/not-a-uuid")

    assert response.status_code == 422


def test_list_projects_includes_the_seeded_project(client):
    response = client.get("/api/v1/projects")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["slug"] == "ai-subjective-experience-evidence"
    assert items[0]["title"] == "Evidence for AI Subjective Experience"
    assert items[0]["status"] == "active"


def test_unknown_project_returns_404(client):
    response = client.get(f"/api/v1/projects/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research project not found"


def test_health_remains_available(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["application"] == "ANIMA"
