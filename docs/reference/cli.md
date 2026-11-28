# CLI reference

This file is generated from `arena --help` and the help of every subcommand.
Regenerate it with `uv run python scripts/gen_cli_docs.py`.
Hidden commands are not listed.

## `arena`

```text
Usage: arena COMMAND

Lean Refactor Arena harness.

Commands:
   bench           Benchmark file tools.
   campaign
   check-models    Live smoke check (costs a few cents): both profile models answer and our cost
                   matches OpenRouter's bill.
   doctor
   fetch-official  Download the pinned organizer files into vendor/; --revision fetches another
                   arena-space revision, unverified.
   index           Build and inspect offline declaration indexes.
   lean            Manage Lean sessions.
   provision
   run
   submit          Prepare a competition submission under runs/submission/<name>/.
   --help (-h)     Display this message and exit.
   --version       Display application version.
```

## `arena run`

```text
Usage: arena run --profile CHOICE --theorem STR --run-id STR --agent-dir PATH [OPTIONS]

Parameters:
      --thinking STR                [default: high]
      --cards                       [default: False]
      --code-mode STR               [default: off]
      --all-toolchains              [default: False]
      --pi-extension PATH...        [default: []]
        --empty-pi-extension
   *  --profile CHOICE              [choices: subscription, openrouter, deepseek, deepseek-or,
                                    sol-terra] [required]
   *  --theorem STR                 [required]
   *  --run-id STR                  [required]
   *  --agent-dir PATH              [required]
      --limit-usd FLOAT             [default: 2.9]
      --no-lean-session             [default: False]
      --preflight --no-preflight    [default: False]
      --test-extension PATH...      [default: []]
        --empty-test-extension
      --resume-run --no-resume-run  [default: False]
      --dry-run --no-dry-run        [default: False]
      --plain --no-plain            [default: False]
```

## `arena campaign`

```text
Usage: arena campaign [OPTIONS]

Parameters:
   --thinking STR                      [default: high]
   --cards --no-cards                  [default: True]
   --code-mode STR                     [default: sol]
   --all-toolchains                    [default: True]
     --no-all-toolchains
   --pi-extension PATH...              [default: []]
     --empty-pi-extension
   --prefix STR                        [default: final]
   --profile CHOICE                    [choices: subscription, openrouter, deepseek, deepseek-or,
                                       sol-terra]
   --benchmark PATH
   --agent-dir PATH
   --lean-workers INT
   --lanes PATH
   --resume STR...
   --rows STR
   --replicates INT
   --limit-usd FLOAT
   --jobs INT
   --min-free-gb FLOAT                 [default: 8.0]
   --cleanup-wait FLOAT                [default: 300.0]
   --prewarm-minutes FLOAT             [default: 0]
   --dry-run --no-dry-run              [default: False]
   --show-commands --no-show-commands  [default: False]
   --json --no-json                    [default: False]
   --plain --no-plain                  [default: False]
```

## `arena submit`

```text
Usage: arena submit COMMAND [OPTIONS]

Prepare a competition submission under runs/submission/<name>/.

Prepares files only. The owner uploads. Nothing in this command contacts a network service.

Upload sequence, from the submission checklist:

 1 Check that proofs.jsonl and provenance.json agree and that per-problem spend stays within the
   chosen track's limit. The closed-track maximum is $3.00 per problem, summed over every
   contributing run and reported when a row exceeds it.
 2 The owner uploads proofs.jsonl under Submit > Proofs and chooses the track. A first successful
   submission claims the username and shows a key once; later submissions replace the current
   leaderboard entry.
 3 Compare the official worker's theorem-by-theorem result with the local proxy. A subset upload is
   allowed, but unsubmitted benchmark rows score zero in the overall average.
 4 Upload code.zip under Submit > Code, which is already open, and submit the technical report to
   OpenReview by November 8, 2026.

By default every run under runs/pi-budget whose id starts with <prefix>- (campaign default final) is
considered and each row takes its best verified proof. --runs RUN_ID ... names runs explicitly; then
each row comes from one named run and two runs for one row are refused. --archive needs --commit
REF, a code commit (not a GitButler workspace commit; HEAD must be clean). Cross-run hybrids and the
diff against an earlier submission are in arena-hybrids submit.

Commands:
   budget-table  Write budget.md and budget.tex from runs/submission/NAME/provenance.json.
Parameters:
   --name STR                  [default: final]
   --prefix STR                [default: final]
   --runs STR...               [default: ()]
   --max-cold INT              [default: 5]
   --ceiling-usd FLOAT         [default: 3.0]
   --discover --no-discover    [default: False]
   --archive --no-archive      [default: False]
   --commit STR
   --overwrite --no-overwrite  [default: False]
   --json --no-json            [default: False]
```

