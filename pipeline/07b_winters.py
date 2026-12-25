"""Whole winters with the clock ahead: does the number of road deaths change? -> results/winters.json (Fig. 5)

usage: 07b_winters.py [mode ...] (default: all)
fit        every record found in which a law kept the clock ahead (or set it back) through whole winters
two_hours  what the deaths of a winter would change by if only the evening and the morning hour changed ->
           results/winter_two_hours.json
for_good   regions whose clock was moved in every month of the year: level of deaths against other regions ->
           results/moved_for_good.json

fit. For every winter (November to February; south of the equator May to August) the deaths of its months are
divided by those of April to September (October to March) in the two halves of the year beside it. Two known
causes of the differences between winters are taken out of the logarithm of this ratio: the mean temperature
of the winter, and in Turkey, Jordan, Morocco and Kyrgyzstan the days of Ramadan and of the two feasts, which
move through the year. Their coefficients come from inside the stretches without a change of the clock and
cannot take up the effect of the law. The estimate is the difference between winters with the clock ahead and
not ahead among the ten winters on each side of a change; changes at most eight winters apart are one case.
Winters are compared only if the months of reference had the same clock; where a law moved the clock in every
month of the year nothing can be said in this way (see for_good). The error comes from the scatter inside the
stretches (t value for its degrees of freedom), multiplied by the ratio found at made-up changes inside the
long stretches if that is above one. 2020 and 2021 are left out. Records of countries that moved the clock
because energy was short are shown apart, since the shortage changed traffic itself; the American winter of
1974 (January and February) is compared with the exempt states."""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2, t as student

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import DERIVED, RAW, RESULTS, TYPED
import clocks
from crashes import RUSSIA_2016, load, run, write
from estimate import percent, poisson_model, say, together

registers = importlib.import_module("07_registers")

COLD = {False: (11, 12, 1, 2), True: (5, 6, 7, 8)}  # south of the equator?
TOGETHER_WITHIN = 8  # changes of the clock at most so many winters apart are one case
WEATHER = {
    "Great Britain": "United_Kingdom",
    "Colombia": None,
    "United States": None,
}  # name in the weather files, if not that of the country; None: not used
SOUTH = {"Namibia", "Chile"}
SHORTAGE = ["Colombia", "United States"]  # clock moved because energy was short
MONTHS, NEAR = (
    (4, 5, 6, 7, 8, 9),
    10,
)  # months of reference in the north; winters used on each side of a change
OTHER_MONTHS = [
    (5, 6, 7, 8),
    (5, 6, 7, 8, 9),
    (6, 7, 8),
    (6, 7, 8, 9),
    (4, 5, 6, 7, 8, 9, 10),
    (3, 4, 5, 6, 7, 8, 9, 10),
    (4, 5, 9, 10),
]
OTHER_NEAR = [3, 5, 7, 15, 40]

# ---------------------------------------------------------------- the American winter of 1974
EXEMPT = ["Arizona", "Hawaii", "Indiana"]  # no summer time in January 1974; in Indiana 80 of 92 counties
LAW_1974 = {
    1974: ("1974-01-06", "1974-10-27"),
    1975: ("1975-02-23", "1975-10-26"),
    1976: ("1976-04-25", "1976-10-31"),
    1977: ("1977-04-24", "1977-10-30"),
    1978: ("1978-04-30", "1978-10-29"),
}


def american(W):
    """1968 to 1978 by state; Kentucky, Idaho and Oregon, exempt in parts in 1974, are left out"""
    D, P = pd.read_csv(TYPED / "dst_by_state_united_states.csv").set_index(["state", "year"]), []
    for (s, y), g in W[~W.place.isin(["Kentucky", "Idaho", "Oregon"])].groupby(["place", "year"]):
        status = (
            ("none" if s in EXEMPT else "all")
            if y >= 1974 or (s, y) not in D.index
            else D.loc[(s, y), "status"]
        )
        first, last = LAW_1974[y] if y >= 1974 else registers.SUMMER[y]
        if s == "Michigan" and y == 1975:
            first = "1975-04-27"
        days = pd.date_range(f"{y}-01-01", f"{y}-12-31")
        on = (
            pd.Series((days >= first) & (days < last) & (status == "all"), days.month).groupby(level=0).mean()
        )
        P.append(g.assign(ahead=g.month.map(on)))
    T = pd.concat(P)
    return T.assign(changed=~T.place.isin(EXEMPT))


