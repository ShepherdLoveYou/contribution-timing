"""Build paper/main.pdf from paper/main.md and the CT_OUT table tree.

The tables are read from ``$CT_OUT/tables`` (default ``results/tier2/tables``),
which is the Tier-2 tree the release manuscript reports; the Tier-1
``results/tables`` copy holds a one-row panel and cannot support the text.

No empirical number is typed into the manuscript: every numeric token in
``main.md`` is resolved here from a generated CSV. The PDF is typeset with
Typst (open source, Apache-2.0), using New Computer Modern for text and math.
A fixed ``SOURCE_DATE_EPOCH`` makes the binary output reproducible.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
# The manuscript is a Tier-2 artifact: Tier 1 holds a one-row panel and cannot
# support the cross-section the text reports.
TABLES = ROOT / os.environ.get("CT_OUT", "results/tier2") / "tables"
FIGURES = ROOT / os.environ.get("CT_OUT", "results/tier2") / "figures"
MD = ROOT / "paper" / "main.md"
OUT = Path(os.environ.get("CT_PAPER_OUT", str(ROOT / "paper" / "main.pdf")))
TYP = ROOT / "paper" / "main.typ"
THRESHOLD = 0.20
REPS = 2000  # placebo draws per series, from the pre-specified design
SOURCE_DATE_EPOCH = "1796256000"  # 2026-12-03T00:00:00Z, fixed for byte-stable PDFs

TABLE_COLS = {
    "t0_fetch": ["symbol", "status", "first", "last", "rows", "bytes", "error"],
    "t0_cleaning": ["symbol", "kept", "reason"],
    "t1_series": ["symbol", "market", "years", "p", "corr", "cv_a", "cv_u", "improvement", "flag"],
    "t2_factors": ["symbol", "p", "corr", "cv_a", "cv_u", "improvement", "predicted", "residual", "convention"],
    "t2b_dividend": ["symbol", "convention", "corr", "improvement"],
    "t3_families": ["symbol", "kind", "improvement"],
    "t4_funding": ["symbol", "regime", "improvement", "deployed_fraction", "avg_time_in_cash"],
    "t5_windows": ["symbol", "start", "end", "p", "corr", "improvement"],
    "t6_placebo": ["symbol", "real", "placebo_mean", "placebo_sd", "pctile"],
    "t7_predictor": ["symbol", "vr12", "corr"],
    "s1": ["mu", "sigma", "corr", "cv_a", "cv_u", "median_improvement", "win_rate"],
    "s2": ["kind", "sigma", "cv_a", "median_improvement", "win_rate"],
    "s3": ["phi", "theta", "net_improvement", "deployed_fraction"],
    "s4": ["kind", "horizon", "median_improvement", "win_rate"],
    "s5": ["process", "corr_mean"],
    "p2_validation": ["symbol", "exact", "approx", "rel_error"],
}

# Descriptive captions only; empirical numbers always come from generated CSVs.
FIGURE_TITLES = {
    "f1": "Reallocation gain and signal sign",
    "f2": "Win rate by rule family (C1)",
    "f3": "Funding cost crosses zero",
    "f4": "Market case panel (identical specification)",
}

TABLE_TITLES = {
    "t0_fetch": ("T0a", "Universe fetch audit"),
    "t0_cleaning": ("T0b", "Cleaning decisions"),
    "t1_series": ("T1", "Cross-section of contribution-timing improvements"),
    "t2_factors": ("T2", "P1 factor decomposition"),
    "t2b_dividend": ("T2b", "Price-only versus dividend-adjusted improvements"),
    "t3_families": ("T3", "Rule-family robustness"),
    "t4_funding": ("T4", "Funding regimes"),
    "t5_windows": ("T5", "Alternative moving-average windows"),
    "t6_placebo": ("T6", "Random-trigger placebo"),
    "t7_predictor": ("T7", "Variance-ratio predictor"),
    "s1": ("S1", "Drift and volatility grid"),
    "s2": ("S2", "Rule-family intensity"),
    "s3": ("S3", "Withholding grid"),
    "s4": ("S4", "Horizon"),
    "s5": ("S5", "Stochastic process"),
    "p2_validation": ("P2", "Exact versus approximate funding term"),
}

DATA = {name: pd.read_csv(TABLES / f"{name}.csv")
        for name in list(TABLE_COLS) + ["s1_drift"]}

# Regional aggregates in the Tier-2 universe; every other non-"US-" key is a
# national market and every "US-" key is a US sector or industry exposure.
REGIONAL_MARKETS = {"EAFE", "EM", "EU", "LATAM", "PACIFIC"}


def fmt(x) -> str:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if not np.isfinite(v):
        return "n/a"
    if v != 0.0 and abs(v) < 1e-4:
        return f"{v:.2e}"
    return f"{v:.4f}"


def csvstat(table: str, col: str, stat: str) -> str:
    df = DATA[table]
    if stat == "nrows":
        return str(len(df))
    if stat == "n_negative":
        col = col or "improvement"
        return str(int((df[col] < 0).sum()))
    if stat == "reps":
        return str(REPS)
    if stat in ("reallocate", "defer", "withhold"):
        return fmt(df.loc[df["regime"] == stat, col].median())
    if stat == "spread":
        means = df.groupby("kind")[col].mean()
        return fmt(means.max() - means.min())
    s = df[col].astype(float)
    if stat == "maxabs":
        return fmt(s.abs().max())
    return fmt(getattr(s, stat)())


def cell_value(table: str, symbol: str, col: str) -> str:
    """Formatted value for one row, or ``n/a`` when the row or column is absent."""
    df = DATA[table]
    if "symbol" not in df.columns or col not in df.columns:
        return "n/a"
    row = df.loc[df["symbol"].astype(str) == symbol, col]
    if row.empty:
        return "n/a"
    return fmt(row.iloc[0])


def count_rows(table: str, col: str, value: str) -> str:
    """Integer count of rows whose column equals a literal value."""
    df = DATA[table]
    if col not in df.columns:
        return "0"
    return str(int((df[col].astype(str).str.strip() == value.strip()).sum()))


def filtered_cell(table: str, filters: list[tuple[str, str]], col: str) -> str:
    """Formatted value for the row matching all key/value filters.

    Used where a table has more than one row per symbol (for example the two
    return conventions in T2b or the five rule families in T3). A missing
    table, filter column or output column falls back to ``n/a``.
    """
    df = DATA.get(table)
    if df is None or col not in df.columns:
        return "n/a"
    if any(key not in df.columns for key, _ in filters):
        return "n/a"
    mask = pd.Series(True, index=df.index)
    for key, value in filters:
        mask &= df[key].astype(str).str.strip() == value.strip()
    rows = df.loc[mask, col]
    if rows.empty:
        return "n/a"
    return fmt(rows.iloc[0])


def _dividend_pairs() -> dict[str, tuple[float, float]]:
    """Symbol -> (price improvement, adjusted improvement) from T2b."""
    df = DATA.get("t2b_dividend")
    if df is None or not {"symbol", "convention", "improvement"}.issubset(df.columns):
        return {}
    pairs: dict[str, tuple[float, float]] = {}
    for symbol, group in df.groupby("symbol"):
        price = group.loc[group["convention"].astype(str).str.strip() == "price", "improvement"]
        adj = group.loc[group["convention"].astype(str).str.strip() == "adj", "improvement"]
        if not price.empty and not adj.empty:
            pairs[symbol] = (float(price.iloc[0]), float(adj.iloc[0]))
    return pairs


def count_if(table: str, condition: str) -> str:
    """Count pairs or symbols satisfying a named, CSV-derived condition.

    A table that a results tree does not contain counts as zero, matching the
    Tier-1 fallback of ``cell``/``count``/``nunique``. An unknown condition is
    a manuscript bug and fails loudly instead of printing a silent zero.
    """
    if table == "t2b_dividend":
        pairs = _dividend_pairs()
        tests = {
            "sign_flip": lambda p, a: (p > 0) != (a > 0),
            "adj_lt_price": lambda p, a: a < p,
            "adj_gt_price": lambda p, a: a > p,
            "adj_eq_price": lambda p, a: a == p,
            "adj_ge_price": lambda p, a: a >= p,
        }
        if condition not in tests:
            raise ValueError(f"unknown countif condition: {table}:{condition}")
        return str(sum(1 for p, a in pairs.values() if tests[condition](p, a)))
    if table == "t3_families" and condition == "sign_flip_symbols":
        df = DATA.get("t3_families")
        if df is None or not {"symbol", "improvement"}.issubset(df.columns):
            return "0"
        return str(int(sum(
            len(set((group["improvement"].astype(float) > 0).tolist())) > 1
            for _, group in df.groupby("symbol")
        )))
    raise ValueError(f"unknown countif condition: {table}:{condition}")


def market_count(kind: str) -> str:
    """Distinct market keys, split into national, regional and US sector keys."""
    markets = set(DATA["t1_series"]["market"].astype(str))
    sector = {m for m in markets if m.startswith("US-")}
    regional = {m for m in markets if m in REGIONAL_MARKETS}
    national = markets - sector - regional
    return str(len({"national": national, "regional": regional, "sector": sector}[kind]))


def vr_stats() -> tuple[str, str]:
    df = DATA["t7_predictor"]
    x = df["vr12"].to_numpy(dtype=float)
    y = df["corr"].to_numpy(dtype=float)
    n = len(df)
    if n < 3 or not (np.isfinite(x).all() and np.isfinite(y).all()):
        return "n/a", "n/a"
    X = np.column_stack([np.ones(n), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    ssr = float(resid @ resid)
    se = np.sqrt(max(ssr / (n - 2), 0.0) * np.linalg.inv(X.T @ X)[1, 1])
    return fmt(beta[1]), fmt(beta[1] / se) if se > 0 else "n/a"


DRIFT = DATA["s1_drift"]


def drift_value(which: str, quantity: str, edge: str) -> str:
    source = "docs/design.md" if which == "drift" else "S1 reproduction"
    sub = DRIFT[(DRIFT["source"] == source) & (DRIFT["quantity"] == quantity)]
    return fmt(sub[edge].iloc[0])


def p2_lines() -> tuple[str, str, str, str]:
    worst = float(DATA["p2_validation"]["rel_error"].abs().max())
    triggered = worst >= THRESHOLD
    if triggered:
        para = (
            "The pre-specified stop condition applies. The largest relative error between the exact "
            f"cash-flow simulation and the closed-form P2 expression is {fmt(worst)}, above the "
            f"{THRESHOLD:.2f} threshold. P2 is therefore demoted to a heuristic in this paper: it "
            "identifies the sign of the funding term but is not a validated quantitative approximation. "
            "The exact discrete identity in Appendix A is used for every reported funding number."
        )
        recon = (
            "Because the closed-form P2 term is a heuristic here, the reconciliation is qualitative: "
            "the sign of the funding term is mechanically negative when equity out-earns cash, and the "
            "exact simulation in T4 confirms the ordering of regimes, but the magnitude is not trusted."
        )
        limit = (
            f"P2 is a heuristic, not a validated approximation: the observed maximum relative error "
            f"is {fmt(worst)}, above the pre-specified {THRESHOLD:.2f} stop condition. "
            "No quantitative claim rests on the closed-form funding term."
        )
        status = f"a heuristic (stop condition triggered at {fmt(worst)})"
    else:
        para = (
            f"The largest relative error is {fmt(worst)}, below the {THRESHOLD:.2f} threshold, so P2 "
            "is validated as a quantitative approximation on these series."
        )
        recon = "The closed-form funding term is validated, so the reconciliation is quantitative as well as directional."
        limit = f"P2 is validated; the maximum relative error is {fmt(worst)}."
        status = f"validated (max relative error {fmt(worst)})"
    return para, recon, limit, status


COEF, TSTAT = vr_stats()
P2_PARA, P2_RECON, P2_LIMIT, P2_STATUS = p2_lines()

RESOLVER = {
    "P2_PARAGRAPH": lambda: P2_PARA,
    "P2_RECONCILIATION": lambda: P2_RECON,
    "P2_LIMITATION": lambda: P2_LIMIT,
    "P2_STATUS": lambda: P2_STATUS,
    "p2:max_rel": lambda: fmt(DATA["p2_validation"]["rel_error"].abs().max()),
    "p2:status": lambda: P2_STATUS,
    "vr:coef": lambda: COEF,
    "vr:tstat": lambda: TSTAT,
    "vr:r2": lambda: "n/a" if COEF == "n/a" else fmt(np.nan),
    "markets:national": lambda: market_count("national"),
    "markets:regional": lambda: market_count("regional"),
    "markets:sector": lambda: market_count("sector"),
}


def resolve(token: str) -> str:
    if token in RESOLVER:
        return RESOLVER[token]()
    parts = token.split(":")
    if parts[0] == "csvstat" and len(parts) == 3 and parts[2] in ("nrows", "n_negative", "reps"):
        return csvstat(parts[1], "", parts[2])
    if parts[0] == "csvstat" and len(parts) == 4:
        return csvstat(parts[1], parts[2], parts[3])
    if parts[0] == "cell" and len(parts) == 4:
        return cell_value(parts[1], parts[2], parts[3])
    if parts[0] == "count" and len(parts) == 4:
        return count_rows(parts[1], parts[2], parts[3])
    if parts[0] == "countif" and len(parts) == 3:
        return count_if(parts[1], parts[2])
    if parts[0] == "cellif" and len(parts) >= 5 and len(parts) % 2 == 1:
        filters = [(parts[i], parts[i + 1]) for i in range(2, len(parts) - 2, 2)]
        return filtered_cell(parts[1], filters, parts[-1])
    if parts[0] == "nunique" and len(parts) == 3:
        df = DATA.get(parts[1])
        if df is None or parts[2] not in df.columns:
            return "n/a"
        return str(int(df[parts[2]].nunique()))
    if parts[0] == "drift" and len(parts) == 3:
        return drift_value("drift", parts[1], parts[2])
    if parts[0] == "drift2" and len(parts) == 3:
        return drift_value("drift2", parts[1], parts[2])
    raise ValueError(f"unresolved token: {token}")


# ---------------------------------------------------------------------------
# Markdown -> Typst rendering
# ---------------------------------------------------------------------------

_BOLD = "\x00B\x00"
_ITAL = "\x00I\x00"

# LaTeX command -> Typst math. Unknown commands degrade to their bare name
# instead of leaking a backslash into the PDF.
_MATH_SYMBOLS = {
    "cdot": "dot.c", "times": "times", "in": "in", "ni": "in",
    "ge": ">=", "geq": ">=", "le": "<=", "leq": "<=",
    "ne": "!=", "neq": "!=", "approx": "approx", "equiv": "equiv",
    "mu": "mu", "sigma": "sigma", "rho": "rho", "theta": "theta",
    "pi": "pi", "epsilon": "epsilon", "delta": "delta", "gamma": "gamma",
    "alpha": "alpha", "beta": "beta", "lambda": "lambda",
    "sum": "sum", "prod": "prod", "infty": "oo",
    "to": "arrow.r", "rightarrow": "arrow.r", "leftarrow": "arrow.l",
    "hat": "hat", "vec": "vec", "tilde": "tilde",
}
_SYMBOL_RE = re.compile(r"\\(" + "|".join(sorted(_MATH_SYMBOLS, key=len, reverse=True)) + r")(?![A-Za-z])")


def _read_group(text: str, start: int) -> tuple[str, int]:
    """Read ``{...}`` starting at ``start``; return (content, index after group)."""
    depth = 0
    i = start
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    return text[start + 1:], len(text)


def _braced_command(text: str, command: str, render) -> str:
    token = "\\" + command
    out: list[str] = []
    i = 0
    while True:
        j = text.find(token, i)
        if j < 0:
            out.append(text[i:])
            return "".join(out)
        out.append(text[i:j])
        k = j + len(token)
        if k < len(text) and text[k] == "{":
            arg, k = _read_group(text, k)
            # A leading space keeps commands adjacent to a variable (d\sqrt{})
            # from being parsed as one long identifier in Typst math.
            out.append(" " + render(arg))
            i = k
        else:
            out.append(token)
            i = k


# Typst parses adjacent letters as one identifier; LaTeX allows products such
# as ``dp`` to be written without a space. Protect function names and quoted
# strings, then separate the remaining single-letter variables.
_MATH_WORDS = [
    "overline", "upright", "operatorname", "frac", "sqrt", "thin", "med",
    "sum", "prod", "times", "dot", "hat", "vec", "tilde", "approx", "equiv",
    "arrow", "alpha", "beta", "gamma", "delta", "epsilon", "lambda",
    "sigma", "rho", "theta", "mu", "pi", "oo", "in",
]


def _space_identifiers(expr: str) -> str:
    keep: list[str] = []

    def protect(match: re.Match) -> str:
        keep.append(match.group(0))
        return f"\x00K{len(keep) - 1}\x00"

    expr = re.sub(r'"[^"]*"', protect, expr)
    # A custom boundary is required: regex \\b treats '_' as a word character,
    # so \sum_i would otherwise lose the protected "sum" token.
    pattern = (r"(?<![A-Za-z])(" + "|".join(sorted(_MATH_WORDS, key=len, reverse=True))
               + r")(?![A-Za-z])")
    expr = re.sub(pattern, protect, expr)
    previous = None
    while previous != expr:
        previous = expr
        expr = re.sub(r"([A-Za-z])([A-Za-z])", r"\1 \2", expr)
    for i, value in enumerate(keep):
        expr = expr.replace(f"\x00K{i}\x00", value)
    return expr


def tex_to_typst(expr: str) -> str:
    """Translate the small LaTeX subset used in main.md into Typst math."""
    tag = ""
    m = re.search(r"\\tag\{([^}]*)\}", expr)
    if m:
        tag = ' quad upright("(' + m.group(1) + ')")'
        expr = expr[:m.start()] + expr[m.end():]

    # A small scanner is clearer than nested regex for the two-group command.
    def _fractions(text: str) -> str:
        out: list[str] = []
        i = 0
        while True:
            j = text.find("\\frac", i)
            if j < 0:
                out.append(text[i:])
                return "".join(out)
            out.append(text[i:j])
            k = j + 5
            if k < len(text) and text[k] == "{":
                num, k = _read_group(text, k)
                if k < len(text) and text[k] == "{":
                    den, k = _read_group(text, k)
                    out.append(f"frac({num}, {den})")
                    i = k
                else:
                    out.append("\\frac"); i = j + 5
            else:
                out.append("\\frac"); i = j + 5

    expr = _fractions(expr)
    expr = _braced_command(expr, "sqrt", lambda a: f"sqrt({a})")
    expr = _braced_command(expr, "overline", lambda a: f"overline({a})")
    expr = _braced_command(expr, "bar", lambda a: f"overline({a})")
    expr = _braced_command(expr, "mathrm", lambda a: f'upright("{a}")')
    expr = _braced_command(expr, "operatorname", lambda a: f'upright("{a}")')
    expr = _braced_command(expr, "text", lambda a: f'"{a}"')
    expr = re.sub(r"\\bar\s+([A-Za-z])", r" overline(\1)", expr)
    expr = expr.replace(r"\left", "").replace(r"\right", "")
    expr = expr.replace(r"\{", "{").replace(r"\}", "}")
    expr = expr.replace(r"\,", "thin").replace(r"\;", "med").replace(r"\:", "med")
    expr = expr.replace(r"\!", "")
    expr = expr.replace(r"\_", "_")
    expr = _SYMBOL_RE.sub(lambda m: " " + _MATH_SYMBOLS[m.group(1)] + " ", expr)
    expr = re.sub(r"\\([A-Za-z]+)", r"\1", expr)
    expr = _space_identifiers(expr)
    expr = re.sub(r"\s+", " ", expr).strip()
    return expr + tag


def typst_escape(text: str) -> str:
    """Escape Typst markup metacharacters in ordinary prose."""
    for ch in ("\\", "#", "<", ">", "[", "]", "@", "_"):
        text = text.replace(ch, "\\" + ch)
    return text


def inline(text: str) -> str:
    """Render inline Markdown (code, math, bold, italic) as Typst markup."""
    text = re.sub(r"\{\{([^}]+)\}\}", lambda m: resolve(m.group(1)), text)
    # Protect code spans and math before emphasis conversion, so a bold phrase
    # containing an equation (e.g. **Monthly $L=200$ bug.**) still works.
    protected: list[str] = []

    def _protect(match: re.Match) -> str:
        protected.append(match.group(0))
        return f"\x00P{len(protected) - 1}\x00"

    text = re.sub(r"`[^`]*`|\$[^$]*\$", _protect, text)
    bit = re.sub(r"\*\*(.+?)\*\*", _BOLD + r"\1" + _BOLD, text)
    bit = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", _ITAL + r"\1" + _ITAL, bit)
    bit = typst_escape(bit)
    bit = bit.replace(_BOLD, "*").replace(_ITAL, "_")
    for i, value in enumerate(protected):
        rendered = value if value.startswith("`") else "$" + tex_to_typst(value[1:-1]) + "$"
        bit = bit.replace(f"\x00P{i}\x00", rendered)
    return bit


def typst_table(header: list[str], rows: list[list[str]]) -> str:
    """A breakable Typst table with a repeating header and numeric alignment."""
    n = max(len(header), 1)
    align: list[str] = []
    for j in range(n):
        values = [str(r[j]).strip() for r in rows if j < len(r)]
        numeric = bool(values) and all(re.fullmatch(r"-?[\d,.]+(?:[eE][+-]?\d+)?", v) for v in values)
        align.append("right" if numeric else "left")
    lines = [
        "#block(breakable: true, above: 0.9em, below: 0.5em)[",
        "  #set text(size: 8pt)",
        "  #table(",
        f"    columns: {n},",
        "    inset: (x: 5pt, y: 3pt),",
        "    align: (" + ", ".join(align) + "),",
        "    stroke: none,",
        "    table.hline(stroke: 0.8pt),",
        "    table.header(" + ", ".join("[" + inline(str(h)) + "]" for h in header) + "),",
        "    table.hline(stroke: 0.4pt),",
    ]
    for row in rows:
        cells = []
        for j in range(n):
            cells.append("[" + inline(str(row[j])) + "]" if j < len(row) else "[]")
        lines.append("    " + ", ".join(cells) + ",")
    lines += ["    table.hline(stroke: 0.8pt),", "  )", "]"]
    return "\n".join(lines)


def table_rows(name: str, limit: int | None = None) -> tuple[list[list[str]], int]:
    df = DATA[name]
    cols = [c for c in TABLE_COLS[name] if c in df.columns]
    rows = [[fmt(row[c]) for c in cols] for _, row in df.iterrows()]
    total = len(rows)
    return (rows[:limit] if limit is not None else rows), total


def table_note(name: str, shown: int, total: int) -> str:
    if shown == total:
        return f"Source: results/tier2/tables/{name}.csv (all {total} rows)."
    return (f"Source: results/tier2/tables/{name}.csv ({shown} of {total} rows shown; "
            "the full table is in the repository).")


def generated_table(name: str) -> str:
    cols = [c for c in TABLE_COLS[name] if c in DATA[name].columns]
    limit = None if name == "t1_series" else 40
    rows, total = table_rows(name, limit)
    code, title = TABLE_TITLES[name]
    caption = ("#block(above: 1.1em, below: 0.2em)[#text(size: 9pt, weight: \"bold\", "
               f"fill: rgb(\"#16324f\"))[Table {code}. {inline(title)}]]")
    note = ("#block(above: 0.2em, below: 0.7em)[#text(size: 7.5pt, fill: rgb(\"#555555\"))["
            + inline(table_note(name, len(rows), total)) + "]]")
    return "\n".join([caption, typst_table(cols, rows), note])


def generated_figure(name: str) -> str:
    path = FIGURES / f"{name}.png"
    rel = os.path.relpath(path, TYP.parent).replace("\\", "/")
    return ('#figure(image("' + rel + '", width: 100%), '
            f'caption: [Figure F{name[1:]}. {inline(FIGURE_TITLES[name])}])')


def markdown_table(block: list[str]) -> str:
    rows = []
    for line in block:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    return typst_table(rows[0], rows[1:])


def check_panel_consistency() -> None:
    """A PDF that reports 54 series must be built from a 54-row panel."""
    expected = int(DATA["t0_cleaning"]["kept"].sum())
    actual = len(DATA["t1_series"])
    if actual != expected:
        raise ValueError(f"{expected} kept series but t1_series has {actual} rows")


PREAMBLE = """\
#set page(paper: "a4", margin: (x: 2.3cm, y: 2.2cm), numbering: "1")
#set text(font: "New Computer Modern", size: 10pt, lang: "en")
#set par(justify: true, leading: 0.64em, spacing: 0.9em)
#show heading.where(level: 1): it => block(above: 1.4em, below: 0.55em)[
  #text(size: 12.5pt, weight: "bold", fill: rgb("#16324f"))[#it.body]
]
#show heading.where(level: 2): it => block(above: 1.05em, below: 0.4em)[
  #text(size: 10.8pt, weight: "bold", fill: rgb("#315c8a"))[#it.body]
]
#set figure(gap: 0.8em)
#show figure.caption: it => [#text(size: 8.5pt, fill: rgb("#333333"))[#it.body]]
"""


def render_typst() -> str:
    """Convert main.md into a Typst source document."""
    check_panel_consistency()
    lines = MD.read_text(encoding="utf-8").splitlines()
    out: list[str] = [PREAMBLE]
    i = 0
    in_refs = False
    in_front = True
    title_done = False
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
            continue

        # Display math.
        if line.startswith("$$") and line.endswith("$$") and len(line) > 4:
            # Typst block equations use a single $ pair on its own line.
            out.append("$ " + tex_to_typst(line[2:-2]) + " $")
            i += 1
            continue

        # Markdown tables.
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i])
                i += 1
            out.append(markdown_table(block))
            continue

        # Title block.
        if line.startswith("# ") and not title_done:
            title_done = True
            out.append("#align(center)[\n  #v(0.4em)\n  #text(size: 17pt, weight: \"bold\", "
                       f"fill: rgb(\"#16324f\"))[{inline(line[2:])}]\n]")
            i += 1
            continue

        # Headings.
        if line.startswith("## "):
            in_front = False
            heading = line[3:]
            in_refs = heading.strip().lower() == "references"
            out.append("= " + inline(heading))
            i += 1
            continue
        if line.startswith("### "):
            out.append("== " + inline(line[4:]))
            i += 1
            continue

        # Figure/table tokens may share one line; emit each as a block.
        token_parts = re.split(r"(\{\{(?:TABLE|FIGURE):[^}]+\}\})", line)
        if any(p.startswith("{{") for p in token_parts):
            for part in token_parts:
                part = part.strip()
                if not part:
                    continue
                mt = re.fullmatch(r"\{\{TABLE:(\w+)\}\}", part)
                mf = re.fullmatch(r"\{\{FIGURE:(\w+)\}\}", part)
                if mt:
                    out.append(generated_table(mt.group(1)))
                elif mf:
                    out.append(generated_figure(mf.group(1)))
                else:
                    out.append("#par[" + inline(part) + "]")
            i += 1
            continue

        # Metadata lines on the title page.
        if in_front:
            out.append("#align(center)[#text(size: 9.2pt, fill: rgb(\"#444444\"))["
                       + inline(line) + "]]")
            i += 1
            if line.startswith("Open-access working paper"):
                out.append("#v(1.0em)")
            continue

        body = inline(line)
        out.append(("#par(hanging-indent: 1.1em, leading: 0.62em)[" + body + "]")
                   if in_refs else body)
        i += 1

    return "\n\n".join(out) + "\n"


def build() -> None:
    """Render the Typst source and compile it to a byte-stable PDF."""
    typst = shutil.which("typst")
    if not typst:
        raise RuntimeError("typst is required to build paper/main.pdf")
    env = {**os.environ, "SOURCE_DATE_EPOCH": SOURCE_DATE_EPOCH}
    source = render_typst()
    TYP.write_text(source, encoding="utf-8")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([typst, "compile", "--root", str(ROOT), str(TYP), str(OUT)],
                   check=True, env=env, timeout=300)
    if not OUT.is_file() or OUT.stat().st_size < 10_000:
        raise RuntimeError(f"PDF build produced no usable output: {OUT}")


if __name__ == "__main__":
    check_panel_consistency()
    build()
    print(f"Wrote {OUT}")
