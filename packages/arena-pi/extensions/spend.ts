// The spend rule: after every LLM call the call's actual cost (Pi's `usage.cost.total`) is added to the
// run total. At or above the limit the agent stops. No estimates, no reservations; the call that crosses
// the limit may overshoot it, and that is accepted.
import { render } from "./text.ts";

export type RunNumbers = { limitUsd: number; streamIdleS: number; outageLimitMs: number; retryBaseMs: number };

function requiredNumber(env: NodeJS.ProcessEnv, name: string): number {
  const raw = env[name];
  const value = raw === undefined || raw.trim() === "" ? NaN : Number(raw);
  if (!Number.isFinite(value)) throw new Error(`Arena requires ${name} to be a number, got ${raw === undefined ? "nothing (unset)" : JSON.stringify(raw)}`); // not-model-facing: missing operator configuration.
  return value;
}

/** The run's numbers, set once from models.yaml by the Python side; read once at session start. */
export function runNumbers(env: NodeJS.ProcessEnv = process.env): RunNumbers {
  const limit = requiredNumber(env, "ARENA_LIMIT_USD");
  if (limit <= 0) throw new Error(`Arena requires ARENA_LIMIT_USD to be a positive number of dollars, got ${env.ARENA_LIMIT_USD}`); // not-model-facing: invalid operator configuration.
  return {
    limitUsd: limit,
    streamIdleS: requiredNumber(env, "ARENA_STREAM_IDLE_S"),
    outageLimitMs: requiredNumber(env, "ARENA_OUTAGE_LIMIT_MS"),
    retryBaseMs: requiredNumber(env, "ARENA_RETRY_BASE_MS"),
  };
}

/** The cost Pi reported for one call; a missing or invalid figure counts as zero. */
export function callCost(usage: { cost?: { total?: number } } | undefined): number {
  const total = usage?.cost?.total;
  return typeof total === "number" && Number.isFinite(total) && total > 0 ? total : 0;
}

/** A model's `peak` block from models.yaml (ARENA_MODELS_JSON): a multiplier on weekdays in UTC windows. */
export type PeakPricing = { multiplier: number; weekdays: string[]; utc: string[] };
const WEEKDAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]; // Date.getUTCDay() order

function clockMinutes(clock: string): number {
  const [hours, minutes] = clock.split(":").map(Number);
  return hours * 60 + minutes;
}

/** True when a call at `when` (UTC) bills at peak. Mirrors arena/models.py in_peak. */
export function inPeak(peak: PeakPricing | undefined, when: Date): boolean {
  if (!peak || !peak.weekdays.includes(WEEKDAYS[when.getUTCDay()])) return false;
  const minute = when.getUTCHours() * 60 + when.getUTCMinutes();
  return peak.utc.some(window => {
    const [start, end] = window.split("-");
    return clockMinutes(start) <= minute && minute < clockMinutes(end);
  });
}

/** The usage with every cost component scaled by the peak multiplier when the call was sent at peak. */
export function peakPriced<U extends { cost?: Record<string, number> }>(
  usage: U | undefined, peak: PeakPricing | undefined, when: Date,
): { usage: U | undefined; multiplier: number } {
  const multiplier = peak && inPeak(peak, when) ? peak.multiplier : 1;
  if (multiplier === 1 || !usage?.cost) return { usage, multiplier };
  const cost = Object.fromEntries(Object.entries(usage.cost).map(([key, value]) => [key, value * multiplier]));
  return { usage: { ...usage, cost }, multiplier };
}

export function limitReached(spentUsd: number, limit: number): boolean {
  return spentUsd >= limit;
}

/** Dollars at three decimals, a fourth only when the cost needs it. */
function callUsd(usd: number): string {
  const text = usd.toFixed(4);
  return text.endsWith("0") ? text.slice(0, -1) : text;
}

/** One factual footer line: spend against the limit and, once this actor has a settled call, that call's actual
 *  cost (`null` = its usage was unknown). No advice. */
export async function spendFooter(spentUsd: number, limit: number, lastCallUsd?: number | null): Promise<string> {
  const left = limit > 0 ? Math.max(0, Math.round(100 * (1 - spentUsd / limit))) : 0;
  const line = await render("messages/footer", { spent: spentUsd.toFixed(2), limit: limit.toFixed(2), left });
  if (lastCallUsd === undefined) return line;
  const last = lastCallUsd === null
    ? await render("messages/footer_last.unknown", {})
    : await render("messages/footer_last.cost", { cost: callUsd(lastCallUsd) });
  return line + last;
}

// Cache hit rate in the provider-standard sense: cache_read over every prompt token
// (input + cache_read + cache_write).
export function cacheHitPct(usage: { input?: number; cacheRead?: number; cacheWrite?: number }): number | null {
  const read = usage.cacheRead ?? 0;
  const prompt = (usage.input ?? 0) + read + (usage.cacheWrite ?? 0);
  return prompt ? 100 * read / prompt : null;
}

// After warm-up, a request that wrote more cache than it read, or paid more than this for uncached input,
// means the stable prefix was not reused.
export const CACHE_WARMUP_REQUESTS = 2;
export const UNCACHED_INPUT_ALARM_USD = 0.03;
export function cacheAlarm(usage: { cacheRead?: number; cacheWrite?: number }, settledRequests: number, inputUsd: number):
    { request: number; read: number; write: number; input_usd: number; reason: string } | undefined {
  const read = usage.cacheRead ?? 0, write = usage.cacheWrite ?? 0;
  if (settledRequests <= CACHE_WARMUP_REQUESTS) return undefined;
  const alarm = { request: settledRequests, read, write, input_usd: inputUsd };
  if (write > read) return { ...alarm, reason: "cache_write_over_read" };
  return inputUsd > UNCACHED_INPUT_ALARM_USD ? { ...alarm, reason: "uncached_input" } : undefined;
}
