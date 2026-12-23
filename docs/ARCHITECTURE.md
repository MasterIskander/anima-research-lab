# ANIMA Architecture

## 1. Architectural style

ANIMA starts as a modular monolith: one backend codebase, one relational database, a separate frontend, and a worker process using the same backend package when asynchronous execution is introduced.

Microservices are explicitly out of scope until a measured scaling, isolation, or deployment requirement justifies them.

## 2. Components

### Web application
Research workspace, project management, run monitoring, evidence and claim inspection, and report presentation.

### API
Authentication boundary, authorization, validation, commands, and queries.

### Domain layer
Research entities, invariants, and state-transition rules.

### Application layer
Use cases, orchestration, and transaction boundaries.

### Provider layer
Normalized model-provider interface. MockProvider is the initial implementation.

### Persistence
PostgreSQL, SQLAlchemy 2.x, and Alembic migrations.

### Worker
Executes bounded research runs outside the HTTP request lifecycle.

### Event stream
Server-Sent Events for public-safe progress notifications.

## 3. Technology choices

| Area | Technology |
|---|---|
| Frontend | Next.js App Router |
| UI | React, TypeScript strict |
| Styling | Tailwind CSS |
| Backend | Python 3.12+, FastAPI |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Database | PostgreSQL |
| Workflow | Explicit application-level state machine |
| Live updates | SSE |
| Local infrastructure | Docker Compose |

pgvector, Redis, Celery, Kubernetes, and microservices are deferred.

LangGraph may be evaluated later behind an adapter if workflow complexity demonstrates a concrete need.

## 4. Research run lifecycle

Initial lifecycle:

```text
CREATED
  -> PLAN_PROPOSED
  -> PLAN_APPROVED
  -> RUNNING
  -> CRITIQUE
  -> SYNTHESIS
  -> REVIEW_REQUIRED
  -> COMPLETED
```

Terminal alternatives:

```text
FAILED
CANCELLED
BUDGET_EXHAUSTED
```

Every transition must be validated and recorded as an event.

The persistent machine, its row lock, and its read API are described in section 9. This stage does not execute tasks or call a model provider.

Execution must have explicit limits for tasks, retries, runtime, and provider cost.

Human approval is required before publication and externally consequential actions.

## 5. Provider abstraction

Domain and application code must not depend directly on a vendor SDK.

A provider adapter accepts a normalized request and returns a validated normalized result.

The current adapter is a deterministic MockProvider. It is a simulator, not a language model. Real providers are not registered. A later adapter needs timeouts, retry limits, error normalization, and budget controls. The profile and contract are specified in section 11.

## 6. API conventions

REST handles commands and queries.

Initial route families:

- `/api/v1/programmes`
- `/api/v1/projects`
- `/api/v1/questions`
- `/api/v1/hypotheses`
- `/api/v1/claims`
- `/api/v1/evidence`
- `/api/v1/events`
- `/api/v1/runs`
- `/api/v1/runs/{id}/events`
- `/api/v1/reports`

Research records form this chain:

```text
ResearchProgramme → ResearchProject → ResearchQuestion → ResearchHypothesis
```

A question may also hold claims. Claims connect to evidence through an explicit relation:

```text
ResearchQuestion → ResearchClaim → ResearchClaimEvidence → ResearchEvidence
```

A claim may point at a hypothesis, but it does not have to. The relation is `supports`, `challenges`, or `contextualizes`. One evidence record may support one claim and challenge another. Adding a link does not change claim status. Hypothesis status remains a workflow marker and is not a scientific verdict. Claim status is a recorded assessment, not a score computed from evidence. Provenance stays on the evidence record. Empty provenance means the source facts were not recorded.

SSE is used for one-way run progress. Persisted research events remain the source of truth. A notification stream is not the ledger and is not part of the current ledger implementation.

## 7. Repository layout

```text
backend/
  app/
    api/
    application/
    domain/
    infrastructure/
    providers/
    main.py
  tests/

frontend/
  app/
  components/
  lib/

docs/
specs/
```

## 8. Research Event Ledger

The ledger is the append-only domain record of research activity. It is not an application log, a chat transcript, or a notification stream.

