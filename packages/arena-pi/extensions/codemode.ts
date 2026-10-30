import { spawn } from "node:child_process";

export type CallResult = { ok: boolean; text: string; details: unknown };
export type CodeLimits = { maxCalls: number; parallel: number; seconds: number; outputChars: number; graceSeconds: number };
export type CodeTexts = {
  callCap: string;
  timeout: string;
  scriptError: (message: string) => string;
  outputCut: string;
  calls: (count: number, tools: string) => string;
  callLine: (index: number, tool: string, ok: boolean, id?: string) => string;
  lateCount: (count: number) => string;
  neverRan: (calls: string) => string;
  stillRunning: (calls: string) => string;
};
export type CodeCall = (tool: string, args: unknown, index: number) => Promise<CallResult>;
export type CodeOutcome = {
  isError: boolean; text: string; calls: Array<{ index: number; tool: string }>;
  /** One line per inner call (and the stop summary), kept outside the output cap so a quiet snippet cannot hide a result. */
  footer: string[];
};

type ChildMessage =
  | { type: "print"; text: string }
  | { type: "call"; index: number; tool: string; args: unknown }
  | { type: "done"; json?: string }
  | { type: "fail"; message: string };

const TOOL_NAMES = ["compile", "goal", "search", "read", "scratch", "diagnose"];
const SECRET_ENV = /KEY|TOKEN|SECRET|PASSW|AUTH|CRED/i;

// The snippet is a plain Node program (`tools`, `print`, `require`) in a child Node with the permission model on and
// nothing allowed: no files, processes, network or workers. The first message carries the program; every tool call
// is sent to the host, which answers with the reply. The host kills the child at the wall limit, so a blocked
// program cannot stall it.
const CHILD_SOURCE = `
process.once("message", ({ source, tools, maxCalls, callCap }) => {
  const messageOf = (error) => error && typeof error === "object" && "message" in error ? String(error.message) : String(error);
  // The program ends with its outcome; the host also kills the process when it returns.
  const end = (message) => process.send(message, () => process.exit(0));
  const fail = (error) => end({ type: "fail", message: messageOf(error) });
  const show = (value) => typeof value === "string" ? value : require("node:util").inspect(value, { depth: 4 });
  const print = (...values) => process.send({ type: "print", text: values.map(show).join(" ") });
  console.log = console.info = console.warn = console.error = print;
  let count = 0;
  const pending = new Map();
  process.on("message", (message) => {
    const resolve = pending.get(message.index);
    pending.delete(message.index);
    if (resolve) resolve(message.result);
  });
  const invoke = (tool, args) => {
    if (count >= maxCalls) throw new Error(callCap);
    const index = ++count;
    return new Promise((resolve) => {
      pending.set(index, resolve);
      process.send({ type: "call", index, tool, args });
    });
  };
  const AsyncFunction = (async () => {}).constructor;
  let program;
  try {
    program = new AsyncFunction("tools", "print", "require", source);
  } catch (error) {
    return fail(error);
  }
  program(Object.fromEntries(tools.map((tool) => [tool, (args) => invoke(tool, args)])), print, require).then((value) => {
    let json;
    try {
      json = value === undefined ? undefined : JSON.stringify(value);
    } catch (error) {
      json = show(value);
    }
    end({ type: "done", json });
  }, fail);
});
`;

/** The node or attempt id a reply names, from its top level or its first-level items. */
function idOf(details: unknown): string | undefined {
  const pick = (value: unknown): string | undefined => {
    if (!value || typeof value !== "object") return undefined;
    const record = value as Record<string, unknown>;
    for (const key of ["node", "attempt_id"]) if (typeof record[key] === "string" && record[key]) return record[key] as string;
    return undefined;
  };
  const found = pick(details);
  if (found) return found;
  const items = (details as { items?: unknown } | null)?.items;
  return Array.isArray(items) ? items.map(pick).find(Boolean) : undefined;
}

function messageOf(error: unknown): string {
  return error && typeof error === "object" && "message" in error ? String(error.message) : String(error);
}

