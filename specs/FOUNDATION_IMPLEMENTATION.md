# Foundation v0.1 — Implementation Plan

## Status

Stages FND-001 through FND-010 are accepted on `foundation/v0.1`. The published tip for that work is `5c31c79`, `feat(research): add research run workflow engine`.

This file is the stage sequence. System design stays in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) and [docs/DECISIONS.md](../docs/DECISIONS.md). A future stage in this plan does not override an accepted decision.

## Numbering

An earlier draft of this file used another sequence:

- FND-004 included a ResearchRun entity.
- FND-005 was a provider contract and MockProvider.
- FND-006 was a research runtime.
- FND-007 was a multi-role demonstration.
- FND-008 was an Observatory with Server-Sent Events.
- FND-009 was report generation.
- FND-010 was end-to-end verification.

Those draft stages were not built under those numbers. The accepted ticket history below is the record. Completed stage meanings are not reassigned, and unfinished draft items are not marked done. Work continues at FND-011.

## Goal

Run ANIMA locally as a laboratory that can store research records, keep an append-only audit trail, and move a research run through an explicit workflow. Paid model APIs are not required.

A full deterministic multi-agent demonstration waits until agents, roles, and a mock provider exist. That demonstration is FND-014. It is not part of the completed foundation.

## Completed stages

### FND-001 — Repository foundation

Documentation, repository layout, `.gitignore`, `.env.example`, Docker Compose with PostgreSQL, and the initial architecture decisions.

**Accepted:** the repository tracks no secrets, and the database starts and becomes healthy.

### FND-002 — Backend skeleton

Python project, FastAPI, `/health` and `/ready`, environment-based settings, structured logging, and pytest.

**Accepted:** the API starts locally and the health checks pass.

### FND-003 — Frontend skeleton

Next.js App Router, TypeScript strict, Tailwind CSS, and the ANIMA workspace shell.

**Accepted:** the frontend starts and shows application identity and API connectivity.

### FND-004 — Local application

SQLAlchemy, Alembic, and the three-service Compose stack: database, backend, and frontend. The Observatory shell reads real backend and database status. It does not fill missing records with estimates.

Research runs were not created in this stage.

**Accepted:** migrations apply before the API serves traffic, and the local stack starts without a paid model API.

### FND-005 — Research Registry

Persistent research programmes and projects. One programme, PROJECT SENTIENCE, and its project are seeded. Read API and Observatory pages use those records.

**Accepted:** programme and project data survive a restart, and the pages do not invent extra programmes.

### FND-006 — Research Questions

Questions belong to a project. One PROJECT SENTIENCE question is seeded. Question status and priority are recorded workflow fields.

**Accepted:** the question list comes from the API. An empty additional list is a valid state.

### FND-007 — Hypotheses Registry

Hypotheses belong to a question. None are seeded. Hypothesis status is a workflow marker: `draft`, `proposed`, `under_review`, or `archived`. It is not a verdict.

**Accepted:** contradictory hypotheses can sit side by side. Zero hypotheses is the correct starting state.

### FND-008 — Claims and Evidence Registry

Claims belong to a question and may point at a hypothesis. Evidence is a separate record. A claim-evidence link is `supports`, `challenges`, or `contextualizes`. One evidence record may relate differently to different claims. Provenance is stored as given. An empty provenance object means the source facts were not recorded.

Claim status is a recorded assessment. Adding a link does not change it. Evidence registration does not certify reliability.

**Accepted:** no claims or evidence are seeded, and the registers do not compute a truth score.

### FND-009 — Research Event Ledger

`research_events` is append-only in application code and in PostgreSQL. Event types are strings of the form `domain.entity.action`. `occurred_at` is supplied by the recorder. `recorded_at` is set by the database. `subject_id` is polymorphic and has no foreign key to each research table. `causation_id` references another event and cannot name the same row.

The public API is read-only. `GET /api/v1/events/count` returns a SQL `COUNT(*)`. The Observatory does not use the length of a page as the total. Payload key names are filtered after normalization. String values are not scanned. Existing registry rows are not backfilled.

Migrations: `0005_research_event_ledger`, then `0006_event_causation_not_self`. The second revision was added because `0005` had already been applied locally.

