# How to build the submission

`arena submit` selects one verified proof per row, cold-checks it, and writes the files for the competition. It uploads nothing. The owner uploads by hand.

## Prepare the files

1. Finish the runs. Note the ID of the run you pick for each row. Each row comes from one run. If you name two runs that both cover a row, `arena submit` refuses.
2. Commit the code you want archived. `HEAD` must be clean, and the commit must be a code commit, not a GitButler workspace commit.
3. Run the command.

```sh
uv run arena submit --name final --runs RUN_ID_1 RUN_ID_2 --archive --commit REF
```

During a run, Lean compiles only the measurement version of a row. `arena submit` cold-checks every version the row needs, and lists a row as unchecked when a version is not provisioned. To build the missing versions first, run `uv run arena provision --rest`.

The output goes to `runs/submission/final/`:

- `proofs.jsonl` has one object per row, `{"name": ..., "proof": ...}`. Upload only this file under Submit, Proofs.
- `provenance.json` records, for each row, the run, the model, the proof hash, the local checks, and every charged call.
- `manifest.json` lists what was selected.
- `code.zip` is the code archive, made from `REF`. Its top-level `README.md` holds the reproduction commands.
- `blocked.json` replaces the other files when a row fails a gate.

Useful options: `--max-cold N` limits cold compiles per row (default 5). `--ceiling-usd X` sets the per-problem spend ceiling (default 3.0, the closed-track maximum). `--discover` adds the spend of other on-disk runs of the same row. `--overwrite` replaces an existing submission of the same name.

## Write the budget table

```sh
uv run arena submit budget-table --name final
```

This writes `budget.md` and `budget.tex` from `provenance.json`. Paste them into the report's budget accounting section.

## Combine runs or compare with an earlier submission

Use the `arena-hybrids` addon.

```sh
uv run arena-hybrids submit --help
```

Disclose any hybrid proof in the report.

## Upload

1. Check that `proofs.jsonl` and `provenance.json` agree and that per-problem spend stays within the track limit. The closed-track maximum is $3.00 per problem, summed over every contributing run.
2. Upload `proofs.jsonl` under Submit, Proofs, and choose the track. The first successful submission claims the username and shows a key once. Save that key privately. Later submissions need it and replace the leaderboard entry.
3. Compare the official worker's result for each theorem with the local result. A subset upload is allowed, but rows you do not submit score zero in the overall average.
4. Upload `code.zip` under Submit, Code. The code upload is already open.
5. Submit the technical report to OpenReview by November 8, 2026.

## Write the report

Use the official competition LaTeX template, with a body of 4 to 9 pages. Do not use the `final` or `preprint` options. Review is single-blind, so author names belong in the report. The sections, in order, are Approach, Models, Budget accounting, and Reproduction. Name every model, provider, and version. Give per-problem cost as total, mean, and maximum, with the full table in an appendix. Describe the reproduction procedure from the code archive.

## Check eligibility

Confirm each model's weights and API status before you pick a track. The closed track allows any harness but requires disclosure of every model used. The open track requires public weights and a full run within 48 hours on at most four 80 GB A100 GPUs.
