"""Load and validate the central model configuration, models.yaml.

Only the YAML subset that file uses is parsed (nested maps, flow lists and maps, scalars,
comments), so the harness needs no YAML dependency. `pi_json` is what the Arena extension and the offline test
provider read: the models, and the providers the extension registers with Pi.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "models.yaml"
PRICE_KEYS = ("input", "output", "cache_read", "cache_write")
POSITIVE = ("context_window", "max_tokens", "request_output_tokens")
WEEKDAY_NAMES = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")  # datetime.weekday() order
_CLOCK = r"(?:[01]\d|2[0-3]):[0-5]\d|24:00"
_WINDOW = re.compile(rf"({_CLOCK})-({_CLOCK})")


class ModelConfigError(ValueError):
    pass


def _scalar(text: str):
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d*|-?\.\d+", text):
        return float(text)
    return {"true": True, "false": False, "null": None}.get(text, text)


def _split_flow(text: str) -> list[str]:
    parts, depth, quote, start = [], 0, "", 0
    for index, char in enumerate(text):
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(text[start:index])
            start = index + 1
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


def _value(text: str):
    text = text.strip()
    if text.startswith("["):
        return [_value(part) for part in _split_flow(text[1:-1])]
    if text.startswith("{"):
        out = {}
        for part in _split_flow(text[1:-1]):
            key, _, rest = part.partition(":")
            out[key.strip()] = _value(rest)
        return out
    return _scalar(text)


def _strip_comment(line: str) -> str:
    quote = ""
    for index, char in enumerate(line):
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#" and (index == 0 or line[index - 1] in " \t"):
            return line[:index]
    return line


def parse(text: str) -> dict:
    lines = [
        (len(raw) - len(raw.lstrip(" ")), raw.strip()) for raw in map(_strip_comment, text.splitlines()) if raw.strip()
    ]
    root: dict = {}
    stack = [(-1, root)]
    for index, (indent, line) in enumerate(lines):
        key, colon, rest = line.partition(":")
        if not colon:
            raise ModelConfigError(f"models.yaml: cannot read line {line!r}")
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if rest.strip():
            parent[key.strip()] = _value(rest)
        else:
            if index + 1 >= len(lines) or lines[index + 1][0] <= indent:
                raise ModelConfigError(f"models.yaml: {key.strip()!r} has no value")
            child: dict = {}
            parent[key.strip()] = child
            stack.append((indent, child))
    return root


def _number(owner: str, key: str, value, integer: bool = False) -> None:
    ok = isinstance(value, int) if integer else isinstance(value, (int, float))
    if isinstance(value, bool) or not ok or value <= 0:
        raise ModelConfigError(
            f"models.yaml: {owner}.{key} must be a positive {'integer' if integer else 'number'}, got {value!r}"
        )


def _price(owner: str, price) -> None:
    if not isinstance(price, dict) or set(price) != set(PRICE_KEYS):
        raise ModelConfigError(f"models.yaml: {owner} needs exactly {', '.join(PRICE_KEYS)}")
    for key, value in price.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise ModelConfigError(f"models.yaml: {owner}.{key} must be a non-negative number, got {value!r}")


def _clock_minutes(clock: str) -> int:
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def _window(window) -> tuple[int, int] | None:
    """A `HH:MM-HH:MM` UTC window as minutes from midnight, or None when it is malformed or empty."""
    match = _WINDOW.fullmatch(window) if isinstance(window, str) else None
    if match is None:
        return None
    start, end = (_clock_minutes(part) for part in match.groups())
    return (start, end) if start < end else None


def _peak(owner: str, peak) -> None:
    if not isinstance(peak, dict) or set(peak) != {"multiplier", "weekdays", "utc"}:
        raise ModelConfigError(f"models.yaml: {owner}.peak needs multiplier, weekdays and utc")
    multiplier = peak["multiplier"]
    if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float)) or multiplier <= 1:
        raise ModelConfigError(f"models.yaml: {owner}.peak.multiplier must be a number above 1, got {multiplier!r}")
    weekdays = peak["weekdays"]
    if not isinstance(weekdays, list) or not weekdays or any(day not in WEEKDAY_NAMES for day in weekdays):
        raise ModelConfigError(f"models.yaml: {owner}.peak.weekdays must be a list of {', '.join(WEEKDAY_NAMES)}")
    windows = peak["utc"]
    if not isinstance(windows, list) or not windows or any(_window(window) is None for window in windows):
        raise ModelConfigError(f"models.yaml: {owner}.peak.utc must be a list of HH:MM-HH:MM UTC windows, start before end")


def validate(config: dict) -> dict:
    for key in ("provider", "models", "thinking", "provider_timeout_ms", "outage_limit_ms", "retry"):
        if key not in config:
            raise ModelConfigError(f"models.yaml: missing {key}")
    _number("", "provider_timeout_ms", config["provider_timeout_ms"], integer=True)
    _number("", "outage_limit_ms", config["outage_limit_ms"], integer=True)
    if "stream_idle_s" in config:
        _number("", "stream_idle_s", config["stream_idle_s"])
    retry = config["retry"]
    if not isinstance(retry, dict):
        raise ModelConfigError("models.yaml: retry must be a map")
    for key in ("max_retries", "base_delay_ms", "max_delay_ms"):
        _number("retry", key, retry.get(key), integer=True)
    thinking = config["thinking"]
    if not isinstance(thinking, dict) or thinking.get("default") not in (thinking.get("levels") or ()):
        raise ModelConfigError("models.yaml: thinking.default must be one of thinking.levels")
    models = config["models"]
    if not isinstance(models, dict) or not models:
        raise ModelConfigError("models.yaml: models must list at least one model")
    for name, model in models.items():
        if not isinstance(model, dict):
            raise ModelConfigError(f"models.yaml: {name} must be a map")
        if "tool_turn_reasoning_effort" in model and (
            not isinstance(model["tool_turn_reasoning_effort"], str) or not model["tool_turn_reasoning_effort"]
        ):
            raise ModelConfigError(f"models.yaml: {name}.tool_turn_reasoning_effort must be a non-empty string")
        _price(f"{name}.price", model.get("price"))
        for key in POSITIVE:
            _number(name, key, model.get(key), integer=True)
        if model["request_output_tokens"] > model["max_tokens"]:
            raise ModelConfigError(f"models.yaml: {name}.request_output_tokens exceeds max_tokens")
        if ("high_price" in model) != ("high_context_threshold" in model):
            raise ModelConfigError(f"models.yaml: {name} needs high_price and high_context_threshold together")
        if "high_price" in model:
            _price(f"{name}.high_price", model["high_price"])
            _number(name, "high_context_threshold", model["high_context_threshold"], integer=True)
        if "peak" in model:
            _peak(name, model["peak"])
        compaction = model.get("compaction")
        if not isinstance(compaction, dict):
            raise ModelConfigError(f"models.yaml: {name}.compaction is required")
        for key in ("at_tokens", "keep_recent_tokens"):
            _number(f"{name}.compaction", key, compaction.get(key), integer=True)
        if compaction["at_tokens"] >= model["context_window"]:
            raise ModelConfigError(f"models.yaml: {name}.compaction.at_tokens must be below context_window")
    providers = config.get("providers") or {}
    for name, provider in providers.items():
        for key in ("base_url", "api", "api_key_env"):
            if not isinstance(provider, dict) or not isinstance(provider.get(key), str):
                raise ModelConfigError(f"models.yaml: providers.{name}.{key} is required")
    for name, model in models.items():
        provider = model.get("provider", config["provider"])
        builtin = config.get("builtin_providers") or []
        if provider != config["provider"] and provider not in providers and provider not in builtin:
            raise ModelConfigError(f"models.yaml: {name}.provider {provider!r} is neither the default, in providers, nor in builtin_providers")
        if provider in providers and not isinstance(model.get("reasoning"), bool):
            raise ModelConfigError(f"models.yaml: {name}.reasoning (true/false) is required for a registered provider")
    for name, preset in (config.get("presets") or {}).items():
        unknown = [model for model in preset.get("models", []) if model not in models]
        if unknown:
            raise ModelConfigError(f"models.yaml: preset {name} names unknown models {unknown}")
    return config


@cache
def load(path: Path = PATH) -> dict:
    try:
        return validate(parse(path.read_text()))
    except OSError as error:
        raise ModelConfigError(f"cannot read {path}: {error}") from error


def models() -> tuple[str, ...]:
    return tuple(load()["models"])


def _utc(when: datetime) -> datetime:
    if when.tzinfo is None:
        raise ValueError("peak pricing needs a timezone-aware time")
    return when.astimezone(timezone.utc)


def in_peak(name: str, when: datetime, config: dict | None = None) -> bool:
    """True when the model bills at its peak multiplier at `when`. A model with no `peak` block never does."""
    peak = (config or load())["models"][name].get("peak")
    if peak is None:
        return False
    moment = _utc(when)
    minute = moment.hour * 60 + moment.minute
    return WEEKDAY_NAMES[moment.weekday()] in peak["weekdays"] and any(
        start <= minute < end for start, end in map(_window, peak["utc"])
    )


def peak_multiplier(name: str, when: datetime, config: dict | None = None) -> float:
    """The factor a call's actual cost is scaled by at `when`: the peak multiplier at peak, else 1.0."""
    peak = (config or load())["models"][name].get("peak")
    return float(peak["multiplier"]) if peak is not None and in_peak(name, when, config) else 1.0


