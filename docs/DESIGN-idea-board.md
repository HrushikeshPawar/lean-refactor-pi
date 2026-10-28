# Idea board (replaces the step-edit idea log)

Status: proposed 2026-10-28, owner review pending. Evidence: runs/pi-budget/reh1-* against v9-sol-ski-01 / v9-sol-em-01.

## Why

The idea log (aa55201a, 8082aa62) records *edits*: one row per graph edge, keyed by a tactic-word signature on one step.
In reh1 that failed in four ways:

- Whole-proof drafts have no signature (`sig is None`), so structural attempts never became lines; one compile with three sibling drafts counted as three failures and produced a false dead end.
- Every role got the same push stream, so trunk tweaks pulled structure islands back to the trunk.
- A hypothesis with no compiled attempt never appeared in Sol's digest.
- Nothing replaced the plan tool's standing rule "keep one whole-proof reshape step and one merge step open".

The plan tool had intent but no measurement; the log had measurement but no intent. The board has both: the **idea** is the unit, and attempts are its evidence.

## Who keeps the books

Split: the model **names**, the harness **counts**. The model never makes a call for bookkeeping. It adds a few words to calls it already makes. The harness derives everything else with deterministic rules.

| data | given by | on which call | if missing |
|---|---|---|---|
| idea of an attempt | model: `idea` = an existing id (`I3`) or a new short label | `compile` (call level, or per draft), `scratch` | a worker gets its job's idea; Sol gets its last idea; a new Sol draft with no label gets `I<n> (unlabelled)` and Sol's view shows "label your compiles" |
| idea of a job | the delegation itself: `task` is the label, `scope`/`objective` give kind and measure, `expect` gives the target | `delegate` (already made) | none, delegate already requires a task |
| change of direction for a running job | model: `idea` on the message (`new: <label>` or an id) | `delegate` with `job_id` (already made) | same idea as before |
| idea dropped | the existing call: `cancel` parks the job's idea | `cancel` (already made) | none |
| kind (structure / step / tighten / merge) | harness, from the call's shape: whole drafts are structure, splice/fill/steps are step, a trim job is tighten, a merge job or merge arg is merge | none | none |
| attempts, best, score on its measure, status, gaps, dead ends | harness, from the ledger and evaluations | none | none |

Rules for the harness:

- Every recorded attempt (direct, inside `run`, scratch promotion or probe, rejected call) gets exactly one idea id before it is written. There is no code path that writes an attempt without one.
- An unknown id is treated as a new label, never rejected, so a typo costs no call.
- The model never writes a status, a verdict, a relay or a summary. The harness owns all of them.
- Cost to the model: about 3 to 6 words per compile. No extra tool calls.

## Model

An **idea** (I1, I2, ...):

| field | meaning |
|---|---|
| `id`, `kind` | `structure` (whole-proof shape), `step` (one step range), `tighten` (trim on the best), `merge` |
| `label` | short neutral label: Sol's `move`, or the delegation's mission line; never a technique name chosen by the harness |
| `target` | whole proof, step range on a node, or node set (merge) |
| `owner` | `sol` or a job id; a hypothesis H id maps 1:1 to an idea |
| `status` | `proposed` -> `trying` -> `promising` -> `in_best` / `refuted` / `parked` |
| `best` | best node for this idea, its score on the idea's own measure (tokens, heartbeats, or proxy) |
| `attempts` | count of compile *calls* (sibling drafts in one call count once), last attempt time |
| `evidence` | the existing per-edge rows (kept as the measurement layer) |

Every attempt attaches to exactly one idea: a worker's attempt to its job's idea; Sol's compile to the idea named by its `move`, or a new idea; scratch promotions and probes, compiles inside `run`, and rejected calls (with their rejection) all count.

Status rules (thresholds in agent-text/numbers.yaml):

- `refuted` only after N measured attempt calls without a gain on the idea's own measure.
- `promising` when its best beats its own previous best or is within M points of the run best on its measure.
- `in_best` when the run best's lineage contains its node.
- Dead ends are idea-level. Tactic-signature dead ends remain only for `step` and `tighten` ideas.
- An idea with no attempt after T minutes shows as "no attempt yet, T min".

## Views (what each actor sees)

One board, one view per role; each view shows only what changed since the actor last saw it.

| actor | view |
|---|---|
| Sol | **Portfolio**: each structure idea with its best and status. **Gaps**: no open structure idea besides the trunk; an idea with no attempt; an island stalled; two closed families not merged. Costliest untried steps of the best; refuted ideas. |
| trim | Newest best; what others tried on its steps, so it does not repeat them. |
| merge | Closed nodes from different ideas and which steps each closes most cheaply. |
| token / heartbeat island | Its own idea's best compared with the trunk on its measure; labels of structures already covered, so it moves away from them; techniques only when they apply to its own structure. |
| family island | Existing family labels, so it does not duplicate one; its own attempts. |

The `ideas` tool returns the actor's full view on demand, plus a lookup of one idea or one step.

Gaps: inform first, then act (owner decision 2026-10-28, option C).

- The board tells Sol about a gap: no open structure idea besides the trunk, or two closed families not merged.
- If Sol has not answered the gap within `gap_sol_turns` (5) of its own model requests after the line was shown, the harness acts itself. Sol answers by delegating a structure idea or a merge, or by compiling a new structure idea of its own.
- For a structure gap, the harness starts a family island whose mission is "a structure different from: <labels already tried>", built from the agents' own labels with no harness technique words. For a merge gap, it starts the merge job as it does today.
- The new job takes a free normal slot, or the next slot an island frees. It never cancels a running job.
- Sol is told the job started and can message or cancel it, like the merge job.
- The harness never rejects compiles and never writes proof content.

## Delivery

- A line counts as delivered only when it is in a reply the model reads. For `run`, that is the outer `run` result, appended after the snippet output and outside the output cap.
- Lines over the per-turn cap stay queued for the next turn; they are never marked sent unseen.
- A read error in the board is logged to events.jsonl, never swallowed.

## Text

All agent-facing wording lives in agent-text/ (replies/ideas.yaml, packet/team.md, packet/worker.md). Routes are named by graph position and the agent's own labels, never by technique (no induction/lemma/recursion).
