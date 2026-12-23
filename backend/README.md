# ANIMA backend

## Migrations

Schema changes go through Alembic. The API does not create tables at startup.

From `backend`, with the virtual environment active:

```bash
alembic upgrade head
alembic current
alembic history
alembic heads
```

`alembic current` shows the revision applied to the configured database. `alembic history` lists the migration chain. `alembic heads` shows the latest revision in the repository.

The Docker backend runs `alembic upgrade head` before Uvicorn starts. That command only moves forward. It does not downgrade or delete data.

PostgreSQL data lives in the Compose volume `anima_postgres_data`. Rebuilding images does not remove that volume.

To inspect the running stack:

```bash
docker compose exec backend alembic current
docker compose exec backend alembic history
```

Do not run `alembic downgrade` against the development database unless you intend to drop registry tables.

## Research structure

```text
ResearchProgramme
  -> ResearchProject
    -> ResearchQuestion
      -> ResearchHypothesis

ResearchQuestion
  -> ResearchClaim
    -> ResearchClaimEvidence
      -> ResearchEvidence
```

A programme groups projects. A project holds the questions under investigation. A question may have several competing hypotheses. A hypothesis slug is unique within its question.

A claim is an auditable proposition attached to a question. It may also point at a hypothesis, but it does not have to. Claim status (`proposed`, `supported`, `challenged`, `mixed`, `unresolved`, `rejected`) is a recorded assessment. Adding an evidence link does not change it. A claim can stay `unresolved` no matter how many links it has.

Evidence is a separate record with a globally unique slug. Registering it does not make it reliable. Provenance is a JSON object that may record source identity, source URL or reference, collection method, collection timestamp, responsible actor, and a version or checksum. Empty provenance means those facts were not recorded. ANIMA does not invent them.

`ResearchClaimEvidence` connects one claim to one evidence record with a relation: `supports`, `challenges`, or `contextualizes`. The same evidence may support one claim and challenge another. The triple of claim, evidence, and relation is unique. Contradictory links stay in the register. There is no popularity score, vote, or automatic truth score.

A hypothesis is a proposition under consideration. It is not evidence, and it is not a claim that has been verified. Registering a hypothesis does not mean it has been accepted. Contradictory hypotheses stay side by side. Nothing ranks them by popularity or votes.

`status` on a hypothesis is a workflow state: `draft`, `proposed`, `under_review`, or `archived`. It does not say whether the proposition is true or false. Later evidence may support, challenge, or contextualize a hypothesis without automatically changing that status. ANIMA does not compute a truth score.

The initial PROJECT SENTIENCE question is registered without hypotheses. An empty hypothesis list is a valid laboratory state.

## Research event ledger

`research_events` is append-only. The application service `record_event` validates and inserts one event. It has no update or delete operation. PostgreSQL triggers reject `UPDATE` and `DELETE` and raise `The research event ledger is append-only`. Inserts remain allowed. Downgrading the migration can drop the table; that is schema rollback, not a way to edit history.

There is no public write route. The read routes are listed below.

An event type is a string of the form `domain.entity.action`, such as `research.evidence.registered`. Adding a type does not require a new enum migration. `schema_version` is a positive integer for the payload shape.

`occurred_at` is the claimed time and must be supplied with a timezone. The service does not replace a missing time with the clock. `recorded_at` is set by PostgreSQL with `clock_timestamp()` when the row is stored.

`actor_type` is `human`, `agent`, `system`, or `external`. `actor_id` is optional. The actor is not the same field as the subject. `subject_type` plus optional `subject_id` name the affected research object. `subject_id` has no foreign key, so the same ledger can point at a programme, project, question, hypothesis, claim, evidence record, or a future run. `causation_id` does reference another event, and that event cannot be removed through the ledger. `ck_research_events_causation_not_self` requires `causation_id IS DISTINCT FROM id`, so a direct insert cannot name an event as its own cause. A null cause remains valid. `correlation_id` groups events in one logical operation and does not have to be an event id.

