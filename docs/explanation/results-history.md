# About the results history

The harness went through versions, and each one answers a question the earlier one raised. This page lists the scores that came from official uploads or local runs and the negative results that shaped the rules. The raw reports stay in the repository's history and are not part of the code archive.

Scores are the benchmark mean of token reduction, heartbeat reduction and compatibility on the 15 warm-up rows. "Official" means the competition's grader, and "local" means the harness's own proxy.

## Scores by version

| Version | Score | Source | What changed |
| --- | ---: | --- | --- |
| v3 submission | 84.41, rank 4 of 27 | official, 2026-10-10 | the `submission-v3` file, built after the v6 stack landed |
| v7 | 88.45, rank 7 | official | the v7 stack merged to main as tag `v7`; the leader had 91.28 |
| v8e submission | 90.63, rank 6 | official, 2026-10-23 | the v8d campaign proofs plus one SKI step hybrid built from 28 runs |
| v9 submission b | 90.89 | local only | changed rows CCS, substOld, EM and SKI against v8e's local 90.57; not uploaded |

The v3 file first scored 76.56 and rank 10, because the grader could not resolve a host name and gave the Core rows zero. After the organizers fixed it, the same file scored 84.41. The official score matched the local proxy within 0.6 points on all 15 rows, so the local proxy is the working comparison between runs.

Between uploads the leaderboard moved. By 2026-10-21 the top score was 93.02 and the harness had slipped to rank 8 with its last official 89.35. After v8e, the gap analysis against the leader's 93.06 put most of the difference on the length axis, 83.58 against 88.75, with heartbeats at 88.31 against 90.44.

## What the v9 team runs showed

With Sol as orchestrator and DeepSeek workers, SKI from scratch at 2.5 dollars scored 80.86 and then 79.62. The earlier Sol and DeepSeek finals on the same row were 76.1 to 77.4. In the first of those two runs the credit for new bests was spread over the trim job, Sol, merge jobs and the token island. A stock Codex agent given the same row and a neutral prompt scored 72.5 to 76.8, and the packet was the largest single lever between those variants (+4.3).

## Negative results

These results are kept because each one removed an idea from the code or the plan.

- **Lean timeouts, v6 coverage campaign.** Over 5.6 hours, one row got no answered Lean check, with 238 of 238 checks timing out. The root cause was a slow FUSE-mounted drive, amplified by a timeout that included the import, and the run had no health gate. The result is the gate and the breaker in [the Lean runtime](lean-runtime.md).
- **Golf runs.** Three polishing runs from one saved proof, with DeepSeek, DeepSeek plus cards, and Sol plus cards, each hit the same 63 to 64 token floor. The best moved from 89.10 to 89.26. Sol cost about twice as much as DeepSeek for no gain, and the cards did not help. Golf and seeding were removed.
- **Closer sweeps and mechanical search.** A sweep of 336 closer variants found no win. A later offline sweep of about 13,500 checks over eight rows, covering closers, grind hints, case collapse and Mathlib tactics, found zero gains, because short wins blew up heartbeats. Route searches by sub-agents on SKI, CCS, Wick and EM all held, meaning the existing proofs stood.
- **Other workers.** DeepSeek orchestrating GLM workers on SKI reached 65.73 at about 0.42 dollars, below the DeepSeek-only runs near 69.
- **Open-weights track tests.** Qwen3.8-27B and Leanstral were replayed on recorded turns and run live on SKI. Their compile rates were 42 percent for Qwen against 50 percent for the DeepSeek baseline, and the best Leanstral run reached 49.47 against about 69 for DeepSeek. The orchestrator also never delegated on its own. The closed track became the only submission path.
- **Code mode.** At a 0.5 dollar budget, three runs with the `run` tool scored 65.2 to 66.8, below the 69.8 of the same setup without it. One unrestricted variant reached 71.3, in a single run. The tool stayed as an option and joins test runs after the repo settles.
- **The plan tool.** A v9 run with a planner on SKI at 0.5 dollars scored 67.54, level with the older DeepSeek team's 67.04 at the same budget. The plan tool is no longer in the tool set, and run state now arrives as hidden context messages.

## Where the proofs stand

After the sweeps, the notes conclude that the current proofs are locally optimal for the mechanical and route ideas tried. Gains now have to come from route discovery on new rows or from better harness behavior, not from squeezing existing proofs. The hidden benchmark has 60 problems, against 15 warm-up rows here.
