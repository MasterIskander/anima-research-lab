import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  demonstrationPhase,
  demonstrationPhaseCopy,
  parseDemonstration,
} from "./demonstration.ts";

const base = {
  scenario_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  scenario_version: 1,
  programme_slug: "project-sentience",
  programme_title: "PROJECT SENTIENCE",
  project_slug: "ai-subjective-experience-evidence",
  project_title: "Evidence for AI Subjective Experience",
  question_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
  question_slug: "operational-evidence-criteria",
  question_title: "What evidence could justify attributing subjective experience to an artificial system?",
  question_description: "Limits of attribution remain open.",
  notices: ["This cycle uses MockProvider."],
  positions: [],
  participants: [
    {
      role_key: "explorer",
      slug: "sentience-explorer",
      display_name: null,
      description: null,
      status: null,
      agent_id: null,
      task: null,
      model_profile_id: null,
      model_profile_version: null,
      provider_key: null,
      model_key: null,
      planned_profile_id: null,
      planned_profile_version: null,
    },
  ],
};

describe("demonstration view", () => {
  it("reads an unprepared demonstration without inventing a run", () => {
    const parsed = parseDemonstration({ ...base, run: null });
    assert.ok(parsed);
    assert.equal(parsed.run, null);
    assert.equal(demonstrationPhase(null), "not_prepared");
    assert.equal(demonstrationPhaseCopy.not_prepared, "Demonstration not prepared");
  });

  it("keeps the stored positions and refuses a missing notice", () => {
    const parsed = parseDemonstration({
      ...base,
      run: {
        id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        status: "plan_proposed",
        title: "PROJECT SENTIENCE demonstration",
        objective: "Compare two positions without settling them.",
        correlation_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        failure_reason: null,
        review_decision: null,
        result_summary: null,
      },
      positions: [
        {
          key: "a",
          title: "Functional Evidence",
          statement: "A functional cluster can be defeasible grounds.",
          limit: "It is not a proof of experience.",
        },
      ],
    });
    assert.ok(parsed);
    assert.equal(parsed?.positions[0]?.title, "Functional Evidence");
    assert.equal(demonstrationPhase(parsed?.run?.status ?? null), "awaiting_approval");
    assert.equal(parseDemonstration({ ...base, run: null, notices: [1] }), null);
  });

  it("maps every laboratory status the page has to show", () => {
    assert.equal(demonstrationPhase("created"), "incomplete");
    assert.equal(demonstrationPhase("plan_approved"), "ready");
    assert.equal(demonstrationPhase("running"), "executing");
    assert.equal(demonstrationPhase("critique"), "executing");
    assert.equal(demonstrationPhase("synthesis"), "executing");
    assert.equal(demonstrationPhase("review_required"), "review_required");
    assert.equal(demonstrationPhase("completed"), "completed");
    assert.equal(demonstrationPhase("failed"), "failed");
    assert.equal(demonstrationPhase("cancelled"), "failed");
  });
});
