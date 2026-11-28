A clean, flat, vector-style method diagram for a NeurIPS workshop paper, landscape 16:9, pure white background. Style: rounded rectangles with thin (1.5 px) dark-slate outlines, flat pastel fills, no shadows, no gradients, no 3D. Sans-serif font (like Helvetica or Inter), dark-slate text, high contrast, every word legible at print size. Simple monochrome line icons only where stated. No people, robots, brains, faces, crowns, mascots or logos. No figure title. Render every quoted string exactly once, spelled exactly as given, and no other text.

Layout: five vertical columns from left to right, each a tall rounded panel with a bold header at the top, connected by thick dark-slate right-pointing arrows between consecutive panels at mid-height. Panel fills: column 1 light gray, column 2 light sand, column 3 pale yellow, column 4 pale lavender (widest, about 35% of the width), column 5 pale mint.

Column 1, header "1. Benchmark row". Three stacked small cards, each with a thin document icon: "Theorem statement", "Reference proof", "Listed Lean toolchains".

Column 2, header "2. Lean measurement". Small subheader "compiles and profiles the reference proof". Four stacked small white cards: "Context (imports, opens, declarations)", "Goal before each step", "Heartbeats per line", "Floor (statement closed with sorry)".

Column 3, header "3. Packet". Subheader "≤ 40k characters, facts only". One tall white document card listing four short lines: "Scoring rule with this row's numbers", "Reference proof, priced per step", "Goals", "Ranked declarations".

Column 4, header "4. arena run (one per row)". Inside it, a dashed rounded frame holding:
- Top center: a slate-blue box "Sol (orchestrator)".
- The arrow from column 3 enters this Sol box and carries the label "first message".
- Below Sol: a row of four identical small slate-blue boxes, each labeled "DeepSeek worker", and to their right one slightly different slate-blue box with a dashed outline labeled "Merge slot". Four short arrows from Sol down to the four worker boxes and one to the merge slot; a single label "delegate jobs" sits beside these arrows.
- Under the worker row, a small gray caption: "jobs: trim · island · proof · step · merge".
- Bottom row inside the frame, three boxes side by side, in this order from left to right:
  - left, white: "Spend ledger" with subtext "one total, stops at the limit". It has no arrows.
  - middle, light sand: "Shared Lean service" with subtext "compile + check on all toolchains"; a double-headed arrow between it and the worker row labeled "compile / verdict".
  - right (nearest to column 5), light gray: "Shared candidate graph" with a tiny node-and-edge icon; an arrow from the workers to it labeled "nodes".
- On the right edge of column 4, outside the dashed frame but inside the panel, two small stacked cards with a thin line to the dashed frame: a database-cylinder icon "Search index (SQLite)" and a stacked-cards icon "Strategy cards (27)". Put the small label "tools" next to that bracket, at the top right of column 4.

Column 5, header "5. Submit". Vertical flow with short down arrows: a document card "result.json" → a white box "arena submit" with two small lines beneath it, "static gate" and "cold compile on every toolchain" → a document card with a slightly darker mint fill "proofs.jsonl".

The arrow from column 4 to column 5 starts at the Shared candidate graph box and points to "result.json".

Hard constraints (checked after rendering):
- Draw exactly FOUR boxes labeled "DeepSeek worker" plus ONE "Merge slot" box: five boxes in that row, four worker boxes and one merge box.
- Exactly one arrow leaves column 3: it goes from the Packet card straight to the Sol box and carries the label "first message". No other arrow between column 3 and column 4.
- There is no arrow between "Shared candidate graph" and "Shared Lean service".
- The only arrow from column 4 to column 5 starts at the "Shared candidate graph" box and ends at "result.json". The Spend ledger has no outgoing arrow.
- Draw "arena submit" as a white box containing the two lines "static gate" and "cold compile on every toolchain".
- The Spend ledger subtext reads exactly "one total, stops at the limit" (the word "at" appears once).
- Arrows touching column 5: exactly three. (a) One short arrow from the right side of the "Shared candidate graph" box straight into "result.json". (b) "result.json" down to "arena submit". (c) "arena submit" down to "proofs.jsonl". Nothing else enters column 5.
- The Spend ledger box has no arrows at all.
- The "tools" connector is one short line from the two tool cards to the dashed frame of column 4 only; it never leaves column 4.
