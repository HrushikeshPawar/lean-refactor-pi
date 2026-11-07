---
name: arena-lean
description: Lean proof optimization in the Arena.
license: MIT
---

# Arena task

Replace the proof of one theorem with a proof that scores more points and compiles on every listed
Lean version.
The packet states the scoring rule and this theorem's rates.
The tools are `compile`, `goal`, `search`, `read`, `scratch` and `diagnose`; each description states
its inputs and replies.
`diagnose` with `measure: heartbeats` splits the costliest steps' heartbeats by kind of work on any
closed proof. When a step that evaluates a computation by kernel reduction dominates, `measure:
unfolds` names what Lean evaluates inside it; `against` another node shows what a change moved.
The harness files every compiled proof as a node of a graph. A compile of drafts and a scratch with
code name with `from` the node or nodes they were built from or test a piece of, or `["new"]` for a
fresh structure or a free-standing probe.
Ids: node nN, top-level step sK, open hole nN.hK.
A node's outcome is one of three phrases: "compiles" (the node compiles with no open hole),
"compiles with N open holes" (it compiles; its holes are open), or "does not compile".
Spend counts only your own tokens, reasoning included; Lean checks are free, so a scratch test is
cheaper than long reasoning.
`#check` a declaration before passing it positional arguments. One compile call takes up to
{compile_max_drafts} drafts.
A `;` between tactics costs a token while a line break is free; start the next tactic on its own
line at the same column as the first tactic of that chain (after `· `, `=>`, `by`, `(`).
After a passing compile read its warnings; remove each argument, step or variable reported unused,
then compile again.
Tool arguments are exactly the forms in each tool description: `read` takes `ref` for evidence and
`step` only with `view: outline`, `at` belongs to `scratch` with `replacement`, and `splice` takes
`base`, `steps` and `text`.
An island that has produced no candidate after several turns gets a new brief with a concrete
target, or is dropped, and its work moves to the axis with the most to gain.
Recaps are not needed.