### `arena submit budget-table`

```text
Usage: arena submit budget-table [OPTIONS]

Write budget.md and budget.tex from runs/submission/NAME/provenance.json.

Parameters:
   --name STR  [default: final]
```

## `arena provision`

```text
Usage: arena provision [ARGS]

Parameters:
   ROW --row
   BUILD-TIMEOUT --build-timeout      [default: 14400]
   FULL-CACHE --full-cache            [default: False]
     --no-full-cache
   ALLOW-FULL-FALLBACK                [default: False]
     --allow-full-fallback
     --no-allow-full-fallback
   VERSION --version --empty-version  [default: []]
   PRIMARY --primary --no-primary     [default: False]
   REST --rest --no-rest              [default: False]
   DRY-RUN --dry-run --no-dry-run     [default: False]
   PROGRESS --progress --no-progress  [default: False]
   WATCH --watch --no-watch           [default: False]
   ONLY --only --empty-only           [default: []]
   INDEX-WORKERS --index-workers      [default: 3]
   INDEX-SHARDS --index-shards        [default: 0]
   CHECK --check --no-check           [default: False]
   WORKSPACES-DIR --workspaces-dir
   JSON --json --no-json              [default: False]
```

## `arena check-models`

```text
Usage: arena check-models [OPTIONS]

Live smoke check (costs a few cents): both profile models answer and our cost matches OpenRouter's
bill.

Parameters:
   --profile CHOICE  [choices: subscription, openrouter, deepseek, deepseek-or, sol-terra]
                     [default: openrouter]
   --agent-dir PATH  [default: .pi-agent]
```

## `arena doctor`

```text
Usage: arena doctor [ARGS]

Parameters:
   JSON --json --no-json  [default: False]
```

## `arena fetch-official`

```text
Usage: arena fetch-official [ARGS]

Download the pinned organizer files into vendor/; --revision fetches another arena-space revision,
unverified.

Parameters:
   REVISION --revision
```

## `arena bench`

```text
Usage: arena bench COMMAND

Benchmark file tools.

Commands:
   check  Day-one check of the benchmark file: statements, lengths, heartbeats, missing workspaces,
          disk.
```

### `arena bench check`

```text
Usage: arena bench check

Day-one check of the benchmark file: statements, lengths, heartbeats, missing workspaces, disk.
```

## `arena index`

```text
Usage: arena index COMMAND

Build and inspect offline declaration indexes.

Commands:
   build
   status
```

### `arena index build`

```text
Usage: arena index build ROW [ARGS]

Parameters:
   *  ROW --row              [required]
      VERSION --version
      SHARDS --shards        [default: 0]
      JSON --json --no-json  [default: False]
```

### `arena index status`

```text
Usage: arena index status [ARGS]

Parameters:
   ROW --row
   JSON --json --no-json  [default: False]
```

## `arena lean`

```text
Usage: arena lean COMMAND

Manage Lean sessions.

Commands:
   health
   serve
   status
   stop
```

### `arena lean serve`

```text
Usage: arena lean serve [ARGS]

Parameters:
   SERVICE-DIR --service-dir
```

### `arena lean status`

```text
Usage: arena lean status [ARGS]

Parameters:
   JSON --json --no-json  [default: False]
```

### `arena lean stop`

```text
Usage: arena lean stop
```

### `arena lean health`

```text
Usage: arena lean health RUN [ARGS]

Parameters:
   *  RUN --run              [required]
      JSON --json --no-json  [default: False]
```