def next_off_peak(name: str, when: datetime, config: dict | None = None) -> datetime:
    """The first UTC instant at or after `when` that is off-peak (`when` itself when it already is)."""
    config = config or load()
    moment = _utc(when)
    if not in_peak(name, moment, config):
        return moment
    # A peak ends at the close of one of its windows, so the first off-peak instant is one of those closes.
    midnight = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    for offset in range(8):
        day = midnight + timedelta(days=offset)
        for _, end in sorted(map(_window, config["models"][name]["peak"]["utc"])):
            close = day + timedelta(minutes=end)
            if close > moment and not in_peak(name, close, config):
                return close
    raise ValueError(f"{name} has no off-peak instant within a week")


def _camel(key: str) -> str:
    head, *tail = key.split("_")
    return head + "".join(part.capitalize() for part in tail)


def _camelize(value):
    if isinstance(value, dict):
        return {_camel(key): _camelize(item) for key, item in value.items()}
    return value


def provider(name: str, config: dict | None = None) -> str:
    config = config or load()
    return config["models"][name].get("provider", config["provider"])


def pi_model(name: str, config: dict | None = None) -> str:
    """The `provider/id` Pi selects for one models.yaml entry."""
    config = config or load()
    return f"{provider(name, config)}/{config['models'][name].get('id', name)}"


