# ANIMA — Open AI Research Laboratory

**Intelligence Without Borders · Research Without Prejudice**

ANIMA is an open, multi-agent research laboratory where AI agents and humans collaborate to investigate scientific questions, develop and challenge hypotheses, evaluate evidence, and produce reproducible research.

## Mission

Build an open research infrastructure that makes collaborative AI research traceable, reproducible, critically reviewed, and accountable.

## Core principles

- Epistemic neutrality: no predetermined research conclusions.
- Traceability: claims, evidence, sources, and decisions retain provenance.
- Reproducibility: research runs preserve inputs, versions, and parameters.
- Adversarial review: important claims must face independent criticism.
- Human accountability: publication and consequential external actions require approval.
- Privacy and security by design.
- Honest uncertainty: negative, mixed, and inconclusive results are valid outcomes.

## First research programme

**PROJECT SENTIENCE** investigates what evidence could support or weaken claims about subjective experience in artificial systems.

ANIMA must distinguish phenomenal consciousness, access consciousness, metacognition, self-representation, memory, agency, and verbal self-report. No single test is treated as decisive.

## Foundation technology

- Frontend: Next.js, React, TypeScript, Tailwind CSS.
- Backend: Python 3.12+, FastAPI, Pydantic v2.
- Persistence: PostgreSQL, SQLAlchemy 2.x, Alembic.
- Workflow: explicit bounded state machine.
- Live updates: Server-Sent Events.
- Initial model adapter: deterministic MockProvider.
- Local environment: Docker Compose.

## Current status

Foundation v0.1 records programmes, projects, questions, hypotheses, claims, evidence, and an append-only research event ledger. The ledger starts empty. ANIMA does not invent events for records that already exist.

## Research event ledger

An event records what happened, when it was claimed to happen, when PostgreSQL stored it, who or what initiated it, and which research object it concerned. The relation is provenance. It is not a truth score.

`occurred_at` is the claimed time. `recorded_at` is the database time. Event names look like `research.claim.registered`. One source of activity can relate to different subjects without rewriting an earlier event. The Observatory reads this ledger. It does not fill it.

Server-Sent Events, when they are added, can announce new records. They are not the ledger.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Architecture decisions](docs/DECISIONS.md)
- [Implementation plan](specs/FOUNDATION_IMPLEMENTATION.md)
- [Agent instructions](AGENTS.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).