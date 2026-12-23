import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { isEventStream, proxyResponseHeaders } from "./stream-proxy.ts";

describe("SSE proxy headers", () => {
  it("keeps the event-stream type and disables buffering", () => {
    const headers = proxyResponseHeaders("text/event-stream; charset=utf-8");
    assert.equal(headers.get("Content-Type"), "text/event-stream; charset=utf-8");
    assert.equal(headers.get("Cache-Control"), "no-cache");
    assert.equal(headers.get("X-Accel-Buffering"), "no");
    assert.equal(isEventStream("text/event-stream; charset=utf-8"), true);
  });
});
