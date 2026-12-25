"""Figures 1 to 6 from results/. usage: main_figures.py [figure1 ...]"""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import paths  # noqa: F401
from drawing import (
    DARK,
    EVENING,
    GREY,
    INK,
    LINE,
    MORNING,
    PALE,
    SUN,
    clean,
    forest,
    percent_axis,
    plt,
    results,
    save,
    title,
    value,
)
from crashes import CONTINENT
from light import sun

COUNTRIES = [
    "United States",
    "Mexico",
    "Brazil",
    "Great Britain",
    CONTINENT,
    "Russia",
    "Australia",
    "Kazakhstan",
    "Uruguay",
]
SHORT = {CONTINENT: "Continental Europe, Israel"}


def figure1():
    """The light that a clock law moves, the balance of 1,000 fatal crashes, and what darkness adds"""
    B = results("steps")["of 1,000"]
    height = 5.85
    fig = plt.figure(figsize=(7.2, height))
    a, b, c, d = (
        fig.add_axes([x, y / height, width, h / height])
        for x, y, width, h in (
            (0.215, 4.35, 0.765, 1.2),
            (0.085, 1.75, 0.575, 1.86),
            (0.715, 1.75, 0.27, 1.86),
            (0.265, 0.36, 0.52, 0.72),
        )
    )
    days = [
        (
            "Mexico City, 21 June",
            19.43,
            -99.13,
            -360,
            172,
            "until 2022: clock ahead",
            "since 2023: not ahead",
        ),
        ("Astana, 21 December", 51.17, 71.43, 300, 355, "until 2023: clock ahead", "since 2024: not ahead"),
    ]
    for i, (city, lat, lon, offset, day, first, second) in enumerate(days):
        up, down = (float(v[0]) / 60 for v in sun(*(np.array([float(x)]) for x in (lat, lon, offset, day))))
        top, left = 4.6 - 2.6 * i, a.get_yaxis_transform()
        a.text(-0.27, top + 0.15, city, transform=left, fontweight="bold", va="center")
        for k, (label, ahead) in enumerate(((first, 1), (second, 0))):
            y = top - 0.75 * (k + 1) + 0.15
            a.barh(y, 24, height=0.56, color=DARK)
            a.barh(y, down - up, left=up + ahead, height=0.56, color=SUN)
            a.text(-0.27, y, label, transform=left, va="center", fontsize=6.6)
        for x, colour, label in ((down, EVENING, "evening hour"), (up, MORNING, "morning hour")):
            a.add_patch(plt.Rectangle((x, top - 1.72), 1, 1.44, fill=False, ec=colour, lw=1.6, zorder=5))
            a.text(x + 0.5, top - 0.12, label, ha="center", va="bottom", fontsize=6.4)
    a.set(
        xlim=(3, 23),
        xticks=range(4, 24, 2),
        ylim=(-0.05, 5.3),
        yticks=[],
        xlabel="hour of the legal clock (yellow, sun above the horizon)",
    )
    a.spines[["top", "right", "left"]].set_visible(False)
    title(a, "a  The two hours whose light a clock law decides", -0.27)
    parts = [
        ("around\nsunrise", "around sunrise", MORNING),
        ("forenoon", "forenoon", DARK),
        ("midday,\nafternoon", "midday and afternoon", DARK),
        ("around\nsunset", "around sunset", EVENING),
        ("later\nevening", "late evening", DARK),
        ("rest of\nthe night", "rest of the night", DARK),
    ]
    sums = [
        ("sunset and\nsunrise", "around sunset and sunrise", "#c98f5f"),
        ("all other\nhours", "all other hours", DARK),
        ("whole\nday", "whole day", INK),
    ]
    for ax, rows in ((b, parts), (c, sums)):
        for x, (_, key, colour) in enumerate(rows):
            r = B[key]
            ax.bar(x, r["change"], width=0.68, color=colour)
            ax.plot([x, x], [r["low"], r["high"]], color=INK, lw=0.9)
            up_ = r["change"] >= 0
            text = f"{r['change']:+.0f}".replace("-", "−").replace("+0", "0").replace("−0", "0") + (
                f"\n({r['low']:.0f} to {r['high']:.0f})".replace("-", "−") if key == "whole day" else ""
            )
            ax.text(
                x,
                r["high"] + 1.5 if up_ or key == "whole day" else r["low"] - 1.5,
                text,
                ha="center",
                va="bottom" if up_ or key == "whole day" else "top",
                fontsize=7.4,
                fontweight="bold",
                linespacing=1.05,
            )
        ax.axhline(0, color=GREY, lw=0.8)
        ax.set(
            xlim=(-0.55, len(rows) - 0.45),
            ylim=(-54, 54),
            yticks=(-40, -20, 0, 20, 40),
            xticks=range(len(rows)),
        )
        ax.set_yticklabels(["−40", "−20", "0", "+20", "+40"])
        ax.set_xticklabels([r[0] for r in rows], fontsize=6.6, color=INK)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color=LINE, lw=0.6)
        clean(ax)
    near = B["around sunset and sunrise"]["change"]
    c.plot([1.62, 2.38], [near] * 2, color="#c98f5f", lw=1.6, ls=(0, (2, 1.2)))
    c.text(
        2.42,
        near - 2.5,
        f"{near:.0f}".replace("-", "−") + " if the other\nhours did not change",
        ha="right",
        va="top",
        fontsize=6.2,
    )
    c.set_yticklabels([])
    b.set_ylabel("change with the clock ahead,\nof 1,000 fatal crashes")
    title(
        b,
        "b  Fatal crashes by part of the day, 452 clock switches in 17 countries".replace(
            "452", str(sum(map(sum, results("steps")["switches"].values())))
        ),
        -0.133,
    )
    title(c, "c  The balance", 0.0)
    foot, D = results("steps")["somebody on foot"]["together"], results("darkness")
    change = [100 * (np.exp(foot["log"] + k * 1.96 * foot["se"]) - 1) for k in (0, -1, 1)]
    whole = B["whole day"]
    rows = [
        (
            "All fatal crashes",
            "clock ahead",
            [whole[k] / 10 for k in ("change", "low", "high")],
            GREY,
        ),
        (
            "",
            "darkness adds",
            [100 * D["all"]["main"]["together"][k] for k in ("share", "low", "high")],
            DARK,
        ),
        ("Involving pedestrians", "clock ahead", change, GREY),
        (
            "",
            "darkness adds",
            [100 * D["somebody on foot"]["main"]["together"][k] for k in ("share", "low", "high")],
            DARK,
        ),
    ]
    for y, (group, label, (v, low, high), colour) in zip((3.35, 2.45, 1.0, 0.1), rows):
        d.barh(y, v, height=0.72, color=colour)
        d.plot([low, high], [y, y], color=INK, lw=0.9)
        d.text(
            -0.49, y, group, transform=d.get_yaxis_transform(), va="center", fontsize=6.8, fontweight="bold"
        )
        d.text(-0.015, y, label, transform=d.get_yaxis_transform(), va="center", ha="right", fontsize=6.4)
        digits = 0 if abs(v) > 10 else 1
        text = f"{v:+.{digits}f}% ({low:.{digits}f} to {high:.{digits}f})".replace("-", "−")
        text = text.replace("+0.0%", "0.0%").replace("−0.0%", "0.0%")
        d.text(max(high, 0) + 0.8, y, text, va="center", fontsize=6.8, fontweight="bold")
    d.axvline(0, color=GREY, lw=0.8)
    d.set(
        xlim=(-9, 47),
        ylim=(-0.45, 3.9),
        yticks=[],
        xticks=(0, 10, 20, 30, 40),
        xlabel="% of these fatal crashes",
    )
    clean(d)
    d.spines["left"].set_visible(False)
    title(d, "d  What a clock law changes over the whole day, and what darkness adds", -0.493)
    save(fig, "figure1")


