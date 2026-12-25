"""Does a clock put ahead change the number of road deaths, over the whole day?

counts     the plain number of fatal crashes in the weeks on each side of the switches, by part of the day,
           without a model -> results/weekly_counts.json (Fig. 4a)
made_up    the design of `steps` at dates on which no clock was changed: how far it can be trusted ->
           results/steps_made_up.json
steps      every switch of the clock in the countries that change it by season: the step in the daily number
           of fatal crashes, by part of the day; the same for people on foot, for the United States by hours
           from sunset, for Great Britain and France by severity; the balance of 1,000 crashes ->
           results/steps.json (Fig. 1b,c, 4b,c)
windows    all other hours when the hours around sunset and sunrise are cut in another way or fixed at the
           clock time of the switch, without midday, against midday, and with curved in place of straight
           lines -> results/windows.json (Extended Data Fig. 4c)
odd_even   whether the steps at dates without a switch return every year: the same dates in odd and in even
           years -> results/steps_odd_even.json
shape      whether straight lines take a smooth season for a step: numbers without an effect of the clock go
           through the same model -> results/steps_smooth_season.json
new_laws   a second design for the parts of the day: the weeks that the American laws of 1987 and 2007 gave to
           DST -> results/new_laws.json
injuries   the same design for all crashes with somebody hurt, where such records exist ->
           results/injuries.json
april      why an earlier study found fewer crashes after the American law of 1987: the choice of the weeks of
           comparison -> results/april.json
usage: 06_total_number.py [mode ...] (default: all; `steps` needs the result of `made_up`)

steps: days from w weeks before to w weeks after the week of a switch, w = 4, 6 and 8, all places of a country
that switch on the same day together, without 2020 and without the days from 20 December to 7 January. Poisson
model with free terms for every switch and for the days of the week in every decade, a straight line on each
side of the switch, a step at the switch, the first week after it by itself, and movable feasts (Easter with
the week before and after it, Carnival, Thanksgiving, Halloween). The step is measured within the year, so
that slow changes of the seasons over the years cannot enter. Given is the clock ahead against not ahead, that
is the step in spring and the reverse of the step in autumn; mean of the three windows, the error holds the
scatter between them and is at least the root mean square of the steps found in the same country at made-up
dates (every second week that has no true switch within the window and no day of the turn of the year within
four weeks)."""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from dateutil.easter import easter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RESULTS
import clocks
from crashes import CONTINENT, EQUAL_DAYS, all_severities, load, run, write
from estimate import average, percent, poisson_model, say, together
from light import DAY, whole_day

SWITCHING = ["United States", "Mexico", "Brazil", "Australia", *EQUAL_DAYS]
WEEKS, PARTS = (4, 6, 8), [*DAY, "whole day"]
KINDS = {
    "first week": WEEKS,
    "curved": (6, 8),
}  # for the whole day: the coefficient of the first week; curved instead of straight lines
HOURS = {f"hour {k:+d} from sunset": k for k in range(-4, 5)}
TWILIGHT = ("around sunset", "around sunrise")
AWAY, NEAR = (
    "all other hours",
    "around sunset and sunrise",
)  # the calculations that promised lives let only the second change
MOVED = [m for m in range(-22, 33, 2) if abs(m) >= 9]  # weeks from a switch to a made-up one
BADLY_HURT = {
    "killed or badly hurt": None,
    "killed or badly hurt, on foot": 1,
    "killed or badly hurt, nobody on foot": 0,
}
NAMES = (
    {n: SWITCHING for n in [*PARTS, AWAY, NEAR, "somebody on foot", "nobody on foot"]}
    | {n: ["United States"] for n in HOURS}
    | {n: list(EQUAL_DAYS) for n in [*BADLY_HURT, *(f"killed or badly hurt, {p}" for p in DAY)]}
)


def feasts(days, country):
    """Days whose traffic is out of the ordinary and which move against the switch"""
    each_year = lambda f: pd.DatetimeIndex(days.year.map({y: pd.Timestamp(f(y)) for y in days.year.unique()}))
    k = (days - each_year(easter)).days
    out = {
        "easter": (k >= -3) & (k <= 1),
        "before easter": (k >= -9) & (k <= -4),
        "after easter": (k >= 2) & (k <= 7),
    }
    if country == "Brazil":
        out["carnival"] = (k >= -51) & (k <= -46)
    if country == "United States":
        thursday = each_year(lambda y: clocks.nth_weekday(y, 11, 3, 3))
        out |= {
            "thanksgiving": (days >= thursday - pd.Timedelta(days=1))
            & (days <= thursday + pd.Timedelta(days=3)),
            "halloween": (days.month == 10) & (days.day == 31),
        }
    if country == CONTINENT:
        m, d, k = days.month, days.day, (days - each_year(clocks.passover)).days
        out |= {
            "first of May": (m == 5) & (d <= 3),
            "eighth of May": (m == 5) & (d == 8),
            "All Saints": (m == 10) & (d == 31) | (m == 11) & (d <= 2),
            "eleventh of November": (m == 11) & (d == 11),
            "Passover": (k >= -1) & (k <= 7),
        }
    return {k: np.asarray(v, float) for k, v in out.items()}


