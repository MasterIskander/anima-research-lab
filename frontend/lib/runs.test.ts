import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  emptyRunsText,
  lifecycleView,
  parseRunList,
  reviewDecisionLabel,
  runCountText,
  runLoadErrorText,
  runStatusLabel,
  timelineLabel,
} from "./runs.ts";

const run = {
  id: "11111111-1111-4111-8111-111111111111",
  question_id: "22222222-2222-4222-8222-222222222222",
  title: "A registered attempt",
  objective: "Examine one question.",
  status: "created",
  created_at: "2026-08-01T09:00:00Z",
  updated_at: "2026-08-01T09:00:00Z",
  started_at: null,
  completed_at: null,
  created_by_type: "human",
  created_by_id: "ada",
  correlation_id: null,
  failure_reason: null,
  proposed_plan: null,
  approved_plan: null,
  result_summary: null,
  execution_metadata: null,
  question: {
    id: "22222222-2222-4222-8222-222222222222",
    slug: "operational-evidence-criteria",
    title: "A question",
  },
};

describe("parseRunList", () => {
  it("accepts an empty register and one run", () => {
    assert.deepEqual(parseRunList({ items: [] }), { ok: true, items: [] });
    const parsed = parseRunList({ items: [run] });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.status, "created");
    }
  });

  it("rejects a status that would mean scientific truth", () => {
    assert.deepEqual(parseRunList({ items: [{ ...run, status: "true" }] }), { ok: false });
    assert.deepEqual(parseRunList({}), { ok: false });
  });
});

describe("research run display", () => {
  it("states that the workflow exists and no runs have been created", () => {
    assert.equal(runCountText(0), emptyRunsText);
    assert.match(emptyRunsText, /workflow engine is available/i);
    assert.match(emptyRunsText, /no research runs have been created/i);
  });

  it("renders status labels and the lifecycle position", () => {
    assert.equal(runStatusLabel("plan_approved"), "Plan approved");
    const created = lifecycleView("created");
    assert.equal(created.terminal, null);
    assert.equal(created.steps[0]?.state, "current");
    assert.equal(created.steps[1]?.state, "upcoming");
    const running = lifecycleView("running");
    assert.equal(running.steps.find((step) => step.status === "running")?.state, "current");
    assert.equal(running.steps.find((step) => step.status === "created")?.state, "complete");
    const cancelled = lifecycleView("cancelled");
    assert.equal(cancelled.terminal, "cancelled");
    assert.equal(runStatusLabel(cancelled.terminal), "Cancelled");
    assert.ok(cancelled.steps.every((step) => step.state === "upcoming"));
  });

  it("formats an event timeline entry from the recorded fields", () => {
    assert.equal(
      timelineLabel("research.run.created", "01 Aug 2026, 09:00 UTC", "Human · ada"),
      "research.run.created · 01 Aug 2026, 09:00 UTC · Human · ada",
    );
  });

  it("names only the three human review decisions", () => {
    assert.equal(reviewDecisionLabel("approved"), "Approved");
    assert.equal(reviewDecisionLabel("rejected"), "Rejected");
    assert.equal(reviewDecisionLabel("inconclusive"), "Inconclusive");
    assert.equal(reviewDecisionLabel("needs_revision"), null);
    assert.equal(reviewDecisionLabel("true"), null);
  });
});

describe("research run errors", () => {
  it("uses the observatory error sentence", () => {
    assert.equal(runLoadErrorText, "The observatory could not load research runs.");
  });
});
