# agy (Antigravity CLI) for Lean proof-shortening swarm
Local: ~/.local/share/mise/installs/agy/latest/agy, v1.4.10. Config ~/.gemini/{antigravity-cli,config,policies,oauth_creds.json} (exists; logged in, smoke test passed).
Models (agy models): gemini-3.8-flash-{high,medium,low}, claude-sonnet-4-6, claude-opus-4-6-thinking, gpt-oss-120b-medium. No bare "gemini-3.8-flash"; pick effort suffix.
Flags: -p/--print PROMPT (arg; stdin ignored when -p), --output-format text|json|stream-json, --input-format stream-json, --json-schema, --print-timeout, --model, --effort, --mode accept-edits|auto|plan, --sandbox, --add-dir, --dangerously-skip-permissions, --settings '<json|file>', --conversation/-c, --log-file, --agent, --project. Subagents exist (changelog mentions them, /browser subagent); no explicit N-parallel manager flag found.
Smoke test (done, free): `agy --model gemini-3.8-flash-low --output-format json -p 'Reply with exactly: ok'` -> ok, 4s, ~6.9k input tokens (system prompt overhead).
Headless permissions: print mode cannot prompt; shell commands are auto-denied even with --mode accept-edits (+ --sandbox, + settings allow "command(echo *)" -- my rule syntax guess did not work). File edits not tested. Only known fix: --dangerously-skip-permissions (I did NOT run it: blocked by the harness classifier). Untested: whether --sandbox then confines writes to cwd; treat as unverified and check with an outside-write probe first. Rule syntax per error: permissions.allow entries like command(<target>); try e.g. "command(uv run arena-check *)" and "command(flock *)" in a settings file.
Quotas (antigravity.google/docs/plans): Ultra/Pro refresh every 5h plus weekly cap; other/free tiers weekly quota only. Complex tasks consume more. Headless shares the same quota as interactive; forum staff warn against rapid polling loops. Pro/Ultra may buy AI credit overages. No BYO key. Exact numbers not published; use `/usage` interactively.
Concurrency: no official doc found; sessions are keyed by conversation_id, so separate cwd per agent + separate processes should be isolated. Shared: ~/.gemini oauth + quota.

## Command (single agent)
cd /work/row_X && agy --model gemini-3.8-flash-high --sandbox --dangerously-skip-permissions --output-format json --print-timeout 30m -p "$(cat PROMPT.md)" > result.json
(Do not redirect run output to .log per repo rule; result.json is the machine-readable result, fine.)
## N in parallel
for each row: own dir /work/<row>/ (copy of statement.lean, proof.lean, PROMPT.md); `xargs -P N` or background jobs, one agy process per dir; no shared files. Start N<=4 given quota + 6.9k-token overhead per turn.
## Layout
PROMPT.md: goal shorten proof; files; compile only via
 `cd /mnt/SharedDrive/ActiveProjects/lean-refactor-pi && flock /tmp/claude-1000/lean-compile.lock uv run arena-check eval <row> /work/<row>/proof.lean`
token-counting rules inline; never touch other dirs; keep best passing version in best.lean; stop after K compiles. Lock serializes Lean (memory). Risk: the lock is held only during compile, so agents queue; set per-agent compile cap.
Caveat: --dangerously-skip-permissions lets agents run any shell command; scope by sandbox (unverified) and by running as a dedicated dir/container.