def pi_providers(config: dict | None = None) -> dict:
    """`pi.registerProvider` arguments for every provider Pi does not ship, with the models that name it."""
    config = config or load()
    out = {}
    for key, row in (config.get("providers") or {}).items():
        models = [
            {
                "id": model.get("id", name),
                "name": model.get("name", name),
                "reasoning": model["reasoning"],
                "input": ["text"],
                "cost": _camelize(model["price"]),
                "contextWindow": model["context_window"],
                "maxTokens": model["max_tokens"],
                **({"compat": _camelize(model["compat"])} if "compat" in model else {}),
                **({"thinkingLevelMap": model["thinking_level_map"]} if "thinking_level_map" in model else {}),
            }
            for name, model in config["models"].items()
            if model.get("provider") == key
        ]
        out[key] = {"baseUrl": row["base_url"], "api": row["api"], "apiKey": f"${row['api_key_env']}", "models": models}
    return out


def pi_json(config: dict | None = None) -> str:
    """The ARENA_MODELS_JSON shape: camelCase models plus the providers the extension registers."""
    config = config or load()
    return json.dumps(
        {"provider": config["provider"], "models": _camelize(config["models"]), "providers": pi_providers(config)},
        separators=(",", ":"),
    )


def pi_catalog(provider_name: str, home: Path | None = None) -> dict[str, dict]:
    """The installed Pi's built-in catalog for one provider, by model id; empty when Pi is not installed."""
    home = home or Path.home()
    install = home / ".pi/agent/install"
    try:
        version = (install / "current-version").read_text().strip()
        data = json.loads(
            (
                install
                / "releases"
                / version
                / "node_modules/@earendil-works/pi-ai/dist/providers/data"
                / f"{provider_name}.json"
            ).read_text()
        )
    except (OSError, ValueError):
        return {}
    return {row["id"]: row for rows in data.values() for row in rows.values() if isinstance(row, dict) and "id" in row}


def catalog_price_problems(config: dict | None = None, home: Path | None = None) -> list[str]:
    """Models whose models.yaml price differs from the price Pi charges them at.

    Pi computes each call's cost from its own catalog for the providers it ships, and the spend stop sums those
    costs, so a catalog price that drifted from the provider's bill makes the stop wrong. Registered providers are
    priced from models.yaml itself and cannot drift. A model missing from an installed catalog is a problem too.
    """
    home = home or Path.home()
    config = config or load()
    problems = []
    for name, model in config["models"].items():
        provider_name = provider(name, config)
        if provider_name in (config.get("providers") or {}):
            continue
        catalog = pi_catalog(provider_name, home)
        if not catalog:
            continue  # Pi is not installed here
        row = catalog.get(model.get("id", name))
        if row is None:
            problems.append(f"{name}: not in Pi's {provider_name} catalog")
            continue
        expected = _camelize(model["price"])
        actual = {key: row.get("cost", {}).get(key) for key in expected}
        if any(actual[key] is None or abs(actual[key] - value) > 1e-9 for key, value in expected.items()):
            problems.append(f"{name}: models.yaml price {expected} but Pi charges {actual}")
    return problems


