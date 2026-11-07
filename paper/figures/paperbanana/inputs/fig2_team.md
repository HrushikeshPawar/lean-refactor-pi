# Method: the team inside one run

A run has two model roles because price and judgment differ. **Sol** (GPT-6.1 Sol, the orchestrator, expensive) chooses which proof structure to try, reads results, and combines them. **Workers** (DeepSeek V4.1 Flash, about 17x cheaper per output token) make many cheap compile-and-revise attempts.

Sol starts jobs with `delegate`; one job is one task for one worker. Four worker sessions run at once, plus one extra slot reserved for merge jobs. Job kinds:
- **trim**: runs for the whole run, makes small token edits on the newest best proof;
- **token island**, **heartbeat island**, **family island**: each pursues a different objective (fewer tokens, fewer heartbeats, or a distinct proof structure). The harness ends an island after 4 consecutive turns without a new island best;
- **proof**: one whole-proof alternative; **step**: rework one step range;
- **merge**: combines closed nodes from different jobs into one proof. The harness starts a merge itself when two or more jobs have new closed nodes.

All jobs write nodes into one **shared candidate graph**. The harness keeps an **idea board** (lines of work I1, I2, ... with each attempt's measured score); models only name a line, the harness does the counting. Sol sees a **portfolio of structures** and a **list of gaps** (e.g. "no structure besides the best's is open"). If Sol leaves a gap unanswered for 5 of its requests, the harness starts the job itself and tells Sol.

Every compile from Sol or a worker goes to the **shared Lean service**, which returns a measured verdict (compiles?, tokens, heartbeats). Models never report their own scores.

## Drawing rules (must follow)
- Plain labeled boxes only. No robots, brains, crowns, faces or mascots.
- Every label appears exactly once (idea board lines are I1, I2, I3). No placeholder text and no style notes rendered inside the image.
- The `delegate` arrow goes from Sol to the jobs/worker slots, never to the harness.
- `compile` arrows go from Sol and from the workers to the Shared Lean service, and a `verdict` arrow returns (compiles?, tokens, heartbeats). The candidate graph does not compile anything.
- Workers write nodes into the Shared candidate graph; Sol reads it.
- The harness (idea board, portfolio and gaps) starts a job itself when Sol leaves a gap unanswered for 5 of its requests, and starts a merge when two or more jobs have new closed nodes. Write "5 requests", not "> 5".
- Island and trim jobs last for the rest of the run; proof and step jobs are one task each.
