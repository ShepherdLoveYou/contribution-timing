"""Build paper/main.pdf from paper/main.md and the CT_OUT table tree.

The tables are read from ``$CT_OUT/tables`` (default ``results/tier2/tables``),
which is the Tier-2 tree the release manuscript reports; the Tier-1
``results/tables`` copy holds a one-row panel and cannot support the text.

No empirical number is typed into the manuscript: every numeric token in
``main.md`` is resolved here from a generated CSV row. ReportLab's invariant
mode keeps the output byte-stable. This script is used because the target
machine has no pdflatex; LaTeX fragments are produced separately by
``make_paper_assets.py``.
"""

from __future__ import annotations

import os
import re
import sys
from html import escape
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image,
                                KeepTogether, LongTable, PageTemplate,
                                Paragraph, Spacer, TableStyle)

import reportlab
reportlab.rl_config.invariant = 1
pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

# DejaVu Serif ships with matplotlib, so the math font is available on every
# platform the build already supports. Times-Roman cannot carry the Greek and
# operator glyphs used in the manuscript.
_FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DejaVuSerif", str(_FONT_DIR / "DejaVuSerif.ttf")))
pdfmetrics.registerFont(TTFont("DejaVuSerif-Italic", str(_FONT_DIR / "DejaVuSerif-Italic.ttf")))

ROOT = Path(__file__).resolve().parents[1]
# The manuscript is a Tier-2 artifact: Tier 1 holds a one-row panel and cannot
# support the cross-section the text reports.
TABLES = ROOT / os.environ.get("CT_OUT", "results/tier2") / "tables"
FIGURES = ROOT / os.environ.get("CT_OUT", "results/tier2") / "figures"
MD = ROOT / "paper" / "main.md"
OUT = Path(os.environ.get("CT_PAPER_OUT", str(ROOT / "paper" / "main.pdf")))
THRESHOLD = 0.20
REPS = 2000  # placebo draws per series, from the pre-specified design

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


GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ",
    "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ",
    "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ",
    "Psi": "Ψ", "Omega": "Ω",
}

SYMBOLS = {
    "in": "∈", "notin": "∉", "cdot": "·", "times": "×", "pm": "±",
    "mp": "∓", "ge": "≥", "le": "≤", "neq": "≠", "approx": "≈",
    "equiv": "≡", "infty": "∞", "partial": "∂", "sum": "Σ", "prod": "Π",
    "rightarrow": "→", "to": "→", "leftarrow": "←", "ldots": "…",
    "dots": "…", "mid": "|", "vert": "|", "quad": "    ", "qquad": "        ",
}

_GREEK_RE = re.compile(
    "\\\\(" + "|".join(sorted(GREEK, key=len, reverse=True)) + ")"
)
_SYMBOL_RE = re.compile(
    "\\\\(" + "|".join(sorted(SYMBOLS, key=len, reverse=True)) + ")"
)


