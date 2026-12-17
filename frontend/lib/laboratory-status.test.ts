import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { interpretLaboratoryStatus } from "./laboratory-status.ts";

describe("interpretLaboratoryStatus", () => {
  it("reports the API as unavailable without judging the database", () => {
    assert.deepEqual(interpretLaboratoryStatus(null, null), {
      api: "unavailable",
      database: "not_observed",
      application: null,
      environment: null,
    });
  });

  it("does not treat a failed health response as a database failure", () => {
    const status = interpretLaboratoryStatus(
      { ok: false, body: { detail: "boom" } },
      { ok: true, body: { status: "ready", database: "connected" } },
    );

    assert.equal(status.api, "unavailable");
    assert.equal(status.database, "not_observed");
  });

  it("keeps the API operational when readiness cannot be reached", () => {
    const status = interpretLaboratoryStatus(
      {
        ok: true,
        body: { status: "ok", application: "ANIMA", environment: "development" },
      },
      null,
    );

    assert.equal(status.api, "operational");
    assert.equal(status.database, "unavailable");
    assert.equal(status.application, "ANIMA");
    assert.equal(status.environment, "development");
  });

  it("marks the database unavailable when readiness is not connected", () => {
    const status = interpretLaboratoryStatus(
      { ok: true, body: { status: "ok", application: "ANIMA", environment: "development" } },
      { ok: false, body: { detail: "Database is unavailable" } },
    );

    assert.equal(status.api, "operational");
    assert.equal(status.database, "unavailable");
  });

  it("accepts a connected readiness payload", () => {
    const status = interpretLaboratoryStatus(
      { ok: true, body: { status: "ok", application: "ANIMA", environment: "development" } },
      { ok: true, body: { status: "ready", database: "connected" } },
    );

    assert.deepEqual(status, {
      api: "operational",
      database: "connected",
      application: "ANIMA",
      environment: "development",
    });
  });

  it("drops labels that are not plain tokens", () => {
    const status = interpretLaboratoryStatus(
      {
        ok: true,
        body: {
          status: "ok",
          application: "ANIMA\n<script>",
          environment: "dev;drop",
        },
      },
      { ok: true, body: { status: "ready", database: "connected" } },
    );

    assert.equal(status.application, null);
    assert.equal(status.environment, null);
  });
});