def figure2():
    """The two hours in all countries, and the profile of fatal crashes around sunset and sunrise"""
    C, N, P = results("countries"), results("numbers"), results("profile")
    fig = plt.figure(figsize=(7.2, 5.9))
    for j, (win, colour, text, low, high, ticks) in enumerate(
        (
            ("evening", EVENING, "a  Evening hour: light against dark", -70, 75, (-60, -40, -20, 0, 30, 60)),
            ("morning", MORNING, "b  Morning hour: dark against light", -50, 160, (-40, -20, 0, 30, 60, 120)),
        )
    ):
        ax = fig.add_axes([0.175 if j == 0 else 0.61, 0.565, 0.22, 0.395])
        rows = [(SHORT.get(c, c), C[win][c], colour) for c in COUNTRIES] + [
            ("Together", C[win]["together"], INK),
            ("Together, in number", N[win]["together"], GREY),
        ]
        forest(ax, rows, low, high, ticks, -0.78, "change in fatal crashes, %", labels=j == 0)
        for i, (name, r, _) in enumerate(rows):
            ax.text(
                1.06,
                len(rows) - 1 - i,
                value(r),
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=6.8,
                fontweight="bold" if name == "Together" else "normal",
            )
        ax.text(
            1.06, len(rows) - 0.38, "% (95% CI)", transform=ax.get_yaxis_transform(), fontsize=6.2, color=GREY
        )
        title(ax, text, -0.78 if j == 0 else -0.28)
    b, c = fig.add_axes([0.075, 0.075, 0.52, 0.37]), fig.add_axes([0.665, 0.075, 0.315, 0.37])
    for ax, key, name, colour, text, x0, x1, ticks, low in (
        (
            b,
            "after_sunset",
            "sunset",
            EVENING,
            "c  Fatal crashes around sunset, clock ahead against not ahead",
            -120,
            180,
            (-60, -40, -20, 0, 20, 40, 60),
            -68,
        ),
        (
            c,
            "after_sunrise",
            "sunrise",
            MORNING,
            "d  Around sunrise",
            -60,
            120,
            (-40, -20, 0, 20, 40, 60),
            -45,
        ),
    ):
        ax.axvspan(0, 60, color=colour, alpha=0.10, lw=0)
        for country in ("United States", "Mexico", "Brazil", "Russia", "Kazakhstan", "Great Britain"):
            v = [r for r in P[key][country] if x0 <= r["start"] < x1]
            ax.plot(
                [r["start"] + 10 for r in v],
                [r["log"] for r in v],
                color="#9aa0ab",
                lw=0.7,
                alpha=0.9,
                label="single countries" if country == "Mexico" else None,
            )
        T = [r for r in P[key]["together"] if x0 <= r["start"] < x1]
        for r in T:
            ax.plot(
                [r["start"] + 10] * 2,
                [r["log"] - 1.96 * r["se"], r["log"] + 1.96 * r["se"]],
                color=colour,
                lw=1.6,
                solid_capstyle="round",
            )
        ax.plot(
            [r["start"] + 10 for r in T],
            [r["log"] for r in T],
            "-o",
            color=colour,
            lw=1.6,
            ms=5,
            mec="white",
            mew=0.7,
            label="all countries together",
        )
        percent_axis(ax, "y", ticks, low, 62)
        ax.set(
            xlim=(x0, x1), xticks=range(x0, x1 + 1, 60), xlabel=f"minutes from {name} by the reference clock"
        )
        clean(ax)
        title(ax, text, -0.135 if name == "sunset" else -0.2)
    b.set_ylabel("change in fatal crashes, %")
    b.legend(frameon=False, fontsize=6.4, loc="lower left", handlelength=1.6)
    b.text(30, np.log(1.36), "light instead\nof dark", ha="center", va="center", fontsize=6.4)
    c.text(30, np.log(0.66), "dark instead\nof light", ha="center", va="center", fontsize=6.4)
    save(fig, "figure2")


