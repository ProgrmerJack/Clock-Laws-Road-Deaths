"""Shared style of the figures"""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from paths import FIGURES, RESULTS

EVENING, MORNING, INK, GREY, LINE = "#d9591c", "#257de0", "#191919", "#666666", "#e4e4e4"
DARK, SUN, PALE = "#46506b", "#ffd98a", "#eba57f"
plt.rcParams.update(
    {
        "font.family": "Liberation Sans",
        "font.size": 7,
        "axes.linewidth": 0.6,
        "axes.edgecolor": GREY,
        "xtick.color": GREY,
        "ytick.color": GREY,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.major.size": 2.5,
        "ytick.major.size": 2.5,
        "pdf.fonttype": 42,
    }
)


def results(name):
    return json.load(open(RESULTS / f"{name}.json"))


def save(fig, name):
    fig.savefig(FIGURES / f"{name}.png", dpi=220)
    fig.savefig(FIGURES / f"{name}.pdf")
    plt.close(fig)
    print(name, "drawn")


def clean(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)


def title(ax, text, x=0.0):
    ax.set_title(text, loc="left", fontsize=8, fontweight="bold", x=x)


def log_of(percent):
    return np.log(1 + percent / 100)


def percent_axis(ax, axis, ticks, low, high):
    """Axis of changes in per cent, spaced as logarithms: -50 and +100 % lie equally far from 0"""
    labels = [f"{t:+d}".replace("-", "−") if t else "0" for t in ticks]
    if axis == "y":
        ax.set_ylim(log_of(low), log_of(high))
        ax.set_yticks([log_of(t) for t in ticks], labels)
        ax.axhline(0, color=GREY, lw=0.8)
    else:
        ax.set_xlim(log_of(low), log_of(high))
        ax.set_xticks([log_of(t) for t in ticks], labels)
        ax.axvline(0, color=GREY, lw=0.8)
    ax.grid(axis=axis, color=LINE, lw=0.6)


def forest(ax, rows, low, high, ticks, label_x=-1.0, xlabel="change, %", size=4.6, font=6.8, labels=True):
    """rows: (label, estimate dict(log, se) or None for a heading, colour). A label that starts with a space
    is set further in; 'Together' is drawn as a diamond. Arrows: the interval goes beyond the axis"""
    n, a0, b0 = len(rows), log_of(low), log_of(high)
    for i, (label, r, colour) in enumerate(rows):
        y, big = n - 1 - i, label.startswith("Together")
        if labels:
            heading = colour is None
            x = label_x + (0 if heading else 0.07 if label.startswith(" ") else 0.02)
            ax.text(
                x,
                y,
                label.strip(),
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=font,
                fontweight="bold" if heading else "normal",
            )
        if r is None:
            continue
        a, b = r["log"] - 1.96 * r["se"], r["log"] + 1.96 * r["se"]
        ax.plot(
            [max(a, a0), min(b, b0)],
            [y, y],
            color=colour,
            lw=1.8 if big else 1.3,
            solid_capstyle="butt" if a < a0 or b > b0 else "round",
        )
        ax.plot(
            r["log"],
            y,
            "D" if big else "o",
            ms=size - 0.4 if big else size,
            color=colour,
            mec="white",
            mew=0.7,
            clip_on=False,
        )
        if a < a0:
            ax.plot(a0, y, "<", ms=3, color=colour, clip_on=False)
        if b > b0:
            ax.plot(b0, y, ">", ms=3, color=colour, clip_on=False)
    percent_axis(ax, "x", ticks, low, high)
    ax.set(ylim=(-0.7, n - 0.3), yticks=[], xlabel=xlabel)
    clean(ax)
    ax.spines["left"].set_visible(False)


def value(r, digits=0):
    """'−35 (−39 to −30)'"""
    out = []
    for k in (0, -1, 1):
        s = f"{100 * (np.exp(r['log'] + k * 1.96 * r['se']) - 1):.{digits}f}"
        out.append(s.lstrip("-") if float(s) == 0 else s.replace("-", "−"))
    return f"{out[0]} ({out[1]} to {out[2]})"
