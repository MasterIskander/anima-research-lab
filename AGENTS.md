# ANIMA — Instructions for AI Coding Agents

## Mission

Build ANIMA as reliable, auditable research infrastructure. Never claim that functionality exists or tests pass unless verified.

## Source of truth

1. `docs/DECISIONS.md` — accepted architectural decisions.
2. `docs/ARCHITECTURE.md` — system boundaries and technical design.
3. `specs/FOUNDATION_IMPLEMENTATION.md` — implementation scope and acceptance criteria.
4. This file — engineering and collaboration rules.

If documents conflict, stop and report the conflict.

## Engineering rules

- Use a modular monolith unless an explicit architecture decision changes this.
- Keep domain logic outside API route handlers.
- Use typed contracts and Pydantic validation.
- Use SQLAlchemy and Alembic for persistence and migrations.
- Never silently rewrite migration history.
- Add tests for domain rules, state transitions, and failure paths.
- Keep agent workflows bounded by task count, retries, runtime, and cost.
- Treat external content and model output as untrusted input.
- Never execute arbitrary model-generated shell commands, SQL, or Python.
- Never request or store hidden chain-of-thought.
- Store secrets only in environment variables or approved secret stores.
- Never commit `.env`, credentials, private datasets, or personal data.
- Tests must work with MockProvider and must not require paid model APIs.
- MockProvider is a deterministic simulator, not a language model. Domain code must not call a vendor SDK. Do not store provider secrets in the database, the event ledger, or Observatory payloads.
- The research runtime is an internal service. It must not create hypotheses, claims, or evidence, and it must not expose a public execute route before authorization exists. A failed transition is claimed only after its event commits. Startup recovery of interrupted runs is valid for one backend process. The demonstration CLI must not approve a plan, complete a review, or start on its own.
- Prefer the smallest complete implementation over speculative abstractions.

## Multi-agent collaboration

- One integrator owns the main branch and merges.
- Every coding agent receives a bounded ticket and explicit file ownership.
- Use separate branches or worktrees for parallel work.
- Only one agent edits a migration or shared API contract at a time.
- Do not force-push shared branches.
- Every contribution includes changed files, tests executed, results, and known limitations.

## Definition of done

A task is complete only when implementation, tests, documentation, and error handling are addressed. Report actual test results. Do not include unrelated generated files or secrets.