def figure3():
    """When, and for whom, the light matters"""
    H, W, S, U = results("hours_seasons"), results("people"), results("severity"), results("police")
    together = lambda k: H[k]["together"]
    reverse = lambda r: dict(log=-r["log"], se=r["se"])  # from 'turned dark' to 'light against dark'
    fig = plt.figure(figsize=(7.2, 5.6))
    a, b = fig.add_axes([0.165, 0.6, 0.215, 0.345]), fig.add_axes([0.165, 0.075, 0.215, 0.4])
    c, d = fig.add_axes([0.655, 0.53, 0.325, 0.415]), fig.add_axes([0.655, 0.075, 0.325, 0.35])
    first, second = ("Evening hour, light", None, None), ("Morning hour, dark", None, None)
    dash = lambda k: k.replace(" to ", "–")
    forest(
        a,
        [first]
        + [
            (dash(k), together(f"sunset {k}"), EVENING)
            for k in ("before 17:30", "17:30 to 18:30", "18:30 to 19:30", "after 19:30")
        ]
        + [second]
        + [
            (dash(k), together(f"sunrise {k}"), MORNING)
            for k in ("before 5:30", "5:30 to 6:30", "6:30 to 7:30", "after 7:30")
        ],
        -65,
        100,
        (-50, -25, 0, 50, 100),
        -0.72,
    )
    title(a, "a  By clock time of sunset and sunrise", -0.72)
    seasons = ("winter", "spring and autumn", "summer")
    season = lambda s, w: H[f"{s}, {w}"][
        "without the United States" if s == "winter" else "together"
    ]  # American winters: only 1 to 6 November and February 1975
    forest(
        b,
        [first]
        + [(s, season(s, "evening"), EVENING) for s in seasons]
        + [second]
        + [(s, season(s, "morning"), MORNING) for s in seasons],
        -65,
        135,
        (-50, -25, 0, 50, 100),
        -0.72,
    )
    title(b, "b  By season", -0.72)
    e = lambda k: W[k]["evening"]
    forest(
        c,
        [
            ("All countries", None, None),
            ("with pedestrians", together("somebody on foot, evening"), EVENING),
            ("without pedestrians", together("nobody on foot, evening"), EVENING),
            ("Brazil and Mexico, killed", None, None),
            ("pedestrians", e("on foot"), EVENING),
            ("on a bicycle", e("on a bicycle"), EVENING),
            ("on a motorcycle", e("on a motorcycle"), EVENING),
            ("in a car or larger vehicle", e("in a car or larger vehicle"), EVENING),
            ("aged under 18", e("aged 1 to 17"), EVENING),
            ("18 to 34", e("aged 18 to 34"), EVENING),
            ("35 to 59", e("aged 35 to 59"), EVENING),
            ("60 and over", e("aged 60 and over"), EVENING),
        ],
        -84,
        30,
        (-80, -60, -40, -20, 0, 20),
        -0.6,
    )
    title(c, "c  Who is spared when the evening hour is light", -0.6)
    brazil, mexico = "Brazil's highways, states with DST until 2019, ", "Mexico's cities, DST until 2022, "
    forest(
        d,
        [
            ("Russia: killed", S["Russia, killed, evening"], EVENING),
            (" injured, nobody killed", S["Russia, hurt, nobody killed, evening"], PALE),
            ("Kazakhstan: killed", S["Kazakhstan, killed, evening"], EVENING),
            (" injured, nobody killed", S["Kazakhstan, hurt, nobody killed, evening"], PALE),
            ("Great Britain: killed", S["Great Britain, killed, evening"], EVENING),
            (
                " seriously injured, nobody killed",
                S["Great Britain, badly hurt, nobody killed, evening"],
                "#e28a5d",
            ),
            (" slightly injured", S["Great Britain, slightly hurt, evening"], PALE),
            ("Continent, Israel: killed", S[f"{CONTINENT}, killed, evening"], EVENING),
            (
                " seriously injured, nobody killed",
                S[f"{CONTINENT}, badly hurt, nobody killed, evening"],
                "#e28a5d",
            ),
            ("Brazil, highways: killed", reverse(U[brazil + "somebody killed, evening"]), EVENING),
            (
                " killed or seriously injured",
                reverse(U[brazil + "killed or badly injured, evening"]),
                "#e28a5d",
            ),
            (" anybody injured or killed", reverse(U[brazil + "any casualty, evening"]), PALE),
            ("Mexico, cities: killed", reverse(U[mexico + "somebody killed, evening"]), EVENING),
            (" injured, nobody killed", reverse(U[mexico + "hurt, nobody killed, evening"]), PALE),
            ("California 2007: killed", U["California 2007, somebody killed, evening"], EVENING),
            (" anybody injured", U["California 2007, an injury, evening"], PALE),
        ],
        -70,
        30,
        (-60, -40, -20, 0, 20),
        -0.6,
    )
    title(d, "d  By severity, from police records", -0.6)
    save(fig, "figure3")