`payload` is a JSON object. `{}` is valid and means no extra structured information was recorded. Key names are normalized to lowercase letters and digits. A key is rejected when the normalized name contains a forbidden token, including `apikey`, `password`, `secret`, `credential`, `systemprompt`, `chainofthought`, and `internalreasoning`. The check walks nested objects and arrays. It does not scan the text of string values. The same rule redacts keys in the Observatory. This is key-name filtering, not a general content inspection. The service does not invent missing payload fields.

Migration `0005_research_event_ledger` creates the empty ledger and does not copy existing programmes, projects, questions, hypotheses, claims, or evidence into it. Migration `0006_event_causation_not_self` adds the self-causation check. It is a follow-up because `0005` was already applied on the local development database. After both revisions the ledger stays empty until some later operation records an event. This version does not record ordinary registry edits automatically. Creating a research run and moving it through the workflow does append an event, in the same transaction as the run change.

## Research runs

`research_runs` belongs to one research question. Deleting that question is restricted. The table starts empty.

Status moves only through `create_run` and `transition_run`. Neither method commits. A second transaction that finds the row locked waits, then sees the committed status and must pass the same rules. `SELECT FOR UPDATE` is the concurrency control. There is no public write route.

Forward path: `created`, `plan_proposed`, `plan_approved`, `running`, `critique`, `synthesis`, `review_required`, `completed`. `failed` and `cancelled` are available from every non-terminal state. `budget_exhausted` is available only from `running`. Terminal states stop.

Approving a plan requires a non-empty approved plan. Starting requires that approved plan to already be stored. Completing requires a non-empty result summary and a human reviewer with an id. The review decision is one of `approved`, `rejected`, or `inconclusive`. It records the reviewer's judgement of the run's output. It does not change hypotheses, claims, or evidence, and it does not mean the question has been settled. `completed` means the procedure finished. Plans and summaries are JSON objects. Restricted key names are rejected. String values are not scanned. The completion event stores the previous status, the new status, the decision, and the reviewer id. It does not copy the plan text.

`started_at` records the supplied time of the transition into `running`. `completed_at` records the supplied time of a terminal transition. The service does not substitute the database clock for a missing time.

## Agent registry

`agents`, `agent_roles`, and `agent_role_assignments` are separate tables. An agent is an identity. It has no provider, model, credential, or prompt column. A role version is a description of a research function. `responsibilities` and `constraints` are arrays of strings. They are not permissions and they are not executed. After creation, those definition fields cannot be updated. Status may become `deprecated`. An assignment stores the role version id, not only the role key. Revocation fills `revoked_at`.

`register_agent`, `update_agent`, `change_agent_status`, `create_role_version`, `deprecate_role_version`, `assign_role`, and `revoke_assignment` validate the operation, append one event through `record_event`, and do not commit. The events are `agent.agent.registered`, `agent.agent.updated`, `agent.agent.status_changed`, `agent.role.created`, `agent.role.status_changed`, `agent.role.assignment_created`, and `agent.role.assignment_revoked`. Deprecation of a role version records `agent.role.status_changed`. The definition itself is not edited. When `actor_type` is `agent`, `actor_id` must be the UUID of an active registered agent, stored as a string. Other actor types keep the existing optional string. The ledger schema is unchanged.

Migration `0008_agent_registry` seeds coordinator, explorer, analyst, critic, and synthesizer at version 1. The insert uses `ON CONFLICT DO NOTHING`. It does not seed agents, assignments, or events. Migration `0011_agent_origin` adds `agents.origin`. Demonstration agents are `system`. Agents created through the management API are `laboratory`. Role writes remain closed. Agent management writes require `ANIMA_OPERATOR_TOKEN`. The Observatory proxy adds that token only for the exact agent write routes and only when the request origin matches `ANIMA_PUBLIC_ORIGIN`. The token is not researcher authentication.

## Model profiles and providers