def daily():
    """For every country a list with one entry a time zone: the clock of every day and the crashes of the day,
    one column a part of the day or group"""
    X = load(SWITCHING, switch_weeks=True)
    e = np.where(X.after_sunset < -720, X.after_sunset + 1440, X.after_sunset)
    part, hour = whole_day(X.after_sunset, X.after_sunrise), np.floor(e / 60)
    groups = {"whole day": X.foot >= 0, "somebody on foot": X.foot > 0, "nobody on foot": X.foot == 0}
    groups |= (
        {p: part == p for p in DAY}
        | {n: hour == k for n, k in HOURS.items()}
        | {AWAY: ~np.isin(part, TWILIGHT), NEAR: np.isin(part, TWILIGHT)}
    )
    keys = ["country", "tz", "d"]
    T = pd.DataFrame({n: X[np.asarray(q)].groupby(keys).size() for n, q in groups.items()})
    B = pd.concat(
        [all_severities(c)[["country", "tz", "d", "part", "severity", "foot", "n"]] for c in EQUAL_DAYS]
    )
    B = B[B.severity <= 2]
    for n, on_foot in BADLY_HURT.items():
        T[n] = B[B.foot == on_foot if on_foot is not None else B.foot >= 0].groupby(keys).n.sum()
    for p in DAY:
        T[f"killed or badly hurt, {p}"] = B[B.part == p].groupby(keys).n.sum()
    out = {c: [] for c in SWITCHING}
    for (c, z), Z in T.fillna(0).groupby(level=["country", "tz"]):
        Z = Z.droplevel(["country", "tz"])
        clock = clocks.offsets(z, Z.index.min(), Z.index.max())
        out[c].append((clock, Z.reindex(clock.index, fill_value=0)))
    return out


def around_switches(X, country, name, spring, weeks, moved=0):
    """One row a switch and day: number of crashes, days from the switch; or from a day `moved` weeks later on
    which no clock was changed"""
    counts, before, length = {}, 7 * weeks, 7 * (2 * weeks + 1)
    for clock, Z in X[country]:
        n, change, days = Z[name].values, np.diff(clock.values, prepend=clock.values[0]), clock.index
        turn = ((days.month == 12) & (days.day >= 20)) | ((days.month == 1) & (days.day <= 7))
        for s in (
            np.flatnonzero(
                (change == (60 if spring else -60)) & ((days.dayofweek == 6) | (country == CONTINENT))
            )
            + 7 * moved
        ):  # spring in Israel: Friday
            a, b = s - before, s - before + length
            if (
                a > 0
                and b <= len(n)
                and (change[a + 1 : b] != 0).sum() == (moved == 0)
                and not (days.year[a:b] == 2020).any()
                and not turn[s - 28 : s + 35].any()
            ):
                counts[days[s]] = counts.get(days[s], 0) + n[a:b]
    if not counts:
        return None
    k = np.arange(-before, length - before)
    T = pd.DataFrame(
        dict(
            n=np.concatenate(list(counts.values())),
            k=np.tile(k, len(counts)),
            start=np.repeat(pd.DatetimeIndex(list(counts)), length),
        )
    )
    T["d"], T["switch"] = T.start + pd.to_timedelta(T.k, unit="D"), T.start.dt.strftime("%Y-%m-%d")
    return T[
        ~(((T.d.dt.month == 12) & (T.d.dt.day >= 20)) | ((T.d.dt.month == 1) & (T.d.dt.day <= 7)))
    ].reset_index(drop=True)