# ---------------------------------------------------------------- records and covariates
def cases():
    """Columns: record, place, year, month, n, ahead (share of the days of the month), changed (a place whose
    winters changed)"""
    W = pd.read_csv(TYPED / "road_deaths_winters.csv").rename(columns={"killed": "n"})
    P = [american(W[W.record == "United States"])]
    W = W[W.record != "United States"]
    P.append(
        W.assign(
            changed=True,
            ahead=[
                registers.ahead(registers.NATIONAL[c][0], y, m, registers.NATIONAL[c][1])
                for c, y, m in zip(W.record, W.year, W.month)
            ],
        )
    )
    R = pd.read_parquet(DERIVED / "registers.parquet")
    P.append(
        R[(R.register == "Chile") & ~R.place.str.contains("agallanes")].assign(record="Chile", changed=True)
    )  # Magallanes, ahead since 2016, has eight deaths a winter
    P.append(
        R[R.register == "Lithuania"].assign(record="Lithuania", changed=True, ahead=lambda q: q.ahead + 1)
    )  # an hour behind its usual clock in the winter of 1998/99, no summer time from 2000 to 2002
    P.append(R[R.register == registers.QUINTANA_ROO].assign(record="Mexico, Quintana Roo", changed=True))
    for place, title in (
        ("Chihuahua", "Mexico, Chihuahua"),
        ("Ciudad_Juarez", "Mexico, Ciudad Juárez"),
    ):  # Central Time until 1998, Mountain Time since
        P.append(R[(R.register == "Mexico") & (R.place == place)].assign(record=title, changed=True))
    T = pd.concat(
        [p[["record", "place", "year", "month", "n", "ahead", "changed"]] for p in P], ignore_index=True
    )
    return T[~T.year.isin([2020, 2021])].assign(place=lambda q: q.place.astype(str))


def months_of(winter, south, record="", reference=MONTHS):
    """The months of a winter and those of the two halves of the year beside it"""
    y = winter
    if record == "United States":
        return [(y, 1), (y, 2)], [[(y - 1, m) for m in range(5, 10)], [(y, m) for m in range(5, 10)]]
    if south:
        warm = [(m + 5) % 12 + 1 for m in reference]
        return [(y, m) for m in COLD[True]], [[(y + i - (m >= 8), m) for m in warm] for i in (0, 1)]
    return [(y - 1, 11), (y - 1, 12), (y, 1), (y, 2)], [
        [(y - 1, m) for m in reference],
        [(y, m) for m in reference],
    ]


def ratios(T, south, record="", reference=MONTHS):
    """One row a winter: deaths in winter for each death in the halves beside it (mean of the two, or the one
    on record)"""
    n, on, out = T.groupby(["year", "month"]).n.sum(), T.groupby(["year", "month"]).ahead.mean(), []
    known = lambda pairs: all(k in n.index for k in pairs)
    for w in range(int(T.year.min()), int(T.year.max()) + 1):
        cold, halves = months_of(w, south, record, reference)
        halves = [h for h in halves if known(h)]
        if known(cold) and halves:
            other = np.mean([sum(n[k] for k in h) for h in halves])
            deaths = sum(n[k] for k in cold)
            if deaths > 0 and other > 0:
                out.append(
                    dict(
                        winter=w,
                        ahead=bool(np.mean([on[k] for k in cold]) > 0.5),
                        deaths=int(deaths),
                        ratio=float(deaths / other),
                        reference=float(np.mean([on[k] for h in halves for k in h])),
                    )
                )
    return pd.DataFrame(out)


