import uuid

from sqlalchemy import func, select, text

from app.infrastructure.models import ResearchProject, ResearchQuestion


PROJECT_DESCRIPTION = (
    "An investigation into the types of observable evidence, theoretical "
    "frameworks and methodological limitations relevant to evaluating claims "
    "of subjective experience in artificial systems."
)
QUESTION_TITLE = (
    "What evidence could justify attributing subjective experience to an artificial system?"
)
QUESTION_DESCRIPTION = (
    "Identify and critically evaluate observable evidence and methodological "
    "criteria that could support or weaken the attribution of subjective "
    "experience to artificial systems. Distinguish behavioral reports, "
    "functional capabilities, metacognitive processes, architectural properties "
    "and other potentially relevant evidence."
)


def _seeded_project_id(client) -> str:
    items = client.get("/api/v1/projects").json()["items"]
    project = next(item for item in items if item["slug"] == "ai-subjective-experience-evidence")
    return project["id"]


def test_seeded_project_and_question_are_linked(client):
    project_id = _seeded_project_id(client)
    project = client.get(f"/api/v1/projects/{project_id}")

    assert project.status_code == 200
    assert project.json()["description"] == PROJECT_DESCRIPTION
    assert project.json()["status"] == "active"

    questions = client.get(f"/api/v1/projects/{project_id}/questions")

    assert questions.status_code == 200
    items = questions.json()["items"]
    assert len(items) == 1
    assert items[0]["project_id"] == project_id
    assert items[0]["slug"] == "operational-evidence-criteria"
    assert items[0]["title"] == QUESTION_TITLE
    assert items[0]["description"] == QUESTION_DESCRIPTION
    assert items[0]["status"] == "open"
    assert items[0]["priority"] == "high"


def test_list_questions(client):
    response = client.get("/api/v1/questions")

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["slug"] == "operational-evidence-criteria"


def test_filter_questions_by_project(client):
    project_id = _seeded_project_id(client)

    matched = client.get("/api/v1/questions", params={"project_id": project_id})
    other = client.get("/api/v1/questions", params={"project_id": str(uuid.uuid4())})

    assert matched.status_code == 200
    assert len(matched.json()["items"]) == 1
    assert matched.json()["items"][0]["project_id"] == project_id
    assert other.status_code == 200
    assert other.json()["items"] == []


def test_filter_questions_by_status(client):
    project_id = _seeded_project_id(client)

    opened = client.get("/api/v1/questions", params={"status": "open"})
    archived = client.get("/api/v1/questions", params={"status": "archived"})
    narrowed = client.get(
        f"/api/v1/projects/{project_id}/questions",
        params={"status": "open"},
    )
    suspended = client.get(
        f"/api/v1/projects/{project_id}/questions",
        params={"status": "suspended"},
    )
    invalid = client.get("/api/v1/questions", params={"status": "conscious"})

    assert opened.status_code == 200
    assert len(opened.json()["items"]) == 1
    assert archived.status_code == 200
    assert archived.json()["items"] == []
    assert narrowed.status_code == 200
    assert len(narrowed.json()["items"]) == 1
    assert suspended.status_code == 200
    assert suspended.json()["items"] == []
    assert invalid.status_code == 422


def test_get_question(client):
    question_id = client.get("/api/v1/questions").json()["items"][0]["id"]

    response = client.get(f"/api/v1/questions/{question_id}")

    assert response.status_code == 200
    assert response.json()["id"] == question_id
    assert response.json()["priority"] == "high"


def test_unknown_question_returns_404(client):
    response = client.get(f"/api/v1/questions/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research question not found"


def test_unknown_project_questions_return_404(client):
    response = client.get(f"/api/v1/projects/{uuid.uuid4()}/questions")

    assert response.status_code == 404
    assert response.json()["detail"] == "Research project not found"


def test_question_seed_does_not_duplicate(session):
    project_id = session.scalar(
        select(ResearchProject.id).where(
            ResearchProject.slug == "ai-subjective-experience-evidence"
        )
    )

    session.execute(
        text(
            """
            INSERT INTO research_projects (id, programme_id, slug, title, description, status)
            SELECT
                CAST(:id AS uuid),
                programme.id,
                :slug,
                :title,
                :description,
                CAST(:status AS project_status)
            FROM research_programmes AS programme
            WHERE programme.slug = 'project-sentience'
            ON CONFLICT (slug) DO NOTHING
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "slug": "ai-subjective-experience-evidence",
            "title": "Evidence for AI Subjective Experience",
            "description": PROJECT_DESCRIPTION,
            "status": "active",
        },
    )
    session.execute(
        text(
            """
            INSERT INTO research_questions (
                id, project_id, slug, title, description, status, priority
            )
            SELECT
                CAST(:id AS uuid),
                project.id,
                :slug,
                :title,
                :description,
                CAST(:status AS question_status),
                CAST(:priority AS question_priority)
            FROM research_projects AS project
            WHERE project.slug = 'ai-subjective-experience-evidence'
            ON CONFLICT ON CONSTRAINT uq_research_questions_project_slug DO NOTHING
            """
        ),
        {
            "id": str(uuid.uuid4()),
            "slug": "operational-evidence-criteria",
            "title": QUESTION_TITLE,
            "description": QUESTION_DESCRIPTION,
            "status": "open",
            "priority": "high",
        },
    )
    session.commit()

    project_count = session.scalar(select(func.count()).select_from(ResearchProject))
    question_count = session.scalar(select(func.count()).select_from(ResearchQuestion))
    current_project_id = session.scalar(
        select(ResearchProject.id).where(
            ResearchProject.slug == "ai-subjective-experience-evidence"
        )
    )

    assert project_count == 1
    assert question_count == 1
    assert current_project_id == project_id


def test_programme_and_health_remain_available(client):
    programmes = client.get("/api/v1/programmes")
    health = client.get("/health")

    assert programmes.status_code == 200
    assert programmes.json()["items"][0]["slug"] == "project-sentience"
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