def one_step(X, country, spring, weeks, name, kind="step", moved=0, odd=None):
    T = around_switches(X, country, name, spring, weeks, moved)
    if T is not None and odd is not None:  # only odd or only even years
        T = T[T.start.dt.year % 2 == odd].reset_index(drop=True)
    if (
        T is None or T.groupby("switch").n.sum().gt(0).sum() < 10 or T.n.sum() < 500
    ):  # too few for a cluster error
        return None
    days = pd.DatetimeIndex(T.d)
    T["step"] = ((T.k >= 0) if spring else (T.k < 0)).astype(float)
    T["first week"], T["slope"], T["slope after"] = (
        T.k.between(0, 6).astype(float),
        T.k / 10,
        T.k.clip(lower=0) / 10,
    )
    T["weekday"] = days.dayofweek.astype(str) + "_" + (days.year // 10).astype(str)
    linear, coefficient = (
        ["step", "first week", "slope", "slope after"],
        "first week" if kind == "first week" else "step",
    )
    if kind == "curved":
        T["bend"], T["bend after"] = T.slope**2, T["slope after"] ** 2
        linear += ["bend", "bend after"]
    for k, v in feasts(days, country).items():
        if k == "Passover":
            v = v * (pd.DatetimeIndex(T.start).dayofweek == 4)  # Israel's spring
        if v.any():
            T[k] = v
            linear.append(k)
    linear.remove(coefficient)
    r = poisson_model(
        T.assign(ahead=T[coefficient]), "n", ["switch", "weekday"], linear, clusters=("switch",)
    )
    return r | dict(switches=int(T.switch.nunique()), crashes=int(T.n.sum()))


def at_other_dates(X, names, kinds):
    """The same steps at dates without a switch. Root mean square by group, country and window"""
    jobs = {
        (n, c, s, w, "step", m): (one_step, c, s, w, n, "step", m)
        for n, places in names.items()
        for c in places
        for s in (True, False)
        for w in WEEKS
        for m in MOVED
    }
    jobs |= {
        ("whole day", c, s, w, k, m): (one_step, c, s, w, "whole day", k, m)
        for k in kinds
        for c in SWITCHING
        for s in (True, False)
        for w in kinds[k]
        for m in MOVED
    }
    done, out = run(X, jobs, 15), {}
    rms = lambda v: float(np.sqrt(np.mean(np.square(v))))
    for n, k in [*((n, "step") for n in names), *(("whole day", k) for k in kinds)]:
        r, weeks = {}, kinds.get(k, WEEKS)
        for c in names[n]:
            sets = [
                v for s in (True, False) for m in MOVED if all(v := [done[(n, c, s, w, k, m)] for w in weeks])
            ]
            if sets:
                means = [average(v) for v in sets]
                r[c] = dict(
                    dates=len(sets),
                    scatter=rms([v["log"] for v in means]),
                    against_error=rms([v["log"] / v["se"] for v in means]),
                    **{f"{w} weeks": rms([v[i]["log"] for v in sets]) for i, w in enumerate(weeks)},
                    steps=[v["log"] for v in means],
                )
        size = np.array([v["dates"] for v in r.values()])
        out[n if k == "step" else k] = r | {
            "all": dict(
                dates=int(size.sum()),
                against_error=float(
                    np.sqrt((size * [v["against_error"] ** 2 for v in r.values()]).sum() / size.sum())
                ),
            )
        }
        print(
            f"{n}, {k}: {size.sum()} made-up dates, estimate/error {out[n if k == 'step' else k]['all']['against_error']:.2f} (1 if the error is right) | "
            + "; ".join(
                f"{c} {v['dates']} dates, scatter {percent(v['scatter']):.1f} %" for c, v in r.items()
            ),
            flush=True,
        )
    return out


def made_up():
    write("steps_made_up", at_other_dates(daily(), NAMES, KINDS))


def counts():
    """Plain numbers of fatal crashes in the six weeks on each side of the switches, put in order from the
    side where the clock is not ahead to the side where it is"""
    X, side, out = daily(), 6, {}
    for places, text in ((SWITCHING, "all countries"), (SWITCHING[1:], "without the United States")):
        out[text] = {}
        for n in ("around sunset", "around sunrise", "late evening", AWAY, "whole day"):
            for spring in (True, False):
                total, switches = np.zeros(2 * side), 0
                for c in places:
                    T = around_switches(X, c, n, spring, side)
                    T = T.assign(week=T.k // 7)[T.k < 7 * side]
                    N = T.pivot_table(index="switch", columns="week", values="n", aggfunc=["sum", "size"])
                    N = N["sum"][(N["size"] == 7).all(axis=1) & (N["size"].shape[1] == 2 * side)]
                    total, switches = total + N.sum().values, switches + len(N)
                out[text].setdefault(n, {})["spring" if spring else "autumn"] = dict(
                    crashes=[int(v) for v in (total if spring else total[::-1])], switches=switches
                )
            print(
                text,
                "|",
                n,
                "|",
                {
                    k: (
                        v["switches"],
                        [round(float(100 * (x / np.mean(v["crashes"]) - 1)), 1) for x in v["crashes"]],
                    )
                    for k, v in out[text][n].items()
                },
            )
    write("weekly_counts", out)


def odd_even():
    """Do the steps at dates without a switch return every year? The same dates in odd and in even years, and
    the error by counting alone"""
    X, names, out = daily(), ("whole day", AWAY), {}
    done = run(
        X,
        {
            (n, c, s, m, w, o): (one_step, c, s, w, n, "step", m, o)
            for n in names
            for c in SWITCHING
            for s in (True, False)
            for m in MOVED
            for w in WEEKS
            for o in (0, 1, None)
        },
        15,
    )
    for n in names:
        out[n] = {}
        for c in SWITCHING:
            v = [
                [
                    average(e) | dict(counting=float(np.mean([x["counting"] for x in e])))
                    if all(e := [done[(n, c, s, m, w, o)] for w in WEEKS])
                    else None
                    for o in (0, 1, None)
                ]
                for s in (True, False)
                for m in MOVED
            ]
            v = [e for e in v if all(e)]
            if len(v) < 10:
                continue
            even, odd, both = (np.array([e[k]["log"] for e in v]) for k in range(3))
            out[n][c] = dict(
                dates=len(v),
                r=float(np.corrcoef(even, odd)[0, 1]),
                returning=float((even * odd).mean() / (both**2).mean()),
                scatter=float(np.sqrt((both**2).mean())),
                chance=float(np.sqrt(np.mean([e[2]["counting"] ** 2 for e in v]))),
            )
            print(
                f"{n}, {c}: {len(v)} dates, odd against even years r {out[n][c]['r']:.2f}, returning share of the squared scatter {out[n][c]['returning']:.2f}, scatter {percent(out[n][c]['scatter']):.1f} %, chance alone {percent(out[n][c]['chance']):.1f} %",
                flush=True,
            )
    write("steps_odd_even", out)


def shape():
    """Do straight lines take a smooth season for a step? Daily numbers without any effect of the clock, drawn
    from a season of one or two waves a year fitted to each country's own counts, go through the same model.
    An error of this kind has the same sign at both switches and would not cancel"""
    X, names, out = daily(), ("whole day", AWAY), {}
    main = json.load(open(RESULTS / "steps.json"))
    for waves in (1, 2):
        smooth = {}
        for c in SWITCHING:
            smooth[c] = []
            for clock, Z in X[c]:
                day, V = clock.index, {}
                a = 2 * np.pi * (day.dayofyear.values - 1) / 365.25
                wave = np.column_stack([f(k * a) for k in range(1, waves + 1) for f in (np.sin, np.cos)])
                for n in names:
                    level = pd.Series(Z[n].values).groupby(day.year.values).transform("mean").values
                    b = np.zeros(wave.shape[1] + 1)
                    for _ in range(30):  # Poisson model: level of the year times a smooth season
                        A = np.column_stack([np.ones(len(day)), wave])
                        mu = np.maximum(level, 1e-9) * np.exp(A @ b)
                        b = b + np.linalg.solve(
                            A.T @ (mu[:, None] * A) + 1e-9 * np.eye(A.shape[1]), A.T @ (Z[n].values - mu)
                        )
                    V[n] = np.maximum(level, 1e-9) * np.exp(A @ b)
                smooth[c].append((clock, pd.DataFrame(V, index=day)))
        done = run(
            smooth,
            {
                (n, c, s, w): (one_step, c, s, w, n)
                for n in names
                for c in SWITCHING
                for s in (True, False)
                for w in WEEKS
            },
            14,
        )
        for n in names:
            r = {
                (c, s): float(np.mean([done[(n, c, s, w)]["log"] for w in WEEKS]))
                for c in SWITCHING
                for s in (True, False)
                if all(done[(n, c, s, w)] for w in WEEKS)
            }
            weight = {c: 1 / main[n][c]["se"] ** 2 for c in SWITCHING}
            mean = lambda sides: (
                sum(weight[c] * v for (c, s), v in r.items() if s in sides)
                / sum(weight[c] for (c, s), v in r.items() if s in sides)
            )
            out[f"{n}, {waves} wave{'s' if waves > 1 else ''}"] = dict(
                together=mean((True, False)),
                spring=mean((True,)),
                autumn=mean((False,)),
                by_country={f"{c}, {'spring' if s else 'autumn'}": v for (c, s), v in r.items()},
            )
            print(
                f"{n}, {waves} wave(s) a year: false step {percent(mean((True, False))):+.2f} %, spring {percent(mean((True,))):+.2f}, autumn {percent(mean((False,))):+.2f}",
                {f"{c[:9]} {'sp' if s else 'au'}": round(float(percent(v)), 2) for (c, s), v in r.items()},
                flush=True,
            )
    write("steps_smooth_season", out)


def balance(X, out):
    """Of 1,000 fatal crashes that the eight weeks beside the switches have with the clock not ahead: how many
    fall into every part of the day, and how many more or fewer with the clock ahead"""
    count = {p: 0 for p in PARTS}
    for p in PARTS:
        for c in SWITCHING:
            for spring in (True, False):
                T = around_switches(X, c, p, spring, 8)
                count[p] += int(T.n[(T.k < 0) if spring else (T.k >= 7)].sum())
    r, count[AWAY], count[NEAR] = (
        {},
        sum(count[p] for p in DAY if p not in TWILIGHT),
        sum(count[p] for p in TWILIGHT),
    )
    for p in [*PARTS, AWAY, NEAR]:
        share, e = 1000 * count[p] / count["whole day"], out[p]["together"]
        r[p] = dict(share=share) | {
            k: float(share * (np.exp(e["log"] + z * e["se"]) - 1))
            for k, z in (("change", 0), ("low", -1.96), ("high", 1.96))
        }
    r["sum of the parts"] = float(sum(r[p]["change"] for p in DAY))
    print(
        "of 1,000 fatal crashes:",
        "; ".join(
            f"{p} {r[p]['share']:.0f}, {r[p]['change']:+.1f} ({r[p]['low']:+.1f} to {r[p]['high']:+.1f})"
            for p in r
            if p != "sum of the parts"
        ),
        "| sum of the parts",
        round(r["sum of the parts"], 1),
        flush=True,
    )
    return r


def at_the_switches(X, names, kinds, fake):
    """Estimates by country and together; the single steps; a function that gives the mean of the windows with
    the error found at other dates"""
    jobs = {
        (n, c, s, w, "step"): (one_step, c, s, w, n)
        for n, places in names.items()
        for c in places
        for s in (True, False)
        for w in WEEKS
    }
    jobs |= {
        ("whole day", c, s, w, k): (one_step, c, s, w, "whole day", k)
        for k in kinds
        for c in SWITCHING
        for s in (True, False)
        for w in kinds[k]
    }
    done, out = run(X, jobs, 14), {}

    def with_scatter(r, n, c, which="scatter"):
        """The error is at least the scatter at made-up dates; with fewer than five such dates the factor
        found in all countries is used"""
        f = fake[n].get(c, {"dates": 0})
        least = f[which] if f["dates"] >= 5 else r["se"] * max(1, fake[n]["all"]["against_error"])
        return r | dict(se=float(max(r["se"], least)), se_model=r["se"])

    mean = lambda n, c, s, k="step", weeks=None: (
        with_scatter(done[(n, c, s, weeks, k)], n, c, f"{weeks} weeks")
        if weeks
        else with_scatter(
            average([done[(n, c, s, w, k)] for w in kinds.get(k, WEEKS)]), n if k == "step" else k, c
        )
    )
    for n, places in names.items():
        few = [c for c in places if not all(done[(n, c, s, w, "step")] for s in (True, False) for w in WEEKS)]
        places = [c for c in places if c not in few]
        if few:
            print(f"{n}: too few crashes in {', '.join(few)}")
        r = {c: {"spring": mean(n, c, True), "autumn": mean(n, c, False)} for c in places}
        out[n] = {c: together([v["spring"], v["autumn"]]) for c, v in r.items()}
        for s in ("spring", "autumn"):
            out[n][s] = together([v[s] for v in r.values()])
        out[n]["together"] = together([v[s] for v in r.values() for s in ("spring", "autumn")])
        if len(places) > 1:
            out[n]["without the United States"] = together(
                [v[s] for c, v in r.items() if c != "United States" for s in ("spring", "autumn")]
            )
        for w in WEEKS:
            out[n][f"{w} weeks"] = together(
                [
                    with_scatter(done[(n, c, s, w, "step")], n, c, f"{w} weeks")
                    for c in places
                    for s in (True, False)
                ]
            )
        print(
            f"{n}: {say(out[n]['together'])} | "
            + "; ".join(f"{c} {say(v)}" for c, v in out[n].items() if c != "together"),
            flush=True,
        )
    return out, done, mean


def steps():
    X = daily()
    out, done, mean = at_the_switches(X, NAMES, KINDS, json.load(open(RESULTS / "steps_made_up.json")))
    for s, name in ((True, "clock goes forward"), (False, "clock goes back")):
        r = {c: mean("whole day", c, s, "first week") for c in SWITCHING}
        out[f"first week after the {name}"] = r | {
            "together": together(list(r.values())),
            "without the United States": together([v for c, v in r.items() if c != "United States"]),
        }
        print(
            f"first week after the {name}: {say(out[f'first week after the {name}']['together'])}, without the United States {say(out[f'first week after the {name}']['without the United States'])} | "
            + "; ".join(f"{c} {say(v)}" for c, v in r.items()),
            flush=True,
        )
    for w in WEEKS:
        for t, s in (("spring", True), ("autumn", False)):
            out["late evening"][f"{t}, {w} weeks"] = together(
                [mean("late evening", c, s, weeks=w) for c in SWITCHING]
            )
            print(f"late evening, {t}, {w} weeks: {say(out['late evening'][f'{t}, {w} weeks'])}")
    out["single"] = {
        n: {f"{c}, {'spring' if s else 'autumn'}": mean(n, c, s) for c in SWITCHING for s in (True, False)}
        for n in ("whole day", AWAY)
    }
    r = {(c, s): mean("whole day", c, s, "curved") for c in SWITCHING for s in (True, False)}
    out["whole day, curved lines"] = {c: together([r[(c, True)], r[(c, False)]]) for c in SWITCHING} | {
        "together": together(list(r.values()))
    }
    print("whole day, curved lines:", say(out["whole day, curved lines"]["together"]), flush=True)
    out["of 1,000"] = balance(X, out)
    out["switches"] = {
        c: [done[("whole day", c, s, 4, "step")]["switches"] for s in (True, False)] for c in SWITCHING
    }
    out["crashes, 8 weeks on each side"] = {
        c: sum(done[("whole day", c, s, 8, "step")]["crashes"] for s in (True, False)) for c in SWITCHING
    }
    print(
        "switches:",
        out["switches"],
        "together",
        sum(map(sum, out["switches"].values())),
        "| crashes within 8 weeks:",
        out["crashes, 8 weeks on each side"],
    )
    write("steps", out)


CUTS = [
    (-30, 90),
    (-30, 60),
    (0, 60),
    (0, 90),
    (-60, 120),
    (-30, 120),
]  # minutes from sunset and from sunrise; the first is that of the parts of the day


def curved(D, names):
    """Curved lines on both sides of the switch, windows of six and eight weeks; error at least the scatter at
    dates without a switch"""
    jobs = {
        (n, c, s, w, m): (one_step, c, s, w, n, "curved", m)
        for n in names
        for c in SWITCHING
        for s in (True, False)
        for w in KINDS["curved"]
        for m in [0, *MOVED]
    }
    done, out = run(D, jobs, 15), {}
    for n in names:
        r = {}
        for c in SWITCHING:
            fake = [
                average(v)["log"]
                for s in (True, False)
                for m in MOVED
                if all(v := [done[(n, c, s, w, m)] for w in KINDS["curved"]])
            ]
            for s in (True, False):
                e = average([done[(n, c, s, w, 0)] for w in KINDS["curved"]])
                r[(c, s)] = e | dict(
                    se=max(e["se"], float(np.sqrt(np.mean(np.square(fake)))) if len(fake) >= 5 else 0.0)
                )
        out[f"{n}, curved lines"] = {
            "together": together(list(r.values())),
            "without the United States": together([v for (c, _), v in r.items() if c != "United States"]),
        } | {
            t: together([v for (_, s), v in r.items() if s == q])
            for t, q in (("spring", True), ("autumn", False))
        }
        print(
            f"{n}, curved lines: " + "; ".join(f"{k} {say(v)}" for k, v in out[f"{n}, curved lines"].items()),
            flush=True,
        )
    return out


def at_fixed_time(X):
    """Minutes from sunset and sunrise by the clock time that both have on the day of the nearest switch, so
    that the windows do not move with the sun"""
    out = {"after_sunset": X.after_sunset.values.copy(), "after_sunrise": X.after_sunrise.values.copy()}
    for z, Z in X.groupby("tz"):
        clock = clocks.offsets(z, X.d.min(), X.d.max())
        switches = clock.index[clock.diff().abs() > 0].values
        if not len(switches):
            continue
        rows, days = X.index.get_indexer(Z.index), Z.d.values
        k = (
            np.clip(np.searchsorted(switches, days), 1, len(switches) - 1)
            if len(switches) > 1
            else np.zeros(len(Z), int)
        )
        nearest = (
            np.where(
                np.abs(days - switches[k - 1]) <= np.abs(switches[k] - days), switches[k - 1], switches[k]
            )
            if len(switches) > 1
            else np.full(len(Z), switches[0])
        )
        for column, sun_time in (("after_sunset", "sunset"), ("after_sunrise", "sunrise")):
            mean = (
                Z.groupby(Z.d.dt.dayofyear)[sun_time]
                .mean()
                .reindex(range(1, 367))
                .interpolate(limit_direction="both")
                .values
            )
            out[column][rows] -= (
                mean[pd.DatetimeIndex(nearest).dayofyear.values - 1] - mean[Z.d.dt.dayofyear.values - 1]
            )
    return out["after_sunset"], out["after_sunrise"]


def windows():
    X, D = load(SWITCHING, switch_weeks=True), {c: [] for c in SWITCHING}
    e, r, groups = (
        np.where(X.after_sunset < -720, X.after_sunset + 1440, X.after_sunset),
        X.after_sunrise.values,
        {},
    )
    for a, b in CUTS:
        near = ((e >= a) & (e < b)) | ((r >= a) & (r < b))
        groups |= {f"{NEAR}, {a} to {b}": near, f"{AWAY}, {a} to {b}": ~near}
    e2, r2 = at_fixed_time(X)
    e2 = np.where(e2 < -720, e2 + 1440, e2)
    fixed = ((e2 >= -30) & (e2 < 90)) | ((r2 >= -30) & (r2 < 90))
    groups |= {
        f"{NEAR}, fixed at the clock time of the switch": fixed,
        f"{AWAY}, fixed at the clock time of the switch": ~fixed,
    }
    midday = np.asarray(whole_day(X.after_sunset, X.after_sunrise)) == "midday and afternoon"
    groups |= {
        f"{AWAY} without midday": groups[f"{AWAY}, -30 to 90"] & ~midday,
        "whole day without midday": ~midday,
        "midday and afternoon": midday,
    }
    T = pd.DataFrame({n: X[np.asarray(q)].groupby(["country", "tz", "d"]).size() for n, q in groups.items()})
    for (c, z), Z in T.fillna(0).groupby(level=["country", "tz"]):
        Z = Z.droplevel(["country", "tz"])
        clock = clocks.offsets(z, Z.index.min(), Z.index.max())
        D[c].append((clock, Z.reindex(clock.index, fill_value=0)))
    names = {n: SWITCHING for n in groups}
    fake = at_other_dates(D, {n: v for n, v in names.items() if "fixed" not in n}, {})
    fake |= {
        n: fake[n.split(",")[0] + ", -30 to 90"] for n in names if "fixed" in n
    }  # at other dates the fixed time would be another one: the scatter of the main windows is used
    out, _, mean = at_the_switches(D, names, {}, fake)
    for n in (
        f"{AWAY} without midday",
        "whole day without midday",
    ):  # the hours at midday as a control: difference of the two steps, country by country and direction
        pairs = [
            (mean(n, c, s), mean("midday and afternoon", c, s)) for c in SWITCHING for s in (True, False)
        ]
        out[f"{n}, against midday"] = {
            "together": together(
                [dict(log=a["log"] - b["log"], se=float(np.hypot(a["se"], b["se"]))) for a, b in pairs]
            )
        }
        print(f"{n}, against midday: {say(out[f'{n}, against midday']['together'])}")
    write("windows", out | curved(D, [f"{AWAY}, -30 to 90", f"{NEAR}, -30 to 90"]))


def _by_day(X, groups):
    """Daily counts by time zone in the form of `daily`; groups: name -> mask"""
    T, out = (
        pd.DataFrame({n: X[np.asarray(q)].groupby(["tz", "d"]).n.sum() for n, q in groups.items()}).fillna(0),
        [],
    )
    for z, Z in T.groupby(level="tz"):
        Z = Z.droplevel("tz")
        clock = clocks.offsets(z, Z.index.min(), Z.index.max())
        out.append((clock, Z.reindex(clock.index, fill_value=0)))
    return out


def injuries():
    """All crashes with somebody hurt or killed: Great Britain; France, Estonia and Lithuania; California; the
    federal highways of Brazil (with a list of all crashes)"""
    parts = lambda X, q, tail="": (
        {f"whole day{tail}": q}
        | {
            f"{p}{tail}": q & (X.part == p)
            for p in ("around sunset", "late evening", "around sunrise", "midday and afternoon")
        }
    )
    X = {}
    for c, areas in (("Great Britain", None), (CONTINENT, ["France", "Estonia", "Lithuania"])):
        B = all_severities(c)
        B = B if areas is None else B[B.area.isin(areas)]
        X[c] = _by_day(B, parts(B, np.ones(len(B), bool)))
    C = pd.read_parquet(DERIVED / "california.parquet")
    middle = (
        C[C.lat.between(32, 42.1) & C.lon.between(-125, -114)].groupby("county")[["lat", "lon"]].median()
    )  # positions by county
    C = C.drop(columns=["lat", "lon"]).join(middle, on="county").assign(tz="America/Los_Angeles")
    H, D = (
        pd.read_parquet(DERIVED / "brazil_highways.parquet"),
        pd.read_parquet(DERIVED / "brazil.parquet", columns=["scene", "state", "lat", "lon"]),
    )
    H = H[H.state.notna()].join(
        D[D.scene].groupby("state")[["lat", "lon"]].mean(), on="state"
    )  # by state, the mean place of its road deaths
    H["tz"], H["hurt"] = (
        "America/"
        + H.state.astype(int).map(importlib.import_module("07_registers").BRAZIL).fillna("Sao_Paulo"),
        H.bad + H.light,
    )
    for c, Z, lower in (
        ("United States", C, {"America/Los_Angeles": -480}),
        ("Brazil", H, clocks.LOWER_BRAZIL),
    ):
        Z = clocks.on_lower_clock(Z[Z.d.notna() & Z.m.notna()].assign(n=1), c, lower)
        Z["part"] = whole_day(Z.after_sunset, Z.after_sunrise)
        X[c] = _by_day(
            Z,
            parts(Z, (Z.hurt > 0) | (Z.dead > 0))
            | ({"all crashes on the highways": np.ones(len(Z), bool)} if c == "Brazil" else {}),
        )
    names = {
        n: list(X)
        for n in ("whole day", "around sunset", "late evening", "around sunrise", "midday and afternoon")
    } | {"all crashes on the highways": ["Brazil"]}
    fake = at_other_dates(X, names, {})
    out, done, _ = at_the_switches(X, names, {}, fake)
    out["crashes, 8 weeks on each side"] = {
        c: sum(done[("whole day", c, s, 8, "step")]["crashes"] for s in (True, False)) for c in X
    }
    out["switches"] = {
        c: [done[("whole day", c, s, 4, "step")]["switches"] for s in (True, False)] for c in X
    }
    out["at other dates"] = {
        n: {c: {k: v for k, v in r.items() if k != "steps"} for c, r in fake[n].items()} for n in names
    }
    print("switches:", out["switches"], "crashes:", out["crashes, 8 weeks on each side"])
    write("injuries", out)


def new_laws():
    """The weeks that a new law gave to DST against the four weeks on each side of them, years since the law
    against years before; without Arizona, Hawaii and Indiana"""
    X, out = load(["United States"]), {}
    X = X[
        ~X.area.isin(["Phoenix", "Honolulu"])
        & ~X.area.str.contains("Indiana")
        & ~X.d.dt.year.isin([2020, 2021])
    ]
    near = np.isin(whole_day(X.after_sunset, X.after_sunrise), TWILIGHT)
    keys = ["area", "year", "week", "season", "time"]
    T = X.groupby(keys).size().rename("whole day").to_frame()
    T[NEAR] = X[near].groupby(keys).size()
    T[AWAY] = X[~near].groupby(keys).size()
    T = T.fillna(0).reset_index()
    for law, first, a, b, start, end in (
        ("1987, April", 1987, 14, 16, 1976, 2003),
        ("1987, April, years until 2006", 1987, 14, 16, 1976, 2006),
        ("2007, March", 2007, 10, 12, 1987, 2024),
    ):
        Z = T[T.year.between(start, end) & T.week.between(a - 4, b + 4)].copy()
        Z["ahead"] = (Z.week.between(a, b) & (Z.year >= first)).astype(float)
        out[law] = {
            n: poisson_model(Z, n, ["season", "time"], clusters=("area", "year"))
            for n in ("whole day", NEAR, AWAY)
        }
        print(f"{law}: " + "; ".join(f"{n} {say(v)}" for n, v in out[law].items()), flush=True)
    out["both laws"] = {
        n: together([out[k][n] for k in ("1987, April", "2007, March")]) for n in ("whole day", NEAR, AWAY)
    }
    out["both laws, years until 2006"] = {
        n: together([out[k][n] for k in ("1987, April, years until 2006", "2007, March")])
        for n in ("whole day", NEAR, AWAY)
    }
    for k in ("both laws", "both laws, years until 2006"):
        print(f"{k}: " + "; ".join(f"{n} {say(v)}" for n, v in out[k].items()))
    write("new_laws", out)


def april():
    """United States: the three weeks of April that got DST by the law of 1987, 1987 to 2003 against 1976 to
    1986, beside other weeks"""
    X = load(["United States"])
    X = X[
        X.d.dt.year.between(1976, 2003)
        & ~X.area.isin(["Phoenix", "Honolulu"])
        & ~X.area.str.contains("Indiana")
    ]
    T = X.groupby(["area", "year", "week", "season", "time"]).size().rename("n").reset_index()
    new = T.week.between(14, 16)
    T["ahead"], out = (new & (T.year >= 1987)).astype(float), {}
    for name, a, b in (
        ("January to March", 0, 13),
        ("May to August", 18, 34),
        ("the four weeks on each side", 10, 20),
    ):
        out[name] = poisson_model(
            T[new | T.week.between(a, b)], "n", ["season", "time"], clusters=("area", "year")
        )
        print(f"April since 1987, beside {name}: {say(out[name])}", flush=True)
    # the drift behind it: the share of the year's fatal crashes that falls in winter and in summer, weeks
    # whose law did not change
    N = T[~T.week.between(13, 17)].groupby(["year", "week"]).n.sum().unstack()
    for name, a, b in (("January to March", 0, 12), ("May to August", 18, 34)):
        share = np.log(N.loc[:, a:b].sum(axis=1) / N.sum(axis=1))
        late, early = share[share.index >= 1987], share[share.index < 1987]
        out[f"share of the year, {name}"] = dict(
            log=float(late.mean() - early.mean()),
            se=float(np.sqrt(late.var(ddof=1) / len(late) + early.var(ddof=1) / len(early))),
        )
        print(
            f"share of {name} in the year's fatal crashes, 1987 to 2003 against 1976 to 1986: {say(out[f'share of the year, {name}'])}"
        )
    write("april", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or [
        "counts",
        "made_up",
        "steps",
        "shape",
        "odd_even",
        "windows",
        "new_laws",
        "injuries",
        "april",
    ]:
        globals()[mode]()
