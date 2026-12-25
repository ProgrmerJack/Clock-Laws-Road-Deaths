"""The steps of 06 with the season learned from all years together, instead of a straight line on each side of
every switch.

The logarithm of the expected number of fatal crashes a week, up to 12 weeks on each side of a switch, is a
sum of a level for every year, a smooth season shared by all years, its drift over the decades, smooth
departures of single years, bumps that return on the same dates every year, and noise from week to week; and,
with free coefficients, of the step at the switch, the first week after it and the days with unusual traffic.
The five terms between level and step are Gaussian processes. Their five sizes and two lengths are estimated
from the data by restricted likelihood, together with the step. Years in which a place that otherwise switches
did not (Mexico since 2023, Brazil since 2019) stand beside the others with the clock not ahead. The same is
done at dates without a switch.
usage: 06b_season_model.py [made_up] [steps]"""

import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import cho_factor, cho_solve, lapack
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from paths import RESULTS
from crashes import CONTINENT, run, write
from estimate import average, percent, say, together

switch = importlib.import_module("06_total_number")
NAMES = [
    "whole day",
    switch.AWAY,
    switch.NEAR,
    "midday and afternoon",
    "late evening",
    "somebody on foot",
    "nobody on foot",
]
CHECKED = NAMES[:2]  # at dates without a switch; the other counts take the factor found for all other hours
SIDE, FEWEST = 12, 4  # weeks on each side at most and at least
MIDDLE, WIDTH = (
    np.r_[np.full(5, np.log(0.03)), np.log(40), np.log(40)],
    np.r_[np.ones(5), 0.5, 0.5],
)  # broad prior of the sizes (log) and lengths (days)
LIMITS = [(-9, 0)] * 5 + [(np.log(10), np.log(200))] * 2


def usual_dates(switches):
    """Year -> date on which most places switched; and for years without a switch the Sunday nearest to the
    usual day of the last five"""
    by_year = {}
    for dates in switches:
        for year, day in dates.items():
            by_year.setdefault(year, []).append(day)
    known = {y: pd.Series(v).mode()[0] for y, v in by_year.items()}
    day = int(np.median([known[y].dayofyear for y in sorted(known)[-5:]]))

    def date(year):
        d = pd.Timestamp(year, 1, 1) + pd.Timedelta(days=day - 1)
        return known.get(year, d + pd.Timedelta(days=int((6 - d.dayofweek + 3) % 7 - 3)))

    return date


def by_week(X, country, name, spring, moved=0):
    """One row a week and set of places that switch on the same day: number of crashes, week from the switch,
    middle day, step, first week, feasts"""
    switches = []
    for clock, _ in X[country]:
        change, days = np.diff(clock.values, prepend=clock.values[0]), clock.index
        switches.append(
            {
                days[s].year: days[s]
                for s in np.flatnonzero(
                    (change == (60 if spring else -60)) & ((days.dayofweek == 6) | (country == CONTINENT))
                )
            }
        )
    usual, k, sets = usual_dates(switches), np.arange(-7 * SIDE, 7 * (SIDE + 1)), {}
    for (clock, Z), dates in zip(X[country], switches):
        if len(dates) < 3:  # places that hardly ever switch have a season of their own
            continue
        n, days, change = Z[name].values, clock.index, np.diff(clock.values, prepend=clock.values[0])
        closed = (
            ((days.month == 12) & (days.day >= 20))
            | ((days.month == 1) & (days.day <= 7))
            | (days.year == 2020)
        )
        years = range(days[0].year, days[-1].year + 1)
        for year in (
            years if len(dates) > len(years) / 2 else sorted(dates)
        ):  # places that seldom switch do not stand for the others in the years between
            start = dates.get(year, usual(year)) + pd.Timedelta(weeks=moved)
            p = (start - days[0]).days
            inside = (p + k >= 0) & (p + k < len(n))
            if not 0 <= p < len(n):
                continue
            here, usable = p + k[inside], np.zeros(len(k), bool)
            usable[inside] = ~closed[here]
            own = (moved == 0) & (year in dates) & (k[inside] == 0)
            other = k[inside][(change[here] != 0) & ~own]  # any other change of the clock ends the window
            last = min([*other[other > 0], *k[~usable & (k >= 0)]], default=np.inf)
            first = max([*other[other <= 0], *(k[~usable & (k < 0)] + 1)], default=-np.inf)
            whole = (usable & (k >= first) & (k < last)).reshape(-1, 7).all(1)
            if whole[:SIDE].sum() < FEWEST or not whole[SIDE] or whole[SIDE + 1 :].sum() < FEWEST:
                continue
            count = np.zeros(len(k))
            count[inside] = n[here]
            key = (start, year in dates, whole.tobytes())
            sets[key] = sets.get(key, 0) + count.reshape(-1, 7).sum(1)
    rows = []
    for g, ((start, switched, whole), count) in enumerate(sets.items()):
        days = pd.DatetimeIndex(start + pd.to_timedelta(k, unit="D"))
        feasts = {
            f: v.reshape(-1, 7).mean(1)
            for f, v in switch.feasts(days, country).items()
            if f != "Passover" or start.dayofweek == 4
        }
        for w in np.flatnonzero(np.frombuffer(whole, bool)):
            week = w - SIDE
            rows.append(
                dict(
                    set=g,
                    year=start.year,
                    switched=switched,
                    n=count[w],
                    day=days[7 * w + 3].dayofyear,
                    step=float(switched and (week >= 0) == spring),
                    first_week=float(switched and week == 0),
                    **{f: v[w] for f, v in feasts.items()},
                )
            )
    return pd.DataFrame(rows).fillna(0)