/** Runs one snippet (the body of an async function) as a Node program with the harness tools bound as `tools`, plus `print` and `require`. */
export async function runSnippet(code: string, call: CodeCall, limits: CodeLimits, texts: CodeTexts,
  signal?: AbortSignal): Promise<CodeOutcome> {
  const printed: string[] = [];
  const calls: Array<{ index: number; tool: string }> = [];
  // Per call: "queued" until it reaches `call`, "running" while it is there, then "done" or "never" (stopped first).
  const state = new Map<number, { state: "queued" | "running" | "done" | "never"; ok?: boolean; id?: string; late?: boolean }>();
  const inflight = new Set<Promise<unknown>>();
  const queue: Array<() => void> = [];
  let running = 0;
  let stopped = false;
  const admit = () => running < limits.parallel ? (running++, Promise.resolve()) : new Promise<void>(resolve => queue.push(resolve));
  const leave = () => { const next = queue.shift(); if (next) next(); else running--; };
  // Once the run has stopped, a call (queued or new) never reaches `call`; in-flight calls finish on their own.
  const stoppedReply: CallResult = { ok: false, text: texts.timeout, details: null };
  const runCall = async (tool: string, args: unknown, index: number): Promise<CallResult> => {
    const entry: { state: "queued" | "running" | "done" | "never"; ok?: boolean; id?: string; late?: boolean } = { state: "queued" };
    state.set(index, entry);
    await admit();
    try {
      if (stopped) { entry.state = "never"; return stoppedReply; }
      entry.state = "running";
      const running = call(tool, args, index);
      inflight.add(running);
      let result: CallResult;
      try {
        result = await running;
      } catch (error) {
        result = { ok: false, text: messageOf(error), details: null };
      } finally {
        inflight.delete(running);
      }
      entry.state = "done";
      entry.ok = result.ok;
      entry.id = idOf(result.details);
      entry.late = stopped;
      return result;
    } finally {
      leave();
    }
  };

  let settle: (outcome: { json?: string; error?: string }) => void = () => {};
  const settled = new Promise<{ json?: string; error?: string }>(resolve => { settle = resolve; });
  // The program inherits the environment without anything key-like.
  const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => !SECRET_ENV.test(name)));
  const child = spawn(process.execPath, ["--permission", "-e", CHILD_SOURCE], { stdio: ["ignore", "ignore", "pipe", "ipc"], env });
  const errors: string[] = [];
  child.stderr!.on("data", (chunk: Buffer) => errors.push(chunk.toString("utf8")));
  child.on("message", (message: ChildMessage) => {
    if (message.type === "print") printed.push(message.text);
    else if (message.type === "call") {
      calls.push({ index: message.index, tool: message.tool });
      void runCall(message.tool, message.args, message.index)
        .then(result => { if (child.connected) child.send({ index: message.index, result }); });
    } else if (message.type === "done") settle({ json: message.json });
    else settle({ error: message.message });
  });
  child.on("error", error => settle({ error: messageOf(error) }));
  child.on("exit", () => settle({ error: errors.join("").trim().split("\n").at(-1) || "exit" }));
  child.send({ source: code, tools: TOOL_NAMES, maxCalls: limits.maxCalls, callCap: texts.callCap });

  const names = () => [...new Set(calls.map(item => item.tool))].join(", ");
  const label = (item: { index: number; tool: string }) => `${item.tool} #${item.index}`;
  const footerLines = (stopped: boolean): string[] => {
    const lines: string[] = [];
    for (const item of calls) {
      const entry = state.get(item.index);
      if (entry?.state === "done") lines.push(texts.callLine(item.index, item.tool, entry.ok === true, entry.id));
    }
    if (!stopped) return lines;
    const late = calls.filter(item => state.get(item.index)?.late).length;
    if (late) lines.push(texts.lateCount(late));
    const never = calls.filter(item => ["queued", "never"].includes(state.get(item.index)?.state ?? "")).map(label);
    if (never.length) lines.push(texts.neverRan(never.join(", ")));
    const running = calls.filter(item => state.get(item.index)?.state === "running").map(label);
    if (running.length) lines.push(texts.stillRunning(running.join(", ")));
    return lines;
  };
  const finish = (lines: string[], isError: boolean, stop = false): CodeOutcome => {
    const text = lines.join("\n");
    return { isError, text: text.length > limits.outputChars ? text.slice(0, limits.outputChars) + texts.outputCut : text,
      calls: calls.slice(), footer: footerLines(stop) };
  };

  let timer: ReturnType<typeof setTimeout> | undefined;
  let halt = () => {};
  const expired = new Promise<"timeout">(resolve => {
    halt = () => { stopped = true; resolve("timeout"); };
    timer = setTimeout(halt, limits.seconds * 1000);
    if (signal?.aborted) halt();
    signal?.addEventListener("abort", halt, { once: true });
  });
  try {
    const outcome = await Promise.race([settled, expired]);
    if (outcome === "timeout") {
      // Calls queued or not yet started are fixed as never run; calls in flight get a short grace to settle.
      for (const entry of state.values()) if (entry.state === "queued") entry.state = "never";
      child.kill("SIGKILL");
      if (inflight.size && limits.graceSeconds > 0) {
        let grace: ReturnType<typeof setTimeout> | undefined;
        await Promise.race([Promise.allSettled([...inflight]), new Promise(resolve => { grace = setTimeout(resolve, limits.graceSeconds * 1000); })]);
        clearTimeout(grace);
      }
      return finish([...printed, texts.timeout, texts.calls(calls.length, names())], false, true);
    }
    if (outcome.error !== undefined) return finish([...printed, texts.scriptError(outcome.error)], true);
    const lines = [...printed];
    if (outcome.json !== undefined) lines.push(outcome.json);
    lines.push(texts.calls(calls.length, names()));
    return finish(lines, false);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", halt);
    child.kill("SIGKILL");
  }
}