`research_events` stores a stable UUID, an event type, a payload schema version, `occurred_at`, `recorded_at`, an actor, a polymorphic subject, optional correlation and causation identifiers, and a JSON object payload. `occurred_at` is the claimed time of the event and is supplied by the recorder. `recorded_at` is the time PostgreSQL stores the row. ANIMA does not invent either timestamp, and it does not invent an actor.

Event types are strings in the form `domain.entity.action`, for example `research.claim.registered`. They are not a PostgreSQL enum, so a new type does not need a migration. Actor category is controlled: `human`, `agent`, `system`, or `external`.

The subject is polymorphic. `subject_type` names the kind of research object, and `subject_id` may name its UUID. There is no foreign key from `subject_id` to programmes, projects, questions, hypotheses, claims, evidence, or future runs. That keeps one ledger able to refer to all of them. `causation_id` does reference another event, and deletion of the cause is restricted. The check `causation_id IS DISTINCT FROM id` rejects an event that names itself as its cause. A null cause remains valid.

Application code can append a validated event. It exposes no update and no delete. PostgreSQL triggers reject `UPDATE` and `DELETE` at runtime. A migration downgrade may drop the table; that rollback is not a runtime edit. The public API is read-only: `GET /api/v1/events/count`, `GET /api/v1/events`, `GET /api/v1/events/{event_id}`, and `GET /api/v1/events/{event_id}/caused-events`. The count route returns `{"count": N}` from SQL `COUNT(*)` and accepts the same filters as the list, without `limit` or `offset`. Lists accept bounded `limit` and `offset` and are ordered by `recorded_at` descending, then `id` ascending. `since` and `until` filter `occurred_at` inclusively. The Observatory total comes from the count route. The length of a page is not a total.

The payload is a JSON object. It may carry operation metadata, identifiers, a short description, references, assumptions, a sanitized result, or reproducibility data. It must not carry hidden chain-of-thought, private system prompts, credentials, raw private user data, or unrestricted execution instructions. Key names are normalized by lowercasing them and removing characters that are not letters or digits. A key is rejected when that normalized name contains a forbidden token such as `apikey`, `password`, `secret`, `credential`, `systemprompt`, `chainofthought`, or `internalreasoning`. The same rule redacts keys before the Observatory displays a payload. The check walks nested objects and arrays. It does not read string values. This is key-name filtering, not content inspection or a data-loss-prevention system. An empty object means no extra structured information was available. The service does not replace it with a guess.

Migration `0005_research_event_ledger` does not backfill events for records that already exist. An empty ledger is the correct state after installation.

Ordinary programme, project, question, hypothesis, claim, and evidence edits are not recorded automatically. A research-run transition appends its own event in the same database transaction as the status change. An agent-registry mutation does the same. Creating a model profile or changing its status does the same. A MockProvider call does not append an event. Real provider calls are not registered. `actor_id` stays a string. A registered agent may be named by writing its UUID into that string. There is no foreign key from the ledger to `agents`.

Future Server-Sent Events may announce that a new event was recorded. Those notifications are not the audit record.

## 9. Research runs

A research run is one registered attempt to investigate a research question. Its status is a workflow state. It is not evidence, and it is not a verdict on the question.

The allowed forward path is `created` → `plan_proposed` → `plan_approved` → `running` → `critique` → `synthesis` → `review_required` → `completed`. Any non-terminal state may move to `failed` or `cancelled`. Only `running` may move to `budget_exhausted`. `completed`, `failed`, `cancelled`, and `budget_exhausted` are terminal. `completed` means the procedure finished. It does not establish that a hypothesis or claim is true.

Completion requires a human reviewer with an id and one review decision: `approved`, `rejected`, or `inconclusive`. That decision is about the run's output. It does not alter hypotheses, claims, or evidence. The completion event records the two statuses, the decision, and the reviewer id. It does not copy the plan.

The transition service checks the current row with `SELECT FOR UPDATE`, validates the requested step, updates the run, and appends a research event. It does not commit. The caller owns the transaction, so a rollback removes both the status change and the event. There is no public route that mutates a run.

`started_at` is the caller-supplied time of the transition into `running`. `completed_at` is the caller-supplied time of the transition into a terminal state. Missing times are not filled in by the clock.

