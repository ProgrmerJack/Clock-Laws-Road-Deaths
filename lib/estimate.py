"""The models of the paper: odds that a crash falls in a window, number of crashes a week, random effects, and
the comparison of years before and after a law."""

import numpy as np
import pandas as pd
import scipy.sparse as sp
import scipy.sparse.linalg as sl
from scipy.linalg import cho_factor, cho_solve
from scipy.stats import t as student

CLUSTERS = ("cluster", "area", "year")  # groups of the error: area and year, areas, whole years


def _error(influence, table, variance, clusters):
    """The largest of the errors by counting and by groups (only sets of more than ten groups)."""
    v = [variance] + [
        (np.bincount(pd.factorize(table[c])[0], influence) ** 2).sum()
        for c in clusters
        if table[c].nunique() > 10
    ]
    return float(np.sqrt(max(v)))


def _design(table, columns, linear=()):
    n = len(table)
    blocks = [sp.csr_matrix(table[c].values.astype(float)[:, None]) for c in ("ahead", *linear)]
    blocks += [sp.csr_matrix((np.ones(n), (np.arange(n), pd.factorize(table[c])[0]))) for c in columns]
    return sp.hstack(blocks).tocsr()


def _solve(A, b, ridge, working):
    """Newton's method. `working` gives weights and residuals for a linear predictor. Steps are shortened as a
    whole; it ends when the linear predictor of every cell stands still. Returns the coefficients, the
    residuals and the first row of the inverse Hessian."""
    for _ in range(200):
        weight, residual = working(A @ b)
        H = (A.T @ sp.diags(weight) @ A + ridge).tocsc()
        step = sl.spsolve(H, A.T @ residual - ridge @ b)
        move = abs(A @ step).max()
        b = b + step * min(1, 2 / move) if move > 0 else b
        if move < 1e-7:
            break
    else:
        raise RuntimeError("no convergence")
    weight, residual = working(A @ b)
    first = np.zeros(A.shape[1])
    first[0] = 1
    return b, residual, sl.spsolve((A.T @ sp.diags(weight) @ A + ridge).tocsc(), first)


def odds_model(X, win, column="window", reference="unchanged", time="time"):
    """Logistic model of the odds that a crash falls in window `win` and not in the reference hours.

    Free terms: X.season (area and week or month of the year) and X[time] (area and year); one coefficient for
    the clock being ahead. X has one row a crash, or a column n with the number of crashes of the row;
    X.weekdays adds free terms where it differs. Returns the coefficient (log odds) and its error."""
    refs = [reference] if isinstance(reference, str) else list(reference)
    q = X[column].isin([win, *refs])
    terms = ["season", time] + (["weekdays"] if "weekdays" in X and X.weekdays.nunique() > 1 else [])
    keys, n = list(dict.fromkeys(["ahead", *terms, *CLUSTERS])), X["n"][q] if "n" in X else 1.0
    T = (
        X.loc[q, keys]
        .assign(size=n, sum=(X[column][q] == win) * n)
        .groupby(keys, observed=True)[["sum", "size"]]
        .sum()
        .reset_index()
    )
    T = T[
        T.groupby("season", observed=True)["sum"].transform("sum").values > 0
    ]  # seasons without a crash in the window tell nothing
    k, n = T["sum"].values, T["size"].values.astype(float)
    A = _design(T, terms)

    def working(eta):
        p = 1 / (1 + np.exp(-eta))
        return n * p * (1 - p), k - n * p

    b, residual, c = _solve(
        A, np.zeros(A.shape[1]), sp.diags(np.r_[0, np.full(A.shape[1] - 1, 1e-3)]), working
    )
    influence = np.asarray(A @ c) * residual
    return dict(
        log=float(b[0]),
        se=_error(influence, T, c[0], CLUSTERS),
        counting=float(np.sqrt(c[0])),
        n_ahead=int(k[T.ahead == 1].sum()),
        n_not=int(k[T.ahead == 0].sum()),
    )


