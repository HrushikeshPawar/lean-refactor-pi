A clean, flat, vector-style system diagram for a NeurIPS workshop paper, landscape 16:9, pure white background. Style: rounded rectangles with thin (1.5 px) dark-slate outlines, flat pastel fills, no shadows, no gradients, no 3D. Sans-serif font (like Helvetica or Inter), dark-slate text, every word legible at print size. No people, robots, brains, faces, crowns, mascots, logos or decorative icons. No figure title. Render every quoted string exactly once, spelled exactly as given, and no other text.

Layout: three regions. Left column (about 25% width), center region (about 45%), right column (about 30%).

Left column, top: a slate-blue box with white text, two lines: "Sol" (bold) and "GPT-6.1 Sol, orchestrator". Directly under it, a small gray caption: "chooses structures, reads results, combines".

Center region, top: a large pale-teal rounded panel with header "DeepSeek V4.1 Flash workers". Inside, a 2×2 grid of white boxes labeled "Slot 1", "Slot 2", "Slot 3", "Slot 4", and to the right of the grid one white box with a dashed outline labeled "Merge slot". Under the grid, one line of five small rounded pill tags, each a different pastel color: "trim", "island", "proof", "step", "merge". Under the tags a small gray caption: "island and trim jobs last the whole run".

A thick slate arrow from the Sol box to the workers panel, labeled "delegate".

Right column, top: a pale-yellow panel with header "Harness". Inside, three stacked white cards:
- "Idea board" with three short lines below it: "I1 · measured score", "I2 · measured score", "I3 · measured score".
- "Portfolio and gaps".
- "Rules" with two short lines: "starts a merge when 2+ jobs have new closed nodes" and "starts a job when Sol leaves a gap open for 5 requests".
A dashed arrow from the Harness panel to the workers panel labeled "starts jobs". A thin arrow from the Harness panel to the Sol box, curving over the top, labeled "gaps and updates".

Bottom of the canvas, spanning the width, two boxes:
- bottom-left/center: a light-gray box "Shared candidate graph" with a small node-and-edge glyph. An arrow from the workers panel down to it labeled "write nodes". An arrow from it to the Sol box labeled "read".
- bottom-right: a light-sand box "Shared Lean service". Two double-headed arrows connect it to its callers, each labeled "compile / verdict": one to the Sol box (routed along the bottom) and one to the workers panel. One more arrow from it up to the Harness panel labeled "measured: compiles?, tokens, heartbeats".

The candidate graph box has no arrow to the Lean service.

Hard constraints (checked after rendering):
- There is no arrow between "Shared candidate graph" and "Shared Lean service".
- The Sol-to-Lean "compile / verdict" arrow is one separate line along the bottom edge of the canvas; it does not join, branch into, or touch any other arrow.
- The workers-to-Lean "compile / verdict" arrow is a separate double-headed line from the bottom-right corner of the workers panel to the Shared Lean service.
- The "read" arrow is a single straight line from the Shared candidate graph to the Sol box, with the label "read" in clean text.
