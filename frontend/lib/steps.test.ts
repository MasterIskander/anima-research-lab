import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  emptyStepsText,
  executionIsSimulated,
  parseRunStepList,
  simulationBanner,
  stepLoadErrorText,
} from "./steps.ts";

const step = {
  id: "11111111-1111-4111-8111-111111111111",
  run_id: "22222222-2222-4222-8222-222222222222",
  sequence: 1,
  phase: "exploration",
  role_key: "explorer",
  agent_id: "33333333-3333-4333-8333-333333333333",
  role_id: "44444444-4444-4444-8444-444444444444",
  role_version: 1,
  model_profile_id: "55555555-5555-4555-8555-555555555555",
  model_profile_version: 1,
  provider_key: "mock",
  model_key: "mock-sim-1",
  status: "succeeded",
  input_payload: { task: "Look." },
  output_payload: {
    summary: "A simulated note.",
    uncertainties: ["The source set is empty."],
    limitations: ["This is not an external observation."],
    counterarguments: [],
    source_references: [],
    simulation: true,
  },
  output_schema_version: 1,
  execution_metadata: { provider_type: "mock", execution_mode: "simulation", deterministic: true },
  error_code: null,
  created_at: "2026-08-04T09:00:00Z",
  started_at: "2026-08-04T09:00:01Z",
  completed_at: "2026-08-04T09:00:02Z",
  agent: {
    id: "33333333-3333-4333-8333-333333333333",
    slug: "explorer-one",
    display_name: "Explorer",
  },
  role: {
    id: "44444444-4444-4444-8444-444444444444",
    role_key: "explorer",
    version: 1,
    title: "Explorer",
  },
};

describe("execution steps", () => {
  it("reads an empty register and a simulated step", () => {
    assert.deepEqual(parseRunStepList({ items: [] }), { ok: true, items: [] });
    const parsed = parseRunStepList({ items: [step] });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.model_profile_version, 1);
      assert.equal(executionIsSimulated(parsed.items), true);
      assert.equal(parsed.items[0]?.output_payload?.source_references?.length, 0);
    }
    assert.match(simulationBanner, /MockProvider/);
    assert.match(simulationBanner, /does not cite external scientific sources/);
  });

  it("keeps an empty execution distinct from a load failure", () => {
    assert.equal(emptyStepsText, "No execution steps recorded yet.");
    assert.notEqual(stepLoadErrorText, emptyStepsText);
  });
});