def poisson_model(T, column, terms, linear=(), clusters=("area", "year"), every=False):
    """Number of crashes a cell (log link) with free terms and one coefficient for the clock being ahead;
    every=True: also for each of `linear`"""
    keep = np.ones(len(T), bool)
    for c in terms:
        g = pd.factorize(T[c])[0]
        keep &= np.bincount(g, T[column].values.astype(float))[g] > 0
    T = T[keep]
    k = T[column].values.astype(float)
    A = _design(T, terms, linear)
    b = np.zeros(A.shape[1])
    g = pd.factorize(T[terms[0]])[0]
    b[1 + len(linear) : 1 + len(linear) + g.max() + 1] = np.log(np.bincount(g, k) / np.bincount(g))
    ridge = sp.diags(np.r_[0, np.full(A.shape[1] - 1, 1e-4)])
    b, residual, c = _solve(A, b, ridge, lambda eta: (np.exp(eta), k - np.exp(eta)))
    if every:
        names = ["ahead", *linear]
        inverse = sl.splu((A.T @ sp.diags(np.exp(A @ b)) @ A + ridge).tocsc()).solve(
            np.eye(A.shape[1], len(names))
        )
        return {
            name: dict(
                log=float(b[j]),
                se=_error(np.asarray(A @ inverse[:, j]) * residual, T, inverse[j, j], clusters),
                counting=float(np.sqrt(inverse[j, j])),
            )
            for j, name in enumerate(names)
        }
    influence = np.asarray(A @ c) * residual
    return dict(log=float(b[0]), se=_error(influence, T, c[0], clusters), counting=float(np.sqrt(c[0])))


def many_places(T, column, linear, days=None, ridge=1e-4):
    """The model of `poisson_model` for many places: free terms for place and week (column place_week), place
    and time of day (place_half) and week and time of day (week_half), and a coefficient for every column of
    `linear`. The terms of a place touch those of other places only through week_half, so that they are
    eliminated place by place. days: column with the number of days (or other exposure) behind every row. The
    errors are grouped by place"""
    groups = ("place_week", "place_half", "week_half")
    keep = np.ones(len(T), bool) if days is None else T[days].values > 0
    for _ in range(3):
        for c in groups:
            g = pd.factorize(T[c])[0]
            keep &= np.bincount(g[keep], T[column].values[keep].astype(float), minlength=g.max() + 1)[g] > 0
    T = T[keep]
    k, n = T[column].values.astype(float), len(T)
    size = np.ones(n) if days is None else T[days].values.astype(float)
    week, half, common = (pd.factorize(T[c])[0] for c in groups)
    one = lambda g: sp.csr_matrix((np.ones(n), (np.arange(n), g)))
    W, H, Z = (
        one(week),
        one(half),
        sp.hstack([sp.csr_matrix(T[list(linear)].values.astype(float)), one(common)]).tocsr(),
    )
    a, h, z = (
        np.log(np.bincount(week, k) / np.bincount(week, size)),
        np.zeros(H.shape[1]),
        np.zeros(Z.shape[1]),
    )

    def equations(mu):
        """Solver for the Newton step: right-hand sides for the terms of the weeks, of the times of day and of
        all others"""
        D, wH, wZ = np.bincount(week, mu), sp.diags(mu) @ H, sp.diags(mu) @ Z
        WH, WZ = (W.T @ wH).tocsr(), (W.T @ wZ).tocsr()
        inverse = sp.diags(1 / D)
        own = sl.splu((H.T @ wH - WH.T @ inverse @ WH + ridge * sp.eye(H.shape[1])).tocsc())
        cross = (H.T @ wZ - WH.T @ inverse @ WZ).toarray()
        through = own.solve(cross)
        rest = cho_factor(
            (Z.T @ wZ - WZ.T @ inverse @ WZ).toarray() + ridge * np.eye(Z.shape[1]) - cross.T @ through,
            lower=True,
        )

        def solve(ga, gh, gz):
            gh, gz = gh - WH.T @ (ga / D), gz - WZ.T @ (ga / D)
            y = own.solve(gh)
            dz = cho_solve(rest, gz - cross.T @ y)
            dh = y - through @ dz
            return (ga - WH @ dh - WZ @ dz) / D, dh, dz

        return solve

    for _ in range(200):
        mu = size * np.exp(a[week] + h[half] + Z @ z)
        da, dh, dz = equations(mu)(W.T @ (k - mu), H.T @ (k - mu) - ridge * h, Z.T @ (k - mu) - ridge * z)
        move = np.abs(da[week] + dh[half] + Z @ dz).max()
        part = min(1, 2 / move) if move > 0 else 0
        a, h, z = a + part * da, h + part * dh, z + part * dz
        if move < 1e-7:
            break
    else:
        raise RuntimeError("no convergence")
    mu = size * np.exp(a[week] + h[half] + Z @ z)
    solve, out = equations(mu), {}
    for j, c in enumerate(linear):
        da, dh, dz = solve(np.zeros(len(a)), np.zeros(len(h)), np.eye(1, len(z), j)[0])
        out[c] = dict(
            log=float(z[j]),
            se=_error((da[week] + dh[half] + Z @ dz) * (k - mu), T, dz[j], ("place",)),
            counting=float(np.sqrt(dz[j])),
        )
    return out


