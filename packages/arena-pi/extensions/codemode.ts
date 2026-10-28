import { spawn } from "node:child_process";

export type CallResult = { ok: boolean; text: string; details: unknown };
export type CodeLimits = { maxCalls: number; parallel: number; seconds: number; syncMs: number; outputChars: number };
export type CodeTexts = {
  callCap: string;
  timeout: string;
  scriptError: (message: string) => string;
  outputCut: string;
  calls: (count: number, tools: string) => string;
};
export type CodeCall = (tool: string, args: unknown, index: number) => Promise<CallResult>;
export type CodeOutcome = { isError: boolean; text: string; calls: Array<{ index: number; tool: string }> };

type ChildMessage =
  | { type: "print"; text: string }
  | { type: "call"; index: number; tool: string; args: unknown }
  | { type: "done"; json?: string }
  | { type: "fail"; message: string };

const TOOL_NAMES = ["compile", "goal", "search", "read", "scratch"];
const SECRET_ENV = /KEY|TOKEN|SECRET|PASSW|AUTH|CRED|LANGFUSE/i;

// The snippet runs in a child Node with the permission model on and nothing allowed (no files, processes, network
// or workers), so the five tools are its only reach even if it climbs out of the vm context, and code blocked after
// an await cannot stall the host. The first message carries the setup; every tool call is sent to the host,
// which answers with the reply.
const CHILD_SOURCE = `
const vm = require("node:vm");
process.once("message", ({ source, tools, maxCalls, syncMs, callCap }) => {
const messageOf = (error) => error && typeof error === "object" && "message" in error ? String(error.message) : String(error);
const fail = (error) => process.send({ type: "fail", message: messageOf(error) });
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
const context = vm.createContext({
  tools: Object.fromEntries(tools.map((tool) => [tool, (args) => invoke(tool, args)])),
  print: (...values) => process.send({ type: "print", text: values.map((value) => typeof value === "string" ? value : JSON.stringify(value)).join(" ") }),
});
let promise;
try {
  promise = new vm.Script(source, { filename: "snippet.js" }).runInContext(context, { timeout: syncMs });
} catch (error) {
  fail(error);
}
if (promise) promise.then((value) => {
  let json;
  try {
    json = JSON.stringify(value);
  } catch (error) {
    return fail(error);
  }
  process.send({ type: "done", json });
}, fail);
});
`;

// --code-open: the program is plain Node inside the run's sandbox (see arena/code_open.py), with require, the shell,
// files and the network; the same messages carry tool calls, prints (console.log too) and the outcome.
const OPEN_SOURCE = `
process.once("message", ({ source, tools }) => {
  const messageOf = (error) => error && typeof error === "object" && "message" in error ? String(error.message) : String(error);
  // The program ends with its outcome; the host also kills its process group when it returns.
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
  const call = (tool, args) => new Promise((resolve) => {
    const index = ++count;
    pending.set(index, resolve);
    process.send({ type: "call", index, tool, args });
  });
  const AsyncFunction = (async () => {}).constructor;
  let program;
  try {
    program = new AsyncFunction("tools", "print", "require", source);
  } catch (error) {
    return fail(error);
  }
  program(Object.fromEntries(tools.map((tool) => [tool, (args) => call(tool, args)])), print, require).then((value) => {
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

function messageOf(error: unknown): string {
  return error && typeof error === "object" && "message" in error ? String(error.message) : String(error);
}

/** Runs one snippet (the body of an async function) with the harness tools bound as `tools`, and `print`. */
export async function runSnippet(code: string, call: CodeCall, limits: CodeLimits, texts: CodeTexts,
  signal?: AbortSignal, sandbox?: string[]): Promise<CodeOutcome> {
  const printed: string[] = [];
  const calls: Array<{ index: number; tool: string }> = [];
  const queue: Array<() => void> = [];
  let running = 0;
  let stopped = false;
  const admit = () => running < limits.parallel ? (running++, Promise.resolve()) : new Promise<void>(resolve => queue.push(resolve));
  const leave = () => { const next = queue.shift(); if (next) next(); else running--; };
  // Once the run has stopped, a call (queued or new) never reaches `call`; in-flight calls finish on their own.
  const stoppedReply: CallResult = { ok: false, text: texts.timeout, details: null };
  const runCall = async (tool: string, args: unknown, index: number): Promise<CallResult> => {
    await admit();
    try {
      return stopped ? stoppedReply : await call(tool, args, index);
    } catch (error) {
      return { ok: false, text: messageOf(error), details: null };
    } finally {
      leave();
    }
  };

  let settle: (outcome: { json?: string; error?: string }) => void = () => {};
  const settled = new Promise<{ json?: string; error?: string }>(resolve => { settle = resolve; });
  const [command, ...prefix] = sandbox ?? [process.execPath, "--permission"];
  // An open program inherits the environment without anything key-like.
  const env = sandbox ? Object.fromEntries(Object.entries(process.env).filter(([name]) => !SECRET_ENV.test(name))) : process.env;
  const child = spawn(command, [...prefix, "-e", sandbox ? OPEN_SOURCE : CHILD_SOURCE], { stdio: ["ignore", "ignore", "pipe", "ipc"], env, detached: Boolean(sandbox) });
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
  child.send({ source: sandbox ? code : `(async () => {\n${code}\n})()`, tools: TOOL_NAMES, maxCalls: limits.maxCalls,
    syncMs: limits.syncMs, callCap: texts.callCap });

  const names = () => [...new Set(calls.map(item => item.tool))].join(", ");
  const finish = (lines: string[], isError: boolean): CodeOutcome => {
    const text = lines.join("\n");
    return { isError, text: text.length > limits.outputChars ? text.slice(0, limits.outputChars) + texts.outputCut : text,
      calls: calls.slice() };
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
    if (outcome === "timeout") return finish([...printed, texts.timeout, texts.calls(calls.length, names())], false);
    if (outcome.error !== undefined) return finish([...printed, texts.scriptError(outcome.error)], true);
    const lines = [...printed];
    if (outcome.json !== undefined) lines.push(outcome.json);
    lines.push(texts.calls(calls.length, names()));
    return finish(lines, false);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", halt);
    if (sandbox && child.pid) { try { process.kill(-child.pid, "SIGKILL"); } catch {} } else child.kill("SIGKILL");
  }
}
