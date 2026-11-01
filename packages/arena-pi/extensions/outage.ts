import type { AssistantMessage } from "@earendil-works/pi-ai";

export type FailureKind = "transport" | "model" | "usage_limit" | "rejected";

// A subscription's usage window or prepaid credit is spent (Pi: "You have hit your ChatGPT usage limit ...",
// OpenRouter: "402 Insufficient credits ..."): retrying cannot help.
const USAGE_LIMIT = /usage limit|usage_limit_reached|"code":\s*402\b|insufficient credits/i;

// The provider refused the request itself (Pi: "OpenAI API error (400): ... model_not_found"): a 4xx other than
// 408 (timeout) or 429 (rate limit). The same request fails the same way on every retry.
const REJECTED = /API error \((?!408|429)4\d\d\)/;

export function classifyFailure(message: AssistantMessage | undefined): FailureKind | undefined {
  if (!message || message.stopReason !== "error") return undefined;
  if (USAGE_LIMIT.test(message.errorMessage ?? "")) return "usage_limit";
  if (REJECTED.test(message.errorMessage ?? "")) return "rejected";
  if (message.usage?.totalTokens || message.content.length > 0) return "model";
  return "transport";
}

const ZERO_USAGE: AssistantMessage["usage"] = {
  input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0,
  cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 },
};

/** Usage to charge for one assistant message. A usage-limit refusal has no bill, so it is known $0.
 *  Any other failure with no cost stays unset, which the ledger records as unknown. */
export function usageToSettle(message: AssistantMessage): AssistantMessage["usage"] | undefined {
  const failedWithoutUsage = (message.stopReason === "error" || message.stopReason === "aborted")
    && !message.usage?.totalTokens;
  const reported = failedWithoutUsage ? undefined : message.usage;
  const total = reported?.cost?.total;
  const known = typeof total === "number" && Number.isFinite(total) && total >= 0;
  const kind = classifyFailure(message);
  if ((kind === "usage_limit" || kind === "rejected") && !known) {
    return { ...ZERO_USAGE, cost: { ...ZERO_USAGE.cost } };
  }
  return reported;
}

export function nextWait(
  attempt: number,
  baseMs: number,
  startedAt: number,
  now: number,
  limitMs: number,
): { stop: true } | { stop: false; delayMs: number } {
  const elapsed = now - startedAt;
  if (elapsed >= limitMs) return { stop: true };
  const backoff = Math.min(30_000, baseMs * 2 ** (attempt - 1));
  return { stop: false, delayMs: Math.min(backoff, limitMs - elapsed) };
}
