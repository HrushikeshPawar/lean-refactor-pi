# Experiments

Finished experiments, kept as records with their results. Nothing in the harness imports them; each README has a question, setup, result with run ids, and verdict. Scripts that import `arena` need the harness at tag `v9`.

- `automation-sweep/`: mechanical proof rewrites (closers, hints, golfing) without a model; few or no gains, not added to the harness.
- `code-open/`: code mode with the whole host open to the program; one run scored 71.3 against 65-67 sandboxed, left the harness for the from-scratch rule, kept for a later A/B.
- `codex-oob/`: stock Codex CLI against the harness on the same rows; stock 72.5-76.8 on SKI against the harness 80.86.
- `golf-mode/`: an agent polishing session from a best proof; no gain over the seed, removed in T02.
- `open-track-modal/`: self-hosted Qwen and Leanstral workers on Modal; the open track left the submission path.
- `opencode-v2/`: workers inside OpenCode v2 over MCP; isolation and serve API verified, not adopted.
- `openrouter-price-watch/`: 24-hour poll of OpenRouter prices to confirm DeepSeek's peak windows and Sol's endpoint tiers.
- `proof-swarm/`: external CLI agents (agy/Gemini, grok-4.7) shortening submission proofs in parallel through one compile wrapper; gains on EM, Wick and subst, none on already golfed rows; plus a from-scratch 4 agy + 4 grok run on SKI (`fresh/ski1/FINDINGS.md`); kit, row state and history kept.
- `strategy-bank/`: builders for the strategy cards in `agent-text/cards.json`, read by `arena/patterns.py`, and `card_effect.py`, the offline report of whether shown cards led to their move.