def figure4():
    """The whole day: plain counts at the switches; hours around sunset and sunrise, all other hours and the
    sum by country; crashes and traffic by the hour; other records"""
    S, I, R, V, E = (
        results("steps"),
        results("injuries"),
        results("registers"),
        results("traffic"),
        results("traffic_europe"),
    )
    W, L = results("winters")["together"], results("new_laws")["both laws"]["whole day"]
    C, height, week = results("weekly_counts")["all countries"], 7.75, np.arange(-6, 6)
    fig = plt.figure(figsize=(7.2, height))
    part = 5.6 / height  # the three lower panels keep their size
    for j, (key, text, colour) in enumerate(
        (
            ("around sunset", "Around sunset", EVENING),
            ("around sunrise", "Around sunrise", MORNING),
            ("all other hours", "All other hours", DARK),
            ("late evening", "Later evening alone", DARK),
            ("whole day", "Whole day", INK),
        )
    ):
        ax = fig.add_axes([0.084 + 0.1845 * j, 1 - 1.72 / height, 0.164, 1.2 / height])
        ax.axvspan(-0.5, 5.6, color=SUN, alpha=0.16, lw=0)
        for side, style, shift in (
            ("spring", dict(mfc=colour, ls="-"), -0.07),
            ("autumn", dict(mfc="white", ls=(0, (2, 1.2))), 0.07),
        ):
            n = np.array(C[key][side]["crashes"], float)
            ax.plot(
                [week + shift] * 2,
                100 * (np.array([n - 1.96 * np.sqrt(n), n + 1.96 * np.sqrt(n)]) / n.mean() - 1),
                color=colour,
                lw=0.8,
                alpha=0.55,
            )
            ax.plot(
                week + shift,
                100 * (n / n.mean() - 1),
                color=colour,
                marker="o",
                ms=3.1,
                mec=colour,
                mew=0.8,
                lw=0.9,
                label=f"clock put {'forward' if side == 'spring' else 'back'}",
                **style,
            )
        ax.axhline(0, color=GREY, lw=0.7, zorder=0)
        ax.set(xlim=(-6.5, 5.6), ylim=(-26, 22), xticks=(-6, -3, 0, 3), yticks=(-20, -10, 0, 10, 20))
        ax.set_yticklabels(["−20", "−10", "0", "+10", "+20"] if j == 0 else [])
        clean(ax)
        ax.text(0.0, 1.03, text, transform=ax.transAxes, fontsize=7, va="bottom")
        if j == 0:
            ax.set_ylabel("fatal crashes a week,\n% from the mean")
            ax.text(
                0.03, 0.03, "clock not\nahead", transform=ax.transAxes, fontsize=6.0, va="bottom", color=GREY
            )
            ax.text(
                0.97,
                0.97,
                "clock\nahead",
                transform=ax.transAxes,
                fontsize=6.0,
                va="top",
                ha="right",
                color=GREY,
            )
        if j == 4:
            ax.legend(
                frameon=False,
                fontsize=6.0,
                loc="lower right",
                handlelength=1.8,
                handletextpad=0.4,
                borderaxespad=0.0,
                labelspacing=0.3,
            )
    fig.text(
        0.5,
        1 - 2.1 / height,
        "weeks from the switch, on the side with the clock not ahead (left) and ahead (right)",
        ha="center",
        fontsize=7,
    )
    fig.text(
        0.0075,
        1 - 0.2 / height,
        f"a  Plain counts at {sum(v['switches'] for v in C['whole day'].values())} switches of the clock, no model",
        fontsize=8,
        fontweight="bold",
    )
    places = ["United States", "Great Britain", "Mexico", "Brazil", "Australia", CONTINENT]
    columns = (
        ("around sunset and sunrise", "Around sunset and sunrise", "#c2703a", -45, 25, (-40, -20, 0, 20)),
        ("all other hours", "All other hours", DARK, -14, 25, (-10, 0, 10, 20)),
        ("whole day", "Whole day", INK, -14, 18, (-10, 0, 10)),
    )
    for j, (key, text, colour, low, high, ticks) in enumerate(columns):
        ax = fig.add_axes([0.175 + 0.283 * j, 0.6 * part, 0.135, 0.315 * part])
        rows = [(SHORT.get(c, c), S[key][c], colour) for c in places] + [
            ("Together", S[key]["together"], INK),
            ("without the United States", S[key]["without the United States"], GREY),
        ]
        forest(ax, rows, low, high, ticks, -1.27, "change, %", labels=j == 0)
        for i, (name, r, _) in enumerate(rows):
            ax.text(
                1.06,
                len(rows) - 1 - i,
                value(r, 1 if j else 0),
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=6.5,
                fontweight="bold" if name == "Together" else "normal",
            )
        ax.text(0.0, 1.0, text, transform=ax.transAxes, fontsize=7, va="bottom")
        if j == 0:
            fig.text(
                0.175 - 1.27 * 0.135,
                0.965 * part,
                f"b  Fatal crashes at {sum(map(sum, S['switches'].values()))} switches of the clock, clock ahead against not ahead",
                fontsize=8,
                fontweight="bold",
            )
    c = fig.add_axes([0.075, 0.08 * part, 0.315, 0.375 * part])
    hours = list(range(-4, 5))
    crashes, traffic, europe = (
        [S[f"hour {k:+d} from sunset"]["United States"] for k in hours],
        [V["change"][f"sunset {k:+d} h, share of the day"] for k in hours],
        [E["together"][f"sunset {k:+d} h, share of the day"] for k in hours],
    )
    for r, colour, marker, name, shift in (
        (crashes, EVENING, "o", "fatal crashes,\nUnited States", -0.1),
        (traffic, DARK, "s", "traffic,\nUnited States", 0.0),
        (europe, "#8a93a8", "^", "traffic, Europe", 0.1),
    ):
        x, y, e = (
            np.array(hours) + 0.5 + shift,
            np.array([v["log"] for v in r]),
            np.array([1.96 * v["se"] for v in r]),
        )
        c.errorbar(
            x,
            y,
            e,
            color=colour,
            lw=1.3,
            elinewidth=0.9,
            marker=marker,
            ms=3.2,
            mec="white",
            mew=0.5,
            label=name,
        )
    c.axvspan(0, 1, color=EVENING, alpha=0.1, lw=0)
    percent_axis(c, "y", (-40, -20, 0, 20), -50, 35)
    c.set(
        xlim=(-4.2, 5.2),
        xticks=(-4, -2, 0, 2, 4),
        xlabel="hours from sunset by the reference clock",
        ylabel="change, %",
    )
    c.legend(
        frameon=False,
        fontsize=6.3,
        loc="lower left",
        handlelength=1.2,
        handletextpad=0.5,
        borderaxespad=0.1,
        labelspacing=0.45,
    )
    clean(c)
    title(c, "c  Crashes and traffic by the hour", -0.2)
    d = fig.add_axes([0.69, 0.08 * part, 0.155, 0.375 * part])
    crashes = lambda n: f"{n / 1e6:.1f} million"
    T = results("totals")["mean of the nine"]["together"]
    rows = [
        ("At the switches", None, None),
        ("fatal crashes", S["whole day"]["together"], INK),
        (" with pedestrians", S["somebody on foot"]["together"], EVENING),
        (" without pedestrians", S["nobody on foot"]["together"], GREY),
        ("killed or seriously injured", S["killed or badly hurt"]["together"], DARK),
        ("anybody injured or killed", I["whole day"]["together"], DARK),
        ("fatal crashes, season learned", results("season_model")["whole day"]["together"], DARK),
        ("Years before and after a law", None, None),
        ("weeks that US laws added to DST", L, DARK),
        ("weeks, four countries", T, DARK),
        (f"months, {R['together']['countries']} countries", R["together"], DARK),
        (
            f" {R['together, countries without switches in the crash records']['countries']} of them without switches above",
            R["together, countries without switches in the crash records"],
            DARK,
        ),
        (f"{W['winters_ahead']} whole winters, {W['countries']} countries", W, DARK),
    ]
    forest(d, rows, -9, 6, (-5, 0, 5), -1.27, "change in the number, whole day, %")
    for i, (name, r, _) in enumerate(rows):
        if r is not None:
            d.text(
                1.05,
                len(rows) - 1 - i,
                value(r, 1),
                transform=d.get_yaxis_transform(),
                va="center",
                fontsize=6.5,
                fontweight="normal",
            )
    title(d, "d  The whole day in all records", -1.27)
    save(fig, "figure4")


