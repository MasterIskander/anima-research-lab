import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  configurationKeyIsRestricted,
  emptyProfilesText,
  parseModelProfileList,
  profileCountText,
  profileLoadErrorText,
  profileMeaningNote,
  profilesShareModel,
  sharedModelNote,
} from "./profiles.ts";

const agent = {
  id: "22222222-2222-4222-8222-222222222222",
  slug: "analyst-one",
  display_name: "Analyst One",
  agent_type: "internal",
  status: "active",
};

const profile = {
  id: "11111111-1111-4111-8111-111111111111",
  agent_id: agent.id,
  profile_key: "default",
  version: 1,
  provider_key: "mock",
  model_key: "mock-sim-1",
  display_name: "Analyst simulation",
  description: null,
  configuration: { temperature: 0, max_tokens: 32 },
  status: "active",
  is_default: true,
  created_at: "2026-08-03T09:00:00Z",
  updated_at: "2026-08-03T09:00:00Z",
  agent,
};

describe("model profile parsers", () => {
  it("accepts an empty register and one versioned profile", () => {
    assert.deepEqual(parseModelProfileList({ items: [] }), { ok: true, items: [] });
    const parsed = parseModelProfileList({ items: [profile] });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.version, 1);
      assert.equal(parsed.items[0]?.status, "active");
      assert.equal(parsed.items[0]?.configuration.max_tokens, 32);
    }
  });

  it("redacts secret key names and rejects a missing list", () => {
    assert.equal(configurationKeyIsRestricted("api_key"), true);
    assert.equal(configurationKeyIsRestricted("auth_token"), true);
    assert.equal(configurationKeyIsRestricted("max_tokens"), false);
    const parsed = parseModelProfileList({
      items: [{ ...profile, configuration: { api_key: "should-not-appear", temperature: 0 } }],
    });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.configuration.api_key, "[redacted]");
      assert.equal(JSON.stringify(parsed.items[0]?.configuration).includes("should-not-appear"), false);
    }
    assert.deepEqual(parseModelProfileList({}), { ok: false });
  });

  it("states that a shared model is not an independent judgement", () => {
    const parsed = parseModelProfileList({
      items: [profile, { ...profile, id: "33333333-3333-4333-8333-333333333333", profile_key: "critique" }],
    });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(profilesShareModel(parsed.items), true);
    }
    assert.match(sharedModelNote, /does not make their roles independent judges/i);
    assert.match(profileMeaningNote, /does not mean the agent is running research/i);
  });
});

describe("model profile display", () => {
  it("keeps an empty register distinct from a load failure", () => {
    assert.equal(profileCountText(0), emptyProfilesText);
    assert.equal(emptyProfilesText, "No model profiles registered yet.");
    assert.match(profileLoadErrorText, /could not load model profiles/i);
    assert.notEqual(profileLoadErrorText, emptyProfilesText);
  });
});
