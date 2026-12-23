import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  appendStreamEvent,
  connectionAfterError,
  createRefreshGate,
  openRunStream,
  parseStreamEvent,
  refreshLiveRecords,
  researchStatusAfterDisconnect,
  researchStatusFromEvents,
  restEventToStreamEvent,
  shouldRefreshRecords,
  stepProgressLabel,
  type JsonHttpResponse,
  type LiveRecordWriters,
  type RestEventRecord,
  type StreamEvent,
} from "./live.ts";

const created: StreamEvent = {
  id: "11111111-1111-4111-8111-111111111111",
  event_type: "research.run.created",
  occurred_at: "2026-12-18T21:56:03.354807Z",
  recorded_at: "2026-12-18T21:56:03.768156Z",
  actor_type: "human",
  actor_id: "ada",
  to_status: "created",
};

const started: StreamEvent = {
  id: "22222222-2222-4222-8222-222222222222",
  event_type: "research.run.step_started",
  occurred_at: "2026-12-18T21:56:08.321750Z",
  recorded_at: "2026-12-18T21:56:08.323605Z",
  actor_type: "agent",
  actor_id: "e875b65e-a7d5-419b-b044-3891421dc0c5",
  step_id: "966bef87-0b8e-4a2a-a50e-606fbd6b72fd",
  sequence: 1,
  phase: "exploration",
};

describe("live stream events", () => {
  it("accepts a public-safe event and rejects a raw payload", () => {
    assert.deepEqual(parseStreamEvent(created), created);
    assert.equal(parseStreamEvent({ ...created, payload: { summary: "no" } }), null);
    assert.equal(parseStreamEvent({ ...created, actor_id: "ada@example.com" }), null);
  });

  it("does not duplicate an event id during replay", () => {
    const once = appendStreamEvent([], created);
    const twice = appendStreamEvent(once, created);
    assert.equal(twice.length, 1);
    const merged = appendStreamEvent(
      [{ ...created, to_status: undefined }],
      created,
    );
    assert.equal(merged[0]?.to_status, "created");
  });

  it("updates research status and step progress from recorded events", () => {
    const events = appendStreamEvent(appendStreamEvent([], created), started);
    assert.equal(researchStatusFromEvents("created", events), "created");
    const running = appendStreamEvent(events, {
      ...created,
      id: "33333333-3333-4333-8333-333333333333",
      event_type: "research.run.started",
      recorded_at: "2026-12-18T21:56:08.293306Z",
      to_status: "running",
    });
    assert.equal(researchStatusFromEvents("created", running), "running");
    assert.equal(stepProgressLabel(running, started.step_id ?? ""), "started");
    assert.equal(shouldRefreshRecords(started), false);
    assert.equal(
      shouldRefreshRecords({
        ...started,
        event_type: "research.run.step_completed",
      }),
      true,
    );
  });

  it("keeps research status when the connection drops", () => {
    assert.equal(researchStatusAfterDisconnect("running"), "running");
    assert.equal(connectionAfterError("running"), "Reconnecting");
    assert.equal(connectionAfterError("completed"), "Disconnected");
  });

  it("ignores a stale REST refresh after a newer event", () => {
    const gate = createRefreshGate();
    const first = gate.next();
    gate.next();
    assert.equal(gate.isCurrent(first), false);
  });
});

const RUN_ID = "6c441356-87e2-41d6-aaaf-5a3ec6a4583a";

type Summary = { note: string } | null;
type Step = { id: string; status: string };

type ViewState = {
  status: string;
  reviewDecision: string | null;
  failureReason: string | null;
  resultSummary: Summary;
  steps: Step[];
  events: StreamEvent[];
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((next) => {
    resolve = next;
  });
  return { promise, resolve };
}

function immediateResponse(body: unknown): JsonHttpResponse {
  return {
    ok: true,
    json: async () => body,
  };
}

function delayedResponse(
  body: unknown,
  wait: Promise<unknown>,
  onJson?: () => void,
): JsonHttpResponse {
  return {
    ok: true,
    json: async () => {
      onJson?.();
      await wait;
      return body;
    },
  };
}

