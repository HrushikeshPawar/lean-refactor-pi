"""Per-problem spend table of a prepared submission, as markdown and LaTeX."""

from __future__ import annotations

import json
from pathlib import Path

from arena import engine


def totals(provenance: dict) -> dict[str, float]:
    problems = provenance.get("problems", provenance)
    return {name: round(float(entry.get("spend_usd") or 0), 6) for name, entry in problems.items()}


def _summary(spend: dict[str, float]) -> tuple[float, float, float]:
    values = list(spend.values())
    return sum(values), (sum(values) / len(values) if values else 0.0), max(values, default=0.0)


def markdown(spend: dict[str, float]) -> str:
    total, mean, top = _summary(spend)
    lines = ["| Problem | Spend (USD) |", "| --- | ---: |"]
    lines += [f"| {name} | {usd:.4f} |" for name, usd in spend.items()]
    lines += [f"| **Total** | {total:.4f} |", f"| **Mean per problem** | {mean:.4f} |", f"| **Maximum per problem** | {top:.4f} |"]
    return "\n".join(lines) + "\n"


def latex(spend: dict[str, float]) -> str:
    total, mean, top = _summary(spend)

    def esc(text: str) -> str:
        return text.replace("\\", "\\textbackslash{}").replace("_", "\\_").replace("&", "\\&").replace("%", "\\%")

    rows = [f"{esc(name)} & {usd:.4f} \\\\" for name, usd in spend.items()]
    tail = [f"Total & {total:.4f} \\\\", f"Mean per problem & {mean:.4f} \\\\", f"Maximum per problem & {top:.4f} \\\\"]
    body = [*rows, "\\hline", *tail]
    return "\n".join(["\\begin{tabular}{lr}", "Problem & Spend (USD) \\\\", "\\hline", *body, "\\end{tabular}"]) + "\n"


def write_tables(name: str) -> list[Path]:
    directory = engine.RUNS_ROOT / "submission" / name
    provenance = directory / "provenance.json"
    if not provenance.is_file():
        raise SystemExit(f"budget-table: {provenance} not found; run `uv run arena submit` first")
    spend = totals(json.loads(provenance.read_text()))
    paths = [directory / "budget.md", directory / "budget.tex"]
    paths[0].write_text(markdown(spend))
    paths[1].write_text(latex(spend))
    return paths
