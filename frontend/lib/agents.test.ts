import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  agentCountText,
  agentLoadErrorText,
  emptyAgentsText,
  parseAgentList,
  parseRoleList,
  roleDefinitionsNote,
  roleLoadErrorText,
} from "./agents.ts";

const agent = {
  id: "11111111-1111-4111-8111-111111111111",
  slug: "ada-observer",
  display_name: "Ada Observer",
  description: null,
  agent_type: "internal",
  origin: "laboratory",
  status: "active",
  default_model_profile: null,
  created_at: "2026-08-02T12:00:00Z",
  updated_at: "2026-08-02T12:00:00Z",
  assignments: [
    {
      id: "33333333-3333-4333-8333-333333333333",
      assigned_at: "2026-08-02T12:00:00Z",
      revoked_at: null,
      assigned_by_type: "human",
      assigned_by_id: "registry-clerk",
      role: {
        id: "22222222-2222-4222-8222-222222222222",
        role_key: "analyst",
        version: 1,
        title: "Analyst",
        status: "active",
      },
    },
  ],
};

const role = {
  id: "22222222-2222-4222-8222-222222222222",
  role_key: "analyst",
  version: 1,
  title: "Analyst",
  description: "Examines evidence.",
  responsibilities: ["Examine registered evidence."],
  constraints: ["Does not convert an interpretation into a truth score."],
  status: "active",
  created_at: "2026-08-02T12:00:00Z",
  assignments: [],
};

describe("agent and role parsers", () => {
  it("accepts an empty agent registry and one registered agent", () => {
    assert.deepEqual(parseAgentList({ items: [] }), { ok: true, items: [] });
    const parsed = parseAgentList({ items: [agent] });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.assignments[0]?.role.version, 1);
    }
  });

  it("rejects a missing registry and a non-descriptive role payload", () => {
    assert.deepEqual(parseAgentList({}), { ok: false });
    assert.deepEqual(
      parseRoleList({ items: [{ ...role, responsibilities: { execute: true } }] }),
      { ok: false },
    );
  });

  it("reads role definitions without treating them as agent instances", () => {
    const parsed = parseRoleList({ items: [role] });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.role_key, "analyst");
      assert.deepEqual(parsed.items[0]?.assignments, []);
    }
    assert.match(roleDefinitionsNote, /not agent instances/i);
    assert.match(roleDefinitionsNote, /not executable instructions or permissions/i);
  });
});

describe("agent registry display", () => {
  it("states that no research agents are registered", () => {
    assert.equal(agentCountText(0), emptyAgentsText);
    assert.equal(emptyAgentsText, "No research agents registered yet.");
    assert.equal(agentCountText(2), "2 research agents registered.");
  });

  it("keeps load failures separate from an empty registry", () => {
    assert.match(agentLoadErrorText, /could not load research agents/i);
    assert.match(roleLoadErrorText, /could not load role definitions/i);
    assert.notEqual(agentLoadErrorText, emptyAgentsText);
  });
});
