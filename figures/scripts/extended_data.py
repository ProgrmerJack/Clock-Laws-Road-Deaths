"""Extended Data Figures 1 to 6 from results/. usage: extended_data.py [extended1 ...]"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from paths import DERIVED
from crashes import CONTINENT
from drawing import (
    DARK,
    EVENING,
    GREY,
    INK,
    LINE,
    MORNING,
    clean,
    forest,
    percent_axis,
    plt,
    results,
    save,
    title,
    value,
)

PANELS = (
    ("evening", EVENING, "a  Evening hour: light against dark"),
    ("morning", MORNING, "b  Morning hour: dark against light"),
)


def extended1():
    """The profile in six countries"""
    P = results("profile")
    fig, axes = plt.subplots(2, 6, figsize=(7.2, 3.4), sharex="row", sharey="row")
    fig.subplots_adjust(left=0.075, right=0.99, top=0.9, bottom=0.12, wspace=0.12, hspace=0.55)
    for i, (key, name, colour) in enumerate(
        (("after_sunset", "sunset", EVENING), ("after_sunrise", "sunrise", MORNING))
    ):
        for ax, c in zip(
            axes[i], ("United States", "Mexico", "Brazil", "Russia", "Kazakhstan", "Great Britain")
        ):
            V = [r for r in P[key][c] if -120 <= r["start"] < 180]
            ax.axvspan(0, 60, color=colour, alpha=0.1, lw=0)
            for r in V:
                ax.plot(
                    [r["start"] + 10] * 2,
                    [max(r["log"] - 1.96 * r["se"], -1.6), min(r["log"] + 1.96 * r["se"], 1.1)],
                    color=colour,
                    lw=1.1,
                    alpha=0.7,
                )
            ax.plot(
                [r["start"] + 10 for r in V],
                [r["log"] for r in V],
                "-o",
                color=colour,
                lw=1.1,
                ms=3.2,
                mec="white",
                mew=0.5,
            )
            percent_axis(ax, "y", (-60, -30, 0, 50, 100), -80, 200)
            ax.set(xlim=(-120, 180), xticks=(-120, 0, 120), xlabel=f"minutes from {name}")
            clean(ax)
            ax.set_title(c, fontsize=7, loc="left")
        axes[i][0].set_ylabel("change, %")
        axes[i][0].set_title("ab"[i] + "  United States", fontsize=7, loc="left", fontweight="bold")
    save(fig, "extended1")


def extended2():
    """The six largest changes, year by year; other choices"""
    C, A, N, Y = results("checks"), results("countries"), results("numbers"), results("years")
    names = [
        ("main estimate", "main estimate"),
        ("reference: rest of the night", "against the rest of the night only"),
        ("reference: late evening", "against the later evening only"),
        ("reference: midday and afternoon", "against midday and afternoon only"),
        ("reference: forenoon", "against 1.5 to 4 h after sunrise only"),
        (
            "20 to 80 minutes after sunset, 20 before to 40 after sunrise",
            "20–80 min after sunset; −20 to 40 min from sunrise",
        ),
        ("only areas whose clock was changed", "only areas whose clock was changed"),
        ("without 2020 and 2021", "without 2020 and 2021"),
        ("times not at a full or half hour", "without times at a full or half hour"),
        ("Monday to Friday", "Monday to Friday"),
        ("Saturday and Sunday", "Saturday and Sunday"),
    ]
    since = ["Russia, 2016 to 2018", "Russia, 2019 to 2021", "Russia, 2022 to January 2026"]
    height = 8.5
    fig = plt.figure(figsize=(7.2, height))
    axes = fig.add_gridspec(
        2, 3, left=0.075, right=0.985, top=1 - 0.42 / height, bottom=1 - 3.75 / height, wspace=0.2, hspace=0.5
    ).subplots()
    panels = [
        ("United States 1987", "a  United States, April", "clock ahead\nsince 1987", 1986.5),
        ("United States 2007", "b  United States, March, November", "clock ahead\nsince 2007", 2006.5),
        ("Brazil 2019", "c  Brazil, November to February", "clock ahead until\nFebruary 2019", 2018.5),
        ("Mexico 2022", "d  Mexico, April to October", "clock ahead\nuntil 2022", 2022.5),
        ("Russia 2016", "e  Russia, ten regions, all year", "clock ahead for good\nsince 2016", 2016),
        (
            "Kazakhstan 2024",
            "f  Kazakhstan, moved regions, all year",
            "clock ahead until\nFebruary 2024",
            2023.6,
        ),
    ]
    for ax, (key, text, note, change) in zip(axes.flat, panels):
        V = Y[f"{key}, evening"]
        for ahead, colour in ((1, EVENING), (0, DARK)):
            Q = [r for r in V if r["ahead"] == ahead]
            for r in Q:
                ax.plot(
                    [r["year"]] * 2,
                    [r["log"] - 1.96 * r["se"], r["log"] + 1.96 * r["se"]],
                    color=colour,
                    lw=1,
                    alpha=0.55,
                    solid_capstyle="round",
                )
            ax.plot(
                [r["year"] for r in Q], [r["log"] for r in Q], "o", ms=4.4, color=colour, mec="white", mew=0.6
            )
        on = [r for r in V if r["ahead"]]
        w = np.array([1 / r["se"] ** 2 for r in on])
        mean = (w * [r["log"] for r in on]).sum() / w.sum()
        ax.plot(
            [min(r["year"] for r in on) - 0.5, max(r["year"] for r in on) + 0.5],
            [mean, mean],
            color=EVENING,
            lw=1,
        )
        percent_axis(ax, "y", (-60, -40, -20, 0, 30, 60), -72, 105)
        ax.axvline(change, color=INK, lw=0.8, ls=":")
        first, last = V[0]["year"], V[-1]["year"]
        ax.set_xlim(first - 0.8, last + 0.8)
        step = 10 if last - first > 25 else 5 if last - first > 14 else 3
        ax.set_xticks(
            range(first, last + 1, 3) if step == 3 else [v for v in range(first, last + 1) if v % step == 0]
        )
        clean(ax)
        title(ax, text, -0.13)
        left = np.mean([r["year"] for r in on]) < np.mean([r["year"] for r in V if not r["ahead"]])
        ax.text(
            0.03 if left else 0.97,
            0.955,
            note,
            transform=ax.transAxes,
            ha="left" if left else "right",
            va="top",
            fontsize=6.4,
        )
    for ax in axes[:, 0]:
        ax.set_ylabel("fatal crashes in the evening\nhour, dark years = 0, %")
    for j, (win, colour, text) in enumerate(PANELS):
        rows = [("All countries together", None, None)] + [
            (n, C[f"{k}, {win}"]["together"], colour) for k, n in names
        ]
        rows += [
            ("without the United States", A[win]["without United States"], colour),
            ("counted as numbers, not as odds", N[win]["together"], colour),
            ("Since the change", None, None),
        ]
        rows += [(k, C[f"{k}, {win}"]["together"], colour) for k in since]
        ax = fig.add_axes([0.375 if j == 0 else 0.7, 0.42 / height, 0.275, 3.44 / height])
        forest(
            ax,
            rows,
            *((-62, 25, (-60, -40, -20, 0, 20)) if j == 0 else (-30, 110, (-20, 0, 30, 60, 100))),
            label_x=-1.33,
            xlabel="change in fatal crashes, %",
            labels=j == 0,
        )
        title(ax, "gh"[j] + text[1:], -0.3 if j == 0 else -0.02)
    save(fig, "extended2")


def extended3():
    """The light evening hour by the share of lit streets: United States, Great Britain, France with Belgium
    and Catalonia"""
    Q = results("street_lighting")
    height = 2.6
    fig = plt.figure(figsize=(7.2, height))
    axes = [fig.add_axes([0.085 + 0.306 * i, 1 - 2.2 / height, 0.288, 1.74 / height]) for i in range(3)]
    for ax in axes[1:]:
        ax.sharey(axes[0])
        ax.tick_params(labelleft=False)
    panels = (
        ("", "", "a  United States", "fatal crashes, counties"),
        (
            "Great Britain, ",
            ", killed or badly hurt",
            "b  Great Britain",
            "killed or seriously injured, districts",
        ),
        (
            f"{CONTINENT}, ",
            ", killed or badly hurt",
            "c  France, Belgium, Catalonia",
            "killed or seriously injured, departments, towns",
        ),
    )
    for i, (ax, (before, after, text, what)) in enumerate(zip(axes, panels)):
        for k, colour, marker in (("nobody on foot", GREY, "s"), ("somebody on foot", EVENING, "o")):
            r = [v for c, v in Q[f"{before}{k}{after}"].items() if "%" in c and v["se"] < 0.7]
            shift = 0.9 if k == "nobody on foot" else -0.9
            ax.errorbar(
                [100 * v["share_lit"] + shift for v in r],
                [v["log"] for v in r],
                [1.96 * v["se"] for v in r],
                color=colour,
                lw=1.2,
                elinewidth=1,
                marker=marker,
                ms=4.2,
                mec="white",
                mew=0.6,
                label="without pedestrians" if k == "nobody on foot" else "with pedestrians",
            )
        percent_axis(ax, "y", (-90, -80, -60, -40, 0, 50), -94, 118)
        ax.set(xlim=(0, 102), xticks=(0, 25, 50, 75, 100), xlabel="night crashes on lit streets, %")
        clean(ax)
        ax.text(
            -0.24 if i == 0 else 0.0,
            1.03,
            what,
            transform=ax.transAxes,
            fontsize=6.4,
            va="bottom",
            color=GREY,
        )
        ax.set_title(text, loc="left", fontsize=8, fontweight="bold", x=-0.24 if i == 0 else 0.0, pad=14)
    axes[0].set_ylabel("evening hour, light against dark, %")
    axes[1].legend(frameon=False, fontsize=6.6, loc="lower right", handlelength=1.6)
    save(fig, "extended3")


def extended4():
    """How far the total can be trusted: the same step at dates without a switch, and other ways of counting
    the whole day and the other hours"""
    F, S, T, R = results("steps_made_up"), results("steps"), results("totals"), results("registers")
    N, Q, G, L = results("windows"), results("new_laws"), results("equal_days"), results("season_model")
    fig = plt.figure(figsize=(7.2, 8.9))
    a, b, c_ = (
        fig.add_axes([0.135, 0.485, 0.3, 0.488]),
        fig.add_axes([0.745, 0.485, 0.145, 0.488]),
        fig.add_axes([0.42, 0.05, 0.3, 0.365]),
    )
    groups, y = [("all other hours", EVENING), ("whole day", INK)], 0
    for name, colour in groups:
        a.text(
            -0.42,
            y + 0.75,
            name[0].upper() + name[1:],
            transform=a.get_yaxis_transform(),
            fontweight="bold",
            va="center",
        )
        for c in ("United States", "Great Britain", "Mexico", "Brazil", "Australia", CONTINENT):
            v = np.array(F[name][c]["steps"])
            a.plot(
                v,
                np.full(len(v), y) + np.linspace(-0.16, 0.16, len(v)),
                "o",
                ms=2.6,
                color="#b8bcc6",
                mec="none",
                label="dates without a switch" if y == 0 else None,
            )
            r = S[name][c]
            a.plot(
                [r["log"] - 1.96 * r["se"], r["log"] + 1.96 * r["se"]],
                [y - 0.32] * 2,
                color=colour,
                lw=1.4,
                solid_capstyle="round",
            )
            a.plot(r["log"], y - 0.32, "D", ms=4.4, color=colour, mec="white", mew=0.6)
            a.text(
                -0.4,
                y - 0.1,
                {CONTINENT: "Continental\nEurope, Israel"}.get(c, c),
                transform=a.get_yaxis_transform(),
                va="center",
            )
            y -= 1
        y -= 0.9
    percent_axis(a, "x", (-10, 0, 10, 20), -21, 27)
    a.set(ylim=(y + 1.2, 1.3), yticks=[], xlabel="step in the number of fatal crashes, %")
    clean(a)
    a.spines["left"].set_visible(False)
    title(a, "a  True switches and dates without a switch", -0.42)
    W = S["whole day"]
    rows = [("Step at the switch", None, None), ("main estimate", W["together"], INK)] + [
        (f"{w} weeks on each side", W[f"{w} weeks"], GREY) for w in (4, 6, 8)
    ]
    rows += [
        ("curved lines", S["whole day, curved lines"]["together"], GREY),
        ("season learned from all years", L["whole day"]["together"], GREY),
        ("clock forward only", W["spring"], GREY),
        ("clock back only", W["autumn"], GREY),
        ("with pedestrians", S["somebody on foot"]["together"], EVENING),
        ("without pedestrians", S["nobody on foot"]["together"], GREY),
    ]
    names = {
        "none": "no drift of the seasons",
        "one wave": "one wave of the year",
        "two waves": "two waves",
        "three waves": "three waves",
        "two waves, curved in time": "two waves, curved in time",
        "three waves, curved in time": "three waves, curved in time",
        "own curve every year, one wave": "one wave, free every year",
        "own curve every year, two waves": "two waves, free every year",
        "two waves, without 2020 and 2021": "two waves, without 2020–2021",
    }
    rows += (
        [("Weeks, years with and without DST", None, None)]
        + [(n, T[k]["together"], GREY) for k, n in names.items()]
        + [("mean of the nine", T["mean of the nine"]["together"], INK)]
    )
    M, Z = results("registers_midday"), results("totals_midday")
    rows += [
        ("Months, years with and without DST", None, None),
        (f"{R['together']['registers']} registers together", R["together"], INK),
        ("with the three kept apart", R["together with the three shown apart"], GREY),
        ("Check: midday and afternoon", None, None),
        ("step at the switch", S["midday and afternoon"]["together"], MORNING),
        ("weeks, mean of the nine", Z["mean of the nine"]["together"], MORNING),
        ("months, four countries", M["midday and afternoon"]["together"], MORNING),
    ]
    forest(b, rows, -14, 8, (-10, -5, 0, 5), -1.55, "change in the number,\nwhole day, %", size=4)
    for i, (name, r, _) in enumerate(rows):
        if r is not None:
            b.text(
                1.04,
                len(rows) - 1 - i,
                value(r, 1),
                transform=b.get_yaxis_transform(),
                va="center",
                fontsize=6,
            )
    title(b, "b  Other ways of counting the whole day", -1.55)
    A, cut = "all other hours", lambda n: N[f"all other hours, {n}"]["together"]
    rows = [
        ("Step at the switch", None, None),
        ("main estimate (−30 to 90 min)", S[A]["together"], INK),
        ("without the United States", S[A]["without the United States"], GREY),
        ("clock forward only", S[A]["spring"], GREY),
        ("clock back only", S[A]["autumn"], GREY),
    ] + [(f"{w} weeks on each side", S[A][f"{w} weeks"], GREY) for w in (4, 6, 8)]
    rows += [
        ("curved lines", cut("-30 to 90, curved lines"), GREY),
        ("season learned from all years", L[A]["together"], GREY),
        ("the same, without the United States", L[A]["without the United States"], GREY),
        ("Other windows, minutes after sunset and sunrise", None, None),
    ]
    rows += [
        (k.replace("-", "−"), cut(k), GREY)
        for k in ("0 to 60", "0 to 90", "-30 to 60", "-30 to 120", "-60 to 120")
    ] + [
        (
            "−30 to 90, fixed at the clock time of the switch",
            cut("fixed at the clock time of the switch"),
            GREY,
        )
    ]
    rows += [
        ("Without midday and the afternoon", None, None),
        ("number", N[f"{A} without midday"]["together"], GREY),
        ("against midday and the afternoon", N[f"{A} without midday, against midday"]["together"], GREY),
        ("Other designs", None, None),
        ("weeks that new US laws added to DST, 1987 and 2007", Q["both laws"][A], GREY),
        ("same days of the year, Great Britain and the continent", G[A]["together"], GREY),
    ]
    forest(c_, rows, -5, 10, (-4, 0, 4, 8), -1.35, "change in the number, all other hours, %", size=4)
    for i, (name, r, _) in enumerate(rows):
        if r is not None:
            c_.text(
                1.04,
                len(rows) - 1 - i,
                value(r, 1),
                transform=c_.get_yaxis_transform(),
                va="center",
                fontsize=6,
            )
    title(c_, "c  Other ways of counting all other hours", -1.35)
    save(fig, "extended4")


NAMES = {
    "United States, 1962 to 1973": "United States, 1962–1973",
    "United States, 1975 to 2024": "United States, 1975–2024",
    "Germany (West)": "West Germany, 1976–1985",
    "Iran": "Iran, 2005–2011",
    "Australia, 1969 to 1978": "Australia, 1969–1978",
}


def extended5():
    """Sleepiness: odds by the hour in Brazil and California, and its part in serious crashes"""
    fig = plt.figure(figsize=(7.2, 5.0))
    axes = [fig.add_axes([0.085, 0.57, 0.395, 0.36]), fig.add_axes([0.59, 0.57, 0.395, 0.36])]
    hours = np.arange(-7, 12)
    B = pd.read_parquet(DERIVED / "sleep_brazil.parquet", columns=["d", "m", "place", "kind"])
    B = B[B.place.isin([31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]) & B.d.dt.month.isin([11, 12, 1])]
    B["year"] = B.d.dt.year - (B.d.dt.month == 1)
    C = pd.read_parquet(DERIVED / "sleep_california.parquet", columns=["d", "m", "kind"])
    C = C[C.d < "2020-01-01"]
    from clocks import nth_sunday

    C["year"] = C.d.dt.year
    S = {
        k: C.year.map({y: nth_sunday(y, *a) for y in range(2001, 2020)})
        for k, a in dict(m=(3, 1), a=(4, 0), o=(10, -1), n=(11, 0)).items()
    }
    C = C[((C.d > S["m"]) & (C.d < S["a"])) | ((C.d > S["o"]) & (C.d < S["n"]))]
    for ax, X, first, dst_before, text, labels in (
        (
            axes[0],
            B,
            2019,
            True,
            "a  Brazil, November to January",
            ("DST (until 2019)", "standard time (since 2019)"),
        ),
        (
            axes[1],
            C,
            2007,
            False,
            "b  California, weeks added to DST in 2007",
            ("DST (2007–2019)", "standard time (2001–2006)"),
        ),
    ):
        X = X[X.kind.isin(["asleep", "ordinary"])].assign(
            hour=lambda q: (q.m // 60).astype(int), hit=lambda q: (q.kind == "asleep").astype(float)
        )
        for ahead, colour in ((False, "#8a8a8a"), (True, EVENING)):
            Q = X[(X.year < first) == (ahead == dst_before)]
            T = Q.groupby(["year", "hour"]).hit.agg(["sum", "size"]).unstack(fill_value=0)
            k, n = T["sum"].values.astype(float), T["size"].values.astype(float)

            def odds(w):
                q = (w @ k + 0.5) / np.maximum(w @ n - w @ k, 1)
                return q / np.exp(np.log(q).mean())

            rng = np.random.default_rng(0)
            draws = np.array(
                [
                    odds(np.bincount(rng.integers(0, len(k), len(k)), minlength=len(k)).astype(float))
                    for _ in range(400)
                ]
            )
            ax.fill_between(
                hours + 0.5,
                np.percentile(draws, 2.5, 0)[hours % 24],
                np.percentile(draws, 97.5, 0)[hours % 24],
                color=colour,
                alpha=0.18,
                lw=0,
            )
            ax.plot(
                hours + 0.5,
                odds(np.ones(len(k)))[hours % 24],
                color=colour,
                lw=2,
                label=labels[0] if ahead else labels[1],
            )
        ax.set_yscale("log")
        ax.set(xlim=(-7, 12), xticks=range(-6, 13, 2), ylim=(0.1, 17), xlabel="hour of the legal clock")
        ax.set_yticks([0.125, 0.25, 0.5, 1, 2, 4, 8], ["⅛", "¼", "½", "1", "2", "4", "8"])
        ax.minorticks_off()
        ax.set_xticklabels([str(v % 24) for v in range(-6, 13, 2)])
        ax.grid(axis="y", color=LINE, lw=0.6)
        clean(ax)
        ax.legend(frameon=False, fontsize=6.5, loc="upper left", handlelength=1.5, borderaxespad=0.1)
        title(ax, text, -0.19 if ax is axes[0] else -0.12)
    axes[0].set_ylabel("odds that the driver was asleep\n(1 = average of the day)")
    R = results("serious_by_hour")
    ax = fig.add_axes([0.085, 0.085, 0.9, 0.34])
    h, r = np.arange(24) + 0.5, R["states with DST until 2019"]
    ax.bar(h, r["change"], width=0.82, color="#c9ccd2", label="all serious crashes")
    for x, v, s in zip(h, r["change"], r["se"]):
        ax.plot([x, x], [v - 1.96 * s, v + 1.96 * s], color=GREY, lw=0.8)
    ax.bar(
        h,
        R["part of sleepiness"]["found"],
        width=0.82,
        color=EVENING,
        label="part of sleepiness, by calculation",
    )
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set(
        xlim=(0, 24),
        xticks=range(0, 25, 3),
        ylim=(-3.6, 1.5),
        yticks=(-3, -2, -1, 0, 1),
        xlabel="hour of the legal clock",
        ylabel="change with DST, points\n(% of all serious crashes)",
    )
    ax.grid(axis="y", color=LINE, lw=0.6)
    clean(ax)
    ax.legend(frameon=False, fontsize=6.4, loc="lower left", handlelength=1.2)
    title(ax, "c  Serious crashes on Brazil's federal highways when the clock is ahead", -0.083)
    save(fig, "extended5")


def extended6():
    """All registers of road deaths by month"""
    R = results("registers")
    apart = ["Iran", "Australia, 1969 to 1978", "Colombia"]
    names = sorted(
        (
            k
            for k, v in R.items()
            if isinstance(v, dict) and "models" in v and not k.endswith("one change") and k not in apart
        ),
        key=lambda k: R[k]["se"],
    )
    line = lambda k, colour: (NAMES.get(k, f"{k}, {R[k]['first']}–{R[k]['last']}"), R[k], colour)
    rows = (
        [("Used", None, None)]
        + [line(k, DARK) for k in names]
        + [("Together", R["together"], INK), ("Shown apart", None, None)]
        + [line(k, GREY) for k in apart]
    )
    fig = plt.figure(figsize=(7.2, 5.6))
    ax = fig.add_axes([0.235, 0.075, 0.42, 0.9])
    forest(
        ax,
        rows,
        -42,
        62,
        (-30, -15, 0, 15, 30, 50),
        -0.54,
        "change in the number of road deaths with the clock ahead, whole day, %",
    )
    ax.text(
        1.03,
        len(rows) - 1,
        "% (95% CI)",
        transform=ax.get_yaxis_transform(),
        va="center",
        fontsize=6.4,
        color=GREY,
    )
    ax.text(
        1.7,
        len(rows) - 1,
        "road deaths",
        transform=ax.get_yaxis_transform(),
        va="center",
        ha="right",
        fontsize=6.4,
        color=GREY,
    )
    for i, (name, r, _) in enumerate(rows):
        if r is not None:
            y, bold = len(rows) - 1 - i, "bold" if name == "Together" else "normal"
            ax.text(
                1.03,
                y,
                value(r, 1),
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=6.8,
                fontweight=bold,
            )
            ax.text(
                1.7,
                y,
                f"{r['deaths']:,}",
                transform=ax.get_yaxis_transform(),
                va="center",
                ha="right",
                fontsize=6.8,
                fontweight=bold,
            )
    save(fig, "extended6")


if __name__ == "__main__":
    for name in sys.argv[1:] or [
        "extended1",
        "extended2",
        "extended3",
        "extended4",
        "extended5",
        "extended6",
    ]:
        globals()[name]()
