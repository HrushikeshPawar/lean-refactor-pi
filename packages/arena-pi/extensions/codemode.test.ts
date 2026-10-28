import assert from "node:assert/strict";
import { createServer } from "node:net";
import type { AddressInfo } from "node:net";
import test from "node:test";
import { runSnippet, type CodeCall, type CodeLimits, type CodeTexts } from "./codemode.ts";

const limits: CodeLimits = { maxCalls: 24, parallel: 3, seconds: 5, outputChars: 8000, graceSeconds: 0 };
const texts: CodeTexts = {
  callCap: "CAP",
  timeout: "TIMEOUT",
  scriptError: message => `ERROR ${message}`,
  outputCut: "[CUT]",
  calls: (count, tools) => `CALLS ${count} ${tools}`,
  callLine: (index, tool, ok, id) => `LINE ${index} ${tool} ${ok ? "ok" : "failed"}${id ? ` ${id}` : ""}`,
  lateCount: count => `LATE ${count}`,
  neverRan: calls => `NEVER ${calls}`,
  stillRunning: calls => `RUNNING ${calls}`,
};
const reply = (text: string) => ({ ok: true, text, details: { text } });
const sleep = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));

test("a loop with Promise.all gives unique call indexes and holds the parallel cap", async () => {
  let inFlight = 0;
  let peak = 0;
  const seen: Array<{ index: number; tool: string }> = [];
  const call: CodeCall = async (tool, args, index) => {
    seen.push({ index, tool });
    inFlight += 1;
    peak = Math.max(peak, inFlight);
    await sleep(5);
    inFlight -= 1;
    return reply(`${tool}:${JSON.stringify(args)}`);
  };
  const code = `
    const results = await Promise.all([1, 2, 3, 4, 5, 6].map(n => tools.compile({ draft: n })));
    print("first", results[0].text);
    return results.map(result => result.ok).length;`;
  const outcome = await runSnippet(code, call, limits, texts);
  assert.equal(outcome.isError, false);
  assert.deepEqual(seen.map(item => item.index).sort((a, b) => a - b), [1, 2, 3, 4, 5, 6]);
  assert.equal(new Set(seen.map(item => item.index)).size, 6);
  assert.ok(peak <= limits.parallel, `peak ${peak}`);
  assert.equal(peak, limits.parallel);
  assert.match(outcome.text, /^first compile:\{"draft":1\}\n6\nCALLS 6 compile$/);
  assert.deepEqual(outcome.calls.map(item => item.index), [1, 2, 3, 4, 5, 6]);
});

test("the call after the cap throws the cap text", async () => {
  const call: CodeCall = async () => reply("ok");
  const code = `
    for (let n = 0; n < 3; n++) await tools.goal({ n });
    return "done";`;
  const outcome = await runSnippet(code, call, { ...limits, maxCalls: 2 }, texts);
  assert.equal(outcome.isError, true);
  assert.equal(outcome.text, "ERROR CAP");
  assert.equal(outcome.calls.length, 2);
});

test("output longer than outputChars is cut with the cut text", async () => {
  const outcome = await runSnippet(`print("x".repeat(100)); return "y".repeat(100);`, async () => reply(""),
    { ...limits, outputChars: 50 }, texts);
  assert.equal(outcome.isError, false);
  const full = ["x".repeat(100), JSON.stringify("y".repeat(100)), "CALLS 0 "].join("\n");
  assert.equal(outcome.text, `${full.slice(0, 50)}[CUT]`);
});

test("thrown and syntax errors give the script error text with printed output before it", async () => {
  const thrown = await runSnippet(`print("before"); throw new Error("boom");`, async () => reply(""), limits, texts);
  assert.deepEqual([thrown.isError, thrown.text], [true, "before\nERROR boom"]);
  const rejected = await runSnippet(`await Promise.reject(new TypeError("async boom"));`, async () => reply(""), limits, texts);
  assert.deepEqual([rejected.isError, rejected.text], [true, "ERROR async boom"]);
  const syntax = await runSnippet(`return (;`, async () => reply(""), limits, texts);
  assert.equal(syntax.isError, true);
  assert.match(syntax.text, /^ERROR /);
  assert.doesNotMatch(syntax.text, /\n\s+at /);
});

test("the wall limit returns without waiting for an in-flight call, which finishes on its own", async () => {
  let finished = false;
  const call: CodeCall = async () => { await sleep(1000); finished = true; return reply("filed"); };
  const code = `print("started"); await tools.compile({}); return "never";`;
  const started = Date.now();
  const outcome = await runSnippet(code, call, { ...limits, seconds: 0.5 }, texts);
  assert.ok(Date.now() - started < 900);
  assert.equal(outcome.isError, false);
  assert.equal(outcome.text, "started\nTIMEOUT\nCALLS 1 compile");
  assert.equal(finished, false);
  await sleep(1200);
  assert.equal(finished, true);
});

test("a snippet blocked after an await is stopped by the wall limit", async () => {
  const started = Date.now();
  const outcome = await runSnippet(`await tools.read({}); while (true) {}`, async () => reply("read"),
    { ...limits, seconds: 0.5 }, texts);
  assert.ok(Date.now() - started < 2000);
  assert.equal(outcome.isError, false);
  assert.equal(outcome.text, "TIMEOUT\nCALLS 1 read");
});

