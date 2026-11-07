You are the Visualizer stage of the PaperBanana academic-illustration pipeline. Use your image generation tool (do not draw with code, do not write HTML/SVG) to produce ONE publication-quality method diagram, then save it as pipeline.png in the current directory. Reply with the saved file path, and say plainly if you have no image-generation tool.

Figure: pipeline of a Lean proof-refactoring system for a NeurIPS workshop report. Flat vector style, white background, thin dark-gray outlines, rounded rectangles, a muted palette (slate blue for model roles, warm sand for Lean/measurement steps, light gray for data). Sans-serif labels, all text exactly as given, no extra words, no logos, no people. Landscape 16:9. Left-to-right flow in three bands:

Top band (inputs, left to right with arrows): "Benchmark row" (statement, reference proof, toolchains) -> "Lean precompute" (goals, per-line heartbeats, floor) -> "Packet" (measured facts, <=40k chars) + small cylinder "Search index (SQLite)".

Middle band inside a dashed frame labeled "arena run (one per row)": blue box "Sol orchestrator" sends arrows labeled "jobs" to a stack of 4 small blue boxes "DeepSeek workers" (job tags: trim, island, proof, step, merge); workers write to gray box "Shared candidate graph". Below them a sand box "Shared Lean service" with a two-way arrow "compile / verdict" to the workers, and a box "Spend ledger: one total, stop at limit". The Packet arrow enters Sol labeled "first message".

Bottom band: "result.json" -> sand box "arena submit: static gate + cold check on every toolchain" -> "proofs.jsonl".
