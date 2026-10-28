# How to edit agent text

Every string a model sees lives in `agent-text/`. Code holds no model-facing prose.

## Find the text

- `agent-text/packet/` holds the task packet templates, such as `task.md`, `worker.md`, and `scoring.md`.
- `agent-text/messages/` holds notices and continuation messages, as YAML.
- `agent-text/replies/` holds tool replies, as YAML.
- `agent-text/tools/` and `agent-text/tool-schemas.json` describe the tools.
- `agent-text/numbers.yaml` holds numbers that every template can use.
- `agent-text/rules.yaml`, `shown.yaml`, `cards.json`, and `skill/` hold rules, where each text is shown, cards, and the skill text.

`agent-text/README.md` states the template syntax. Placeholders are `{name}` or `{name:fmt}` with formats `d`, `.Nf`, and `g`. Write literal braces as `{{` and `}}`. Rendering is strict, so a missing or unused value is an error. Keep templates free of logic. Put conditionals and sorting in Python or TypeScript and pass the finished fragments as values.

## Change a template

1. Edit the file. Keep numbers in `numbers.yaml`, not in the sentence.
2. Render it to see the result.

```sh
uv run arena-check text render --list
```

`--list` shows every template key. Pass `--key KEY` to render one.

3. Regenerate the word-budget table in `agent-text/README.md`.

```sh
uv run arena-check text budget --write
```

## Run the text tests

Run `uv run pytest -q -p no:cacheprovider tests/test_text.py tests/test_text_lint.py` from the repo root.

`tests/test_text.py` checks rendering, strict placeholders, and the budget table. `tests/test_text_lint.py` fails when a long literal sits in an agent-facing Python or TypeScript file. If it fails, move the sentence into `agent-text/`.
