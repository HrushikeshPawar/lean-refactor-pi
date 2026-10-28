# How to run on several accounts

Each account is one Pi agent directory that holds its own login. A campaign can run one lane per agent directory, with one run at a time on each lane. The `accounts` addon reports quota and writes the lanes file.

## Describe the accounts

Copy `addons/accounts/accounts.yaml.example` to `addons/accounts/accounts.yaml`, the default config path, and edit it. Keys stay inside each agent directory. The config file holds none.

Set `name`, `kind` (`opencode-go` or `codex`), `agent_dir`, and `limits` for each account. OpenCode Go limits are USD billed, with the peak-hour 2x applied. Codex limits are percent used. `accounts.yaml` is git-ignored. Pass `--config PATH` to use another file.

## Check the quota

```sh
uv run accounts status
```

This prints each account's 5-hour, weekly, and monthly use.

## Write the lanes file

```sh
uv run accounts lanes --out lanes.yaml
```

The file is a list of `{name, agent_dir}` entries for accounts that still have headroom.

## Start the campaign on the lanes

Pass `--lanes` in place of `--agent-dir`. Rows are dealt to lanes in turn, and all replicates of a row stay on one lane.

```sh
uv run arena campaign --prefix final --profile subscription --lanes lanes.yaml --rows ROW1,ROW2,ROW3 --replicates 1
```

Do not combine `--lanes` with `--jobs`. About three lanes of Sol plus DeepSeek fit in 30 GB of RAM.

## Resume runs stopped by a usage limit

When an account hits its limit, its run stops with `stop_reason: usage_limit`. List those runs and get the resume command.

```sh
uv run accounts resume-stopped
```

The command prints an `arena campaign --resume ... --lanes ...` line for accounts with room. Run it. A resumed run keeps its session and spend, and may continue under a different agent directory.
