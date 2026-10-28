// Pi extension: Langfuse tracing. Reads ~/.pi/agent/langfuse.json into the LANGFUSE_* environment, then loads the
// patched @langfuse/pi-observability-plugin (see ../arena_langfuse/plugin.py) as this extension.
import { readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const PLUGIN = join(homedir(), ".pi/agent/npm/node_modules/@langfuse/pi-observability-plugin/src/index.ts");

function configure(): void {
  const path = join(homedir(), ".pi", "agent", "langfuse.json");
  let config: { publicKey: string; secretKey: string; baseUrl: string };
  try {
    config = JSON.parse(readFileSync(path, "utf8"));
  } catch (error) {
    throw new Error(`Langfuse config at ${path} is unusable (${(error as Error).name})`);
  }
  const host = String(config.baseUrl).replace(/\/+$/, "");
  Object.assign(process.env, {
    LANGFUSE_PUBLIC_KEY: String(config.publicKey),
    LANGFUSE_SECRET_KEY: String(config.secretKey),
    LANGFUSE_HOST: host,
    LANGFUSE_BASE_URL: host,
    PI_LANGFUSE_MAX_CHARS: "100000000",
    LANGFUSE_TIMEOUT: "60",
  });
}

export default async function (pi: ExtensionAPI): Promise<void> {
  configure();
  const plugin = await import(pathToFileURL(PLUGIN).href);
  await plugin.default(pi);
}
