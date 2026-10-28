# OpenCode v2 worker backend

Question. Can harness workers run inside OpenCode v2, whose free DeepSeek model only works there, while the arena tools stay ours over MCP and workers stay as isolated as Pi workers?

Setup. Three notes. `opencode-v2-vs-pi.md` (2026-10-16) is a docs-level comparison; it measures nothing. `PLAN-opencode-v2-mcp.md` (2026-10-23) maps each Pi isolation flag to an OpenCode control and lists phases P0 to P4. `opencode-v2-p0.md` (2026-10-23, opencode v2.0.24) is the P0 verification: config isolation through HOME and XDG dirs, a deny-all agent with MCP only, `opencode serve` session API, and a canary leak test. No arena code was built.

Result. Config isolation, agent permissions and the serve API (create session, prompt, interrupt, token and cost fields) were verified live. The free model returned 403 FreeTierError until a Console credential was imported, and the earlier silent hang came from the free-tier quota (429 after about 40 calls); denying the `read` tool also triggers the 403. The canary run leaked nothing (CANARY-PARENT-7731 never appeared; `external_directory` denied reads outside cwd). MCP tools appear only through Code Mode, so the `execute` tool has to stay allowed, and its surface is unaudited. Steer on a live generation and the event stream were not exercised.

Verdict. Not adopted. The vs-Pi note recommends testing the free model through Pi's compatible-provider config first, and the P0 findings add a quota limit, a read-tool requirement and an unaudited Code Mode surface. The plan stops after P0; free models are experiment-only, and the closed-track final uses OpenRouter at list price.