def covariates(record, winters, south):
    P, weather = [], WEATHER.get(record.split(",")[0], record.split(",")[0])
    if weather:
        X = (
            pd.read_csv(RAW / f"weather/cru/crucy.v4.10.1901.2025.{weather}.tmp.per", sep=r"\s+", skiprows=3)
            .set_index("YEAR")
            .iloc[:, :12]
        )
        X.columns = range(1, 13)
        X = X.where(X > -900)
        A = X - X.loc[1960:2025].mean()
        P.append(
            [
                np.nanmean([A.loc[k] if k[0] in A.index else np.nan for k in months_of(w, south)[0]])
                for w in winters
            ]
        )
    if record in registers.MUSLIM:
        F = clocks.feast_days()
        for kind in ("feast", "ramadan"):
            P.append(
                [
                    sum(F.get((kind, *k), 0) for k in months_of(w, south)[0])
                    - sum(F.get((kind, *k), 0) for h in months_of(w, south)[1] for k in h) / 3
                    for w in winters
                ]
            )
    return np.array(P, float).T if P else np.zeros((len(winters), 0))


# ---------------------------------------------------------------- the step at the change of the law
def adjusted(y, ahead, X):
    """The logarithm of the ratio without temperature and feasts (coefficients from inside the stretches);
    scatter there and its degrees of freedom"""
    run_ = np.cumsum(np.r_[0, np.diff(ahead.astype(int)) != 0])
    big = [r for r in np.unique(run_) if (run_ == r).sum() >= 2]
    inside = lambda q: np.concatenate([q[run_ == r] - q[run_ == r].mean() for r in big])
    Y = inside(y)
    df, b = len(Y) - len(big), np.zeros(X.shape[1])
    if X.shape[1] and df - X.shape[1] >= 3:
        Z = np.column_stack([inside(x) for x in X.T])
        b = np.linalg.lstsq(Z, Y, rcond=None)[0]
        Y, y, df = Y - Z @ b, y - (X - X.mean(axis=0)) @ b, df - X.shape[1]
    return y, float(np.sqrt((Y**2).sum() / df)), int(df), run_, b


def date_of_change(record, before, after, ahead):
    """First winter with the new clock, by the law, also where the record has a gap between the winters before
    and after"""
    if record in registers.NATIONAL:
        zone, lower = registers.NATIONAL[record]
        for w in range(before + 1, after):
            if (
                bool(
                    np.mean(
                        [
                            registers.ahead(zone, y, m, lower)
                            for y, m in months_of(w, record in SOUTH, record)[0]
                        ]
                    )
                    > 0.5
                )
                == ahead
            ):
                return w
    return after


def episodes(V, run_, near=NEAR, record=""):
    """Winters used for every case of the record: (label, mask); only winters whose months of reference had
    the same clock"""
    w, a, groups = V.winter.values, V.ahead.values, []
    for i in np.flatnonzero(a[1:] != a[:-1]) + 1:
        if groups and w[i] - w[groups[-1][-1]] <= TOGETHER_WITHIN:
            groups[-1].append(i)
        else:
            groups.append([i])
    out = []
    for g in groups:
        first, last = (date_of_change(record, int(w[i - 1]), int(w[i]), bool(a[i])) for i in (g[0], g[-1]))
        q, clock = (
            (w >= first - near) & (w < last + near) & (run_ >= run_[g[0]] - 1) & (run_ <= run_[g[-1]]),
            V.reference.values,
        )
        near_first = clock[
            q & a
        ][
            np.argsort(abs(w[q & a] - first), kind="stable")
        ]  # clocks of the reference months, from the winters ahead: their mean, or that of the winter nearest to the change
        for level in [near_first.mean(), *near_first]:
            use = q & (abs(clock - level) < 0.35)
            if (use & a).any() and (use & ~a).any():
                out.append((first, use))
                break
    return out


