# agent-text layout

`agent-text/` holds every string that a model reads. Python and the Pi extension both render from it, so no model-facing sentence lives in code. The folder's own `README.md` states the editing rules.

## Folders and files

| Path | Format | Content |
| --- | --- | --- |
| `numbers.yaml` | flat scalars plus a `budget` map | Numbers available to every template. |
| `rules.yaml` | map | Rules the harness states to the model, each tied to a template and a marker string. |
| `shown.yaml` | nested map | For each template group, where the text is shown and how often. Feeds the budget table in the folder's `README.md`. |
| `tool-schemas.json` | JSON | Tool names per role and the parameter schema of each tool. See [tool surface](tool-surface.md). |
| `cards.json` | JSON | Reference cards for the `patterns` tool. Each card has `id`, `title`, `tags`, `goal_tags`, `replaces`, `at`, and `when`. |
| `packet/` | `.md` and `.yaml` | The kickoff packets: `task`, `worker`, `team`, `scoring`, `search`, `merge`, `trim`, island packets, price tables, `sections.yaml`, `code-mode.yaml`. |
| `skill/` | `.md` | `SKILL.md` and `lean-facts.md`, the skill text given to each actor. |
| `tools/` | `.yaml` | One file per tool. Each has a `description` and a `params` map. |
| `replies/` | `.yaml` and `.md` | Text of tool replies, one file per tool family. |
| `messages/` | `.yaml` and `.md` | Notices, errors, continuation prompts, compaction memory, salvage text, and `footer.md`. |

## Templates

A `.md` file is one template, keyed by its path without the extension. A key inside a `.yaml` file is addressed as `file.key`, for example `messages/errors.proof_utility_parse`. Tool text uses `tools/<tool>.description` and `tools/<tool>.params.<param>`.

- Placeholders are `{name}` or `{name:fmt}`. The formats are `d`, `.Nf`, and `g`.
- Literal braces are written `{{` and `}}`.
- Rendering is strict. Every placeholder needs a value or a `numbers.yaml` entry, and every supplied value must be used.
- Templates hold no logic. Python or TypeScript computes conditionals, plurals, sorting, and ready-made fragments and passes them as values.
- YAML files use two-space indentation. Values are plain strings, JSON double-quoted strings, or `|` and `|-` block scalars. Lists, anchors, and flow style are not supported.

## numbers.yaml

Plain scalars are numbers available to every template and to the extension. Names group by purpose: search and read limits (`search_hits_default`, `read_source_lines`), goal and scratch limits (`goal_try_max`, `scratch_max_chars`), packet sizing (`packet_max_chars`, `packet_goals`, `packet_library`), orchestration thresholds (`stall_same_step`, `merge_auto_poll_seconds`, `merge_record_tokens`), and code mode (`code_mode_max_calls`, `code_mode_parallel`, `code_mode_seconds`, `code_mode_output_chars`).

The `budget` map holds word ceilings that tests enforce: `static_words`, `packet_words`, `worker_words`, `reply_words`, `nudge_words`, and `island_words`. The comments above each ceiling record why it last changed.

## Per-theorem numbers

Exchange rates and token examples are not in `numbers.yaml`. The packet builder computes them for each theorem from the pinned denominators and passes them to `packet/scoring`: `reference_tokens`, `reference_heartbeats`, `points_per_token`, `points_per_100_heartbeats`, `points_per_lost_version`, `example_short`, `example_pair`. See [scoring](scoring.md).

## Overriding the folder

Set `ARENA_TEXT_DIR` to read text from another directory. Python reads it in `arena/text.py` and the extension in `extensions/text.ts`.