**Accepted:** the ledger is empty after migration, updates and deletes are rejected, and the count stays correct past one page of events.

### FND-010 — Research Runs and Workflow Engine

A research run is one registered attempt to investigate a question. Status is a workflow position:

`created` → `plan_proposed` → `plan_approved` → `running` → `critique` → `synthesis` → `review_required` → `completed`

Any non-terminal state may move to `failed` or `cancelled`. Only `running` may move to `budget_exhausted`. Those four states are terminal.

`completed` means the procedure finished. It does not establish that a hypothesis or claim is true. A human reviewer must supply `review_decision`: `approved`, `rejected`, or `inconclusive`. The reviewer must be a `human` actor with an id. The decision records the review of that run's output. It does not change hypotheses, claims, or evidence. `rejected` and `inconclusive` can still complete the run. There is no `needs_revision` value, because this machine has no return path for rework.

The transition service locks the row with `SELECT FOR UPDATE`, validates the step, updates the run, and appends a research event in the same transaction. The caller commits. A rollback removes both the status change and the event. There is no public create, update, or delete route.

Migration `0007_research_runs` creates the table empty.

**Accepted:** invalid transitions are rejected, every successful transition has an event, and the Observatory shows an empty run register until a run exists.

## Current baseline

The local system can record this chain:

```text
ResearchProgramme → ResearchProject → ResearchQuestion → ResearchHypothesis
ResearchQuestion → ResearchClaim → ResearchClaimEvidence → ResearchEvidence
ResearchQuestion → ResearchRun
```

Research events can name any of those objects without a foreign key from `subject_id`. Run transitions, agent-registry mutations, and model-profile mutations append events in the same transaction as the change. Ordinary programme, project, question, hypothesis, claim, and evidence edits do not.

Seeded records are the PROJECT SENTIENCE programme, one project, one question, and five role definitions. Hypotheses, claims, evidence, events, runs, agents, and model profiles start empty. Tests use the isolated database `anima_test` and do not call a paid model API.

The Observatory reads those APIs. The research runtime, the first PROJECT SENTIENCE demonstration, research provenance, and live run updates are implemented. Reports are not.

## Remaining stages

| Stage | Content | Status |
|---|---|---|
| FND-001–004 | Infrastructure and application | Done |
| FND-005–009 | Registries and event ledger | Done |
| FND-010 | Research runs and workflow engine | Done |
| FND-011 | Agent registry and roles | Done |
| FND-012 | Provider abstraction and MockProvider | Done |
| FND-013 | Research runtime and task orchestration | Done |
| FND-014 | Multi-agent research demonstration | Done |
| FND-015 | Research provenance | Done |
| FND-016 | Observatory live updates | Done |
| FND-017 | User-managed agent registry | In progress |
| FND-018 | Provider connections and model profiles | Planned |
| FND-019 | Real agent runtime | Planned |
| FND-020 | First real research | Planned |

MockProvider follows the agent registry. The laboratory first records who can take part, then which technical system a participant uses.

### FND-011 — Agent Registry and Role Architecture

Introduce a research agent as a stable laboratory identity, and a role as a separate research function.

Keep these four ideas separate. FND-011 records the first two. It does not bind an agent to a model.

- **Agent.** A stable laboratory participant, with a name, description, type, and status.
- **Role.** A research function, such as Coordinator, Explorer, Analyst, Critic, or Synthesizer. Analyst is a role, not a model.
- **Provider and model.** The technical system an agent uses. That binding is FND-012. Two analysts may use different models. One model may serve both an analyst and a critic. When they share a model, the later profile must show that, so the critique is not presented as an independent check.
- **Agent execution.** One agent's participation in one research run. That record belongs to a later runtime stage. FND-011 does not execute agents.

Planned records:

| Record | Purpose |
|---|---|
| Agent | Identity, name, description, type, and status |
| AgentRole | Role definition, task, limits, and version |
| AgentRoleAssignment | One agent linked to one or more roles |

An agent keeps a stable identity. Role configuration is versioned so a later run can name the role version it used.

`research_events.actor_id` stays a string. FND-011 does not add a foreign key from the event ledger to agents. Historical events and external identifiers remain valid strings. When a later event names a registered agent, it stores that agent's UUID as text in `actor_id`.

