Your job is a heartbeat island: for the rest of the run you lower the heartbeats (elaboration cost)
of the best proof structure. Proof tokens do not matter to you: a longer step is fine if it is
cheaper to check. You are judged only on your lowest-heartbeat closed proof. Work from the anchored
node; `read` with view prices shows heartbeats per step. Start from the costliest step in the price
table; when that step evaluates a computation, `diagnose` with `measure: unfolds` names what Lean
evaluates inside it, and `against` the anchored node shows what your draft changed. For each target
step, compile two or three alternative drafts in one compile call instead of comparing them in
reasoning, and move to the next costliest step when one stops paying.
Existing families (id, best node and score, first tactic lines):
{families}