def math_markup(expr: str) -> str:
    """Convert the small LaTeX subset used in the manuscript to ReportLab markup.

    The paper deliberately avoids a TeX dependency. Its formulas use fractions,
    square roots, sums, Greek letters, subscripts and superscripts only, all of
    which have direct Unicode or paragraph-markup equivalents. The conversion is
    deterministic, so the PDF remains byte-reproducible.
    """
    s = expr.strip()
    s = re.sub(r"\\tag\{([^{}]*)\}", r" (\1)", s)

    # Commands with arguments. The manuscript has no nested braces inside these
    # groups, so a bounded regex is sufficient and keeps the converter readable.
    for _ in range(4):
        s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", s)
        s = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", s)
        s = re.sub(r"\\underbrace\{([^{}]*)\}_\{[^{}]*\}", r"\1", s)
        s = re.sub(r"\\(?:mathrm|text|operatorname)\{([^{}]*)\}", r"\1", s)

    s = s.replace(r"\bar a", "ā").replace(r"\bar u", "ū")
    s = re.sub(r"\\bar\s*\{([^{}]*)\}", "\\1\u0304", s)

    # Operators before subscripts, so \sum_i becomes Σ<sub>i</sub>.
    s = re.sub(r"\\sum_\{([^{}]+)\}", r"Σ<sub>\1</sub>", s)
    s = re.sub(r"\\sum_([A-Za-z0-9])", r"Σ<sub>\1</sub>", s)
    s = _GREEK_RE.sub(lambda m: GREEK[m.group(1)], s)
    s = _SYMBOL_RE.sub(lambda m: SYMBOLS[m.group(1)], s)

    s = s.replace(r"\,", " ").replace(r"\;", " ").replace(r"\:", " ")
    s = s.replace(r"\!", "").replace(r"\left", "").replace(r"\right", "")
    # Protect literal set braces from the final brace-stripping pass.
    s = s.replace(r"\{", "\x01").replace(r"\}", "\x02")
    s = s.replace(r"\%", "%").replace(r"\$", "$").replace("\\ ", " ")

    # Subscripts and superscripts, including the p^* case.
    s = re.sub(r"_\{([^{}]+)\}", r"<sub>\1</sub>", s)
    s = re.sub(r"_([A-Za-z0-9])", r"<sub>\1</sub>", s)
    s = re.sub(r"\^\{([^{}]+)\}", r"<super>\1</super>", s)
    s = re.sub(r"\^([A-Za-z0-9*])", r"<super>\1</super>", s)

    # Any command left over is unknown; dropping the backslash is safer than
    # printing raw TeX in the PDF.
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    s = s.replace("{", "").replace("}", "")
    s = s.replace("\x01", "{").replace("\x02", "}")
    s = re.sub(r"\s+", " ", s).strip()

    # Function names stay upright; variables use the italic face.
    for word in ("Cov", "Corr", "CV", "sign", "funding cost"):
        s = s.replace(word, f'<font face="DejaVuSerif">{word}</font>')
    return f'<font face="DejaVuSerif-Italic">{s}</font>'


styles = getSampleStyleSheet()
S_TITLE = ParagraphStyle("title", parent=styles["Title"], fontSize=17, leading=21, spaceAfter=10)
S_H1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=12.5, leading=16,
                      spaceBefore=12, spaceAfter=6, keepWithNext=1,
                      textColor=colors.HexColor("#16324f"))
S_H2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=10.5, leading=14,
                      spaceBefore=9, spaceAfter=4, keepWithNext=1,
                      textColor=colors.HexColor("#315c8a"))
S_BODY = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.3, leading=12.8, spaceAfter=6, alignment=4)
S_SMALL = ParagraphStyle("small", parent=styles["BodyText"], fontSize=7.5, leading=9.5, spaceAfter=3)
S_CAPTION = ParagraphStyle("caption", parent=S_SMALL, fontSize=8, leading=10,
                           alignment=TA_CENTER, spaceBefore=2, spaceAfter=8)
S_EQUATION = ParagraphStyle("equation", parent=S_BODY, fontName="DejaVuSerif-Italic",
                            fontSize=10.2, leading=15, alignment=TA_CENTER,
                            spaceBefore=5, spaceAfter=8)
S_TABLE_CAPTION = ParagraphStyle("tablecaption", parent=S_SMALL,
                                 fontName="Helvetica-Bold", fontSize=8.2,
                                 leading=10.5, spaceBefore=6, spaceAfter=3)
S_REF = ParagraphStyle("reference", parent=S_SMALL, fontSize=7.8, leading=9.8,
                       leftIndent=0.18 * inch, firstLineIndent=-0.18 * inch,
                       spaceAfter=2.5, splitLongWords=1)