def figure5():
    """Whole winters with the clock ahead: the plain series of four countries, and all cases"""
    W = results("winters")
    C, S, apart = W["cases"], W["records"], W["apart"]
    fig = plt.figure(figsize=(7.2, 4.9))
    size = {}
    for v in C.values():
        size[v["record"]] = size.get(v["record"], 0) + (
            v["deaths_ahead"] if v["record"] not in ("Colombia", "United States") else 0
        )
    shown = sorted(size, key=lambda r: -size[r])[:4]
    for i, r in enumerate(shown):
        ax = fig.add_axes([0.085, 0.78 - 0.232 * i, 0.375, 0.15])
        V = S[r]["by_winter"]
        zero = np.mean([np.log(v["ratio"]) for v in V if not v["ahead"] and v["used"]])
        for ahead, colour in ((True, EVENING), (False, DARK)):
            Q = [v for v in V if v["ahead"] == ahead]
            for v in Q:
                y, e = np.log(v["ratio"]) - zero, 1.96 * np.sqrt(1 / v["deaths"])
                ax.plot(
                    [v["winter"]] * 2, [y - e, y + e], color=colour, lw=0.9, alpha=0.5, solid_capstyle="round"
                )
            for used in (True, False):
                U = [v for v in Q if v["used"] == used]
                ax.plot(
                    [v["winter"] for v in U],
                    [np.log(v["ratio"]) - zero for v in U],
                    "o",
                    ms=3.8 if used else 3.2,
                    mfc=colour if used else "white",
                    mec="white" if used else colour,
                    mew=0.5 if used else 0.8,
                    label=("clock ahead" if ahead else "clock not ahead") if used else None,
                )
        percent_axis(ax, "y", (-20, 0, 25), -36, 52)
        first, last = V[0]["winter"], V[-1]["winter"]
        step = 10 if last - first > 25 else 5 if last - first > 14 else 3
        ax.set(xlim=(first - 1, last + 1), xticks=[v for v in range(first, last + 1) if v % step == 0])
        clean(ax)
        ax.text(0.0, 1.05, r, transform=ax.transAxes, fontsize=7, va="bottom")
        if i == 0:
            title(ax, "a  Deaths in winter for each death in summer", -0.2)
            ax.title.set_position((-0.2, 1.0))
            ax.set_title(ax.get_title(loc="left"), loc="left", fontsize=8, fontweight="bold", x=-0.2, pad=15)
            ax.legend(
                frameon=False,
                fontsize=6.4,
                loc="lower right",
                ncol=2,
                handlelength=0.6,
                borderaxespad=0.0,
                columnspacing=1.0,
                handletextpad=0.3,
                bbox_to_anchor=(1.0, 1.02),
            )
    fig.text(
        0.012,
        0.47,
        "change against winters with the clock not ahead, %",
        rotation=90,
        va="center",
        fontsize=7,
    )
    fig.text(0.272, 0.022, "winter (year of its January)", ha="center", fontsize=7)
    b = fig.add_axes([0.725, 0.095, 0.16, 0.845])
    order = sorted((k for k in C if k not in apart), key=lambda k: C[k]["se"])
    label = lambda k: (
        k.replace(", since", " since")
        .replace("United States, 1973/74", "United States, 1974")
        .replace("Mexico, ", "")
    )
    rows = (
        [("Clock ahead in winter", None, None)]
        + [(label(k), C[k], EVENING) for k in order]
        + [("Together", W["together"], INK)]
    )
    rows += [("Moved because energy was short", None, None)] + [(label(k), C[k], GREY) for k in apart]
    forest(b, rows, -40, 60, (-25, 0, 40), -1.42, "road deaths, whole winter\ndays, change in %")
    for i, (text, r, _) in enumerate(rows):
        if r is not None:
            b.text(
                1.05,
                len(rows) - 1 - i,
                value(r),
                transform=b.get_yaxis_transform(),
                va="center",
                fontsize=6.4,
                fontweight="bold" if text == "Together" else "normal",
            )
    title(b, "b  Change over the whole winter", -1.42)
    save(fig, "figure5")


