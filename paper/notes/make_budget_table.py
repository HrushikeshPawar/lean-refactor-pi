"""Build sections/appendix_budget.tex from the README per-row table."""
import re, statistics, sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
text = (root / "README.md").read_text()
block = text.split("### Rows (sorted by score, descending)")[1]
rows = []
for line in block.splitlines():
    if line.startswith("## "):
        break
    m = re.match(r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*(-?[\d.]+)\s*\|\s*(\d+) / (\d+)\s*\|\s*(\d+) / (\d+)\s*\|\s*([\d.]+)\s*\|", line)
    if m:
        rows.append(m.groups())
assert len(rows) == 60, len(rows)

def esc(s):
    s = s.replace("ι", "@IOTA@").replace("\\", "").replace("_", r"\_")
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", r"\\allowbreak{}", s)
    return s.replace(r"\_", r"\_\allowbreak{}").replace("@IOTA@", r"$\iota$")

def n(x):
    return f"{int(x):,}".replace(",", r"\,")

costs = [float(r[7]) for r in rows]
total, mean, mx = sum(costs), sum(costs) / 60, max(costs)
print(f"total {total:.2f} mean {mean:.2f} max {mx:.2f} median {statistics.median(costs):.2f}")
assert (f"{total:.2f}", f"{mean:.2f}", f"{mx:.2f}") == ("117.57", "1.96", "2.66")

out = [r"\section{Per-problem spend and results}\label{app:budget}", "",
 r"Table~\ref{tab:budget-rows} lists all 60 problems in score order. Tokens and heartbeats are the submitted proof against the reference proof. Cost is in US\$ at list prices, as described in Section~\ref{sec:budget}. For the 13 warm-up problems the cost is a flat US\$0.50 for the three Putnam problems and US\$2.50 for the other ten, as the README of the code states. The FTheory problem that kept the reference proof is costed at what its runs spent.", "",
 r"{\footnotesize", r"\setlength{\tabcolsep}{2pt}",
 r"\begin{longtable}{@{}p{0.32\textwidth}lrrrr@{}}",
 r"\caption{Per-problem results and spend for the 60 benchmark problems.}\label{tab:budget-rows}\\",
 r"\toprule Problem & Project & Score \% & Tokens & Heartbeats & Cost \\ \midrule", r"\endfirsthead",
 r"\toprule Problem & Project & Score \% & Tokens & Heartbeats & Cost \\ \midrule", r"\endhead",
 r"\bottomrule", r"\endfoot"]
for name, proj, score, t, tr, h, hr, cost in rows:
    out.append(rf"\texttt{{{esc(name)}}} & {proj} & {score} & {n(t)}/{n(tr)} & {n(h)}/{n(hr)} & {cost} \\")
out += [r"\midrule", rf"Total & & & & & {total:.2f} \\", rf"Mean & & & & & {mean:.2f} \\",
        rf"Maximum & & & & & {mx:.2f} \\", r"\end{longtable}", "}", ""]
(root / "paper/sections/appendix_budget.tex").write_text("\n".join(out))
