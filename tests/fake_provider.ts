/** Offline Pi integration fixture. Never load this extension for a paid run.
 *
 * Scripted mode: ARENA_FAKE_SCRIPT points at a JSON array of steps. Each step is
 *   { text?, tool_calls?: [{ name, arguments }], usage?: { input, output, cacheRead, cacheWrite },
 *     error?: string, delay_ms?: number }
 * A step is consumed per provider request; once exhausted the model answers with plain text and stops.
 * ARENA_FAKE_LOG receives one JSON line per request: the full message transcript and thinking level.
 *
 * Wire mode: ARENA_FAKE_WIRE_URL points at a local HTTP server (tests/pi_support.py AnthropicWire).
 * The model is then served by Pi's real Anthropic Messages client, so the exact payload Pi builds
 * is what the server validates.
 */
import { appendFileSync, readFileSync } from "node:fs";
import { collapseSystemMessages, contentText, createAssistantMessageEventStream, getCurrentTools, getSystemMessageText }
  from "@earendil-works/pi-ai/compat";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

type Step = {
  text?: string;
  tool_calls?: Array<{ name: string; arguments: Record<string, unknown>; raw_arguments?: string }>;
  usage?: { input?: number; output?: number; cacheRead?: number; cacheWrite?: number };
  stop_reason?: "length";  // the response hit its output limit; Pi answers with compaction and a retry
  error?: string;
  delay_ms?: number;
};

// Fixture prices and limits come from models.yaml (via ARENA_MODELS_JSON), as Pi's real catalog must equal them.
const configured = JSON.parse(process.env.ARENA_MODELS_JSON ?? "{}");
// The fake serves the run's own model: its models.yaml name, Pi id and provider, so no clock-dependent entry is needed.
const modelName = process.env.ARENA_MODEL ?? "";
const modelId = process.env.ARENA_PI_MODEL_ID ?? modelName;
const providerName: string = configured.models[modelName]?.provider ?? configured.provider;
// The fake bills like Pi does: tokens times the configured price. Cost is what the run's spend rule reads.
const costOf = (usage: { input: number; output: number; cacheRead: number; cacheWrite: number }) => {
  const price = configured.models[modelName].price;
  const parts = { input: usage.input * price.input / 1e6, output: usage.output * price.output / 1e6,
    cacheRead: usage.cacheRead * price.cacheRead / 1e6, cacheWrite: usage.cacheWrite * price.cacheWrite / 1e6 };
  return { ...parts, total: parts.input + parts.output + parts.cacheRead + parts.cacheWrite };
};
const catalogModel = (id: string) => {
  const { price, contextWindow, maxTokens } = configured.models[id];
  return { cost: price, contextWindow, maxTokens };
};

/** The OpenAI chat body Pi's `openai-completions` client builds for a configured model (models.yaml compat:
 *  system role, `max_tokens`), so `before_provider_request` sees the real payload shape. Minimal: text only. */
function chatBody(modelId: string, messages: any[], maxTokens: number) {
  const chat: Array<Record<string, unknown>> = [];
  for (const message of collapseSystemMessages({ messages } as never).messages as any[]) {
    if (message.role === "system") {
      const text = getSystemMessageText(message);
      if (text.length > 0) chat.push({ role: "system", content: text });
    } else if (message.role === "user") {
      chat.push({ role: "user", content: typeof message.content === "string" ? message.content
        : message.content.filter((part: any) => part.type === "text" && part.text.length > 0)
          .map((part: any) => ({ type: "text", text: part.text })) });
    } else if (message.role === "assistant") {
      const text = message.content.filter((part: any) => part.type === "text" && part.text.trim().length > 0)
        .map((part: any) => part.text).join("");
      const calls = message.content.filter((part: any) => part.type === "toolCall").map((call: any) => (
        { id: call.id, type: "function", function: { name: call.name, arguments: JSON.stringify(call.arguments) } }));
      if (!text && !calls.length) continue;
      chat.push({ role: "assistant", content: text || null, ...(calls.length ? { tool_calls: calls } : {}) });
    } else if (message.role === "toolResult") {
      chat.push({ role: "tool", content: contentText(message.content) || "(no tool output)",
        tool_call_id: message.toolCallId });
    }
  }
  const tools = getCurrentTools(messages).map(tool => (
    { type: "function", function: { name: tool.name, description: tool.description, parameters: tool.parameters } }));
  return { model: modelId, messages: chat, stream: true, max_tokens: maxTokens, ...(tools.length ? { tools } : {}) };
}