def together(estimates):
    """Random effects after DerSimonian and Laird (1986)."""
    y, s = np.array([v["log"] for v in estimates]), np.array([v["se"] for v in estimates])
    w = 1 / s**2
    mean = (w * y).sum() / w.sum()
    Q = float((w * (y - mean) ** 2).sum())
    tau2 = max(0.0, (Q - len(y) + 1) / (w.sum() - (w**2).sum() / w.sum())) if len(y) > 1 else 0.0
    v = 1 / (s**2 + tau2)
    return dict(
        log=float((v * y).sum() / v.sum()), se=float(v.sum() ** -0.5), tau=float(np.sqrt(tau2)), Q=Q, k=len(y)
    )


def average(estimates):
    """Mean of several models of the same number; its error holds the mean variance and the scatter between
    the models"""
    y, s = np.array([v["log"] for v in estimates]), np.array([v["se"] for v in estimates])
    return dict(
        log=float(y.mean()),
        se=float(np.sqrt((s**2).mean() + y.var(ddof=1))),
        lowest=float(y.min()),
        highest=float(y.max()),
    )


def by_year(T, win):
    """log of deaths in the window for each death in unchanged hours, season with daylight saving time minus
    the rest of the year, for every year, with its error by counting. T: year, dst_season (1 or 0), window, n.
    """
    others = [w for w in ("unchanged", "2 to 3 h before sunset", "3 to 4 h after sunset") if w != win]
    g = lambda s, w: T[(T.dst_season == s) & T.window.isin(w)].groupby("year").n.sum()
    Q = pd.DataFrame(dict(a=g(1, [win]), b=g(1, others), c=g(0, [win]), d=g(0, others))).fillna(0)
    Q = Q[(Q.a > 0) & (Q.c > 0)]
    return np.log(Q.a / Q.b) - np.log(Q.c / Q.d), np.sqrt(1 / Q.a + 1 / Q.b + 1 / Q.c + 1 / Q.d), Q.a


def before_after(T, win, first_year):
    """Years from first_year on minus the years before, weighted by their errors; the error is the wider of
    counting and the scatter of the years, with the t value for their number."""
    v, e, n = by_year(T, win)
    after, w = v.index >= first_year, 1 / e**2
    mean = lambda q: float((w[q] * v[q]).sum() / w[q].sum())
    d = mean(after) - mean(~after)
    scatter = np.sqrt((w * (v - np.where(after, mean(after), mean(~after))) ** 2).sum() / (len(v) - 2))
    se = (
        np.sqrt(1 / w[after].sum() + 1 / w[~after].sum())
        * max(scatter, 1)
        * student.ppf(0.975, len(v) - 2)
        / 1.96
    )
    return dict(
        log=d,
        se=float(se),
        scatter=float(scatter),
        n_before=int(n[~after].sum()),
        n_after=int(n[after].sum()),
        by_year={int(y): int(k) for y, k in n.items()},
    )


def percent(x):
    return 100 * (np.exp(x) - 1)


def say(r):
    """'-35.0 % (-39.3 to -30.4)'"""
    a, b = r["log"] - 1.96 * r["se"], r["log"] + 1.96 * r["se"]
    n = f"; n {r['n_ahead']:,} ahead, {r['n_not']:,} not" if "n_ahead" in r else ""
    return f"{percent(r['log']):+.1f} % ({percent(a):+.1f} to {percent(b):+.1f}){n}"