test("after the wall limit a queued call never reaches call", async () => {
  const seen: number[] = [];
  const call: CodeCall = async (_tool, _args, index) => { seen.push(index); await sleep(400); return reply("slow"); };
  const code = `await Promise.all([tools.compile({ n: 1 }), tools.compile({ n: 2 })]); return "never";`;
  const outcome = await runSnippet(code, call, { ...limits, parallel: 1, seconds: 0.3 }, texts);
  assert.match(outcome.text, /^TIMEOUT\nCALLS /);
  await sleep(600);
  assert.deepEqual(seen, [1]);
});

test("the outer signal stops the run the same way", async () => {
  const controller = new AbortController();
  setTimeout(() => controller.abort(), 300);
  const call: CodeCall = async () => { await sleep(1000); return reply("late"); };
  const outcome = await runSnippet(`await tools.read({}); return 1;`, call, limits, texts, controller.signal);
  assert.equal(outcome.text, "TIMEOUT\nCALLS 1 read");
});

test("a snippet can require Node built-ins and use a regex", async () => {
  const code = `
    const util = require("node:util");
    const { createHash } = require("node:crypto");
    return [util.format("%s-%d", "a", 2), "x1y22".replace(/\\d+/g, n => "<" + n + ">"), createHash("sha1").update("a").digest("hex").length];`;
  const outcome = await runSnippet(code, async () => reply(""), limits, texts);
  assert.equal(outcome.text, `["a-2","x<1>y<22>",40]\nCALLS 0 `);
});

test("the program cannot read a file", async () => {
  const outcome = await runSnippet(`return require("node:fs").readFileSync("/etc/hostname", "utf8");`, async () => reply(""), limits, texts);
  assert.equal(outcome.isError, true);
  assert.match(outcome.text, /ERR_ACCESS_DENIED|Access to this API has been restricted/);
});

test("the program cannot reach the network", async () => {
  const server = createServer(socket => socket.destroy());
  await new Promise<void>(resolve => server.listen(0, "127.0.0.1", resolve));
  let connections = 0;
  server.on("connection", () => { connections += 1; });
  const { port } = server.address() as AddressInfo;
  const reaches = [
    `await fetch("http://127.0.0.1:${port}")`,
    `await new Promise((resolve, reject) => { const s = require("node:net").connect(${port}, "127.0.0.1"); s.on("connect", resolve); s.on("error", reject); })`,
    `await require("node:dns").promises.lookup("example.com")`,
  ];
  try {
    for (const reach of reaches) {
      const outcome = await runSnippet(`${reach};\nreturn "open";`, async () => reply(""), limits, texts);
      assert.equal(outcome.isError, true, reach);
      assert.doesNotMatch(outcome.text, /open/);
    }
    assert.equal(connections, 0);
  } finally {
    server.close();
  }
});

test("the program cannot start a process", async () => {
  const outcome = await runSnippet(`require("node:child_process").execSync("true"); return "open";`, async () => reply(""), limits, texts);
  assert.equal(outcome.isError, true);
  assert.doesNotMatch(outcome.text, /open/);
});

test("the program's environment holds no key-like variable", async () => {
  process.env.ARENA_TEST_API_KEY = "secret";
  try {
    const outcome = await runSnippet(`return Object.keys(process.env).filter(name => /KEY|TOKEN|SECRET/i.test(name));`, async () => reply(""), limits, texts);
    assert.equal(outcome.text, `[]\nCALLS 0 `);
  } finally {
    delete process.env.ARENA_TEST_API_KEY;
  }
});

test("a synchronous infinite loop is killed by the wall limit", async () => {
  const started = Date.now();
  const outcome = await runSnippet(`while (true) {}`, async () => reply(""), { ...limits, seconds: 0.5 }, texts);
  assert.ok(Date.now() - started < 2000);
  assert.equal(outcome.isError, false);
  assert.equal(outcome.text, "TIMEOUT\nCALLS 0 ");
});

test("every inner call has a footer line with its node or attempt id, outside the output cap", async () => {
  const call: CodeCall = async (tool, _args, index) => index === 1
    ? { ok: true, text: "", details: { node: "n4" } }
    : { ok: false, text: "", details: { items: [{ attempt_id: "a9" }] } };
  const outcome = await runSnippet(`await tools.compile({}); await tools.read({}); await tools.goal({}); print("x".repeat(100));`, call,
    { ...limits, outputChars: 10 }, texts);
  assert.deepEqual(outcome.footer, ["LINE 1 compile ok n4", "LINE 2 read failed a9", "LINE 3 goal failed a9"]);
});

test("a stop waits the grace for in-flight calls and reports late and never-run calls", async () => {
  const call: CodeCall = async (_tool, _args, index) => { await sleep(900); return { ok: true, text: "", details: { node: `n${index}` } }; };
  const code = `await Promise.all([tools.compile({}), tools.compile({})]); return "never";`;
  const outcome = await runSnippet(code, call, { ...limits, parallel: 1, seconds: 0.6, graceSeconds: 3 }, texts);
  assert.equal(outcome.text, "TIMEOUT\nCALLS 2 compile");
  assert.deepEqual(outcome.footer, ["LINE 1 compile ok n1", "LATE 1", "NEVER compile #2"]);
});