function demonstrationBody(run: {
  status: string;
  review_decision: string | null;
  failure_reason: string | null;
  result_summary: Summary;
}) {
  return { run: { id: RUN_ID, ...run } };
}

function eventRecord(event: StreamEvent): RestEventRecord {
  return {
    id: event.id,
    event_type: event.event_type,
    occurred_at: event.occurred_at,
    recorded_at: event.recorded_at,
    actor_type: event.actor_type,
    actor_id: event.actor_id ?? null,
  };
}

function createView(initial: ViewState) {
  const state = { ...initial, steps: [...initial.steps], events: [...initial.events] };
  const writers: LiveRecordWriters<Step, Summary> = {
    setStatus: (value) => {
      state.status = value;
    },
    setReviewDecision: (value) => {
      state.reviewDecision = value;
    },
    setFailureReason: (value) => {
      state.failureReason = value;
    },
    setResultSummary: (value) => {
      state.resultSummary = value;
    },
    setSteps: (value) => {
      state.steps = value;
    },
    setEvents: (update) => {
      state.events = update(state.events);
    },
  };
  return { state, writers };
}

function refreshAgainst(
  view: ReturnType<typeof createView>,
  gate: ReturnType<typeof createRefreshGate>,
  responses: {
    demonstration: JsonHttpResponse;
    steps: JsonHttpResponse;
    events: JsonHttpResponse;
  },
) {
  return refreshLiveRecords({
    runId: RUN_ID,
    gate,
    writers: view.writers,
    fetchDemonstration: async () => responses.demonstration,
    fetchSteps: async () => responses.steps,
    fetchEvents: async () => responses.events,
    parseDemonstration: (body) => body as { run: { id: string; status: string; review_decision: string | null; failure_reason: string | null; result_summary: Summary } | null },
    parseSteps: (body) => ({ ok: true, items: body as Step[] }),
    parseEvents: (body) => ({ ok: true, items: body as RestEventRecord[] }),
  });
}

const staleRun = {
  status: "running",
  review_decision: null,
  failure_reason: "stale_reason",
  result_summary: { note: "stale" },
};
const freshRun = {
  status: "review_required",
  review_decision: "inconclusive",
  failure_reason: null,
  result_summary: { note: "fresh" },
};
const staleSteps: Step[] = [{ id: "step-stale", status: "running" }];
const freshSteps: Step[] = [{ id: "step-fresh", status: "succeeded" }];
const staleEvent: StreamEvent = {
  ...created,
  id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  event_type: "research.run.started",
  recorded_at: "2026-12-18T21:56:04.000000Z",
  to_status: "running",
};
const freshEvent: StreamEvent = {
  ...created,
  id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
  event_type: "research.run.review_required",
  recorded_at: "2026-12-18T21:56:12.000000Z",
  to_status: "review_required",
};

