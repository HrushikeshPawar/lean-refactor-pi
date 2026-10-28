# Launching the stock-Codex out-of-the-box experiment

Stock Codex CLI 0.163 (gpt-6.1-sol main agent, gpt-6-luna subagents via the built-in multi-agent feature, lean-lsp-mcp
0.31.0 as the only extra tool, plus a read-only `score` command) in a bwrap sandbox. Run from the repo root.

## Test 1: from scratch

    uv run python experiments/codex-oob/launch.py run --theorem Cslib.SKI.parallelReduction_diamond --run-id oob-sol-ski-01

Other flags: `--limit-usd 2.5` (list-price cost stop), `--wall-min 120`, `--effort high` (model_reasoning_effort),
`--codex-sandbox danger-full-access` (default; Codex's own nested sandbox cannot create namespaces inside bwrap),
`--dry` (checks only, one tiny gpt-6-luna call).

## Detached

    setsid nohup uv run python experiments/codex-oob/launch.py run --theorem ... --run-id ID > runs/codex-oob/ID.launcher.log 2>&1 &

The launcher log (and the foreground output) shows progress every ~minute and a summary at the end.

## Outputs (runs/codex-oob/ID/)

prepared.json, prompt.md, bwrap-cmd.txt, codex-home/ (config.toml, agents/luna.toml, sessions/), codex-events.jsonl,
codex-stderr.log, cost.json (refreshed every 10 s), score-log.jsonl, stop.json, final.lean, final-score.json,
scratch/ (the agent's /work/scratch), score-server.log. The edited theorem file lives in the overlay upper dir named in
overlay-path.txt (under /tmp/claude-1000/codex-oob/ID/); best-so-far: `uv run python experiments/codex-oob/oob_score.py best --run-dir runs/codex-oob/ID`.

## Stopping

PIDs are in runs/codex-oob/ID/codex.pid and score-server.pid. Stop early with `kill -TERM -<codex pid>` (the codex
process group; the launcher then notices the exit, collects final.lean, scores it and stops the score server).
Kill the launcher itself only by its explicit PID, never by pattern.

The overlay work dir has mode 000 subdirs; to delete a finished overlay: `chmod 700 /tmp/claude-1000/codex-oob/ID/work/work`
then `rm -rf` the explicit path.