def inline(text: str, style=S_BODY) -> Paragraph:
    text = re.sub(r"\{\{([^}]+)\}\}", lambda m: resolve(m.group(1)), text)

    # Pull math out before escaping so its markup is not turned into entities.
    maths: list[str] = []

    def stash(match: re.Match) -> str:
        maths.append(match.group(1))
        return f"\x00MATH{len(maths) - 1}\x00"

    text = re.sub(r"\$(.+?)\$", stash, text)
    text = escape(text)
    # Helvetica has no CJK glyphs; the bundled CID font keeps the Chinese
    # thesis title in the reference list readable instead of black boxes.
    text = re.sub(r"[\u3400-\u4dbf\u4e00-\u9fff]+",
                  lambda m: f'<font face="STSong-Light">{m.group(0)}</font>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', text)
    for i, expr in enumerate(maths):
        text = text.replace(f"\x00MATH{i}\x00", math_markup(expr))
    return Paragraph(text, style)


def _col_widths(header: list[str], rows: list[list[str]], width: float) -> list[float]:
    """Allocate column width from the longest visible cell in each column.

    Equal widths were the main source of overflow: a three-column table with
    two long prose cells gave each column 2.3 inches, so the text ran into its
    neighbour. The weights below are deterministic and capped so one long
    sentence cannot squeeze every numeric column to zero.
    """
    n = len(header)
    weights = []
    for j in range(n):
        samples = [str(header[j])] + [str(r[j]) for r in rows[:80] if j < len(r)]
        longest = max((len(re.sub(r"<[^>]+>", "", s)) for s in samples), default=1)
        weights.append(max(4, min(40, longest)))
    total = sum(weights) or 1
    minimum = 0.42 * inch
    raw = [max(minimum, width * w / total) for w in weights]
    scale = width / sum(raw)
    return [w * scale for w in raw]


