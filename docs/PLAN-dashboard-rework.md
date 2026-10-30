# Dashboard rework: before and after (approved plan)

Extracted from the approved before-after mockup. Each section's final paragraph is the spec.

Dashboard rework: before and after
Dashboard rework: before and after
Run reh6-Cslib.SKI.parallelReduction_diamond-gpt-6.1-sol-r1. Left is today’s widget (real screenshot); right is a static mockup built from the same CSS and this run’s ideas.jsonl, ledger.jsonl, proofs and cost-ledger.jsonl.
1. Main overview and graph2. Graph edge styles3. Node popup: best / full draft (n63)4. Node popup: Sol node (n2)5. Node popup: worker node (n32)6. Node popup: root / reference (n1)7. Node popup: failed compile (probe n3)8. Node popup: sketch / sorry probe (n4)9. Node popup: scratch experiment (e1)10. Ideas tab (new)11. Plan and Langfuse cards12. Cards tab with card_shown13. Spend by actor14. Hub page
1. Main overview and graph
Header gets two real numbers the run already has: ideas (wins / kept / failed) and spend per new best; “Best proxy −11.00” stops being red noise and reads as a gap to the target.
Progress charts colour every point by who made the proof (role) and star the new bests, taken from the idea log.
Graph fill defaults to role; the legend starts collapsed so it no longer covers the graph; a third side tab, Ideas, opens the attempt log.
Clicking a node opens the reworked popup (section 3) in a centred modal, wide and sized to its content; the page scrolls when it is long, and Esc or a click on the backdrop closes it. The side Node tab keeps a one-line summary with an "open details" button.
BEFORE today’s widget, real screenshot
[img]main overview (header, charts, graph, node panel)[img]graph viewport
AFTER static mockup, real run data
2. Graph edge styles
Four edge kinds, each with its own style: named parent (solid), closest saved / measured parent when it differs (blue dashed), probe filed under a node (dotted), failed compile salvaged into a sketch (orange dash-dot).
Today a probe-to-candidate edge is one dotted line and the named versus measured parent is not distinguishable.
Hover shows role, move, deltas and both parents; the legend lists the edge key and per-role attempt counts.
BEFORE today’s widget, real screenshot
[img]graph viewport: one dotted style for all probe edges
AFTER static mockup, real run data
3. Node popup: best / full draft (n63)
Side panel and six modal tabs collapse into one component: a header plus four groups (Idea, Result, Structure, Proof).
Move / when / cards shown become first-class fields; the harness “Delivered” text is parsed into lines changed and changed steps instead of a raw pre.
Every number carries a delta against the named parent, the measured parent and the run best; the thin “Reasoning and relations” tab is gone.
Ancestry scrolls inside its card instead of being clipped; Proof tabs include diff against both parents.
BEFORE today’s widget, real screenshot
[img]side panel[img]modal: Reasoning and relations (nearly empty)[img]modal: Reasoning & calls (Delivered buried at the bottom)
AFTER static mockup, real run data
4. Node popup: Sol node (n2)
Same component; the actor chip names the orchestrator and model, and the “new best” flag is shown because n2 beat the pinned original.
Deltas are against the original proof, since n1 is its only parent; route “r1 explored” (meaningless in a one-route run) is dropped.
BEFORE today’s widget, real screenshot
[img]side panel: n2
AFTER static mockup, real run data
5. Node popup: worker node (n32)
Worker role and island appear in the header (job2 family island, deepseek-v4.1-flash), and the idea row says the harness did not write it.
Deltas against its parent n28 and against the run best make a worse-than-best draft readable at a glance.
BEFORE today’s widget, real screenshot
[img]side panel: n32 (note clipped)
AFTER static mockup, real run data
6. Node popup: root / reference (n1)
Empty fields (evaluations, verification, attempts, note) are hidden for the pinned reference; only proof, tokens, heartbeats, score and its children and probes remain.
BEFORE today’s widget, real screenshot
[img]side panel: n1 shows the full layout with empty cards
AFTER static mockup, real run data
7. Node popup: failed compile (probe n3)
Every Lean error is listed with line number and the offending proof line (today 3 of 6 headlines, no context); the proof tab marks the error lines.
Actor, move, when and the idea row are shown; salvage is linked (n3 → n4, 6 → 1 errors, 81% kept).
“Heartbeats —” and “Open goals 6 error(s)” become a plain “no score: probe is not evaluated” row; the modal gets Proof, Diff and Lean tabs, not just Calls.
BEFORE today’s widget, real screenshot
[img]side panel: probe n3[img]modal: only a Calls tab, &ldquo;no call matched&rdquo;
AFTER static mockup, real run data
8. Node popup: sketch / sorry probe (n4)
The hole list (id, goal, status, fills) and the salvage rounds (errors per round, strategies, kept share) the harness already records are shown; the 3 open goals stop being a bare count.
Shows what it was salvaged from (n3), the proof with sorry marked and a diff against n3, plus an explicit “no score: not evaluated” row.
BEFORE today’s widget, real screenshot
[img]side panel: probe n4 (tokens, open goals, route, parent)
AFTER static mockup, real run data
9. Node popup: scratch experiment (e1)
The right-hand column is no longer cut off: diagnostics wrap, ids shorten (full id on hover) and facts wrap instead of overflowing.
“unanchored; attached to current best” is replaced by a sentence; the promotion row says where the trial went (probe n6); the note and the actor are in the header.
BEFORE today’s widget, real screenshot
[img]side panel: scratch e1 (right edge clipped)
AFTER static mockup, real run data
10. Ideas tab (new)
Nothing reads ideas.jsonl today; the Plan card says “No plan saved”. A new tab lists every attempt: time, actor, parent → node, move and when, change chips, outcome, tokens / heartbeats / score with deltas, status and call.
Summary strip (attempts, wins, kept, failed, new bests, win rate by role); filters by role, status and kind, plus “wins only” (click them); group-by Move or Shape (click the segment); click a row to expand it (shape, sources, call, cards shown, links).
Rows with no node show “no node” and the outcome.
BEFORE today’s widget, real screenshot
[img]closest thing today: the Plan card (&ldquo;No plan saved&rdquo;)
AFTER static mockup, real run data
11. Plan and Langfuse cards
Plan becomes Ideas: attempts / wins / kept / failed, win rate per role and the six latest attempts, linking to the Ideas tab.
Langfuse card (and the drill tab’s warning) is hidden when the server runs with --no-langfuse instead of showing an error.
BEFORE today’s widget, real screenshot
[img]Routes, Lean, Langfuse cards[img]Plan and Merge jobs row[img]Langfuse drill tab
AFTER static mockup, real run data
12. Cards tab with card_shown
Besides each actor’s focus / asks, the tab now shows which of the 20 deck cards the harness actually showed (21 events here): a use count per card, then a log of time, who, card, how (brief / tool) and the best node at that time.
The same card list is attached to each attempt in the Idea group and the Ideas row expansion.
BEFORE today’s widget, real screenshot
[img]Cards tab: focus / asks history only
AFTER static mockup, real run data
13. Spend by actor
New card above the per-request charts: requests, cost, share, attempts, wins, new bests, $ per win and $ per new best for each actor (orchestrator and the five jobs).
A “Rejected calls” table lists the 2 refused tool calls (bad_ref) that cost a turn but returned nothing.
BEFORE today’s widget, real screenshot
[img]Spend and cache tab: totals by component and turn type only
AFTER static mockup, real run data
14. Hub page
Dark like every other page (the live hub follows the OS and looked light in the audit; the mockup pins dark).
Header no longer overflows: per-theorem bests move to a wrapping row under it; columns get fixed widths with two-line cells so nothing truncates (Submission, Best proxy).
“stalled” on a run that spent its budget becomes “stopped · budget”.
BEFORE today’s widget, real screenshot
[img]hub: header runs off the right edge, truncated columns, &ldquo;stalled&rdquo; everywhere
AFTER static mockup, real run data
