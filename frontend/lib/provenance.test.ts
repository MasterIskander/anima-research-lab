import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  linkStatusLabel,
  parseProvenance,
  provenanceKindLabel,
  sourceStatusLabel,
} from "./provenance.ts";

const origin = {
  step_id: "11111111-1111-4111-8111-111111111111",
  sequence: 1,
  role_key: "explorer",
  agent_id: "22222222-2222-4222-8222-222222222222",
  agent_slug: "sentience-explorer",
  agent_name: "SENTIENCE-EXPLORER",
  role_version: 1,
  model_profile_id: "33333333-3333-4333-8333-333333333333",
  model_profile_version: 1,
  provider_key: "mock",
  model_key: "mock-sim-1",
  scenario_version: 1,
};

const statement = {
  id: "11111111-1111-4111-8111-111111111111:summary",
  kind: "AGENT_ARGUMENT",
  text: "Both positions stay open.",
  origin,
  input_position_keys: ["a", "b"],
  supports_position: null,
  supports_position_status: "not_established",
  based_on_step_ids: [],
  based_on_status: "recorded",
  target_argument_id: null,
  target_status: "not_established",
};

const report = {
  run_id: "44444444-4444-4444-8444-444444444444",
  status: "completed",
  question: {
    id: "55555555-5555-4555-8555-555555555555",
    slug: "operational-evidence-criteria",
    title: "What evidence could justify attributing subjective experience to an artificial system?",
    status: "recorded",
  },
  sources: { status: "no_external_sources", items: [] },
  scenario: {
    scenario_id: "66666666-6666-4666-8666-666666666666",
    scenario_version: 1,
    recorded_on: "approved_plan",
    kind: "SCENARIO_ASSUMPTION",
  },
  positions: [
    {
      id: "scenario:position:a",
      kind: "SCENARIO_ASSUMPTION",
      key: "a",
      title: "Functional Evidence",
      statement: "A functional cluster can be defeasible grounds.",
      limit: "It is not a proof.",
      scenario_version: 1,
    },
  ],
  arguments: [statement],
  critique: [{ ...statement, id: "critic", kind: "CRITIQUE", text: "The link is unstated." }],
  unclassified: [],
  synthesis: {
    id: "synth",
    kind: "INTERPRETATION",
    text: "The disagreement remains.",
    origin: { ...origin, role_key: "synthesizer", sequence: 4 },
    based_on_step_ids: [origin.step_id],
    based_on_status: "recorded",
  },
  conclusion: {
    kind: "INTERPRETATION",
    text: "The disagreement remains.",
    synthesis_status: "recorded",
    synthesis_reason: null,
    source_status: "no_external_sources",
    counterarguments: [{ text: "The link is unstated.", step_id: origin.step_id }],
  },
  human_decision: {
    kind: "HUMAN_DECISION",
    decision: "inconclusive",
    reviewer_id: "ada",
    reviewer_id_kind: "stored_actor_id",
    identity_verified: false,
    event_id: "77777777-7777-4777-8777-777777777777",
    status: "recorded",
  },
  gaps: ["No external sources are recorded."],
  notice: "A provenance chain does not establish that the conclusion is true.",
};

describe("provenance report", () => {
  it("keeps source, scenario, argument, critique, and human decision distinct", () => {
    const parsed = parseProvenance(report);
    assert.ok(parsed);
    assert.equal(parsed?.sources.status, "no_external_sources");
    assert.equal(sourceStatusLabel(parsed?.sources.status ?? ""), "No external sources");
    assert.equal(parsed?.positions[0]?.kind, "SCENARIO_ASSUMPTION");
    assert.equal(parsed?.arguments[0]?.kind, "AGENT_ARGUMENT");
    assert.equal(parsed?.critique[0]?.kind, "CRITIQUE");
    assert.equal(parsed?.human_decision?.kind, "HUMAN_DECISION");
    assert.equal(provenanceKindLabel.INTERPRETATION, "Interpretation");
  });

  it("shows an unestablished link and rejects a missing notice", () => {
    const parsed = parseProvenance(report);
    assert.equal(parsed?.arguments[0]?.supports_position_status, "not_established");
    assert.equal(linkStatusLabel("not_established"), "Not established");
    assert.equal(parseProvenance({ ...report, notice: "" }), null);
  });

  it("accepts an incomplete chain with no conclusion", () => {
    const parsed = parseProvenance({
      ...report,
      status: "created",
      positions: [],
      arguments: [],
      critique: [],
      unclassified: [],
      synthesis: null,
      conclusion: null,
      human_decision: null,
      scenario: null,
      gaps: ["No runtime steps are recorded.", "No human decision is recorded."],
    });
    assert.ok(parsed);
    assert.equal(parsed?.conclusion, null);
    assert.equal(parsed?.human_decision, null);
    assert.equal(parsed?.gaps.length, 2);
  });
});
