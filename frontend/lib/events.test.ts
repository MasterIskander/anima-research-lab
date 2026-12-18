import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  displayPayload,
  emptyLedgerText,
  eventCountText,
  eventLoadErrorText,
  formatActor,
  formatEventTimestamp,
  formatSubject,
  hasNextEventPage,
  parseEventCount,
  parseEventList,
  parseEventPage,
  visibleEvents,
} from "./events.ts";

const event = {
  id: "11111111-1111-4111-8111-111111111111",
  event_type: "research.question.created",
  schema_version: 1,
  occurred_at: "2026-06-01T12:30:00Z",
  recorded_at: "2026-06-01T12:31:00Z",
  actor_type: "system",
  actor_id: null,
  subject_type: "research.question",
  subject_id: "22222222-2222-4222-8222-222222222222",
  correlation_id: null,
  causation_id: null,
  payload: {},
};

describe("parseEventList", () => {
  it("accepts an empty ledger", () => {
    assert.deepEqual(parseEventList({ items: [] }), { ok: true, items: [] });
  });

  it("accepts one event and rejects an unknown actor", () => {
    const parsed = parseEventList({ items: [event] });
    assert.equal(parsed.ok, true);
    if (parsed.ok) {
      assert.equal(parsed.items[0]?.event_type, "research.question.created");
      assert.equal(parsed.items[0]?.actor_id, null);
    }
    assert.deepEqual(parseEventList({ items: [{ ...event, actor_type: "oracle" }] }), {
      ok: false,
    });
  });

  it("rejects a payload that is not an object and a missing list", () => {
    assert.deepEqual(parseEventList({ items: [{ ...event, payload: ["transcript"] }] }), {
      ok: false,
    });
    assert.deepEqual(parseEventList({}), { ok: false });
  });
});

describe("event ledger display", () => {
  it("states that an empty ledger has recorded nothing", () => {
    assert.equal(eventCountText(0), emptyLedgerText);
    assert.match(emptyLedgerText, /ledger exists/i);
    assert.match(emptyLedgerText, /no events have yet been recorded/i);
  });

  it("shows the event type, time, actor, and subject from the record", () => {
    const parsed = parseEventList({
      items: [{ ...event, actor_type: "human", actor_id: "ada", payload: { note: "registered" } }],
    });
    assert.equal(parsed.ok, true);
    if (!parsed.ok) {
      return;
    }
    const record = parsed.items[0];
    assert.ok(record);
    assert.equal(record.event_type, "research.question.created");
    assert.equal(formatEventTimestamp(record.occurred_at), "01 Jun 2026, 12:30 UTC");
    assert.equal(formatActor(record.actor_type, record.actor_id), "Human · ada");
    assert.equal(
      formatSubject(record.subject_type, record.subject_id),
      "research.question · 22222222-2222-4222-8222-222222222222",
    );
    assert.equal(displayPayload(record.payload), '{\n  "note": "registered"\n}');
    assert.equal(displayPayload({}), "No additional payload was recorded.");
  });

  it("does not display a restricted payload value", () => {
    const shown = displayPayload({
      note: "api_key stays in this sentence",
      meta: {
        "x-api-key": "not-shown",
        items: [{ my_api_key: "also-hidden", systemPrompt: "hidden-prompt" }],
      },
      internal_reasoning: "hidden-reasoning",
    });
    assert.match(shown, /api_key stays in this sentence/);
    assert.doesNotMatch(shown, /not-shown/);
    assert.doesNotMatch(shown, /also-hidden/);
    assert.doesNotMatch(shown, /hidden-prompt/);
    assert.doesNotMatch(shown, /hidden-reasoning/);
    assert.match(shown, /\[redacted\]/);
  });
});

describe("parseEventCount", () => {
  it("accepts zero and a total larger than one page", () => {
    assert.equal(parseEventCount({ count: 0 }), 0);
    assert.equal(parseEventCount({ count: 101 }), 101);
  });

  it("rejects a missing, fractional, or negative count", () => {
    assert.equal(parseEventCount({}), null);
    assert.equal(parseEventCount({ count: 1.5 }), null);
    assert.equal(parseEventCount({ count: -1 }), null);
  });
});

describe("event load errors", () => {
  it("uses the observatory error sentence", () => {
    assert.equal(eventLoadErrorText, "The observatory could not load research events.");
  });
});

describe("event pages", () => {
  it("keeps an invalid page on the first page and detects a further page", () => {
    assert.equal(parseEventPage(undefined), 1);
    assert.equal(parseEventPage("0"), 1);
    assert.equal(parseEventPage("2"), 2);
    assert.equal(visibleEvents([1, 2, 3], 2).length, 2);
    assert.equal(hasNextEventPage(3, 2), true);
    assert.equal(hasNextEventPage(2, 2), false);
  });
});