describe("stale REST refresh application", () => {
  it("does not let a late REST A overwrite state after SSE invalidation and REST B", async () => {
    const view = createView({
      status: "created",
      reviewDecision: null,
      failureReason: null,
      resultSummary: null,
      steps: [],
      events: [created],
    });
    const gate = createRefreshGate();
    const holdA = deferred<void>();
    const startedA = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: delayedResponse(demonstrationBody(staleRun), holdA.promise, () =>
        startedA.resolve(),
      ),
      steps: delayedResponse(staleSteps, holdA.promise),
      events: delayedResponse([eventRecord(staleEvent)], holdA.promise),
    });
    await startedA.promise;
    gate.next();
    await refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(freshRun)),
      steps: immediateResponse(freshSteps),
      events: immediateResponse([eventRecord(freshEvent)]),
    });
    holdA.resolve();
    await refreshA;
    assert.equal(view.state.status, "review_required");
    assert.equal(view.state.reviewDecision, "inconclusive");
    assert.equal(view.state.failureReason, null);
    assert.deepEqual(view.state.resultSummary, { note: "fresh" });
    assert.deepEqual(view.state.steps, freshSteps);
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id, freshEvent.id],
    );
  });

  it("does not let a stale steps.json overwrite newer steps", async () => {
    const view = createView({
      status: "running",
      reviewDecision: null,
      failureReason: null,
      resultSummary: null,
      steps: [{ id: "step-current", status: "running" }],
      events: [created],
    });
    const gate = createRefreshGate();
    const holdSteps = deferred<void>();
    const stepsStarted = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(staleRun)),
      steps: delayedResponse(staleSteps, holdSteps.promise, () => stepsStarted.resolve()),
      events: immediateResponse([eventRecord(staleEvent)]),
    });
    await stepsStarted.promise;
    gate.next();
    await refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(freshRun)),
      steps: immediateResponse(freshSteps),
      events: immediateResponse([eventRecord(freshEvent)]),
    });
    holdSteps.resolve();
    await refreshA;
    assert.deepEqual(view.state.steps, freshSteps);
    assert.equal(view.state.status, "review_required");
  });

  it("does not let a stale events.json overwrite current events", async () => {
    const view = createView({
      status: "running",
      reviewDecision: null,
      failureReason: null,
      resultSummary: null,
      steps: freshSteps,
      events: [created],
    });
    const gate = createRefreshGate();
    const holdEvents = deferred<void>();
    const eventsStarted = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(staleRun)),
      steps: immediateResponse(staleSteps),
      events: delayedResponse([eventRecord(staleEvent)], holdEvents.promise, () =>
        eventsStarted.resolve(),
      ),
    });
    await eventsStarted.promise;
    view.writers.setEvents((current) => appendStreamEvent(current, freshEvent));
    gate.next();
    holdEvents.resolve();
    await refreshA;
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id, freshEvent.id],
    );
    assert.equal(
      view.state.events.some((event) => event.id === staleEvent.id),
      false,
    );
  });

  it("does not let a stale demonstration response change run fields", async () => {
    const view = createView({
      status: "running",
      reviewDecision: null,
      failureReason: null,
      resultSummary: { note: "current" },
      steps: freshSteps,
      events: [created],
    });
    const gate = createRefreshGate();
    const holdDemonstration = deferred<void>();
    const demonstrationStarted = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: delayedResponse(
        demonstrationBody(staleRun),
        holdDemonstration.promise,
        () => demonstrationStarted.resolve(),
      ),
      steps: immediateResponse(staleSteps),
      events: immediateResponse([eventRecord(staleEvent)]),
    });
    await demonstrationStarted.promise;
    gate.next();
    view.writers.setStatus("review_required");
    view.writers.setReviewDecision("inconclusive");
    view.writers.setFailureReason(null);
    view.writers.setResultSummary({ note: "fresh" });
    holdDemonstration.resolve();
    await refreshA;
    assert.equal(view.state.status, "review_required");
    assert.equal(view.state.reviewDecision, "inconclusive");
    assert.equal(view.state.failureReason, null);
    assert.deepEqual(view.state.resultSummary, { note: "fresh" });
    assert.deepEqual(view.state.steps, freshSteps);
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id],
    );
  });

  it("keeps the latest state when sequential SSE events invalidate intermediate REST refreshes", async () => {
    const view = createView({
      status: "created",
      reviewDecision: null,
      failureReason: null,
      resultSummary: null,
      steps: [],
      events: [created],
    });
    const gate = createRefreshGate();
    const holdA = deferred<void>();
    const holdB = deferred<void>();
    const startedA = deferred<void>();
    const startedB = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: delayedResponse(demonstrationBody(staleRun), holdA.promise, () =>
        startedA.resolve(),
      ),
      steps: delayedResponse(staleSteps, holdA.promise),
      events: delayedResponse([eventRecord(staleEvent)], holdA.promise),
    });
    await startedA.promise;
    gate.next();
    const refreshB = refreshAgainst(view, gate, {
      demonstration: delayedResponse(
        demonstrationBody({
          status: "running",
          review_decision: null,
          failure_reason: null,
          result_summary: { note: "middle" },
        }),
        holdB.promise,
        () => startedB.resolve(),
      ),
      steps: delayedResponse([{ id: "step-middle", status: "running" }], holdB.promise),
      events: delayedResponse([eventRecord(staleEvent)], holdB.promise),
    });
    await startedB.promise;
    gate.next();
    await refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(freshRun)),
      steps: immediateResponse(freshSteps),
      events: immediateResponse([eventRecord(freshEvent)]),
    });
    holdB.resolve();
    holdA.resolve();
    await refreshB;
    await refreshA;
    assert.equal(view.state.status, "review_required");
    assert.equal(view.state.reviewDecision, "inconclusive");
    assert.deepEqual(view.state.resultSummary, { note: "fresh" });
    assert.deepEqual(view.state.steps, freshSteps);
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id, freshEvent.id],
    );
    const merged = appendStreamEvent(view.state.events, freshEvent);
    assert.equal(merged.length, view.state.events.length);
    assert.equal(merged[0]?.id, created.id);
    assert.equal(restEventToStreamEvent(eventRecord(freshEvent)).id, freshEvent.id);
  });

  it("does not apply any stale field when steps.json is delayed and SSE invalidates the refresh", async () => {
    const view = createView({
      status: "running",
      reviewDecision: null,
      failureReason: null,
      resultSummary: { note: "current" },
      steps: [{ id: "step-current", status: "running" }],
      events: [created],
    });
    const gate = createRefreshGate();
    const holdSteps = deferred<void>();
    const stepsStarted = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(staleRun)),
      steps: delayedResponse(staleSteps, holdSteps.promise, () => stepsStarted.resolve()),
      events: immediateResponse([eventRecord(staleEvent)]),
    });
    await stepsStarted.promise;
    gate.next();
    view.writers.setStatus("review_required");
    view.writers.setReviewDecision("inconclusive");
    view.writers.setFailureReason(null);
    view.writers.setResultSummary({ note: "fresh" });
    view.writers.setSteps(freshSteps);
    view.writers.setEvents((current) => appendStreamEvent(current, freshEvent));
    holdSteps.resolve();
    await refreshA;
    assert.equal(view.state.status, "review_required");
    assert.equal(view.state.reviewDecision, "inconclusive");
    assert.equal(view.state.failureReason, null);
    assert.deepEqual(view.state.resultSummary, { note: "fresh" });
    assert.deepEqual(view.state.steps, freshSteps);
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id, freshEvent.id],
    );
  });

  it("does not apply any stale field when events.json is delayed and SSE invalidates the refresh", async () => {
    const view = createView({
      status: "running",
      reviewDecision: null,
      failureReason: null,
      resultSummary: { note: "current" },
      steps: [{ id: "step-current", status: "running" }],
      events: [created],
    });
    const gate = createRefreshGate();
    const holdEvents = deferred<void>();
    const eventsStarted = deferred<void>();
    const refreshA = refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(staleRun)),
      steps: immediateResponse(staleSteps),
      events: delayedResponse([eventRecord(staleEvent)], holdEvents.promise, () =>
        eventsStarted.resolve(),
      ),
    });
    await eventsStarted.promise;
    gate.next();
    view.writers.setStatus("review_required");
    view.writers.setReviewDecision("inconclusive");
    view.writers.setFailureReason(null);
    view.writers.setResultSummary({ note: "fresh" });
    view.writers.setSteps(freshSteps);
    view.writers.setEvents((current) => appendStreamEvent(current, freshEvent));
    holdEvents.resolve();
    await refreshA;
    assert.equal(view.state.status, "review_required");
    assert.equal(view.state.reviewDecision, "inconclusive");
    assert.equal(view.state.failureReason, null);
    assert.deepEqual(view.state.resultSummary, { note: "fresh" });
    assert.deepEqual(view.state.steps, freshSteps);
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id, freshEvent.id],
    );
  });

  it("applies a current REST refresh and keeps event deduplication and recorded order", async () => {
    const laterDuplicate = {
      ...created,
      recorded_at: "2026-12-18T21:56:03.768156Z",
    };
    const view = createView({
      status: "created",
      reviewDecision: null,
      failureReason: null,
      resultSummary: null,
      steps: [],
      events: [freshEvent],
    });
    const gate = createRefreshGate();
    await refreshAgainst(view, gate, {
      demonstration: immediateResponse(demonstrationBody(freshRun)),
      steps: immediateResponse(freshSteps),
      events: immediateResponse([eventRecord(freshEvent), eventRecord(laterDuplicate)]),
    });
    assert.equal(view.state.status, "review_required");
    assert.equal(view.state.reviewDecision, "inconclusive");
    assert.equal(view.state.failureReason, null);
    assert.deepEqual(view.state.resultSummary, { note: "fresh" });
    assert.deepEqual(view.state.steps, freshSteps);
    assert.deepEqual(
      view.state.events.map((event) => event.id),
      [created.id, freshEvent.id],
    );
    assert.equal(view.state.events.length, 2);
  });
});

