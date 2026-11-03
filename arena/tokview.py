"""Where a proof's graded tokens go: costliest lines and repeated spans, exact and computed from the text alone."""

from __future__ import annotations

import re

from arena import text

_IDENT = r"[A-Za-z_Ͱ-Ͽἀ-῿][\w'₀-₉.]*"
_WORD = re.compile(r"(?<![\w.'])[A-Za-z_Ͱ-Ͽἀ-῿][\w'₀-₉]*(?![\w.'])")
_SHORT = re.compile(r"^(?:h[\w'₀-₉]*|[a-zA-Z]|[a-zA-Z][0-9₀-₉']*|[α-ωΑ-Ω][0-9₀-₉']*|ih\w*|key)$")
_NOT_NAMES = frozenset(
    ["by", "fun", "λ", "at", "with", "from", "using", "only", "in", "then", "else", "if", "let", "have", "show", "suffices", "calc", "match", "do", "this", "generalizing", "intro", "intros", "rintro", "exact", "refine", "apply", "rw", "rcases", "obtain", "cases", "induction", "constructor", "use", "left", "right", "rfl", "simp", "simpa", "simp_all", "norm_num", "linarith", "nlinarith", "omega", "positivity", "ring", "field_simp", "specialize", "subst", "revert", "unfold", "change", "convert", "congr", "ext", "funext", "aesop", "split", "first", "try", "repeat", "case", "next", "conv", "set", "generalize", "symm", "exfalso", "contradiction", "by_contra", "by_cases", "push_neg", "all_goals", "any_goals", "decide", "fin_cases", "interval_cases", "filter_upwards", "gcongr", "rename_i", "sorry", "and_intros", "exists", "existsi", "rewrite"]
)
PLACEHOLDER = "LOC"


def _local_names(body: str) -> set[str]:
    """Names the proof body binds: binder lists, `have` names, rcases/obtain patterns, case and next arguments."""
    names: set[str] = set()
    for raw in body.splitlines():
        line = raw.split("--")[0]
        for m in re.finditer(r"\b(?:intro|intros|rintro|rename_i|fun|λ|∀|∃|∃!)\b([^=:]*?)(?:=>|,|:(?!=)|$|<;>|;)", line):
            names.update(re.findall(_IDENT, m.group(1)))
        for m in re.finditer(r"\bobtain\b(.*?):=", line):
            names.update(re.findall(_IDENT, m.group(1)))
        for m in re.finditer(r"\b(?:rcases|cases'?|induction'?|by_cases)\b.*?\bwith\b(.*)$", line):
            names.update(re.findall(_IDENT, m.group(1)))
        for m in re.finditer(r"\b(?:case\s+\S+|next)(.*?)=>", line):
            names.update(re.findall(_IDENT, m.group(1)))
        for m in re.finditer(rf"\b(?:have|haveI|let|set|suffices|generalize)\s+({_IDENT})\s*(?::|:=|\s)", line):
            names.add(m.group(1))
        for m in re.finditer(rf"\bby_contra!?\s+({_IDENT})", line):
            names.add(m.group(1))
    return names - _NOT_NAMES - {"with", "at", "in", "only", "using", "_", "from"}


def alpha_renamed(proof: str) -> str:
    """The proof with every local name after `:= by` replaced by one placeholder, so spans that differ only in
    local names read as equal."""
    marker = proof.find(":= by")
    if marker < 0:
        return proof
    head, rest = proof[: marker + len(":= by")], proof[marker + len(":= by") :]
    locals_ = _local_names(rest)

    def swap(match: re.Match) -> str:
        word = match.group(0)
        return PLACEHOLDER if word in locals_ or (_SHORT.match(word) and word not in _NOT_NAMES and word != "this") else word

    return head + _WORD.sub(swap, rest)


def costly_lines(proof: str) -> tuple[list[dict], bool, int | None]:
    """(the costliest lines as `{line, tokens, text}`, whether the empty line after a declaration-final `:=` is
    counted, the proof's graded total). Lines come back empty when the per-line count cannot be tied to the total."""
    from arena.engine import _proof_length
    from arena.profile import _line_token_counts, _mask_comments

    try:
        total = _proof_length(proof)
    except ValueError:
        return [], False, None
    counts = _line_token_counts(proof, total)
    empty_after_decl = False
    if counts is None:
        counts = _line_token_counts(proof, total - 1)
        empty_after_decl = counts is not None
    if counts is None:
        return [], False, total
    masked = _mask_comments(proof).splitlines()
    cap = int(text.numbers()["token_lines_max"])
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:cap]
    shown = int(text.numbers()["token_line_chars"])
    rows = []
    for line, tokens in ranked:
        source = " ".join(masked[line - 1].split())
        rows.append({"line": line, "tokens": tokens, "text": source if len(source) <= shown else source[: shown - 1] + "…"})
    return rows, empty_after_decl, total


def repeated_spans(proof: str) -> tuple[list[dict], list[dict]]:
    """(plain repeats, same-shape repeats needing parameters), each `{text, count, tokens, saved_tokens}`."""
    from arena import campaign

    plain = campaign.repeated_text(proof, 0.0)
    numbers = text.numbers()
    min_count, min_span = int(numbers["token_shape_min_count"]), int(numbers["token_shape_min_tokens"])
    seen = {(row["count"], row["tokens"]) for row in plain}  # the same spans, seen again after renaming
    shaped = []
    for row in campaign.repeated_text(alpha_renamed(proof), 0.0):
        params = min(row["text"].count(PLACEHOLDER), int(numbers["token_shape_params_max"]))
        saved = row["saved_tokens"] - params * (row["count"] + 1)
        if PLACEHOLDER in row["text"] and row["count"] >= min_count and row["tokens"] >= min_span and saved > 0 and (row["count"], row["tokens"]) not in seen:
            shaped.append({**row, "saved_tokens": saved})
    return plain, shaped


def _repeat_line(row: dict) -> str:
    return text.render(
        "replies/tools.token_repeat_line", count=row["count"], tokens=row["tokens"], saved_tokens=row["saved_tokens"], text=row["text"]
    )


def token_lines(node: str, proof: str) -> list[str]:
    """The diagnose reply's token section: empty when the proof gives nothing to show."""
    rows, empty_after_decl, total = costly_lines(proof)
    plain, shaped = repeated_spans(proof)
    body = [
        text.render("replies/tools.token_line", line=row["line"], tokens=row["tokens"], text=row["text"]) for row in rows
    ]
    if plain:
        body.append(text.render("replies/tools.token_repeat_head"))
        body.extend(_repeat_line(row) for row in plain)
    if shaped:
        body.append(text.render("replies/tools.token_shape_head", placeholder=PLACEHOLDER))
        body.extend(_repeat_line(row) for row in shaped)
    if empty_after_decl:
        body.append(text.render("replies/tools.token_empty_after_decl"))
    if not body:
        return []
    return [text.render("replies/tools.token_head", node=node, total=total), *body]