`agent_model_profiles` is separate from `agents` and `agent_roles`. A profile names one agent, one `provider_key`, one `model_key`, and one version. It stores no API key, token, or prompt. `configuration` is a JSON object. Key names are rejected when their normalized form contains the same restricted tokens as the event ledger, including `token`, `password`, `credential`, and `secret`. String values are not scanned. `max_tokens`, `max_new_tokens`, and `max_output_tokens` remain allowed because they are length limits.

A stored version does not change its provider, model, or configuration. Those changes are a new version. Status may move among `draft`, `active`, `deprecated`, and `archived`. `archived` stops. At most one version of a profile key is active. At most one active profile for an agent is the default. The first activation becomes that default when the agent has none.

`create_model_profile`, `create_model_profile_version`, and `change_model_profile_status` append `agent.model_profile.created`, `agent.model_profile.version_created`, or `agent.model_profile.status_changed` through `record_event` and do not commit. The payload names the profile, version, provider, and model. It does not copy the configuration. `invoke_model_profile` reads an active profile and calls the registered adapter. It writes no research record and no ledger event.

The only registered adapter is `mock`. `MockProvider` does not use the network, a clock, or a random source. The same normalized request and mock version return the same response. Its `execution_metadata` says `provider_type` is `mock`, `deterministic` is true, and `execution_mode` is `simulation`. It is not a language model. Streaming, tool calling, and multimodal input are unsupported. Real vendor adapters are not registered. Domain code does not import a vendor SDK.

Structured output accepts `type`, `properties`, `required`, `enum`, `const`, `minimum`, `maximum`, `minLength`, `maxLength`, `pattern`, `minItems`, `maxItems`, `items`, and `additionalProperties`, including nested objects and arrays. Supported constraints are honored, and the result is validated before it is returned. Any other keyword, including `oneOf`, `anyOf`, `allOf`, and `not`, is an unsupported capability. Conflicting constraints produce an error rather than an invalid document.

Migration `0009_agent_model_profiles` creates the table empty. There is no public write route.

## Research runtime

`execute_run` is an internal service. It runs only when a research run is `plan_approved` and `approved_plan` is schema version 1. The plan names the objective, scope, constraints, and ordered steps for explorer, analyst, critic, and synthesizer. Each step names an active agent, an active role assignment, and an active mock model profile. The service does not change the approved plan.

The service uses `transition_run` for `running`, `critique`, `synthesis`, `review_required`, and `failed`. Explorer and analyst run during `running`. The critic's input includes their stored results. The synthesizer's input includes the critic. `result_summary.counterarguments` is copied from the critic step. The cycle stops at `review_required`. Completion still requires a human reviewer and one of `approved`, `rejected`, or `inconclusive`.

`research_run_steps` stores one row per call. Provider calls sit outside the database transaction. The step change and its event commit together. A provider or validation failure marks that step `failed`, leaves earlier `succeeded` steps in place, and moves the run to `failed`. There is no retry. A second `execute_run` on the same run does not call the provider again.

An unexpected exception after `running` is committed tries the same `failed` transition and `research.run.execution_failed` event in one transaction. If that transaction rolls back, the caller gets an error and the run is not described as failed. The original exception stays attached to that error.

This deployment runs one backend process. At startup it recovers runs left in `running`, `critique`, or `synthesis` by the previous process: each becomes `failed` with reason `execution_interrupted`, one failure event, and no new step output. `review_required` is not recovered. Repeating startup does not add another event. The process refuses to serve if recovery cannot commit. A second backend replica would fail a run that is still executing; that deployment needs a lease, which is not part of this stage.

Structured results use schema version 1 and include `simulation: true` and an empty `source_references` array. They are not hypotheses, claims, or evidence. Event payloads identify the run, step, profile, and provider. They do not copy the step body or the system instruction.

Migration `0010_research_run_steps` creates the table empty. Read routes are `GET /api/v1/runs/{run_id}/steps` and `GET /api/v1/steps/{step_id}`. There is no public execute route.

## PROJECT SENTIENCE demonstration

`python -m app.demo` drives one simulated cycle through the services above. It does not add a public write route, and the API process does not call it on startup.