describe("live stream connection", () => {
  it("reconnects from recorded events and closes the source on unmount", () => {
    const listeners = new Map<string, (event: MessageEvent<string>) => void>();
    let closed = 0;
    let source: FakeSource | null = null;
    const states: string[] = [];
    const received: string[] = [];
    class FakeSource {
      readyState = 0;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor() {
        source = this as FakeSource;
      }
      addEventListener(type: string, listener: (event: MessageEvent<string>) => void) {
        listeners.set(type, listener);
      }
      close() {
        closed += 1;
        this.readyState = 2;
      }
    }
    const stop = openRunStream({
      runId: "6c441356-87e2-41d6-aaaf-5a3ec6a4583a",
      researchStatus: () => "running",
      onEvent: (event) => received.push(event.id),
      onConnection: (state) => states.push(state),
      EventSourceImpl: FakeSource,
    });
    assert.deepEqual(states, ["Connecting"]);
    source?.onopen?.({} as Event);
    source?.onerror?.({} as Event);
    assert.equal(states.at(-1), "Reconnecting");
    listeners.get("research_event")?.({ data: JSON.stringify(created) } as MessageEvent<string>);
    listeners.get("research_event")?.({ data: JSON.stringify(created) } as MessageEvent<string>);
    assert.deepEqual(received, [created.id, created.id]);
    stop();
    assert.equal(closed, 1);
    assert.equal(states.at(-1), "Disconnected");
  });

  it("does not close on a terminal event before the server ends the stream", () => {
    const listeners = new Map<string, (event: MessageEvent<string>) => void>();
    let closed = 0;
    let source: FakeSource | null = null;
    const states: string[] = [];
    const received: string[] = [];
    class FakeSource {
      readyState = 1;
      onopen: ((event: Event) => void) | null = null;
      onerror: ((event: Event) => void) | null = null;
      constructor() {
        source = this as FakeSource;
      }
      addEventListener(type: string, listener: (event: MessageEvent<string>) => void) {
        listeners.set(type, listener);
      }
      close() {
        closed += 1;
      }
    }
    openRunStream({
      runId: "6c441356-87e2-41d6-aaaf-5a3ec6a4583a",
      researchStatus: () => "completed",
      onEvent: (event) => received.push(event.event_type),
      onConnection: (state) => states.push(state),
      EventSourceImpl: FakeSource,
    });
    listeners.get("research_event")?.({
      data: JSON.stringify({
        ...created,
        id: "44444444-4444-4444-8444-444444444444",
        event_type: "research.run.completed",
        to_status: "completed",
        review_decision: "inconclusive",
      }),
    } as MessageEvent<string>);
    listeners.get("research_event")?.({
      data: JSON.stringify({
        ...created,
        id: "55555555-5555-4555-8555-555555555555",
        event_type: "research.run.note_recorded",
        recorded_at: "2026-12-18T21:56:11.000000Z",
      }),
    } as MessageEvent<string>);
    assert.equal(closed, 0);
    assert.deepEqual(received, ["research.run.completed", "research.run.note_recorded"]);
    source?.onerror?.({} as Event);
    assert.equal(closed, 1);
    assert.equal(states.at(-1), "Disconnected");
  });
});
