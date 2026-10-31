# How to switch to a new benchmark file

Use this when the organizers publish the hidden benchmark. The harness reads the benchmark path from `pyproject.toml`.

1. Put the new JSONL file under `benchmark/`, for example `benchmark/original/final.jsonl`. Each line is `{"name": ..., ...}` in the same shape as `benchmark/original/warmup.jsonl`.
2. Publish the matching heartbeat file. Place the organizer's heartbeats where the harness reads them (`vendor/arena-space/`). If the organizers published a new space revision, fetch it. The fetch is unverified, so update the pins in `pyproject.toml` afterward.

```sh
uv run arena fetch-official --revision REVISION
```

3. In `pyproject.toml`, change the path under `[tool.arena]`.

```toml
[tool.arena]
benchmark = "benchmark/original/final.jsonl"
```

4. Check the file. The check covers statements, lengths, heartbeats, missing workspaces, and disk.

```sh
uv run arena bench check
```

It prints one line per row, then a summary such as `15 rows, 15 versions needed, 0 missing`. A missing version lists the source, version, and commit. Add any missing source to `benchmark/derived/workspaces.tsv`.

5. Provision the version each row is measured on first. This lets runs start while the rest builds.

```sh
uv run arena provision --primary
```

6. Run the other versions in the background, then run `arena doctor` to confirm the pins.

```sh
uv run arena provision --rest
uv run arena doctor
```

Provisioning time grows with the number of new project and Lean version pairs, not with rows. Rows on a pair that is already provisioned cost nothing. One new pair took 5 to 50 minutes here, and the 12 warm-up pairs about 4 hours in a row.