def figure6():
    """What darkness adds, whatever the clock: as a share of all fatal crashes, over the years, by time after
    sunset and before sunrise, and at night"""
    L, N = results("darkness_by_place"), results("nights")
    height = 8.9
    fig = plt.figure(figsize=(7.2, height))
    K = results("darkness")
    rows = [(SHORT.get(c, c), c) for c in COUNTRIES] + [
        ("Median, from laws and nights", "together"),
        ("Median, from places alone", "places"),
    ]
    for j, (group, text) in enumerate(
        (("all", "All fatal crashes"), ("somebody on foot", "Fatal crashes involving pedestrians"))
    ):
        e = fig.add_axes([0.265 + 0.4 * j, 1 - 2.27 / height, 0.21, 1.77 / height])
        for i, (label, c) in enumerate(rows):
            r = K[group]["main"][c] if c != "places" else K[group]["from places"]["together"]
            y, last = len(rows) - 1 - i, c in ("together", "places")
            for value_, colour, name in (
                (r["in_the_dark"], "#d5d8e0", "in the dark"),
                (r["share"], PALE, "added by darkness, at night"),
                (r["without_night"], EVENING, "in the evening and morning"),
            ):
                e.barh(y, 100 * value_, height=0.7, color=colour, label=name if i == 0 else None)
            e.plot([100 * r["low"], 100 * r["high"]], [y, y], color=INK, lw=0.9)
            digits = 0 if j else 1
            e.text(
                1.03,
                y,
                f"{100 * r['share']:.{digits}f} ({100 * r['low']:.{digits}f} to {100 * r['high']:.{digits}f})",
                transform=e.get_yaxis_transform(),
                va="center",
                fontsize=6.5,
                fontweight="bold" if last else "normal",
            )
            if j == 0:
                e.text(
                    -1.19,
                    y,
                    label,
                    transform=e.get_yaxis_transform(),
                    va="center",
                    fontsize=6.8,
                    fontweight="bold" if last else "normal",
                )
        e.set(
            xlim=(0, 72),
            ylim=(-0.6, len(rows) - 0.4),
            yticks=[],
            xticks=(0, 20, 40, 60),
            xlabel="% of these crashes",
        )
        clean(e)
        e.text(0.0, 1.02, text, transform=e.transAxes, fontsize=7, va="bottom")
        if j == 0:
            handles, names = e.get_legend_handles_labels()
            fig.legend(
                [handles[k] for k in (0, 2, 1)],
                [names[0], "added by darkness, evening and morning", "added at night"],
                frameon=False,
                fontsize=6.8,
                loc="lower right",
                ncol=3,
                handlelength=1.1,
                handletextpad=0.5,
                columnspacing=1.2,
                borderaxespad=0.0,
                bbox_to_anchor=(0.985, 1 - 0.285 / height),
            )
    fig.text(
        0.0135,
        1 - 0.27 / height,
        "a  The part of fatal crashes that darkness adds",
        fontsize=8,
        fontweight="bold",
    )
    # the years: deaths a year per million people, means of three years; the same hour in light and in dark
    A, S = (
        results("darkness_by_year"),
        results("darkness_same_hour")["United States"]["16 and over"]["periods"],
    )
    ax = fig.add_axes([0.085, 1 - 4.55 / height, 0.47, 1.47 / height])
    named = {
        "Poland": (DARK, (2006.6, 23.4), "right"),
        "Russia": (DARK, (2012.6, 21.6), "left"),
        "Kazakhstan": (DARK, None, None),
        "Great Britain": (MORNING, (1980.5, 5.3), "left"),
        "France": (DARK, (2005.2, 1.6), "right"),
        "Brazil": (DARK, (2005.4, 7.5), "right"),
        "United States": (EVENING, (1984.5, 10.3), "left"),
    }
    for c, r in sorted(A.items(), key=lambda q: q[0] == "United States"):
        v, years = np.array(r["per_million"]), np.array(r["years"])
        mean = [v[max(0, k - 1) : k + 2].mean() for k in range(len(v))]
        colour, place, side = named.get(c, ("#bdbdbd", None, None))
        big = c == "United States"
        ax.plot(
            years,
            mean,
            color=colour,
            lw=2.4 if big else 1.2 if c in named else 0.8,
            zorder=5 if big else 3 if c in named else 2,
        )
        if place:
            ax.text(
                *place,
                c.replace("Russia", "Russia, Kazakhstan"),
                color=colour,
                fontsize=6.6,
                ha=side,
                fontweight="bold" if big else "normal",
            )
    ax.text(1996.8, 17.2, "Slovenia", color="#8c8c8c", fontsize=6.4, va="center")
    ax.set(xlim=(1974, 2026), ylim=(0, 27), xticks=range(1980, 2021, 10), yticks=(0, 5, 10, 15, 20, 25))
    ax.set_ylabel("deaths a year per million people")
    ax.grid(axis="y", color=LINE, lw=0.6)
    clean(ax)
    ax = fig.add_axes([0.655, 1 - 4.55 / height, 0.33, 1.32 / height])
    for x, r in enumerate(S):
        for shift, key, colour in ((-0.2, "in_the_light", SUN), (0.2, "in_the_dark", DARK)):
            v = r[key] / r["switches"]
            ax.bar(x + shift, v, width=0.38, color=colour, label=key.replace("_", " ") if x == 0 else None)
            ax.text(x + shift, v + 1.2, f"{v:.0f}", ha="center", fontsize=6.4)
        ax.text(x, 90, f"×{np.exp(r['log']):.1f}", ha="center", fontsize=6.8, fontweight="bold")
    ax.set(xlim=(-0.6, 4.6), ylim=(0, 99), xticks=range(5), yticks=(0, 20, 40, 60, 80))
    ax.set_xticklabels([f"{a}–\n{b}" for a, b in (r["years"] for r in S)], fontsize=6.4)
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("deaths a switch")
    ax.grid(axis="y", color=LINE, lw=0.6)
    clean(ax)
    ax.legend(
        frameon=False,
        fontsize=6.4,
        loc="lower left",
        ncol=2,
        bbox_to_anchor=(-0.005, 1.0),
        handlelength=1.0,
        labelspacing=0.25,
        borderaxespad=0.0,
    )
    for x, text, small in (
        (0.0135, "b  The toll of darkness over the years", "deaths added by darkness, three-year means"),
        (
            0.6,
            "c  The same evening hour, United States",
            "adult pedestrians killed in four weeks before or after a switch",
        ),
    ):
        fig.text(x, 1 - 2.87 / height, text, fontsize=8, fontweight="bold")
        fig.text(x, 1 - 3.0 / height, small, fontsize=6.4, color=GREY)
    middle = {
        "-30 to 0": -15,
        "0 to 30": 15,
        "30 to 60": 45,
        "60 to 90": 75,
        "90 to 120": 105,
        "120 to 180": 150,
        "180 to 240": 210,
        "more than 240": 270,
    }
    for side, x, width, text, label in (
        ("evening", 0.085, 0.5, "d  After sunset, 16:00 to 22:00", "minutes after sunset"),
        ("morning", 0.655, 0.33, "e  Before sunrise, 5:00 to 8:00", "minutes before sunrise"),
    ):
        ax = fig.add_axes([x, 1 - 6.8 / height, width, 1.42 / height])
        for (k, colour, marker, name), shift in zip(
            (
                ("somebody on foot", EVENING, "o", "with pedestrians"),
                ("all", INK, "D", "all fatal crashes"),
                ("nobody on foot", GREY, "s", "without pedestrians"),
            ),
            (-3, 0, 3),
        ):
            r = [(middle[n], v["together"]) for n, v in L[k][side].items() if v["together"]["se"] < 0.45]
            ax.errorbar(
                [m + shift for m, _ in r],
                [v["log"] for _, v in r],
                [1.96 * v["se"] for _, v in r],
                color=colour,
                lw=1.2,
                elinewidth=1,
                marker=marker,
                ms=4.2,
                mec="white",
                mew=0.6,
                label=name,
            )
        percent_axis(ax, "y", (0, 50, 100, 200, 400), -35, 1050)
        ax.set(
            xlim=(-35, 290) if side == "evening" else (-35, 122),
            xticks=range(0, 241, 60) if side == "evening" else range(0, 121, 30),
            xlabel=label,
        )
        clean(ax)
        ax.axvspan(-35, 0, color=SUN, alpha=0.2, lw=0)
        ax.set_title(
            text, loc="left", fontsize=8, fontweight="bold", x=-0.143 if side == "evening" else -0.12, pad=14
        )
        ax.text(
            -0.143 if side == "evening" else -0.12,
            1.03,
            "against daylight in the same week at the same clock time",
            transform=ax.transAxes,
            fontsize=6.4,
            va="bottom",
            color=GREY,
        )
        if side == "evening":
            ax.set_ylabel("dark against light, %")
            ax.legend(
                frameon=False,
                fontsize=6.6,
                loc="upper right",
                handlelength=1.6,
                ncol=3,
                columnspacing=1.4,
                borderaxespad=0.2,
            )
    # the night, by country
    countries = ["Russia", "Kazakhstan", "Great Britain", "United States", "together"]
    for j, (group, colour) in enumerate((("somebody on foot", EVENING), ("nobody on foot", GREY))):
        ax = fig.add_axes([0.265 + 0.4 * j, 1 - 8.52 / height, 0.21, 0.8 / height])
        for y, c in enumerate(reversed(countries)):
            r, last = N[f"fatal, {group}"]["night"][c], c == "together"
            ax.errorbar(
                r["log"],
                y,
                xerr=1.96 * r["se"],
                color=colour,
                lw=1.3,
                marker="D" if last else "o",
                ms=4.4,
                mec="white",
                mew=0.6,
            )
            ax.text(
                1.03,
                y,
                value(r),
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=6.5,
                fontweight="bold" if last else "normal",
            )
            if j == 0:
                ax.text(
                    -1.19,
                    y,
                    {"together": "Together", "United States": "United States, with Alaska"}.get(c, c),
                    transform=ax.get_yaxis_transform(),
                    fontsize=6.8,
                    va="center",
                    fontweight="bold" if last else "normal",
                )
        percent_axis(ax, "x", (-50, 0, 100, 400), -56, 620)
        ax.set(ylim=(-0.6, 4.6), yticks=[], xlabel="fatal crashes, dark against lighter, %")
        clean(ax)
        ax.spines["left"].set_visible(False)
        name = {"somebody on foot": "With pedestrians", "nobody on foot": "Without pedestrians"}[group]
        ax.text(0.0, 1.03, name, transform=ax.transAxes, fontsize=7, va="bottom")
    fig.text(
        0.0135,
        1 - 7.36 / height,
        "f  At night, 22:00 to 5:00, in the light nights of the north",
        fontsize=8,
        fontweight="bold",
    )
    fig.text(
        0.0135,
        1 - 7.49 / height,
        "places where the sun is far below the horizon against places where it is not, in the same week at the same clock time",
        fontsize=6.4,
        color=GREY,
    )
    save(fig, "figure6")


if __name__ == "__main__":
    for name in sys.argv[1:] or ["figure1", "figure2", "figure3", "figure4", "figure5", "figure6"]:
        globals()[name]()
