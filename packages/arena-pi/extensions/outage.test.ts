import assert from "node:assert/strict";
import { test } from "node:test";
import { classifyFailure, nextWait } from "./outage.ts";

test("classifies transport failures separately from billed model failures", () => {
  assert.equal(classifyFailure({ role: "assistant", content: [], stopReason: "error", usage: { totalTokens: 0 } } as any), "transport");
  assert.equal(classifyFailure({ role: "assistant", content: [], stopReason: "error", usage: { totalTokens: 1 } } as any), "model");
  assert.equal(classifyFailure({ role: "assistant", content: [{ type: "text", text: "failed" }], stopReason: "error" } as any), "model");
  assert.equal(classifyFailure({ role: "assistant", content: [], stopReason: "stop" } as any), undefined);
  assert.equal(classifyFailure({ role: "assistant", content: [], stopReason: "error", usage: { totalTokens: 0 },
    errorMessage: "You have hit your ChatGPT usage limit (plus plan). Try again in ~42 min." } as any), "usage_limit");
  assert.equal(classifyFailure({ role: "assistant", content: [], stopReason: "error", usage: { totalTokens: 0 },
    errorMessage: '402 {"error":{"code":402,"message":"Insufficient credits. Add more using https://openrouter.ai/settings/credits"}}' } as any), "usage_limit");
  assert.equal(classifyFailure({ role: "assistant", content: [], stopReason: "error", usage: { totalTokens: 0 },
    errorMessage: "stream ended after 402 events" } as any), "transport");
  // The request itself is refused: retrying cannot help, so the run stops at once instead of backing off.
  const refused = (code: number) => classifyFailure({ role: "assistant", content: [], stopReason: "error", usage: { totalTokens: 0 },
    errorMessage: `OpenAI API error (${code}): {"type":"invalid_request_error","code":"model_not_found"}` } as any);
  assert.equal(refused(400), "rejected");
  assert.equal(refused(404), "rejected");
  assert.equal(refused(429), "transport");
  assert.equal(refused(408), "transport");
});

test("backs off exponentially and caps the wait at the outage deadline", () => {
  assert.deepEqual([1, 2, 3, 4, 5].map(attempt => nextWait(attempt, 2000, 100, 100, 600000)), [
    { stop: false, delayMs: 2000 }, { stop: false, delayMs: 4000 }, { stop: false, delayMs: 8000 },
    { stop: false, delayMs: 16000 }, { stop: false, delayMs: 30000 },
  ]);
  assert.deepEqual(nextWait(1, 2000, 100, 599900, 600000), { stop: false, delayMs: 200 });
  assert.deepEqual(nextWait(1, 2000, 100, 600100, 600000), { stop: true });
  assert.deepEqual(nextWait(1, 2000, 500, 500, 600000), { stop: false, delayMs: 2000 });
});
