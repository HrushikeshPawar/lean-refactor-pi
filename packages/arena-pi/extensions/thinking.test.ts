import assert from "node:assert/strict";
import { test } from "node:test";
import { requestDetailedSummary } from "./thinking.ts";

test("requestDetailedSummary sets summary on Responses payloads only", () => {
  assert.deepEqual(requestDetailedSummary({ reasoning: { effort: "high", summary: "auto" } }),
    { reasoning: { effort: "high", summary: "detailed" } });
  const chat = { messages: [] };
  assert.equal(requestDetailedSummary(chat), chat);
});
