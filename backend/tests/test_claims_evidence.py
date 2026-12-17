import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.domain.registry import ClaimEvidenceRelation, ClaimStatus, EvidenceType
from app.infrastructure.models import (
    ResearchClaim,
    ResearchClaimEvidence,
    ResearchEvidence,
    ResearchQuestion,
)


def _question_id(session) -> uuid.UUID:
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    assert question_id is not None
    return question_id


def _clear(session, *records) -> None:
    for record in records:
        session.delete(record)
    session.commit()


def test_claims_and_evidence_are_not_seeded(client, session):
    claims = client.get("/api/v1/claims")
    evidence = client.get("/api/v1/evidence")

    assert claims.status_code == 200
    assert claims.json() == {"items": []}
    assert evidence.status_code == 200
    assert evidence.json() == {"items": []}
    assert session.scalar(select(func.count()).select_from(ResearchClaim)) == 0
    assert session.scalar(select(func.count()).select_from(ResearchEvidence)) == 0


def test_claim_and_evidence_registry(client, session):
    question_id = _question_id(session)
    claim = ResearchClaim(
        question_id=question_id,
        slug="observable-report-is-insufficient",
        statement="A verbal report alone does not establish subjective experience.",
        explanation="The proposition is auditable and is not a fact.",
        status=ClaimStatus.UNRESOLVED,
    )
    other = ResearchClaim(
        question_id=question_id,
        slug="behavior-can-be-relevant",
        statement="Behavioral evidence can be relevant without being decisive.",
        status=ClaimStatus.PROPOSED,
    )
    evidence = ResearchEvidence(
        slug="methods-note-reports",
        title="A methods note on reports",
        description="Describes how a report was collected. Reliability is not presumed.",
        evidence_type=EvidenceType.OBSERVATION,
        source_reference="Lab notebook, not a published source.",
        provenance={
            "source_identity": "laboratory notebook",
            "collection_method": "recorded during a methods review",
            "responsible_actor": "registry test",
        },
    )
    session.add_all([claim, other, evidence])
    session.commit()
    support = ResearchClaimEvidence(
        claim_id=claim.id,
        evidence_id=evidence.id,
        relation=ClaimEvidenceRelation.SUPPORTS,
        rationale="The note shows why a report needs context.",
    )
    challenge = ResearchClaimEvidence(
        claim_id=other.id,
        evidence_id=evidence.id,
        relation=ClaimEvidenceRelation.CHALLENGES,
        rationale="The same note also shows a case where behavior carried information.",
    )
    session.add_all([support, challenge])
    session.commit()

    try:
        listed = client.get("/api/v1/claims")
        by_question = client.get("/api/v1/claims", params={"question_id": str(question_id)})
        unresolved = client.get("/api/v1/claims", params={"status": "unresolved"})
        proposed = client.get(
            f"/api/v1/questions/{question_id}/claims",
            params={"status": "proposed", "limit": 1},
        )
        detail = client.get(f"/api/v1/claims/{claim.id}")
        claim_evidence = client.get(f"/api/v1/claims/{claim.id}/evidence")
        evidence_list = client.get("/api/v1/evidence", params={"evidence_type": "observation"})
        papers = client.get("/api/v1/evidence", params={"evidence_type": "research_paper"})
        evidence_detail = client.get(f"/api/v1/evidence/{evidence.id}")
        evidence_claims = client.get(
            f"/api/v1/evidence/{evidence.id}/claims",
            params={"relation": "challenges"},
        )
        invalid = client.get("/api/v1/claims", params={"status": "true"})

        assert listed.status_code == 200
        assert len(listed.json()["items"]) == 2
        assert by_question.status_code == 200
        assert len(by_question.json()["items"]) == 2
        assert unresolved.status_code == 200
        assert unresolved.json()["items"][0]["slug"] == "observable-report-is-insufficient"
        assert unresolved.json()["items"][0]["question"]["id"] == str(question_id)
        assert unresolved.json()["items"][0]["hypothesis"] is None
        assert proposed.status_code == 200
        assert len(proposed.json()["items"]) == 1
        assert detail.status_code == 200
        assert detail.json()["status"] == "unresolved"
        assert claim_evidence.status_code == 200
        assert claim_evidence.json()["items"][0]["relation"] == "supports"
        assert claim_evidence.json()["items"][0]["evidence"]["id"] == str(evidence.id)
        assert evidence_list.status_code == 200
        assert evidence_list.json()["items"][0]["provenance"]["source_identity"] == (
            "laboratory notebook"
        )
        assert papers.status_code == 200
        assert papers.json()["items"] == []
        assert evidence_detail.status_code == 200
        assert evidence_detail.json()["slug"] == "methods-note-reports"
        assert evidence_claims.status_code == 200
        assert evidence_claims.json()["items"][0]["relation"] == "challenges"
        assert evidence_claims.json()["items"][0]["claim"]["id"] == str(other.id)
        assert invalid.status_code == 422
    finally:
        _clear(session, support, challenge, claim, other, evidence)


def test_unknown_claim_and_evidence_return_404(client):
    missing = str(uuid.uuid4())

    assert client.get(f"/api/v1/claims/{missing}").status_code == 404
    assert client.get(f"/api/v1/claims/{missing}/evidence").status_code == 404
    assert client.get(f"/api/v1/evidence/{missing}").status_code == 404
    assert client.get(f"/api/v1/evidence/{missing}/claims").status_code == 404
    assert client.get(f"/api/v1/questions/{missing}/claims").status_code == 404


def test_duplicate_relation_is_rejected(session):
    question_id = _question_id(session)
    claim = ResearchClaim(
        question_id=question_id,
        slug="duplicate-link",
        statement="A proposition used only to test the association constraint.",
        status=ClaimStatus.PROPOSED,
    )
    evidence = ResearchEvidence(
        slug="duplicate-link-note",
        title="Constraint note",
        description="Exists only in the test database.",
        evidence_type=EvidenceType.OTHER,
    )
    session.add_all([claim, evidence])
    session.commit()
    first = ResearchClaimEvidence(
        claim_id=claim.id,
        evidence_id=evidence.id,
        relation=ClaimEvidenceRelation.CONTEXTUALIZES,
    )
    session.add(first)
    session.commit()
    session.add(
        ResearchClaimEvidence(
            claim_id=claim.id,
            evidence_id=evidence.id,
            relation=ClaimEvidenceRelation.CONTEXTUALIZES,
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    _clear(session, first, claim, evidence)


def test_invalid_question_and_hypothesis_references_are_rejected(session):
    missing = uuid.uuid4()
    session.add(
        ResearchClaim(
            question_id=missing,
            slug="missing-question",
            statement="This reference does not exist.",
            status=ClaimStatus.PROPOSED,
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    question_id = _question_id(session)
    session.add(
        ResearchClaim(
            question_id=question_id,
            hypothesis_id=missing,
            slug="missing-hypothesis",
            statement="The hypothesis reference does not exist.",
            status=ClaimStatus.PROPOSED,
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_registry_health_and_readiness_remain_available(client):
    assert client.get("/api/v1/programmes").status_code == 200
    assert client.get("/api/v1/projects").status_code == 200
    assert client.get("/api/v1/questions").status_code == 200
    assert client.get("/api/v1/hypotheses").json() == {"items": []}
    assert client.get("/health").json()["status"] == "ok"
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"
