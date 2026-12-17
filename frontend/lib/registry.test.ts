import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { featuredProgramme, parseProgrammeList, parseProjectList } from "./registry.ts";

const programme = {
  id: "3f1a9c2e-6b47-4d58-8e21-9c0b7a4d2f18",
  slug: "project-sentience",
  title: "PROJECT SENTIENCE",
  description:
    "Investigating the evidence, theories and limits of attributing subjective experience to artificial systems.",
  status: "preparing",
  created_at: "2026-12-17T19:00:00Z",
  updated_at: "2026-12-17T19:00:00Z",
};

describe("parseProgrammeList", () => {
  it("accepts a registry payload", () => {
    const result = parseProgrammeList({ items: [programme] });
    assert.equal(result.ok, true);
    if (result.ok) {
      assert.equal(result.items[0]?.slug, "project-sentience");
    }
  });

  it("rejects an uncontrolled status", () => {
    const result = parseProgrammeList({
      items: [{ ...programme, status: "conscious" }],
    });
    assert.deepEqual(result, { ok: false });
  });

  it("rejects a missing list", () => {
    assert.deepEqual(parseProgrammeList({}), { ok: false });
  });
});

describe("parseProjectList", () => {
  it("accepts an empty project register", () => {
    assert.deepEqual(parseProjectList({ items: [] }), { ok: true, items: [] });
  });
});

describe("featuredProgramme", () => {
  it("prefers PROJECT SENTIENCE when it is present", () => {
    const other = {
      ...programme,
      id: "11111111-1111-4111-8111-111111111111",
      slug: "other-programme",
      title: "Other",
    };
    const selected = featuredProgramme([
      { ...other, status: "preparing" },
      { ...programme, status: "preparing" },
    ]);
    assert.equal(selected?.slug, "project-sentience");
  });
});
