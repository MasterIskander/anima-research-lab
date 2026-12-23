import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  agentFormIsValid,
  createAgentPayload,
  validateAgentForm,
} from "./agent-management.ts";

const valid = {
  display_name: "Field Explorer",
  description: "Looks for explanations.",
  role_id: "22222222-2222-4222-8222-222222222222",
  model_profile_id: "",
};

describe("agent management form", () => {
  it("accepts a complete laboratory agent form", () => {
    assert.equal(agentFormIsValid(validateAgentForm(valid)), true);
    assert.deepEqual(createAgentPayload(valid), {
      display_name: "Field Explorer",
      description: "Looks for explanations.",
      role_id: valid.role_id,
      model_profile_id: null,
    });
  });

  it("requires a name and a role", () => {
    const errors = validateAgentForm({
      display_name: "  ",
      description: "",
      role_id: "",
      model_profile_id: "",
    });
    assert.equal(errors.display_name, "Enter a name for this research participant.");
    assert.equal(errors.role_id, "Choose a research role.");
  });

  it("rejects a malformed model profile id", () => {
    const errors = validateAgentForm({ ...valid, model_profile_id: "not-a-profile" });
    assert.match(errors.model_profile_id ?? "", /model profile/i);
  });
});
