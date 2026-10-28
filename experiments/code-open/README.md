# code-open: the `run` tool as plain Node on the host

## Question
Does a `run` program that is plain Node (`require`, shell, files, network) beat the five-tools-only sandboxed code mode?

## Setup
`--code-mode all --code-open`. `code_open.py` wrote a bwrap description (host mounted read-write, credentials masked, a per-actor overlay of the theorem's Lean workspace); `open_source.js` is the program wrapper the extension ran inside it (`AsyncFunction("tools", "print", "require", source)`, env filtered for key-like names).

## Result
Run cm-ski-open-01 on Cslib.SKI.parallelReduction_diamond, Sol + DeepSeek-or workers, cards, $0.5: proxy 71.3 (233 tok, 399 HB). Sandboxed code-mode runs: cm-ski-sol-01 65.86, cm-ski-sol-02 66.83, cm-ski-all-01 65.23. No code mode, v9-sol-ski-01: 69.8 read at $0.5. n=1, within the 68-74 spread. Sol's bests came from whole-proof regex rewrites via `run`. 2 of 5 workers used the shell to read git history and library files.

## Verdict
Left the harness 2026-10-28: it mounts the host read-write and can read earlier proofs, which breaks the from-scratch rule. The full-Node sandbox (`--code-mode`, `node --permission` with no allow flags) keeps what made it win: a program is plain JavaScript with `require`, regex and string work.

## How to restore
Everything is at tag v9 (commit aa7a23b5 "--code-mode run tool ... --code-open"): `arena/code_open.py`, the `OPEN_SOURCE` path and `sandbox` parameter in `packages/arena-pi/extensions/codemode.ts`, the wiring in `arena.ts` and `arena/cli/run.py`, `tools/run.open_description`.