FND-011 does not include provider profiles, provider integrations, live model calls, automatic task assignment, multi-agent launches, reputation, ratings, authorship, rewards, or a market for donated compute. Authorship of a report and credit for a compute donor are a later policy. An agent or a donor does not become an author by being recorded here.

The full FND-011 ticket, including schema, API, tests, and acceptance criteria, is written separately before implementation.

### FND-012 — Provider Abstraction and MockProvider

Done. `AgentModelProfile` records how an agent is connected to a technical system. It is not the agent and not the role. A version stores `provider_key`, `model_key`, and a JSON configuration without API keys. That version does not change its technical fields later. The Observatory shows the provider and model, including when two profiles share them, so a shared model is not presented as an independent check.

The provider contract accepts a normalized request and returns a validated result. The registered adapter is a deterministic MockProvider. It does not call a network, and it does not create claims, evidence, hypotheses, or run transitions. Structured output is limited to an explicit JSON Schema subset. Supported constraints are enforced and the result is validated; other keywords are rejected. Real providers are not registered. Domain code does not call a vendor SDK. A later real adapter still needs timeouts, retry limits, normalized errors, and budget controls.

### FND-013 — Research Runtime and Task Orchestration

Done. An internal runtime executes an approved plan through MockProvider: explorer, analyst, critic, then synthesizer. It uses the existing run transitions and stops at review required. A human reviewer still completes the run. Steps store the role version and model-profile version that were used. Critic counterarguments are copied into the run summary. Simulated results do not become hypotheses, claims, or evidence, and they do not cite external sources. There is no public execute route and no automatic retry. One backend process, on startup, records runs left in running, critique, or synthesis as failed once the database accepts the write. It does not claim that record was written at the moment of a crash or database outage.

### FND-014 — Multi-agent research demonstration

Done. One PROJECT SENTIENCE cycle uses the registered question, four registered agents, mock profiles, and the FND-013 runtime. Versioned fixtures give the roles different simulated results and keep the critic's objection in the summary. The Observatory reads that stored cycle at `/demonstration`. Preparation, approval, execution, and review are separate commands. Nothing in the cycle is a measurement or a finding, and the backend does not start it automatically. The cycle shows the research mechanism. It does not show agents discovering new scientific knowledge, because the replies are fixed fixtures.

### FND-015 — Research Provenance

Done. A read-only report traces one run from the question and the recorded positions through the stored arguments, critique, synthesis, conclusion, and human decision. Source data, scenario assumptions, agent statements, interpretations, critique, and the human decision stay distinct. A link that the records do not contain is marked not established. The report does not create evidence or change the run. A provenance chain is not a finding.

### FND-016 — Observatory Live Updates

Done. `GET /api/v1/runs/{run_id}/stream` notifies the Observatory from the persisted event ledger. The stream is not the ledger. Events are replayed in recorded order, a reconnect continues from the last event id of the same run, and the payload is a public-safe projection. The demonstration page shows recorded status, steps, and events. Connection state is separate from research state. A late REST refresh does not overwrite a newer stream event or a newer REST result.

### FND-017 — User-Managed Agent Management

A researcher can create a laboratory agent, change its name, description, and role, and deactivate it. System demonstration agents stay protected. Agent, role, and model profile remain separate. There is no user account yet. Mutations require an operator token held by the server, not a fake `user_id`. Real providers and API keys are not part of this stage.

### FND-018 — Provider Connections and Model Profiles

A researcher will connect a provider, store the credential outside the agent row, choose a model, and create a profile that a laboratory agent can use.

### FND-019 — Real Agent Runtime

A later runtime will run laboratory agents with their assigned role, profile, and task.

### FND-020 — First Real Research

A later cycle will run several configured agents, keep competing positions, and record sources and critique.

## Delivery rules

A stage is complete only when implementation, tests, documentation, and error handling are addressed. Reports include the files changed, the tests that were run, and the results.

Do not start parallel work on the same migration or shared API contract. Do not commit secrets, `.env`, or private datasets. Do not seed hypotheses, claims, evidence, events, runs, agents, or model profiles unless a later accepted ticket names the exact records. Do not treat workflow status, a review decision, or a model output as proof of a scientific claim.