Migration `0007_research_runs` creates the table empty. A later runtime records each agent's participation as a separate step. It does not add a second state machine.

Read routes:

- `GET /api/v1/runs`
- `GET /api/v1/runs/{run_id}`
- `GET /api/v1/questions/{question_id}/runs`
- `GET /api/v1/runs/{run_id}/events`

## 10. Agent registry

An agent is a stable laboratory participant. The identity does not store a provider, a model, an API key, or a prompt. Those facts belong to a model profile.

A role is a versioned description of a research function. `role_key` stays the same across versions. `version` starts at 1. The pair is unique. Title, description, responsibilities, and constraints are fixed after the version is created. A later change is a new version. Status may move to `deprecated`. Deprecation does not delete the version or the assignments that already point at it.

`responsibilities` and `constraints` are JSON arrays of descriptive strings. They are not executable instructions, authorization rules, or permissions.

An assignment points at one agent and one exact role version. Revocation sets `revoked_at` and keeps the row. Assigning that role version again inserts a new row. The database rejects a second active assignment of the same role version to the same agent. A deprecated role version cannot be newly assigned. A disabled or archived agent cannot receive a new assignment. Disabling or archiving an agent does not delete the agent or its assignments.

The registry services validate the change, append one research event, and do not commit. The caller owns the transaction. If the event cannot be recorded, the registry change rolls back with it. The seeded role catalog does not invent events.

Agent status moves from `draft` to `active` or `archived`, from `active` to `disabled` or `archived`, and from `disabled` back to `active` or on to `archived`. `archived` stops.

Role definitions and assignments still have no public mutation route. Laboratory agents can be created and changed through a protected management API.

Read routes:

- `GET /api/v1/agents`
- `GET /api/v1/agents/{agent_id}`
- `GET /api/v1/agents/{agent_id}/roles`
- `GET /api/v1/roles`
- `GET /api/v1/roles/{role_id}`
- `GET /api/v1/roles/{role_id}/agents`

`GET /api/v1/agents` accepts `agent_type`, `status`, `limit` (1–100), and `offset`. Results are ordered by display name, then slug. `GET /api/v1/roles` accepts `role_key`, `status`, `version`, `limit`, and `offset`. Results are ordered by role key, then version. An unknown id returns 404. An invalid filter returns 422. An empty agent list is a valid registry.

Migration `0008_agent_registry` creates the three tables and seeds five role definitions at version 1: coordinator, explorer, analyst, critic, and synthesizer. It does not seed agents or assignments. Repeating the seed does not overwrite a definition.

The Observatory reads these routes. It shows an empty agent registry as `No research agents registered yet.` The roles page states that a role definition is not an agent instance.

`agents.origin` is `system` or `laboratory`. The four PROJECT SENTIENCE demonstration agents are `system`. Agents created from `/agents` are `laboratory`. A system agent cannot be changed or deactivated through the management API. A laboratory agent is deactivated, not deleted, so historical steps keep their agent id. Changing a name or role later does not rewrite a stored step.

Management writes require `ANIMA_OPERATOR_TOKEN`. The Next.js proxy adds that header only for the four agent write routes, and only after `Origin` and `Host` match `ANIMA_PUBLIC_ORIGIN`. The browser never receives the token. This is not researcher login, and the agent row has no `user_id`. Docker publishes the Observatory on `127.0.0.1` by default. Anyone who can open that local interface can manage laboratory agents. A public deployment without researcher authentication is not allowed.

Write routes:

- `POST /api/v1/agents`
- `PATCH /api/v1/agents/{agent_id}`
- `POST /api/v1/agents/{agent_id}/deactivate`
- `POST /api/v1/agents/{agent_id}/activate`

Migration `0011_agent_origin` adds the column and marks the demonstration slugs as system agents. It does not seed agents.

## 11. Model profiles and providers

An agent, a role, and a model profile are three records. The profile is the technical configuration: which provider key and model key an agent may use, at which version. It does not make the agent a model, and it does not start a research run.