def make_table(header: list[str], rows: list[list[str]], narrow: bool = False,
               markup: bool = False) -> LongTable:
    # Match the text frame exactly; a hard-coded 7.0in table is 0.17in wider
    # than the A4 frame with 0.72in margins and bleeds into the right margin.
    width = A4[0] - 1.44 * inch
    n = max(len(header), 1)
    col_widths = _col_widths(header, rows, width)

    font = 7.8 if narrow else (7.0 if n <= 6 else 6.4)
    leading = font + 2.1
    body_style = ParagraphStyle(
        "tablecell", fontName="Helvetica", fontSize=font, leading=leading,
        spaceBefore=0, spaceAfter=0, splitLongWords=1,
    )
    head_style = ParagraphStyle(
        "tablehead", parent=body_style, fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    numeric = set()
    for j in range(n):
        values = [str(r[j]) for r in rows[:20] if j < len(r)]
        if values and all(re.fullmatch(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", v) for v in values):
            numeric.add(j)

    def cell(text: str, style: ParagraphStyle) -> Paragraph:
        return Paragraph(str(text) if markup else escape(str(text)), style)

    header_cells = [cell(h, head_style) for h in header]
    body_cells = [[cell(c, body_style) for c in row] for row in rows]
    t = LongTable([header_cells] + body_cells, colWidths=col_widths,
                  repeatRows=1, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16324f")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#9aa7b5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef3f8")]),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.0),
    ]
    for j in sorted(numeric):
        style.append(("ALIGN", (j, 0), (j, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def table_rows(name: str, limit: int | None = None) -> tuple[list[list[str]], int]:
    """Formatted cells for a table, plus the full row count before any limit."""
    df = DATA[name]
    cols = [c for c in TABLE_COLS[name] if c in df.columns]
    cells = [[fmt(v) for v in row] for row in df[cols].itertuples(index=False, name=None)]
    total = len(cells)
    if limit is not None:
        cells = cells[:limit]
    return cells, total


def table_note(name: str, shown: int, total: int) -> str:
    path_obj = TABLES / f"{name}.csv"
    try:
        path = path_obj.relative_to(ROOT).as_posix()
    except ValueError:
        path = str(path_obj)
    if shown >= total:
        return f"Generated from {path}"
    return f"Showing {shown} of {total} rows; full table in {path}"


def generated_table(name: str) -> list:
    df = DATA[name]
    cols = [c for c in TABLE_COLS[name] if c in df.columns]
    limit = None if name == "t1_series" else 40
    rows, total = table_rows(name, limit)
    note = table_note(name, len(rows), total)
    parts: list = [Spacer(1, 4)]
    if name in TABLE_TITLES:
        label, title = TABLE_TITLES[name]
        parts.append(Paragraph(f"Table {label}. {escape(title)}", S_TABLE_CAPTION))
    parts.extend([make_table(cols, rows, narrow=len(cols) <= 4),
                  Paragraph(note, S_SMALL), Spacer(1, 8)])
    return parts


def generated_figure(name: str, width: float) -> list:
    if name not in FIGURE_TITLES:
        raise ValueError(f"unknown figure: {name}")
    path = FIGURES / f"{name}.png"
    if not path.is_file():
        raise FileNotFoundError(path)
    img = Image(str(path))
    scale = width / img.imageWidth
    img.drawWidth = width
    img.drawHeight = img.imageHeight * scale
    img.hAlign = "CENTER"
    caption = Paragraph(f"Figure F{name[1:]}. {escape(FIGURE_TITLES[name])}", S_CAPTION)
    return [Spacer(1, 6), img, caption, Spacer(1, 6)]


def table_inline(text: str) -> str:
    """Escape a markdown table cell and keep its bold/code emphasis."""
    text = escape(str(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', text)
    return text


def markdown_table(block: list[str]) -> LongTable:
    rows = []
    for line in block:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        cells = [re.sub(r"\{\{([^}]+)\}\}", lambda m: resolve(m.group(1)), c) for c in cells]
        rows.append([table_inline(c) for c in cells])
    return make_table(rows[0], rows[1:], narrow=len(rows[0]) <= 4, markup=True)


def check_panel_consistency() -> None:
    """Fail the build when §5 would report two different panel sizes.

    Section 5 states that cleaning keeps K of N requested series and then
    describes the panel in T1. If those disagree the manuscript contradicts
    itself, so a mismatch is an error rather than a warning.
    """
    kept = int((DATA["t0_cleaning"]["kept"].astype(str).str.strip().str.lower()
                == "true").sum())
    n = len(DATA["t1_series"])
    if kept != n:
        raise ValueError(
            f"t0_cleaning reports {kept} kept series but t1_series has {n} rows; "
            "the manuscript would report two different panel sizes"
        )


def build() -> None:
    check_panel_consistency()
    def page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawCentredString(A4[0] / 2, 0.45 * inch, f"{doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(str(OUT), pagesize=A4,
                          leftMargin=0.72 * inch, rightMargin=0.72 * inch,
                          topMargin=0.7 * inch, bottomMargin=0.7 * inch,
                          title="Why Studies Disagree About Buying the Dip",
                          author="Jing Jiang")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates([PageTemplate(id="all", frames=[frame], onPage=page)])

    story: list = []
    lines = MD.read_text(encoding="utf-8").splitlines()
    in_refs = False
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line:
            continue
        if line.startswith("$$") and line.endswith("$$") and len(line) > 4:
            story.append(Paragraph(math_markup(line[2:-2]), S_EQUATION))
            continue
        m = re.fullmatch(r"\{\{TABLE:(\w+)\}\}", line)
        if m:
            story.extend(generated_table(m.group(1)))
            continue
        m = re.fullmatch(r"\{\{FIGURE:(\w+)\}\}", line)
        if m:
            story.extend(generated_figure(m.group(1), doc.width))
            continue
        if line.startswith("## "):
            heading = line[3:].strip()
            in_refs = heading.lower() == "references"
            story.append(CondPageBreak(1.0 * inch))
            story.append(inline(heading, S_H1))
            continue
        if line.startswith("### "):
            story.append(CondPageBreak(0.9 * inch))
            story.append(inline(line[4:], S_H2))
            continue
        if line.startswith("# "):
            story.append(inline(line[2:], S_TITLE))
            continue
        if line.startswith("|"):
            block = [line]
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            story.extend([Spacer(1, 3), markdown_table(block), Spacer(1, 8)])
            continue
        para = inline(line, S_REF if in_refs else S_BODY)
        story.append(KeepTogether([para]) if in_refs else para)

    doc.build(story)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    raise SystemExit(build() or 0)
