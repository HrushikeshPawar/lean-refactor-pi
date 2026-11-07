# Method: a harness for Lean proof refactoring

The harness turns one benchmark row into one verified proof file in five stages. The models decide what to try; the harness does all measuring.

1. **Benchmark row.** Input: the theorem statement, the reference proof, and the list of Lean toolchains the proof must compile on.
2. **Lean measurement.** Before any model runs, Lean measures the row: the context (imports, opens, declarations used), the goal before each proof step, a per-line heartbeat profile of the reference proof, and the "floor" (the statement closed with `sorry`).
3. **Packet.** The measurements become one text packet of at most 40k characters: the scoring rule with this row's numbers, the reference proof with a token and heartbeat price per step, goals, and ranked importable declarations. A SQLite search index over the Lean library (one file per project and Lean version) backs a `search` tool. Strategy cards (27 general rewrite moves) are also available.
4. **arena run (one child process per row).** The packet is the first message to the orchestrator model, **Sol**. Sol delegates jobs to **4 DeepSeek worker slots plus 1 merge slot**. Job kinds: trim, token island, heartbeat island, family island, proof, step, merge. Every job writes candidate proofs as nodes into a **shared candidate graph** (nodes, parents, idea board). All actors compile through one **shared Lean service**, which compiles on the measurement toolchain and checks every new best on all toolchains in the background (only a "portable best" counts). A **spend ledger** adds the actual cost after every model call to one total and stops the run at the limit; agents see no stop option until the last 10% of budget.
5. **Submit.** Each run writes `result.json`. `arena submit` applies a static gate (exact statement, organizer proof filter, no `sorry`), then a cold compile on every toolchain, and writes `proofs.jsonl`.

## Drawing rules (must follow)
- Plain labeled boxes and simple flat icons only (document, database cylinder, gear). No robots, brains, crowns, faces or mascots.
- Every label appears exactly once. No placeholder text, no "...", no style notes or instructions rendered inside the image.
- Stage 2 is "Lean measurement": Lean compiles and profiles the reference proof (it is not static inspection).
- The arrow from the Packet into Sol is labeled "first message".
- The SQLite search index and the strategy cards are tools the agents query during the run: connect them to the arena run, not to the packet.
- Sol and every worker compile through the Shared Lean service. The spend ledger is inside the arena run.
- Use the exact names: Sol, DeepSeek workers (4 slots + 1 merge slot), Shared candidate graph, Shared Lean service, Spend ledger, result.json, arena submit, proofs.jsonl.
