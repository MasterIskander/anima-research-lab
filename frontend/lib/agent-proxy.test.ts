import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  authorizePrivilegedWrite,
  classifyWriteRoute,
  readTrustedOrigin,
  shouldAttachOperatorToken,
} from "./agent-proxy.ts";

const AGENT_ID = "6c441356-87e2-41d6-aaaf-5a3ec6a4583a";
const TRUSTED = "http://127.0.0.1:3000";

describe("agent management proxy allowlist", () => {
  it("allows only the exact agent write routes", () => {
    assert.equal(classifyWriteRoute("POST", ["agents"]), "privileged");
    assert.equal(classifyWriteRoute("PATCH", ["agents", AGENT_ID]), "privileged");
    assert.equal(classifyWriteRoute("POST", ["agents", AGENT_ID, "activate"]), "privileged");
    assert.equal(classifyWriteRoute("POST", ["agents", AGENT_ID, "deactivate"]), "privileged");
  });

  it("rejects extra segments, invalid ids, and the wrong method", () => {
    assert.equal(classifyWriteRoute("POST", ["agents", AGENT_ID]), "rejected");
    assert.equal(classifyWriteRoute("PATCH", ["agents"]), "rejected");
    assert.equal(classifyWriteRoute("PATCH", ["agents", AGENT_ID, "activate"]), "rejected");
    assert.equal(classifyWriteRoute("POST", ["agents", AGENT_ID, "activate", "again"]), "rejected");
    assert.equal(classifyWriteRoute("POST", ["agents", "not-a-uuid", "deactivate"]), "rejected");
    assert.equal(classifyWriteRoute("POST", ["agents", AGENT_ID, "delete"]), "rejected");
  });

  it("does not treat unrelated writes as privileged", () => {
    assert.equal(classifyWriteRoute("POST", ["roles"]), "open");
    assert.equal(shouldAttachOperatorToken("POST", ["roles"]), false);
    assert.equal(shouldAttachOperatorToken("GET", ["agents"]), false);
    assert.equal(shouldAttachOperatorToken("POST", ["agents"]), true);
  });
});

describe("agent management origin checks", () => {
  it("accepts the configured origin and host", () => {
    assert.deepEqual(
      authorizePrivilegedWrite({
        originHeader: TRUSTED,
        hostHeader: "127.0.0.1:3000",
        publicOrigin: TRUSTED,
      }),
      { ok: true },
    );
  });

  it("rejects a foreign, missing, or invalid origin", () => {
    assert.equal(
      authorizePrivilegedWrite({
        originHeader: "https://evil.example",
        hostHeader: "127.0.0.1:3000",
        publicOrigin: TRUSTED,
      }).ok,
      false,
    );
    assert.equal(
      authorizePrivilegedWrite({
        originHeader: null,
        hostHeader: "127.0.0.1:3000",
        publicOrigin: TRUSTED,
      }).ok,
      false,
    );
    assert.equal(
      authorizePrivilegedWrite({
        originHeader: "not-an-origin",
        hostHeader: "127.0.0.1:3000",
        publicOrigin: TRUSTED,
      }).ok,
      false,
    );
  });

  it("rejects a substituted host and a missing public origin", () => {
    const host = authorizePrivilegedWrite({
      originHeader: TRUSTED,
      hostHeader: "evil.example",
      publicOrigin: TRUSTED,
    });
    assert.equal(host.ok, false);
    const missing = authorizePrivilegedWrite({
      originHeader: TRUSTED,
      hostHeader: "127.0.0.1:3000",
      publicOrigin: undefined,
    });
    assert.equal(missing.ok, false);
    if (!missing.ok) {
      assert.equal(missing.status, 503);
    }
    assert.equal(readTrustedOrigin("http://127.0.0.1:3000/agents"), null);
  });

  it("does not put an operator token into the authorization result", () => {
    const decision = authorizePrivilegedWrite({
      originHeader: TRUSTED,
      hostHeader: "127.0.0.1:3000",
      publicOrigin: TRUSTED,
    });
    assert.equal(JSON.stringify(decision).includes("token"), false);
    assert.equal(shouldAttachOperatorToken("POST", ["events"]), false);
  });
});
