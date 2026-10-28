import assert from "node:assert/strict";
import { test } from "node:test";
import { usageToSettle } from "./outage.ts";

test("a usage-limit refusal with no reported cost settles as known zero", () => {
  const usage = usageToSettle({
    role: "assistant", content: [], stopReason: "error",
    errorMessage: "You have hit your ChatGPT usage limit (offline fixture)",
  });
  assert.equal(usage?.cost?.total, 0);
});

test("a transport failure with no usage stays unsettled", () => {
  assert.equal(usageToSettle({
    role: "assistant", content: [], stopReason: "error", errorMessage: "socket reset",
  }), undefined);
});

test("a usage-limit response that already reports a cost keeps that cost", () => {
  const usage = usageToSettle({
    role: "assistant", content: [], stopReason: "error",
    errorMessage: "usage limit",
    usage: { input: 3, output: 1, cacheRead: 0, cacheWrite: 0, totalTokens: 4, cost: { total: 0.02 } },
  });
  assert.equal(usage?.cost?.total, 0.02);
});