`agent_model_profiles` belongs to one agent. Deleting that agent is restricted. A row is identified by `(agent_id, profile_key, version)`. After insert, the provider, model, display name, description, and configuration cannot change. A different configuration is a new version, so an existing profile id keeps the configuration it had. Status may move from `draft` to `active` or `archived`, from `active` to `deprecated` or `archived`, and from `deprecated` back to `active` or on to `archived`. `archived` stops. One profile key has at most one active version. One agent has at most one active default profile. The first activation becomes that default when none exists.

`configuration` is a JSON object. Its key names use the ledger's normalization: lowercase letters and digits, then a substring check for restricted tokens such as `apikey`, `password`, `secret`, `credential`, and `token`. The values are not scanned. `max_tokens`, `max_new_tokens`, and `max_output_tokens` are length limits and stay allowed. The database rejects a restricted key even if application code is bypassed. The rejection message does not echo the stored value.

Profile services append one research event and do not commit. The events are `agent.model_profile.created`, `agent.model_profile.version_created`, and `agent.model_profile.status_changed`. The payload identifies the profile, version, provider, and model. It does not copy the configuration, a prompt, or a secret. A failed event rolls the profile change back. Reading a profile writes no event.

The provider contract lives under `app.providers`. A request names the agent, role key, profile id, and profile version. A response carries output, optional structured output, a finish reason, usage, and execution metadata. Errors are typed: unavailable, timeout, invalid response, unsupported capability, rate limit, and configuration. Messages do not include secrets or stack traces. The registry returns an adapter by `provider_key`. Unknown keys fail before a call. Adapters are registered in code. The laboratory does not import or execute arbitrary provider plugins.

`mock` is the only adapter in this stage. `MockProvider` does not open a network connection, read a clock, or draw a random value. The same normalized request and mock version produce the same response. Streaming, tool calling, and multimodal input are refused rather than simulated. `execution_metadata` records `provider_type: mock`, `deterministic: true`, `mock_provider_version`, and `execution_mode: simulation`. The mock does not create claims, evidence, hypotheses, or run transitions. A model identifier alone does not make a later real provider call reproducible; that also depends on the provider, the model revision, and the parameters.

Structured output uses an explicit JSON Schema subset: `type`, `properties`, `required`, `enum`, `const`, `minimum`, `maximum`, `minLength`, `maxLength`, `pattern`, `minItems`, `maxItems`, `items`, and `additionalProperties`, including nested objects and arrays. Every supported constraint is applied. The value is checked against that schema before a successful response is returned. A keyword outside the subset, including `oneOf`, `anyOf`, `allOf`, and `not`, is rejected as an unsupported capability. Contradictory constraints are rejected instead of producing a value that fails the schema.

There is no public route that creates or edits a profile. The read routes are:

- `GET /api/v1/model-profiles`
- `GET /api/v1/model-profiles/{profile_id}`
- `GET /api/v1/agents/{agent_id}/model-profiles`

Migration `0009_agent_model_profiles` creates the table empty. The Observatory shows that empty state and says a profile is not a running research agent. When two profiles name the same provider and model, the page says that sharing a model does not make their roles independent judges.

## 12. Research runtime

The runtime is an internal application service. It executes a run only from `PLAN_APPROVED`, and only from `approved_plan`. There is no public route that starts, retries, or approves a run.

The approved plan is schema version 1. It names an objective, a scope, constraints, and ordered steps. Each step names one agent, one role version, and one model-profile version. The runtime checks that the agent is active, the role assignment is active, and the profile version belongs to that agent and is active. For this stage the provider key must be `mock`. An invalid plan does not start the cycle.

The cycle uses the existing transitions: `PLAN_APPROVED` to `RUNNING`, then `CRITIQUE`, `SYNTHESIS`, and `REVIEW_REQUIRED`. Explorer and analyst run while the status is `RUNNING`. The critic then sees their stored results. The synthesizer sees the critic as well. After synthesis, the runtime writes `result_summary` and stops. A human review, through the existing completion rule, is still required before `COMPLETED`. The runtime does not create hypotheses, claims, or evidence.

Each call is a row in `research_run_steps`. The row stores the role version, the profile version, the task input, the structured output, and the provider metadata. Provider calls are not wrapped in one long database transaction. Creating or finishing a step, and its ledger event, commit together. A failed step stays recorded, earlier successful steps stay recorded, and the run moves to `FAILED`. There are no automatic retries.