def one_record(T, record, with_covariates=True, reference=MONTHS, near=NEAR):
    south, Z = record in SOUTH, T[T.record == record]
    V = ratios(Z[Z.changed], south, record, reference)
    y = np.log(V.ratio.values)
    if not Z.changed.all():  # a part of the country changed: difference to the places without a change
        U = ratios(Z[~Z.changed], south, record, reference).set_index("winter").ratio
        V = V[V.winter.isin(U.index)].reset_index(drop=True)
        y = np.log(V.ratio.values) - np.log(U.loc[V.winter].values)
        X = np.zeros((len(V), 0))
    else:
        X = covariates(record, V.winter.values, south) if with_covariates else np.zeros((len(V), 0))
    y, sd, df, run_, b = adjusted(y, V.ahead.values, X)
    long = max(np.unique(run_), key=lambda r: (run_ == r).sum())  # made-up changes inside the longest stretch
    Y, k = y[run_ == long], min(6, (run_ == long).sum() // 2)
    fake = (
        [
            float((Y[i : i + k].mean() - Y[i - k : i].mean()) / (sd * np.sqrt(2 / k)))
            for i in range(k, len(Y) - k + 1)
        ]
        if len(Y) >= 8
        else []
    )
    found, used = [], np.zeros(len(V), bool)
    for first, q in episodes(V, run_, near, record):
        used |= q
        on, off = q & V.ahead.values, q & ~V.ahead.values
        before, after = (
            off & (V.winter.values < V.winter[on].min()),
            off & (V.winter.values > V.winter[on].max()),
        )
        side = {
            k: float(y[on].mean() - y[v].mean())
            for k, v in (("against the winters before", before), ("against the winters after", after))
            if v.sum() > 1
        }
        found.append(
            dict(
                first=first,
                log=float(y[on].mean() - y[off].mean()),
                scatter=float(sd * np.sqrt(1 / on.sum() + 1 / off.sum()) * student.ppf(0.975, df) / 1.96),
                own_error=float(sd * np.sqrt(1 / on.sum() + 1 / off.sum())),
                **side,
                winters_ahead=int(on.sum()),
                winters_not=int(off.sum()),
                deaths_ahead=int(V.deaths[on].sum()),
                deaths=int(V.deaths[q].sum()),
                plain=float(np.log(V.ratio.values[on]).mean() - np.log(V.ratio.values[off]).mean()),
                range=[int(V.winter[q].min()), int(V.winter[q].max())],
                ahead=[int(v) for v in V.winter[on]],
            )
        )
    return dict(
        found=found,
        made_up=fake,
        without_overlap=int(len(Y) // (2 * k)) if fake else 0,
        sd=sd,
        df=df,
        coefficients=[float(v) for v in b],
        by_winter=V.assign(value=y, used=used).to_dict("records"),
    )


def name(record, q):
    """Record and the winters ahead"""
    first, last = q["ahead"][0], q["ahead"][-1]
    law = {
        "Turkey": 2017,
        "Morocco": 2019,
        "Namibia": 2018,
        "Jordan": 2023,
        "Belarus": 2012,
        "Kyrgyzstan": 2006,
        "Mexico, Quintana Roo": 2015,
        "Mexico, Chihuahua": 2023,
    }.get(record)
    years = (
        f"since {law - (record not in SOUTH)}"
        if law == q["first"]
        else str(first)
        if first == last and record in SOUTH
        else f"{first - 1}/{first % 100:02d}"
        if first == last
        else f"{first - (record not in SOUTH)}–{last}"
    )
    return f"{record}, {years}"


def fit():
    T, out = cases(), {}
    for with_covariates, tail in ((True, ""), (False, ", without temperature and feasts")):
        done = {r: one_record(T, r, with_covariates) for r in T.record.unique()}
        z = np.concatenate([d["made_up"] for d in done.values()])
        ratio, E = float(np.sqrt(np.mean(z**2))), {}
        for r, d in done.items():
            for q in d["found"]:
                assert name(r, q) not in E
                E[name(r, q)] = q | dict(se=q["scatter"] * max(1.0, ratio), record=r)
        main = [k for k, v in E.items() if v["record"] not in SHORTAGE]
        total = lambda names: (
            together([E[k] for k in names])
            | dict(
                cases=len(names),
                countries=len({E[k]["record"].split(",")[0] for k in names}),
                winters_ahead=len({(E[k]["record"].split(",")[0], w) for k in names for w in E[k]["ahead"]}),
                deaths_ahead=sum(E[k]["deaths_ahead"] for k in names),
            )
        )
        S = dict(
            together=total(main),
            with_shortage=total(list(E)),
            made_up=dict(changes=len(z), against_error=ratio),
            plain=together([v | dict(log=v["plain"]) for k, v in E.items() if k in main]),
        )
        out |= {k + tail: v for k, v in S.items()} | (
            {
                "cases": E,
                "apart": [k for k in E if k not in main],
                "records": {
                    r: dict(sd=d["sd"], df=d["df"], coefficients=d["coefficients"], by_winter=d["by_winter"])
                    for r, d in done.items()
                },
            }
            if with_covariates
            else {"cases" + tail: E}
        )
        print(
            f"{'without temperature and feasts' if tail else 'main'}: {len(z)} made-up changes, estimate/error {ratio:.2f} | together ({len(main)} cases, {S['together']['countries']} countries, {S['together']['winters_ahead']} winters ahead, "
            f"{S['together']['deaths_ahead']:,} deaths in them) {say(S['together'])}, tau {percent(S['together']['tau']):.1f} %, Q {S['together']['Q']:.1f} | with the shortages {say(S['with_shortage'])}"
        )
        for k in sorted(E, key=lambda k: E[k]["se"]):
            print(
                f"   {k}: {say(E[k])} | winters ahead {E[k]['winters_ahead']}, not {E[k]['winters_not']}, {E[k]['range'][0]} to {E[k]['range'][1]}; as counted {percent(E[k]['plain']):+.1f} %"
            )
    for k in main:  # one case left out after the other
        out.setdefault("one left out", {})[k] = together([out["cases"][c] for c in main if c != k])
    for title, starts in (
        ("without the two that stand apart", ("Namibia", "Mexico, Chihuahua, 1990")),
        ("without the five cases found last", ("Belarus", "Kyrgyzstan", "Georgia", "Armenia", "Lithuania")),
    ):
        out[title] = together([out["cases"][c] for c in main if not c.startswith(starts)])
        print(f"{title}: {say(out[title])}")
    v = [percent(r["log"]) for r in out["one left out"].values()]
    print(f"one case left out: {min(v):+.1f} to {max(v):+.1f} %")
    plain, M = (
        together([out["cases"][k] | dict(se=out["cases"][k]["own_error"]) for k in main]),
        out["together"],
    )
    reach = float(student.ppf(0.975, len(main) - 2) * np.sqrt(plain["se"] ** 2 + plain["tau"] ** 2))
    out["scatter between the cases"] = dict(
        Q=M["Q"],
        P=float(chi2.sf(M["Q"], len(main) - 1)),
        Q_errors_not_widened=plain["Q"],
        P_errors_not_widened=float(chi2.sf(plain["Q"], len(main) - 1)),
        freedom=len(main) - 1,
        estimate_errors_not_widened=plain,
        one_more_case=[percent(plain["log"] - reach), percent(plain["log"] + reach)],
    )
    made = {r: one_record(T, r) for r in T.record.unique()}
    out["made-up changes by record"] = {
        r: dict(
            changes=len(d["made_up"]),
            without_overlap=d["without_overlap"],
            against_error=float(np.sqrt(np.mean(np.square(d["made_up"])))),
        )
        for r, d in made.items()
        if d["made_up"]
    }
    out["other choices"] = {}
    for title, choice in {
        **{f"months of reference {', '.join(map(str, m))}": dict(reference=m) for m in OTHER_MONTHS},
        **{f"{n if n < 40 else 'all'} winters on each side": dict(near=n) for n in OTHER_NEAR},
    }.items():
        found = [
            q | dict(se=q["scatter"] * max(1.0, out["made_up"]["against_error"]))
            for r in T.record.unique()
            if r not in SHORTAGE
            for q in one_record(T, r, **choice)["found"]
        ]
        out["other choices"][title] = together(found)
        print(f"   {title}: {say(out['other choices'][title])} ({len(found)} cases)")
    print(
        "scatter between the cases:",
        {k: v for k, v in out["scatter between the cases"].items() if k != "estimate_errors_not_widened"},
        say(plain),
    )
    print("made-up changes by record:", out["made-up changes by record"])
    write("winters", out)


def two_hours():
    """Share of the evening and the morning hour in the fatal crashes of winter (clock not ahead) by country,
    times the changes of these hours in winter"""
    X, H = load(), json.load(open(RESULTS / "hours_seasons.json"))
    e, m = (np.exp(H[f"winter, {w}"]["without the United States"]["log"]) - 1 for w in ("evening", "morning"))
    south_ = X.country.isin(["Brazil", "Uruguay", "Australia"])
    X = X[np.where(south_, X.month.isin(COLD[True]), X.month.isin(COLD[False])) & (X.ahead == 0)]
    T = X.groupby("country").window.agg(
        evening=lambda v: (v == "evening").mean(), morning=lambda v: (v == "morning").mean(), crashes="size"
    )
    T["change"] = 100 * (T.evening * e + T.morning * m)
    print(T.round(3).to_string())
    write("winter_two_hours", T.to_dict("index"))


# ---------------------------------------------------------------- clocks moved in every month of the year
EAST = [
    "krasnoiarskii-krai",
    "irkutskaia-oblast",
    "omskaia-oblast",
    "kemerovskaia-oblast-kuzbass",
    "respublika-khakasiia",
    "respublika-tyva",
    "respublika-buriatiia",
    "amurskaia-oblast",
    "khabarovskii-krai",
    "primorskii-krai",
    "respublika-sakha-iakutiia",
    "evreiskaia-avtonomnaia-oblast",
]  # Siberia and the Far East, clock not moved in these years
VOLGA = [
    "astrakhanskaia-oblast",
    "ulianovskaia-oblast",
    "saratovskaia-oblast",
]  # the moved regions that do not lie in the east


def _level(X, moved, cold):
    """moved: region -> first whole month with the new clock"""
    T = X[X.month.isin(cold)].groupby(["area", "year", "month"]).size().rename("n").reset_index()
    T["period"] = T.year * 100 + T.month
    T["ahead"] = (T.period >= T.area.map(moved).fillna(999999)).astype(float)
    T["season"], T["time"] = T.area + "_" + T.month.astype(str), T.period.astype(str)
    return poisson_model(T, "n", ["season", "time"], clusters=("area", "time"))


def against_2015(M, regions, rest):
    """Fatal crashes of some regions against those expected from the same months of 2015 and the course of the
    rest, by period (logarithm); regions: name -> first whole month with the new clock, so that the months of
    2016 before and after the change are those of every region"""
    out, months = {}, range(1, 13)
    course = {
        (y, m): M.loc[rest, pd.Period(f"{y}-{m:02d}")].sum() / M.loc[rest, pd.Period(f"2015-{m:02d}")].sum()
        for y in (2016, 2017, 2018, 2019, 2022, 2023, 2024, 2025)
        for m in months
    }
    for name, y, use in [
        ("2016, before the change", 2016, lambda r, m: 201600 + m < regions[r]),
        ("2016, after the change", 2016, lambda r, m: 201600 + m >= regions[r]),
    ] + [(str(y), y, lambda r, m: True) for y in (2017, 2018, 2019, 2022, 2023, 2024, 2025)]:
        pairs = [(r, m) for r in regions for m in months if use(r, m)]
        out[name] = float(
            np.log(
                sum(M.loc[r, pd.Period(f"{y}-{m:02d}")] for r, m in pairs)
                / sum(M.loc[r, pd.Period(f"2015-{m:02d}")] * course[(y, m)] for r, m in pairs)
            )
        )
    return out


def for_good():
    """Ten Russian regions that moved in 2016 (between 27 March and 4 December) against those that did not;
    the same for sets of ten regions drawn from the latter; and by period: a step or a drift? Left out:
    Volgograd (moved twice), Moscow Oblast, Kamchatka and North Ossetia, whose records have gaps"""
    X = pd.read_parquet(
        DERIVED / "fatal_crashes.parquet",
        columns=["country", "area", "tz", "d"],
        filters=[("country", "in", ["Russia"])],
    )
    X = X[
        (X.d < "2026-01-01")
        & ~X.area.isin(
            [
                "volgogradskaia-oblast",
                "moskovskaia-oblast",
                "kamchatskii-krai",
                "respublika-severnaia-osetiia-alaniia",
            ]
        )
    ]
    X["year"], X["month"], out = X.d.dt.year, X.d.dt.month, {}
    M = X.groupby(["area", X.d.dt.to_period("M").rename("ym")]).size().unstack(fill_value=0)
    zone, first = X.groupby("area").tz.first(), {}
    for r in RUSSIA_2016:  # first whole month with the new clock
        clock = clocks.offsets(zone[r], "2016-01-01", "2016-12-31")
        day = clock.index[clock.diff() > 0][0]
        first[r] = 201600 + day.month + (1 if day.month < 12 else 89)
    print("first whole month with the new clock:", first)
    dates = list(first.values())
    X = X[~X.year.isin([2020, 2021])]
    still, rng = sorted(set(X.area) - set(RUSSIA_2016)), np.random.default_rng(1)
    sets = [list(rng.choice(still, 10, replace=False)) for _ in range(40)]
    for name, months in (("all year", tuple(range(1, 13))), ("winter", COLD[False])):
        jobs = {"true": (_level, first, months)} | {
            i: (_level, dict(zip(s, dates)), months) for i, s in enumerate(sets)
        }
        done = run(X, jobs, 14)
        r = done.pop("true")
        scatter = float(np.sqrt(np.mean([v["log"] ** 2 for v in done.values()])))
        out[name] = r | dict(se=max(r["se"], scatter), se_model=r["se"], scatter_of_made_up_sets=scatter)
        print(
            f"Russia, ten regions ahead for good since 2016, level of fatal crashes, {name}: {say(out[name])} (error of the model {percent(r['se']):.1f} %, scatter of 40 made-up sets {percent(scatter):.1f} %)",
            flush=True,
        )
    moved, east = M.index.isin(RUSSIA_2016), M.index.isin(EAST)
    draws = [
        against_2015(M, dict(zip(s, dates)), ~moved & ~M.index.isin(s))
        for s in (list(rng.choice(still, 10, replace=False)) for _ in range(300))
    ]
    out["first month"] = first
    out["by period"] = {
        "ten regions against all others": against_2015(M, first, ~moved),
        "scatter of 300 sets of ten regions": {k: float(np.std([d[k] for d in draws])) for k in draws[0]},
        "twelve unmoved regions of the east against all other unmoved ones": against_2015(
            M, {r: 201604 for r in EAST}, ~moved & ~east
        ),
        "seven moved regions of the east against these twelve": against_2015(
            M, {r: v for r, v in first.items() if r not in VOLGA}, east
        ),
    }
    for name, v in out["by period"].items():
        print(f"{name}: " + ", ".join(f"{k} {percent(q):+.1f}" for k, q in v.items()))
    write("moved_for_good", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["fit", "two_hours", "for_good"]:
        globals()[mode]()