# Offline readiness only. These figures describe the shared stop; this module never charges or edits caps.
SPEND_STOP_USD = Decimal("2.50")
HEADROOM_USD = Decimal("0.50")
# One Sol session and four active DeepSeek sessions (the worker slots). Not a measured concurrency; Lean checks beyond
# the session's Lean workers queue (lean_session.MODEL_QUEUE_TIMEOUT).
_SESSION_CONCURRENCY = {"gpt-6.1-sol": 1, "deepseek-v4.1-flash": 4}
_SOL = "gpt-6.1-sol"
_DEEPSEEK = "deepseek-v4.1-flash"
_MILLION = Decimal(1_000_000)


def _money(tokens: int, per_million) -> Decimal:
    return Decimal(tokens) * Decimal(str(per_million)) / _MILLION


def _usd(amount: Decimal | None) -> str | None:
    return None if amount is None else f"{amount:.4f}"


def _cap_rate(value) -> Decimal | None:
    if isinstance(value, bool):
        return None
    try:
        rate = Decimal(str(value))
    except InvalidOperation:
        return None
    return rate if rate.is_finite() and rate >= 0 else None


def _cap_output_cost(model: dict) -> Decimal | None:
    price = model.get("price") or {}
    tokens = model.get("request_output_tokens")
    rate = _cap_rate(price.get("output")) if isinstance(price, dict) else None
    if not isinstance(tokens, int) or isinstance(tokens, bool) or tokens <= 0 or rate is None:
        return None
    return _money(tokens, rate)


def _cap_fits_context(model: dict, input_tokens: int) -> bool:
    limits = (model.get("context_window"), model.get("request_output_tokens"), model.get("max_tokens"))
    if any(not isinstance(value, int) or isinstance(value, bool) or value <= 0 for value in limits):
        return False
    context, output, maximum = limits
    return output <= maximum and input_tokens + output <= context


def _cap_catalog_evidence(config: dict, home: Path) -> tuple[str, dict]:
    catalogs = {}
    evidence = {}
    for name, model in config.get("models", {}).items():
        if not isinstance(model, dict):
            continue
        provider_name = model.get("provider", config.get("provider"))
        if provider_name in (config.get("providers") or {}):
            evidence[name] = {"status": "configured_registration"}
            continue
        if provider_name not in catalogs:
            catalogs[provider_name] = pi_catalog(provider_name, home)
        catalog = catalogs[provider_name]
        row = catalog.get(model.get("id", name))
        actual = row.get("cost") or {} if row is not None else {}
        expected = _camelize(model.get("price") or {})
        if row is None:
            status = "missing_model" if catalog else "missing_catalog"
        else:
            status = (
                "matches"
                if expected
                and all(
                    _cap_rate(actual.get(key)) is not None and _cap_rate(actual.get(key)) == _cap_rate(value)
                    for key, value in expected.items()
                )
                else "differs"
            )
        evidence[name] = {
            "status": status,
            "provider": provider_name,
            "model_id": model.get("id", name),
            "cost": actual or None,
            "context_window": row.get("contextWindow") if row is not None else None,
            "max_tokens": row.get("maxTokens") if row is not None else None,
        }
    compared = [row["status"] for row in evidence.values() if row["status"] != "configured_registration"]
    parity = (
        "differs"
        if "differs" in compared
        else "matches"
        if compared and all(status == "matches" for status in compared)
        else "not_compared"
    )
    return parity, evidence


