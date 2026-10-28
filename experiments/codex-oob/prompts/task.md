# Task: shorten one Lean proof

You are working in a Lean 4 package at /work/project (read and explore all of it, including its dependencies). Your target is the proof of `{theorem}` in `{file}`:

```lean
{statement}
```

Goal: make the proof of this one theorem as short as possible in proof tokens and as cheap as possible in heartbeats, while it still compiles {goal_versions}.

Rules:
- Do not change the statement or anything before the proof.
- No `sorry`, no new axioms.
- Helper lemmas are allowed only inside the proof (as `have`, `let rec` or `where`); new top-level declarations are rejected.

Tools:
- `lake env lean {file}` compiles the file on the version installed in this sandbox.
- A Lean language-server toolset (lean-lsp) is available as MCP tools.
{score_tool}
- Subagents running a smaller model (gpt-6-luna) are available if you want to delegate work.
- /work/scratch is yours for notes and files.
{extra_notes}
The final state of `{file}` is collected when your session ends, and it is scored with the full check. Leave the best compiling proof in that file.