export default function fakeProvider(pi: ExtensionAPI) {
  let request = 0;
  const script: Step[] = process.env.ARENA_FAKE_SCRIPT
    ? JSON.parse(readFileSync(process.env.ARENA_FAKE_SCRIPT, "utf8")) : [];
  const zeroCost = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: 0 };
  const pad = Number(process.env.ARENA_TRACE_PAD ?? "0");
  if (pad > 0) {
    pi.registerTool({
      name: "arena_trace_pad",
      label: "Arena trace pad",
      description: "Test-only pad used to prove a tool result longer than 20,000 characters is kept. Not an Arena product tool.",
      parameters: Type.Object({}),
      async execute() {
        return { content: [{ type: "text" as const, text: "P".repeat(pad) }], details: {} };
      },
    });
  }
  if (process.env.ARENA_FAKE_WIRE_URL) {
    pi.registerProvider(providerName, {
      api: "anthropic-messages", apiKey: "offline-test", baseUrl: process.env.ARENA_FAKE_WIRE_URL,
      models: [{ id: modelId, name: "Offline wire fixture", api: "anthropic-messages",
        baseUrl: process.env.ARENA_FAKE_WIRE_URL, reasoning: true, input: ["text"],
        compat: { allowEmptySignature: true },
        ...catalogModel(modelName) }],
    });
    return;
  }
  pi.registerProvider(providerName, {
    api: "openai-responses", apiKey: "offline-test", baseUrl: "http://127.0.0.1:0",
    models: [{ id: modelId, name: "Offline fixture", reasoning: true,
      input: ["text"], ...catalogModel(modelName) }],
    streamSimple(model, context, options) {
      const stream = createAssistantMessageEventStream();
      // Pi's own summarization requests (compaction) carry no system sections; they are answered
      // with plain text and do not consume a scripted step.
      const first = context.messages[0] as unknown as { sections?: Record<string, unknown> } | undefined;
      const summarizing = !first?.sections || Object.keys(first.sections).length === 0;
      const step: Step | undefined = summarizing ? { text: "Offline summary of the earlier turns." } : script[request];
      const index = summarizing ? -1 - request : request++;
      void (async () => {
        try {
          const input = [...context.messages];
          const padInput = Number(process.env.ARENA_FAKE_PAD_INPUT ?? "0");
          if (padInput > 0) input.push({ role: "user", content: "x".repeat(padInput) } as never);
          // Pi's compaction summaries do not go through extension hooks, so only agent requests are held to the ceiling.
          const raw = chatBody(model.id, input, options?.maxTokens ?? 128_000);
          const payload = (await options?.onPayload?.(raw)) ?? (summarizing ? raw : undefined);
          if (!payload || (!summarizing && Number((payload as { max_tokens?: number }).max_tokens) > 64_000)) {
            throw new Error("Arena did not enforce the fake provider output ceiling");
          }
          if (process.env.ARENA_FAKE_LOG) {
            const requestShape = { max_output_tokens: (payload as any)?.max_output_tokens ?? null,
              max_tokens: (payload as any)?.max_tokens ?? null,
              thinking: (payload as any)?.thinking ?? null,
              reasoning: (payload as any)?.reasoning ?? null };
            const definitions = new Map<string, unknown>();
            for (const message of context.messages as any[]) {
              for (const tool of message.toolsAdded ?? []) definitions.set(tool.name, tool);
            }
            for (const tool of context.tools ?? []) {
              definitions.set(tool.name, { name: tool.name, description: tool.description, parameters: tool.parameters });
            }
            appendFileSync(process.env.ARENA_FAKE_LOG, `${JSON.stringify({ index,
              thinking: options?.reasoning ?? null, tools: (context.tools ?? []).map(tool => tool.name),
              tool_definitions: [...definitions.values()],
              request_shape: requestShape, messages: context.messages })}\n`);
          }
          if (process.env.ARENA_FAKE_CRASH === "1") process.exit(23);
          if (process.env.ARENA_FAKE_ERROR === "1") throw new Error("Offline provider failure with unknown usage");
          // ARENA_FAKE_USAGE_LIMIT_AT=N: request N (0-based index) fails like a spent subscription window.
          if (process.env.ARENA_FAKE_USAGE_LIMIT_AT !== undefined && index === Number(process.env.ARENA_FAKE_USAGE_LIMIT_AT)) {
            throw new Error("You have hit your ChatGPT usage limit (offline fixture)");
          }
          if (step?.delay_ms) await new Promise(done => setTimeout(done, step.delay_ms));
          if (step?.error) {
            const billed = { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, ...step.usage };
            const usage = step.usage ? { ...billed, totalTokens: billed.input + billed.output + billed.cacheRead + billed.cacheWrite,
              cost: costOf(billed) } : { ...billed, totalTokens: 0, cost: zeroCost };
            stream.push({ type: "error", reason: "error", error: {
              role: "assistant", content: [], api: model.api, provider: model.provider, model: model.id,
              responseId: `fake-resp-${process.pid}-${index}`,
              usage, stopReason: "error", errorMessage: step.error, timestamp: Date.now() } });
            return;
          }
          const content: Array<Record<string, unknown>> = [];
          if (step?.text || !step?.tool_calls?.length) {
            content.push({ type: "text", text: step?.text ?? "Offline fixture response." });
          }
          (step?.tool_calls ?? []).forEach((call, number) => content.push({
            type: "toolCall", id: `fake-${index}-${number}`, name: call.name, arguments: call.arguments }));
          const usage = { input: 100, output: 10, cacheRead: 0, cacheWrite: 0, ...step?.usage };
          const message = { role: "assistant" as const, content: content as never, api: model.api,
            responseId: `fake-resp-${process.pid}-${index}`,  // lets a resumed run correlate session usage with requests
            provider: model.provider, model: model.id,
            usage: { ...usage, totalTokens: usage.input + usage.output + usage.cacheRead + usage.cacheWrite,
              cost: costOf(usage) },
            stopReason: step?.stop_reason ?? (step?.tool_calls?.length ? "toolUse" as const : "stop" as const),
            timestamp: Date.now() };
          stream.push({ type: "start", partial: { ...message, content: [] } });
          content.forEach((block, number) => {
            if (block.type === "text") {
              stream.push({ type: "text_start", contentIndex: number, partial: message });
              stream.push({ type: "text_end", contentIndex: number, content: String(block.text), partial: message });
            } else {
              stream.push({ type: "toolcall_start", contentIndex: number, partial: message });
              const call = step?.tool_calls?.[number];
              const rawArguments = call?.raw_arguments ?? JSON.stringify(call?.arguments ?? {});
              stream.push({ type: "toolcall_delta", contentIndex: number, delta: rawArguments,
                partial: message as never });
              stream.push({ type: "toolcall_end", contentIndex: number, toolCall: block as never, partial: message });
            }
          });
          stream.push({ type: "done", reason: message.stopReason, message });
        } catch (error) {
          stream.push({ type: "error", reason: "error", error: {
            role: "assistant", content: [], api: model.api, provider: model.provider, model: model.id,
            usage: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, totalTokens: 0, cost: zeroCost },
            stopReason: "error", errorMessage: String(error), timestamp: Date.now() } });
        } finally { stream.end(); }
      })();
      return stream;
    },
  });
}
