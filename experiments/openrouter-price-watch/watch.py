"""Poll OpenRouter's public endpoint prices for 24 h and record when they change.

Question: does DeepSeek's own OpenRouter endpoint bill peak and off-peak rates by UTC hour,
and does any Sol endpoint tier move? No API key is needed; nothing is spent.

    uv run python experiments/openrouter-price-watch/watch.py            # 24 h, every 5 min
    uv run python experiments/openrouter-price-watch/watch.py --hours 1 --every 60

Writes prices.jsonl (one row per endpoint per poll) next to this file and prints a line
whenever an endpoint's price differs from its previous poll. Ends with a table of the
distinct prices seen and the UTC hours each was seen in.
"""

import argparse
import json
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

MODELS = ["deepseek/deepseek-v4.1-flash-1017", "openai/gpt-6.1-sol"]
# The endpoints the harness routes to: DeepSeek's own, and OpenAI's tiers.
PROVIDERS = {"DeepSeek", "OpenAI"}
OUT = Path(__file__).with_name("prices.jsonl")


def per_million(value: str | None) -> float | None:
    return None if value is None else round(float(value) * 1e6, 6)


def poll() -> list[dict]:
    rows = []
    for model in MODELS:
        url = f"https://openrouter.ai/api/v1/models/{model}/endpoints"
        with urllib.request.urlopen(url, timeout=30) as response:
            endpoints = json.load(response)["data"]["endpoints"]
        for endpoint in endpoints:
            if endpoint["provider_name"] not in PROVIDERS:
                continue
            pricing = endpoint["pricing"]
            rows.append({
                "model": model,
                "tag": endpoint.get("tag"),
                "input": per_million(pricing.get("prompt")),
                "output": per_million(pricing.get("completion")),
                "cache_read": per_million(pricing.get("input_cache_read")),
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=float, default=24)
    parser.add_argument("--every", type=int, default=300, help="seconds between polls")
    args = parser.parse_args()
    deadline = time.monotonic() + args.hours * 3600
    last: dict[tuple, tuple] = {}
    seen: dict[tuple, set[str]] = {}
    while True:
        now = datetime.now(UTC)
        stamp = now.strftime("%a %H:%M")
        try:
            rows = poll()
        except OSError as error:
            print(f"{stamp} UTC  poll failed: {error}", flush=True)
            rows = []
        with OUT.open("a") as out:
            for row in rows:
                out.write(json.dumps({"ts": now.isoformat(), **row}) + "\n")
                key = (row["model"], row["tag"])
                price = (row["input"], row["output"], row["cache_read"])
                if last.get(key) != price:
                    before = "first" if key not in last else f"was {last[key]}"
                    print(f"{stamp} UTC  {row['tag']:<22} {price}  ({before})", flush=True)
                    last[key] = price
                seen.setdefault((*key, price), set()).add(now.strftime("%H"))
        if time.monotonic() + args.every > deadline:
            break
        time.sleep(args.every)
    print("\nDistinct prices (input, output, cache_read per M) and the UTC hours they were seen:")
    for (model, tag, price), hours in sorted(seen.items(), key=lambda item: (item[0][0], str(item[0][1]))):
        print(f"  {tag:<22} {price}  hours {','.join(sorted(hours))}")


if __name__ == "__main__":
    main()
