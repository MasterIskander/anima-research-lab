import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  featuredProgramme,
  hypothesisCountText,
  parseClaimList,
  parseHypothesisList,
  parseProgrammeList,
  parseProjectList,
  parseQuestionList,
  questionCountText,
} from "./registry.ts";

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

describe("parseQuestionList", () => {
  it("rejects an uncontrolled priority", () => {
    const result = parseQuestionList({
      items: [
        {
          id: "b7d1e4a2-3c58-4e16-a9f0-6d2b8c4e1a73",
          project_id: "8c4e2b17-5a63-4f90-9d2e-1b7a6c3e4f80",
          slug: "operational-evidence-criteria",
          title: "What evidence could justify attributing subjective experience?",
          description: "A question about evidence.",
          status: "open",
          priority: "urgent",
          created_at: "2026-12-17T19:00:00Z",
          updated_at: "2026-12-17T19:00:00Z",
        },
      ],
    });
    assert.deepEqual(result, { ok: false });
  });
});

describe("parseHypothesisList", () => {
  it("accepts an empty register", () => {
    assert.deepEqual(parseHypothesisList({ items: [] }), { ok: true, items: [] });
  });

  it("rejects a status that would mean scientific truth", () => {
    const result = parseHypothesisList({
      items: [
        {
          id: "11111111-1111-4111-8111-111111111111",
          question_id: "22222222-2222-4222-8222-222222222222",
          slug: "competing-account",
          title: "A proposition",
          statement: "Something might be the case.",
          rationale: null,
          scope: null,
          status: "true",
          created_at: "2026-12-17T19:00:00Z",
          updated_at: "2026-12-17T19:00:00Z",
          question: {
            id: "22222222-2222-4222-8222-222222222222",
            slug: "operational-evidence-criteria",
            title: "A question",
          },
        },
      ],
    });
    assert.deepEqual(result, { ok: false });
  });
});

describe("parseClaimList", () => {
  it("accepts an empty register and rejects a truth status", () => {
    assert.deepEqual(parseClaimList({ items: [] }), { ok: true, items: [] });
    const rejected = parseClaimList({
      items: [
        {
          id: "11111111-1111-4111-8111-111111111111",
          question_id: "22222222-2222-4222-8222-222222222222",
          hypothesis_id: null,
          slug: "a-proposition",
          statement: "A proposition.",
          explanation: null,
          status: "true",
          created_at: "2026-12-18T00:00:00Z",
          updated_at: "2026-12-18T00:00:00Z",
          question: {
            id: "22222222-2222-4222-8222-222222222222",
            slug: "operational-evidence-criteria",
            title: "A question",
          },
          hypothesis: null,
        },
      ],
    });
    assert.deepEqual(rejected, { ok: false });
  });
});

describe("hypothesisCountText", () => {
  it("uses the supplied count", () => {
    assert.equal(hypothesisCountText(0), "No hypotheses registered yet.");
    assert.equal(hypothesisCountText(1), "1 hypothesis registered.");
    assert.equal(hypothesisCountText(2), "2 hypotheses registered.");
  });
});

describe("questionCountText", () => {
  it("uses the supplied count", () => {
    assert.equal(questionCountText(0), "No research questions recorded yet.");
    assert.equal(questionCountText(1), "1 research question recorded.");
    assert.equal(questionCountText(2), "2 research questions recorded.");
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
