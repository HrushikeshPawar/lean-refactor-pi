# Lean Refactor Arena harness

A harness that runs a team of language-model agents to make Lean 4 proofs cheaper, built for the closed track of the Lean Refactor Arena.

- **Paper:** *The Harness Measures, the Agents Refactor: A System for Lean Proof Refactoring* (Competition track, NeurIPS 2026 Workshop on AI for Verifiable Coding).
- **Blog series:** <https://hrushikeshpawar.github.io/essays/lean-refactor-arena/>
- **Submitted code:** the tag [`vericode-submission`](https://github.com/HrushikeshPawar/lean-refactor-pi/tree/vericode-submission). `main` may have moved on since.
- **Reproducing the submission:** [REPRODUCE.md](REPRODUCE.md).

## The task

Each of the arena's 60 problems comes with a working Lean proof. The task is to return a proof with fewer tokens and fewer heartbeats that still compiles on every Lean toolchain listed for the problem. A problem's score is the mean of three axes: token reduction, heartbeat reduction, and the share of listed toolchains where the proof compiles. The closed track allows API models under a spend cap of US$3 per problem.

## How the harness works

The design rule is that **the harness measures and the agents refactor**. Models decide what to try. Lean decides what counts, and no model reports its own score.

- **Packet.** Before any model runs, the harness measures the reference proof with Lean and writes a packet: the scoring rule with the problem's numbers, the token and heartbeat price of every proof step, the goal before each step, and a ranked list of library declarations.
- **Team.** An orchestrator (GPT-6.1 Sol) reads the packet, plans lines of work and delegates them to up to five DeepSeek V4.1 Flash workers, inside the Pi coding agent. Workers trim the best proof, pursue token, heartbeat or structural alternatives, and merge the best parts of other lines.
- **One Lean service.** Every candidate goes to a shared Lean service that compiles it, counts its tokens and heartbeats, and records it in a candidate graph.
- **Search.** An offline index of every declaration visible from the theorem's imports answers lemma lookups without starting Lean.
- **Strategy cards.** A small deck of general Lean rewrite moves, matched to proof steps on request. `--no-cards` turns them off.
- **Checks and budget.** Every new best proof is compiled on all of the problem's toolchains. Spend stops at the limit in `models.yaml` ($2.90 by default).

`arena submit` then picks the best verified proof per problem and writes `proofs.jsonl`, the file the competition accepts.

## Results

| Metric | Value |
|---|---|
| Combined score (expected) | 82.65% |
| Problems | 60 |
| Total cost | $117.57 |
| Mean cost per problem | $1.96 |
| Max cost per problem | $2.66 (exists_chartMatchingControlOn_of_metricSpace) |
| Mean token reduction | 70.09% |
| Mean heartbeat reduction | 78.53% |
| Warm-up problems (Putnam $0.50, others $2.50) | 13 |

No submitted run used the full $3.00 cap: every run stopped at a $2.50 limit (passed by at most one call) or earlier, on one laptop CPU. The per-problem table is in [REPRODUCE.md](REPRODUCE.md#submitted-results).

## Quick start

```console
$ ./scripts/setup.sh
$ uv run arena campaign --dry-run
$ uv run arena campaign
$ uv run arena submit
```

Check your tools first and read the expected output for each step in [REPRODUCE.md](REPRODUCE.md). To try the harness without spending anything, [Your first run](docs/tutorial/first-run.md) runs it end to end against a scripted fake model.

## Where things live

| Path | What it holds |
|---|---|
| [`arena/`](arena/) | The harness (Python): campaign runner, Lean service, candidate graph, scoring, search, budget and the `arena` CLI. `arena/lean/` holds the Lean commands that measure context, heartbeat profiles and the search index. |
| [`agent-text/`](agent-text/) | Every model-facing text: packet templates, the skill, tool descriptions and replies, and the strategy cards (`cards.json`). No model-facing string lives in code. |
| [`packages/arena-pi/`](packages/arena-pi/) | The Pi coding-agent extension (TypeScript) that gives the agents their tools. |
| [`benchmark/`](benchmark/) | The benchmark files with their sha256 sums, and the pinned Lean project commit for each problem and toolchain. |
| [`models.yaml`](models.yaml) | Model ids, endpoints, prices and the spend limit. |
| [`scripts/`](scripts/) | `setup.sh` (downloads indexes and packet caches, builds the Lean projects) and the code-archive builder. |
| [`tests/`](tests/) | The test suite. The fast suite runs in under a minute. |
| [`addons/`](addons/) | Optional operator tools: live dashboard, Langfuse tracing, account lanes, Lean speed bench and others. A reproduction needs none of them. |
| [`docs/`](docs/) | Tutorial, how-to guides, reference and explanation pages. [Architecture](docs/explanation/architecture.md) is the place to start reading the code. `docs/history/` keeps the plans and reports from earlier versions. |
| [`experiments/`](experiments/) | Side experiments, each with a README giving the question, setup, result and verdict. |
| [`paper/`](paper/) | LaTeX source of the workshop paper, its figures and every built version. |

## Citation

```bibtex
@inproceedings{pawar2026harness,
  title     = {The Harness Measures, the Agents Refactor: A System for Lean Proof Refactoring},
  author    = {Pawar, Hrushikesh},
  booktitle = {NeurIPS 2026 Workshop on AI for Verifiable Coding},
  year      = {2026}
}
```

## License

MIT. See [LICENSE](LICENSE).