The structured result is schema version 1: summary, findings, uncertainties, limitations, counterarguments, recommendations, an empty `source_references` list, and `simulation: true`. Critic counterarguments are copied verbatim into `result_summary`, so a disagreement is not replaced by a smoother synthesis. Mock output is marked `provider_type: mock`, `deterministic: true`, and `execution_mode: simulation`. That record does not make a future live model call reproducible.

Ledger events for the cycle are `research.run.execution_started`, `research.run.step_created`, `research.run.step_started`, `research.run.step_completed`, `research.run.step_failed`, `research.run.execution_completed`, and `research.run.execution_failed`, plus the existing status-transition events. Event payloads identify the run, step, profile, and provider. They do not copy the step bodies.

Two executions of one run cannot both pass `PLAN_APPROVED`: the runtime locks the run row, and `(run_id, sequence)` is unique. A second call finds the run is no longer awaiting execution and does not call the provider again.

An unexpected exception after `RUNNING` has been committed is not limited to provider errors. The runtime then tries to commit `FAILED` together with `research.run.execution_failed`. Open steps are marked `failed` in that same transaction. Their stored output is not filled in. If that transaction does not commit, the call raises and does not claim that the run failed. The original error remains attached to the recovery error.

A lost process cannot write that event at the moment the process disappears, and neither can a call made while the database is unavailable. Foundation runs one backend process. When that process starts, and only then, it recovers runs still in `RUNNING`, `CRITIQUE`, or `SYNTHESIS`. Each such run is committed to `FAILED` with reason `execution_interrupted` and one `research.run.execution_failed` event. Completed steps and the approved plan stay as they were. A second start does not write the event again. `REVIEW_REQUIRED`, `FAILED`, and `COMPLETED` are left alone. The process does not start if this recovery cannot commit. A second backend process must not be run: it would treat a live execution as interrupted. Several instances need a lease that this stage does not add. There is no automatic retry of a provider call.

Read routes:

- `GET /api/v1/runs/{run_id}/steps`
- `GET /api/v1/steps/{step_id}`

Migration `0010_research_run_steps` creates the table empty. The run page shows the saved steps and, when the provider is mock, states that the cycle is a simulation without external scientific sources.

## 13. First demonstration

The first demonstration is one PROJECT SENTIENCE cycle, not a second runtime. A command-line tool uses the existing registry, profile, run, and runtime services.

`prepare` registers four agents, their role assignments, and mock profiles, then proposes one plan. It does not approve that plan. `approve` records a named person's approval of the stored proposal. `execute` calls `execute_run` and refuses to start unless the plan is approved, or to start again after the run has left that state. `review` records `approved`, `rejected`, or `inconclusive` only from `review_required`. Repeating a completed review with the same decision does not write another event.

The scenario id is the run's `correlation_id`. MockProvider returns a versioned fixture only when the step input names that id and version. Other calls keep the generic simulator. Fixtures differ by role, keep `simulation: true`, leave `source_references` empty, and copy the critic's counterargument into the synthesizer so the run summary preserves it. They are not measurements and do not create hypotheses, claims, or evidence.

The Observatory page `/demonstration` reads `GET /api/v1/demonstration`, the run's steps, and the run's events. The backend does not run the demonstration on startup. One backend process remains the runtime assumption from ADR-014.

This cycle shows how ANIMA records competing positions, critique, synthesis, and a human decision. It does not show autonomous agents discovering new scientific knowledge. The role replies are scenario fixtures fixed before the run. A retry after the runtime has finished does not start a second run. Two different review decisions cannot both be stored. After completion, the stored step outputs and the critic's counterargument stay as they were written. Each step keeps the agent, role version, profile version, provider, and model that produced it.

## 14. Research provenance

Provenance is a read-only report for one research run. `GET /api/v1/runs/{run_id}/provenance` assembles it from the stored question, plan, steps, result summary, and completion event. It does not add a table, and building the report does not change those records.

The report separates source data, scenario assumptions, agent arguments, interpretations, critique, and the human decision. A position recorded on the plan is a scenario assumption, with the scenario version when the plan stored one. An explorer statement is an agent argument. An analyst or synthesizer statement is an interpretation. A critic counterargument or limitation is critique. The human decision is taken from the stored review and the completion event's reviewer.