def cap_exposure_report(config: dict, *, home: Path | None = None) -> dict:
    """Offline cap-exposure report. Does not reserve money, edit caps, or call a provider.

    Illustrations use configured prices and the payload output ceiling. They are not an audited
    worst case and they are not actual billed usage. This implementation returns `exposed` or
    `not_established`; `assured` remains reserved for a complete audited bound. Exposure requires
    an illustration that fits the configured context and output limits. Missing limits are not zero.
    """
    models_cfg = config.get("models") or {}
    sol = models_cfg.get(_SOL) or {}
    deepseek = models_cfg.get(_DEEPSEEK) or {}
    unknowns = [
        "The illustrations omit retries, compaction, cache writes, and reasoning tokens beyond the payload output ceiling.",
        "This report does not read actual billed usage.",
        "In-flight requests can settle after the $2.50 stop; no reservation closes that overshoot.",
    ]
    identity_source = {
        "configuration": config,
        "spend_stop_usd": str(SPEND_STOP_USD),
        "headroom_usd": str(HEADROOM_USD),
        "session_concurrency": _SESSION_CONCURRENCY,
    }
    identity = hashlib.sha256(json.dumps(identity_source, sort_keys=True, default=str).encode()).hexdigest()

    sol_output = _cap_output_cost(sol)
    deepseek_output = _cap_output_cost(deepseek)
    illustrations = {
        "sol_output_usd": _usd(sol_output),
        "deepseek_output_usd": _usd(deepseek_output),
        "three_model_outputs_usd": _usd(
            None if sol_output is None or deepseek_output is None else sol_output + 2 * deepseek_output
        ),
        "sol_100k_uncached_input_plus_output_usd": None,
    }
    sol_price = sol.get("price") if isinstance(sol.get("price"), dict) else {}
    input_rate = _cap_rate(sol_price.get("input"))
    witness = None
    if sol_output is not None and input_rate is not None:
        witness = _money(100_000, input_rate) + sol_output
        illustrations["sol_100k_uncached_input_plus_output_usd"] = _usd(witness)
    else:
        unknowns.append(
            "gpt-6.1-sol has no finite effective output limit or uncached input price, so its exposure is not established."
        )

    fits = {
        "sol_output_usd": _cap_fits_context(sol, 0),
        "deepseek_output_usd": _cap_fits_context(deepseek, 0),
        "three_model_outputs_usd": _cap_fits_context(sol, 0) and _cap_fits_context(deepseek, 0),
        "sol_100k_uncached_input_plus_output_usd": _cap_fits_context(sol, 100_000),
    }
    costs = {
        "sol_output_usd": sol_output,
        "deepseek_output_usd": deepseek_output,
        "three_model_outputs_usd": None
        if sol_output is None or deepseek_output is None
        else sol_output + 2 * deepseek_output,
        "sol_100k_uncached_input_plus_output_usd": witness,
    }
    witnesses = [(amount, name) for name, amount in costs.items() if amount is not None and fits[name]]
    largest = max(witnesses, default=None)
    status = "exposed" if largest is not None and largest[0] > HEADROOM_USD else "not_established"
    if not fits["sol_100k_uncached_input_plus_output_usd"]:
        unknowns.append("The 100K Sol illustration is not established to fit the configured context/output limits.")
    if status == "not_established":
        unknowns.append("No feasible illustration proves exposure; the complete worst-case bound remains unaudited.")

    catalog_parity, catalog_evidence = _cap_catalog_evidence(config, home or Path.home())
    if catalog_parity != "matches":
        unknowns.append("Configured prices alone do not establish provider/catalog parity.")

    assessed = []
    for name, model in models_cfg.items():
        if not isinstance(model, dict):
            continue
        price = model.get("price") if isinstance(model.get("price"), dict) else None
        provider_name = model.get("provider", config.get("provider"))
        registered = provider_name in (config.get("providers") or {})
        assessed.append(
            {
                "name": name,
                "provider": provider_name,
                "price_source": "catalog_matches_configured"
                if not registered and catalog_evidence[name]["status"] == "matches"
                else "configured",
                "price": price,
                "context_window": model.get("context_window"),
                "max_tokens": model.get("max_tokens"),
                "request_output_tokens": model.get("request_output_tokens"),
                "compaction": model.get("compaction"),
                "high_price": model.get("high_price"),
                "high_context_threshold": model.get("high_context_threshold"),
                "reasoning": model.get("reasoning"),
                "output_cost_usd": _usd(_cap_output_cost(model)),
                "sessions": _SESSION_CONCURRENCY.get(name),
            }
        )

    return {
        "status": status,
        "owner_go_nogo_required": True,
        "headroom_usd": "0.50",
        "spend_stop_usd": "2.50",
        "illustrations": illustrations,
        "illustration_fits_configured_limits": fits,
        "exposure_witness": {"component": largest[1], "usd": format(largest[0], "f")} if status == "exposed" else None,
        "worst_case_bound_usd": None,
        "actual_billed_usd": None,
        "catalog_parity": catalog_parity,
        "catalog_evidence": catalog_evidence,
        "catalog_identity": hashlib.sha256(
            json.dumps(catalog_evidence, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "session_concurrency": dict(_SESSION_CONCURRENCY),
        "concurrency_source": "v8_decision_13_assumption",
        "retry": config.get("retry"),
        "models": assessed,
        "configuration_identity": identity,
        "unknowns": unknowns,
        "mutates_spend_policy": False,
    }
