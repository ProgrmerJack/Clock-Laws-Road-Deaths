"""Legal time from the time zone database (IANA) and the lower clock of every place."""

import datetime as dt
import functools
import zoneinfo

import numpy as np
import pandas as pd

from light import sun

# standard time of today, minutes from universal time; the lower clock of zones that have had two
LOWER_MEXICO = {
    "America/" + z: v
    for z, v in dict(
        Mexico_City=-360,
        Monterrey=-360,
        Merida=-360,
        Mazatlan=-420,
        Bahia_Banderas=-360,
        Hermosillo=-420,
        Cancun=-360,
        Tijuana=-480,
        Matamoros=-360,
        Ciudad_Juarez=-420,
        Ojinaga=-420,
        Chihuahua=-420,
    ).items()
}
LOWER_BRAZIL = {
    "America/" + z: v
    for z, v in dict(
        Sao_Paulo=-180,
        Campo_Grande=-240,
        Cuiaba=-240,
        Bahia=-180,
        Araguaina=-180,
        Rio_Branco=-300,
        Eirunepe=-300,
        Porto_Velho=-240,
        Manaus=-240,
        Santarem=-240,
        Belem=-180,
        Boa_Vista=-240,
        Fortaleza=-180,
        Recife=-180,
        Maceio=-180,
    ).items()
}


@functools.lru_cache(maxsize=None)
def offsets(zone, first, last):
    """Minutes from universal time at noon, for every day from first to last."""
    z = zoneinfo.ZoneInfo(zone)
    days = pd.date_range(first, last)
    return pd.Series(
        [z.utcoffset(d.to_pydatetime().replace(hour=12)).total_seconds() / 60 for d in days], days
    )


def january_offset(zone):
    """Standard time of a zone of the United States."""
    return zoneinfo.ZoneInfo(zone).utcoffset(dt.datetime(2015, 1, 15, 12)).total_seconds() / 60


def passover(year):
    """First day of Passover after the rule of Gauss (years 1900 to 2099)"""
    A = year + 3760
    a, b = (12 * A + 17) % 19, A % 4
    m = 32.0440932 + 1.5542418 * a + 0.25 * b - 0.003177794 * A
    M = int(m)
    c = (M + 3 * A + 5 * b + 5) % 7
    M += (
        1
        if c in (2, 4, 6) or (c == 0 and a > 11 and m - M >= 0.897723765)
        else 2
        if c == 1 and a > 6 and m - M >= 0.63287037
        else 0
    )
    return pd.Timestamp(year, 3, 1) + pd.Timedelta(days=M - 1 + 13)


@functools.lru_cache(maxsize=None)
def feast_days():
    """Days of Ramadan and of its feast and the feast of sacrifice, with the day before, by month (tabular
    Islamic calendar)"""
    base, out = dt.date(2000, 1, 1).toordinal() - 2451545, []
    for h in range(1380, 1450):
        for month, day, days, kind in (
            (10, 1, range(-1, 4), "feast"),
            (12, 9, range(-1, 6), "feast"),
            (9, 1, range(30), "ramadan"),
        ):
            first = (
                day + int(np.ceil(29.5 * (month - 1))) + (h - 1) * 354 + (3 + 11 * h) // 30 + 1948439 + base
            )
            out += [(dt.date.fromordinal(first + i), kind) for i in days]
    return pd.DataFrame([(k, d.year, d.month) for d, k in out]).value_counts()


def nth_sunday(year, month, k):
    """The k-th Sunday of a month (0 = first, -1 = last)."""
    d = pd.date_range(f"{year}-{month:02d}-01", periods=31)
    return d[(d.weekday == 6) & (d.month == month)][k]


def nth_weekday(year, month, weekday, k):
    """The k-th day (0 = first) of a month that is a given day of the week (0 = Monday)."""
    d = pd.date_range(f"{year}-{month:02d}-01", periods=31)
    return d[(d.weekday == weekday) & (d.month == month)][k]


def on_lower_clock(X, country, lower):
    """Adds to a table of crashes (tz, lat, lon, d = day, m = minute of the legal clock): minutes from sunset
    and from sunrise on the lower clock, clock time of both, and whether the legal clock was one hour ahead of
    the lower one. Crashes without a time or with an impossible one, at exactly 0:00 (which often stands for
    'unknown') or on a third clock are left out."""
    X = X[X.tz.isin(list(lower)) & X.lat.notna() & X.lon.notna() & (X.m > 0) & (X.m < 1440)].copy()
    first, last = X.d.min(), X.d.max()
    X["ahead"] = 0.0
    for z in X.tz.unique():
        q = X.tz == z
        X.loc[q, "ahead"] = (X.d[q].map(offsets(z, first, last)).values - lower[z]) / 60
    X["sunrise"], X["sunset"] = sun(
        X.lat.values, X.lon.values, X.tz.map(lower).values.astype(float), X.d.dt.dayofyear.values
    )
    X["after_sunset"], X["after_sunrise"] = X.m - X.sunset, X.m - X.sunrise
    X["country"] = country
    return X[X.ahead.isin([0, 1])]
