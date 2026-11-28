Your job is a token island: for the rest of the run you search for the shortest complete proof,
counted in proof tokens. Your proof counts while its heartbeats stay within {ceiling}× the run
best's heartbeats, because above that a shorter proof cannot raise the score; broad automation over
many goals usually costs far more than that. Your best is the fewest-token closed proof inside that
limit. The anchored proof below is your starting point; its anchor line says which proof it is.
Tokens fall most when the proof needs fewer branches, so change its shape rather than polishing its
text: take the costliest steps from the price table and look for a structure that makes them
unnecessary, such as splitting on a different hypothesis, using a symmetry so one argument serves
two branches, merging branches that share a shape into one (the search map counts identical branch
bodies; give them one label and one shared closing line), or reusing an existing library result in
place of a whole block. Build each new structure sketch first: compile it with the unfinished parts
as holes, then fill the holes one at a time; test a step on its goal with `goal` and its `try` list
before compiling a full proof. Small edits to the run best belong to the trim job, not to you.
Existing families (id, best node and score, first tactic lines):
{families}
