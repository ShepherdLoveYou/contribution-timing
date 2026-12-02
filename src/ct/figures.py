"""Figures F1-F4.

Matplotlib's Agg backend keeps output deterministic and headless. Each figure
is written as PDF (the manuscript version) and PNG (the repository preview).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .rules import cv_a_closed_form

FIGSIZE = (6.5, 4.0)


def _save(fig: plt.Figure, path: str) -> None:
    # Strip the PDF creation timestamp so repeated runs are byte-identical.
    fig.savefig(path, format="pdf", bbox_inches="tight",
                metadata={"CreationDate": None})
    png = path[:-4] + ".png" if path.lower().endswith(".pdf") else path + ".png"
    fig.savefig(png, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def f1_factor_scatter(t2: pd.DataFrame, path: str) -> None:
    fig, ax = plt.subplots(figsize=FIGSIZE)
    colors = np.where(t2["corr"].to_numpy() >= 0, "#2166ac", "#b2182b")
    ax.scatter(t2["p"], t2["improvement"], c=colors, s=28, alpha=0.85)
    ps = np.linspace(0.02, 0.98, 200)
    curve = cv_a_closed_form(ps, 1.0)
    if len(t2) and np.nanmax(np.abs(t2["improvement"].to_numpy())) > 0:
        scale = np.nanmax(np.abs(t2["improvement"].to_numpy())) / max(curve.max(), 1e-12)
        ax.plot(ps, curve * scale, "--", color="grey", lw=1.4,
                label=r"theoretical CV($a$) (scaled)")
        ax.legend(fontsize=8)
    ax.axhline(0, color="black", lw=0.7)
    ax.set_xlabel("below-MA fraction $p$")
    ax.set_ylabel("improvement vs DCA")
    ax.set_title("F1  Reallocation gain and signal sign")
    fig.tight_layout()
    _save(fig, path)


def f2_win_rate(s2: pd.DataFrame, path: str) -> None:
    fig, ax = plt.subplots(figsize=FIGSIZE)
    x_col = "horizon" if "horizon" in s2.columns else "sigma"
    for kind, g in s2.groupby("kind"):
        g = g.sort_values(x_col)
        ax.plot(g[x_col], g["win_rate"], marker="o", label=kind, lw=1.4)
    ax.set_xlabel(x_col)
    ax.set_ylabel("win rate")
    ax.set_ylim(0, 1)
    ax.set_title("F2  Win rate by rule family (C1)")
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    _save(fig, path)


def f3_funding(s3: pd.DataFrame, path: str) -> None:
    fig, ax = plt.subplots(figsize=FIGSIZE)
    for theta, g in s3.groupby("theta"):
        g = g.sort_values("phi")
        ax.plot(g["phi"], g["net_improvement"], marker="s", lw=1.4, label=f"theta={theta}")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_xlabel("withholding fraction phi")
    ax.set_ylabel("net improvement vs DCA")
    ax.set_title("F3  Funding cost crosses zero")
    ax.legend(fontsize=8)
    fig.tight_layout()
    _save(fig, path)


def f4_case_panel(case: pd.DataFrame, path: str) -> None:
    fig, ax = plt.subplots(figsize=FIGSIZE)
    if case.empty:
        ax.text(0.5, 0.5, "case panel unavailable", ha="center", va="center",
                transform=ax.transAxes)
    else:
        for _, row in case.iterrows():
            ax.bar(row["symbol"], row["improvement"],
                   color="#2166ac" if row["improvement"] >= 0 else "#b2182b")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylabel("improvement vs DCA")
    ax.set_title("F4  Market case panel (identical specification)")
    fig.tight_layout()
    _save(fig, path)
