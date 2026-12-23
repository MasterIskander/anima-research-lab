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

Foundation v0.1 records programmes, projects, questions, hypotheses, claims, evidence, an append-only research event ledger, and research runs. The ledger and the run register start empty. ANIMA does not invent events or runs for records that already exist.

## Research event ledger

An event records what happened, when it was claimed to happen, when PostgreSQL stored it, who or what initiated it, and which research object it concerned. The relation is provenance. It is not a truth score.

`occurred_at` is the claimed time. `recorded_at` is the database time. Event names look like `research.claim.registered`. One source of activity can relate to different subjects without rewriting an earlier event. The Observatory reads this ledger. It does not fill it.

`GET /api/v1/runs/{run_id}/stream` announces ledger rows for one run. The stream is not the ledger. A reconnect continues from the last event id. The Observatory shows recorded events and does not invent agent activity.

## Research agents

An agent is a laboratory participant. A role is the research function that participant performs. A model profile is the technical configuration that participant may later use. Those are three records. Creating an agent does not attach a vendor key.

The Observatory page `/agents` can create a laboratory agent, change its name, description, and role, and deactivate it. The PROJECT SENTIENCE demonstration agents are system agents and cannot be changed from that page. There is no user account yet. Writes require `ANIMA_OPERATOR_TOKEN` on the server. The browser does not receive that token. The proxy adds it only for the exact agent write routes after checking `Origin` and `Host` against `ANIMA_PUBLIC_ORIGIN`. Docker publishes the interface on `127.0.0.1` by default. Anyone who can open that local interface can manage laboratory agents. This scheme is for the local laboratory. A public deployment without researcher authentication is not allowed. Real model providers are not connected in this stage.

## Research runs

A research run is one attempt to investigate a question. The status is a workflow position: `created`, `plan_proposed`, `plan_approved`, `running`, `critique`, `synthesis`, `review_required`, and `completed`. A non-terminal run may instead become `failed` or `cancelled`. A running run may become `budget_exhausted`. Those four states are terminal.

The application service is the only way to change a status. It locks the row, checks the transition, writes the new state, and appends a ledger event. The caller commits both or rolls both back. Workflow status does not say whether the question has been answered.

No research runs are seeded. The public API does not create, update, or delete runs.

## PROJECT SENTIENCE demonstration

The first demonstration is one simulated cycle on the registered question, "What evidence could justify attributing subjective experience to an artificial system?" The run objective also asks for the limits of that attribution. Two positions are recorded: functional evidence, and epistemic underdetermination. Neither is treated as established.

From `backend`, with the API database available:

```bash
python -m app.demo prepare --actor-id ada
python -m app.demo approve --actor-id ada
python -m app.demo execute
python -m app.demo review --actor-id ada --decision inconclusive
```

`prepare` registers SENTIENCE-EXPLORER, SENTIENCE-ANALYST, SENTIENCE-CRITIC, and SENTIENCE-SYNTHESIZER, their current role versions, and a mock profile for each, then proposes the plan. It does not approve it. `approve` and `review` require a person. `execute` calls the existing runtime and will not run without that approval, or run again after the cycle has started. Repeating `prepare` does not create a second set of agents or a second run. The same review decision can be recorded again without a second completion event.

The replies come from MockProvider scenario version 1. They are deterministic and different by role. They are not a study, not external sources, and not evidence for or against machine consciousness. All four roles share that one simulator, so the critique is not a statistically independent check. The cycle demonstrates how ANIMA handles competing positions. It does not show agents producing new scientific knowledge: the replies are fixed before the run. The Observatory shows the stored cycle at `/demonstration`. Starting the backend does not run the demonstration. The runtime still assumes one backend process.

`GET /api/v1/runs/{run_id}/provenance` reads where each stored statement came from: the question, approved-plan scenario assumptions, agent arguments, interpretations, critique, the conclusion, and the human decision. A proposed plan is not treated as the executed plan. A link the records do not contain is marked not established. The conclusion is linked to synthesis only when the summary names that synthesizer step. An empty source list is reported as no external sources. The report does not change the run and does not make the conclusion true.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Architecture decisions](docs/DECISIONS.md)
- [Implementation plan](specs/FOUNDATION_IMPLEMENTATION.md)
- [Agent instructions](AGENTS.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).