A link is marked recorded only when the stored record contains it. The critic's input lists the earlier step ids it received. The run summary names the critic step that supplied a counterargument. The conclusion is linked to the synthesizer only when the summary stores exactly one synthesizer step id and that id is the synthesizer step shown in the report. A synthesizer finding without a step id makes the reference ambiguous. Matching text alone is not a link. A prior-step id is recorded only when that step belongs to the same run and has a lower sequence. Scenario assumptions are read from the approved plan. A proposed plan is not treated as the plan that was executed. If that step id is absent, the report says `No explicit synthesis reference recorded.` Whether an argument supports a particular position is not stored, so that link is not established. An explicit empty source list is `no_external_sources`. A missing list is `not_recorded`. A malformed list is `invalid`. Source objects are reduced to `id`, `title`, `locator`, and `retrieved_at`. An unknown role is `UNCLASSIFIED`, not an agent argument. The stored reviewer id is an actor id. It is not a verified identity.

The demonstration page shows this chain. A longer chain is not a finding. The report does not include system instructions or hidden reasoning.

## 15. Observatory live updates

Live updates are a read of the event ledger. `GET /api/v1/runs/{run_id}/stream` is Server-Sent Events. It does not add a table, and it does not write events.

The stream first checks that the run exists. An unknown run returns 404. Events are limited to `subject_type = research_run` and the requested id. They are sent in `recorded_at` ascending order, then `id`. The SSE event name is `research_event`. The SSE id is the ledger UUID.

A first connection with no cursor replays the stored events for that run, then waits. `after_event_id` starts after that event. `Last-Event-ID` does the same after a reconnect and takes precedence over `after_event_id`. The cursor must belong to the same run. An unknown or foreign cursor returns 400 before streaming. Events that share a `recorded_at` are ordered by `id` and are not dropped.

Writes of events for one run take `SELECT FOR UPDATE` on that run row before `recorded_at` is assigned. That lock makes commit order follow `recorded_at` order for the run, so a later commit cannot appear behind a cursor the stream has already passed. A transaction that writes events for more than one run must lock those run rows in one stable order, for example by run id. Current write paths lock one run at a time. The code does not yet enforce a global order across runs. Each poll reads the run status before the next event batch. A terminal status closes the stream only after the following event read returns a short batch.

The payload is a projection, not the ledger row. Allowed fields are the event id, type, `occurred_at`, `recorded_at`, actor type, actor id, and, when the stored payload contains them, `step_id`, `sequence`, `phase`, `provider_key`, `model_key`, `profile_version`, `step_count`, a safe reason code, `from_status`, `to_status`, `review_decision`, and `reviewer_id`. Raw payloads, step inputs and outputs, prompts, credentials, and stack traces are omitted.

Polling reads PostgreSQL about once a second, in batches, and closes the session before waiting. A comment heartbeat is sent when no new event is available. It has no event id. When the run is `completed`, `failed`, `cancelled`, or `budget_exhausted`, the stream sends the remaining stored events and ends. `review_required` is not terminal.

The demonstration page loads REST state first, then opens the stream through the Observatory origin. It updates status, steps, and the event list from recorded events, and reloads stored results from REST when a step or run record changes. Each REST refresh carries a generation token. A newer refresh or a new stream event invalidates an older token. The page reads the demonstration, steps, and events responses first, checks that the token is still current, and only then applies status, review, steps, and events together. A late REST response must not replace newer status, review, steps, or events, and it must not apply only part of an outdated result. Connection labels are Connecting, Live, Reconnecting, and Disconnected. Those labels do not change the research status.

## 16. Security boundaries

All user input, retrieved documents, external sources, and model outputs are untrusted.

Foundation must not execute arbitrary model-generated code or shell commands.

Public-safe events must be filtered before delivery. Private prompts, credentials, personal data, and hidden reasoning are never public observatory content.

## 17. Deployment

Development is local-first and environment-driven.

Production deployment, authentication hardening, backups, monitoring, tenant isolation, and external agent registration require separate implementation and review.