def fit(T):
    """Step at the switch, its error, and the sizes and lengths of the Gaussian processes. Poisson counts by
    repeated weighting"""
    T = T[T.groupby("set").n.transform("sum") > 0].reset_index(drop=True)
    n, days, decade = (
        T.n.values.astype(float),
        T.day.values.astype(float),
        (T.year.values - T.year.mean()) / 10,
    )
    free = [c for c in T.columns if c not in ("set", "year", "switched", "n", "day") and T[c].std() > 0]
    X = np.c_[T[free].values, pd.get_dummies(T.set).values.astype(float)]
    step, each = free.index("step"), np.arange(len(T))
    apart = np.abs(days[:, None] - days)
    square, drift, same_year = (
        apart**2,
        np.outer(decade, decade),
        (T.year.values[:, None] == T.year.values).astype(float),
    )
    same_date = np.clip(1 - apart / 7, 0, None)  # share of the days that two weeks have in common

    def parts(p):
        size, smooth = np.exp(2 * p[:5]), np.exp(-square / (2 * np.exp(2 * p[5])))
        return (
            size[0] * smooth,
            size[1] * drift * smooth,
            size[2] * same_year * np.exp(-square / (2 * np.exp(2 * p[6]))),
            size[3] * same_date,
            size[4],
        )

    def loss(p, z, variance):
        """Minus the restricted log likelihood with the prior of sizes and lengths, and its gradient"""
        season, slow, single, bumps, noise = parts(p)
        V = season + slow + single + bumps
        V[each, each] += noise + variance
        L, failed = lapack.dpotrf(V, lower=1, overwrite_a=1)
        if failed:
            return 1e10, np.zeros(7)
        size = 2 * np.log(np.diag(L)).sum()
        V = lapack.dpotri(L, lower=1)[0]
        V = np.tril(V) + np.tril(V, -1).T
        VX = V @ X
        C = np.linalg.cholesky(X.T @ VX + 1e-12 * np.eye(X.shape[1]))
        half = np.linalg.solve(C, VX.T)
        P = V - half.T @ half
        Pz = P @ z
        Q, away = P - np.outer(Pz, Pz), (p - MIDDLE) / WIDTH
        smooth, single_q = Q * (season + slow), Q * single
        gradient = [
            (Q * season).sum(),
            (Q * slow).sum(),
            single_q.sum(),
            (Q * bumps).sum(),
            noise * np.trace(Q),
            (smooth * square).sum() / np.exp(2 * p[5]) / 2,
            (single_q * square).sum() / np.exp(2 * p[6]) / 2,
        ]
        return 0.5 * (size + 2 * np.log(np.diag(C)).sum() + z @ Pz + away @ away), np.array(
            gradient
        ) + away / WIDTH

    level = T.groupby("set").n.transform("mean").values
    p, eta = MIDDLE.copy(), np.log(np.clip((n + level) / 2, 0.5, None))
    for most in (60, 12):  # sizes and lengths, then once more at the better linear predictor
        mu = np.exp(eta)
        p = minimize(
            loss,
            p,
            args=(eta + (n - mu) / mu, 1 / mu),
            jac=True,
            method="L-BFGS-B",
            bounds=LIMITS,
            options=dict(maxiter=most, ftol=1e-7),
        ).x
        *K, noise = parts(p)
        K = sum(K)
        K[each, each] += noise
        for _ in range(50):
            mu = np.exp(eta)
            z, V = eta + (n - mu) / mu, K.copy()
            V[each, each] += 1 / mu
            factor = cho_factor(V, lower=True)
            VX = cho_solve(factor, X)
            inverse = np.linalg.pinv(X.T @ VX)
            b = inverse @ (VX.T @ z)
            move = X @ b + K @ cho_solve(factor, z - X @ b) - eta
            eta = eta + np.clip(move, -1, 1)
            if np.abs(move * np.sqrt(np.minimum(mu, 50))).max() < 1e-3:
                break
        else:
            raise RuntimeError("no convergence")
    return dict(
        log=float(b[step]),
        se=float(np.sqrt(inverse[step, step])),
        sizes=[float(v) for v in np.exp(p)],
        sets=int(T.set.nunique()),
        switches=int(T[T.switched].set.nunique()),
        crashes=int(n.sum()),
    )