```bash
python -m app.demo prepare --actor-id ada
python -m app.demo approve --actor-id ada
python -m app.demo execute
python -m app.demo review --actor-id ada --decision inconclusive
```

`prepare` is idempotent. It registers four agents on the existing explorer, analyst, critic, and synthesizer role versions, gives each an active mock profile, and proposes one plan tied to a stable scenario id. `approve` copies that stored plan into `approved_plan` for the named person. `execute` calls `execute_run` only from `plan_approved`. `review` accepts `approved`, `rejected`, or `inconclusive` only from `review_required`.

MockProvider returns the version 1 fixture only when the step input names this scenario. The fixture marks `simulation: true`, leaves `source_references` empty, and gives each role a different result. The synthesizer keeps the critic's counterargument verbatim. No hypotheses, claims, or evidence are created. `GET /api/v1/demonstration` reads the registered question and any run already stored for that scenario.

`GET /api/v1/runs/{run_id}/stream` sends Server-Sent Events for one run. The ledger remains the source of truth. The stream replays stored events, continues from `Last-Event-ID` or `after_event_id`, and sends a public-safe projection. A heartbeat comment is not an event. A terminal run ends the stream after the stored events.

`GET /api/v1/runs/{run_id}/provenance` builds a read-only chain from the stored question, approved plan, steps, result summary, and completion event. Scenario assumptions stay separate from source data. A proposed plan is not treated as the executed plan. A missing source is reported as no external sources. A link the records do not contain is marked not established. The conclusion is linked to synthesis only when the summary names that synthesizer step. A prior step must belong to the same run and have a lower sequence. Reading the report does not change the run.

## Registry API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/programmes` | List programmes |
| GET | `/api/v1/programmes/{programme_id}` | Read one programme |
| GET | `/api/v1/projects` | List projects |
| GET | `/api/v1/projects/{project_id}` | Read one project |
| GET | `/api/v1/projects/{project_id}/questions` | List questions for a project |
| GET | `/api/v1/questions` | List questions |
| GET | `/api/v1/questions/{question_id}` | Read one question |
| GET | `/api/v1/questions/{question_id}/hypotheses` | List hypotheses for a question |
| GET | `/api/v1/hypotheses` | List hypotheses |
| GET | `/api/v1/hypotheses/{hypothesis_id}` | Read one hypothesis |
| GET | `/api/v1/claims` | List claims |
| GET | `/api/v1/claims/{claim_id}` | Read one claim |
| GET | `/api/v1/questions/{question_id}/claims` | List claims for a question |
| GET | `/api/v1/claims/{claim_id}/evidence` | List evidence linked to a claim |
| GET | `/api/v1/evidence` | List evidence |
| GET | `/api/v1/evidence/{evidence_id}` | Read one evidence record |
| GET | `/api/v1/evidence/{evidence_id}/claims` | List claims linked to evidence |
| GET | `/api/v1/events/count` | Count research events |
| GET | `/api/v1/events` | List research events |
| GET | `/api/v1/events/{event_id}` | Read one research event |
| GET | `/api/v1/events/{event_id}/caused-events` | List events caused by one event |
| GET | `/api/v1/runs` | List research runs |
| GET | `/api/v1/runs/{run_id}` | Read one research run |
| GET | `/api/v1/questions/{question_id}/runs` | List runs for a question |
| GET | `/api/v1/runs/{run_id}/events` | List events for a run |
| GET | `/api/v1/runs/{run_id}/steps` | List execution steps for a run |
| GET | `/api/v1/steps/{step_id}` | Read one execution step |
| GET | `/api/v1/demonstration` | Read the PROJECT SENTIENCE demonstration |
| GET | `/api/v1/runs/{run_id}/provenance` | Read the provenance of one research run |
| GET | `/api/v1/runs/{run_id}/stream` | Stream public-safe events for one research run |
| GET | `/api/v1/agents` | List research agents |
| POST | `/api/v1/agents` | Create a laboratory agent |
| GET | `/api/v1/agents/{agent_id}` | Read one research agent |
| PATCH | `/api/v1/agents/{agent_id}` | Update a laboratory agent |
| POST | `/api/v1/agents/{agent_id}/deactivate` | Deactivate a laboratory agent |
| POST | `/api/v1/agents/{agent_id}/activate` | Activate a laboratory agent |
| GET | `/api/v1/agents/{agent_id}/roles` | Read one agent with role assignments |
| GET | `/api/v1/roles` | List role definitions |
| GET | `/api/v1/roles/{role_id}` | Read one role version |
| GET | `/api/v1/roles/{role_id}/agents` | Read one role version with assigned agents |
| GET | `/api/v1/model-profiles` | List model profiles |
| GET | `/api/v1/model-profiles/{profile_id}` | Read one model profile version |
| GET | `/api/v1/agents/{agent_id}/model-profiles` | List model profiles for one agent |