def one_fit(X, country, name, spring, moved=0):
    T = by_week(X, country, name, spring, moved)
    return None if T.empty or T[T.switched].set.nunique() < 10 else fit(T)


def straight(X, country, name, spring, moved):
    """The estimate of 06 for the same dates; None where one of its windows does not fit"""
    r = [switch.one_step(X, country, spring, w, name, "step", moved) for w in switch.WEEKS]
    return average(r) if all(r) else None


def made_up():
    """The step at the dates without a switch that 06 uses, by this model and by straight lines"""
    X = switch.daily()
    dates = [
        (c, n, s, m) for c in switch.SWITCHING for n in CHECKED for s in (True, False) for m in switch.MOVED
    ]
    lines = run(X, {d: (straight, *d) for d in dates}, 15)
    done = run(X, {d: (one_fit, *d) for d in dates if lines[d]}, 15)
    rms, out = lambda v: float(np.sqrt(np.mean(np.square(v)))), {}
    for n in CHECKED:
        r, units = {}, []
        for c in switch.SWITCHING:
            v = [(done[d], lines[d]) for d in dates if d[:2] == (c, n) and done.get(d)]
            own, line = rms([a["log"] for a, _ in v]), rms([b["log"] for _, b in v])
            r[c] = dict(
                dates=len(v),
                scatter=own,
                straight_lines=line,
                against_error=rms([a["log"] / a["se"] for a, _ in v]),
            )
            units += [a["log"] / line for a, _ in v]
        out[n] = r | {"all": dict(dates=len(units), against_straight_lines=rms(units))}
        print(
            f"{n}: scatter {out[n]['all']['against_straight_lines']:.2f} times that of straight lines | "
            + "; ".join(
                f"{c} {v['dates']} dates, {percent(v['scatter']):.1f} % against {percent(v['straight_lines']):.1f}, estimate/error {v['against_error']:.1f}"
                for c, v in r.items()
            ),
            flush=True,
        )
    write("season_model_made_up", out)


def steps():
    """The step at the true switches; its error is at least the scatter at dates without a switch"""
    X, fake, out = switch.daily(), json.load(open(RESULTS / "season_model_made_up.json")), {}
    done = run(
        X, {(c, n, s): (one_fit, c, n, s) for c in switch.SWITCHING for n in NAMES for s in (True, False)}, 15
    )
    for n in NAMES:
        r = {}
        for c in switch.SWITCHING:
            for s in (True, False):
                e, f = done[(c, n, s)], fake[n if n in CHECKED else switch.AWAY][c]
                r[(c, s)] = e | dict(
                    se=max(e["se"], f["scatter"] if n in CHECKED else e["se"] * f["against_error"]),
                    se_model=e["se"],
                )
        out[n] = {c: together([r[(c, True)], r[(c, False)]]) for c in switch.SWITCHING} | {
            t: together([v for (_, s), v in r.items() if s == q])
            for t, q in (("spring", True), ("autumn", False))
        }
        out[n] |= {
            "together": together(list(r.values())),
            "without the United States": together([v for (c, _), v in r.items() if c != "United States"]),
            "single": {f"{c}, {'spring' if s else 'autumn'}": v for (c, s), v in r.items()},
        }
        print(f"{n}: " + "; ".join(f"{k} {say(v)}" for k, v in out[n].items() if k != "single"), flush=True)
    write("season_model", out)


if __name__ == "__main__":
    for mode in sys.argv[1:] or ["made_up", "steps"]:
        globals()[mode]()