`GET /api/v1/questions` accepts optional `project_id` and `status` query parameters.

`GET /api/v1/projects/{project_id}/questions` accepts an optional `status` query parameter. An unknown project returns 404. A project with no matching questions returns an empty list.

`GET /api/v1/hypotheses` accepts optional `question_id` and `status` query parameters. `status` filters workflow state only.

`GET /api/v1/questions/{question_id}/hypotheses` accepts an optional `status` query parameter. An unknown question returns 404. A question with no hypotheses returns an empty list.

`GET /api/v1/claims` accepts optional `question_id`, `hypothesis_id`, `status`, `limit` (1–100), and `offset`. `GET /api/v1/questions/{question_id}/claims` accepts `status`, `limit`, and `offset`. An unknown question returns 404.

`GET /api/v1/evidence` accepts optional `evidence_type`, `limit`, and `offset`.

`GET /api/v1/claims/{claim_id}/evidence` and `GET /api/v1/evidence/{evidence_id}/claims` accept optional `relation`, `limit`, and `offset`. An unknown claim or evidence record returns 404.

`GET /api/v1/events/count` accepts the same filters except `limit` and `offset`: `event_type`, `actor_type`, `actor_id`, `subject_type`, `subject_id`, `correlation_id`, `since`, and `until`. The response is `{"count": N}` from SQL `COUNT(*)`. A passed `limit` does not change that count. `GET /api/v1/events` accepts those filters plus optional `limit` (1–100) and `offset`. `since` and `until` are inclusive bounds on `occurred_at` and must include a timezone. `until` earlier than `since` returns 422. An unknown event id returns 404. A filter that matches nothing returns an empty list or a count of zero. List results are ordered by `recorded_at` descending, then `id` ascending. `GET /api/v1/events/{event_id}/caused-events` uses the same limit, offset, and ordering for events whose `causation_id` is that event.

`GET /api/v1/runs` accepts optional `question_id`, `status`, `limit` (1–100), and `offset`. Results are ordered by `created_at`, then `id`. `status` is the workflow state only. An unknown question id on this collection returns an empty list. `GET /api/v1/questions/{question_id}/runs` returns 404 when the question does not exist. `GET /api/v1/runs/{run_id}` and `GET /api/v1/runs/{run_id}/events` return 404 when the run does not exist.

`GET /api/v1/agents` accepts optional `agent_type`, `status`, `limit` (1–100), and `offset`. Results are ordered by display name, then slug. An empty list is a valid registry. `GET /api/v1/roles` accepts optional `role_key`, `status`, `version`, `limit`, and `offset`. Results are ordered by role key, then version. An unknown agent or role id returns 404. An invalid filter returns 422.

`GET /api/v1/model-profiles` accepts optional `agent_id`, `provider_key`, `status`, `profile_key`, `limit` (1–100), and `offset`. Results are ordered by profile key, version, then id. `GET /api/v1/agents/{agent_id}/model-profiles` returns 404 when the agent does not exist and an empty list when the agent has no profiles. An unknown profile id returns 404. An invalid filter returns 422. An empty list is a valid registry.

Interactive schemas are served at `/docs`.
