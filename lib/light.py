"""Sunrise, sunset and the hours of the day whose light a clock law moves.

All clock times are read on the LOWER of the clocks a place has had. The evening hour (0 to 60 minutes after
sunset on that clock) is dark when the law keeps that clock and light when it puts the clock one hour ahead.
The morning hour (0 to 60 minutes after sunrise) is light with the lower clock and dark with the clock ahead.
"""

import numpy as np

TWILIGHT = 30  # minutes left out on both sides of the hours whose light changes


def sun(lat, lon, offset, day):
    """Sunrise and sunset in minutes of the day on a clock `offset` minutes from universal time.

    Declination and equation of time as in the General Solar Position Calculations of NOAA
    (gml.noaa.gov/grad/solcalc); upper edge of the sun, with refraction (-0.833 degrees). Not a number where
    the sun does not rise or set."""
    g = 2 * np.pi * (day - 1) / 365.25
    decl = (
        0.006918
        - 0.399912 * np.cos(g)
        + 0.070257 * np.sin(g)
        - 0.006758 * np.cos(2 * g)
        + 0.000907 * np.sin(2 * g)
        - 0.002697 * np.cos(3 * g)
        + 0.00148 * np.sin(3 * g)
    )
    equation = 229.18 * (
        0.000075
        + 0.001868 * np.cos(g)
        - 0.032077 * np.sin(g)
        - 0.014615 * np.cos(2 * g)
        - 0.040849 * np.sin(2 * g)
    )
    phi = np.radians(lat)
    with np.errstate(invalid="ignore"):
        half_day = np.degrees(
            np.arccos(
                (np.sin(np.radians(-0.833)) - np.sin(phi) * np.sin(decl)) / (np.cos(phi) * np.cos(decl))
            )
        )
    noon = 720 - 4 * lon - equation + offset
    return noon - 4 * half_day, noon + 4 * half_day


def height(lat, lon, minutes, day):
    """Height of the middle of the sun above the horizon in degrees, without refraction; minutes of the day in
    universal time (may lie outside 0 to 1440)"""
    g = 2 * np.pi * (day - 1 + (minutes - 720) / 1440) / 365.25
    decl = (
        0.006918
        - 0.399912 * np.cos(g)
        + 0.070257 * np.sin(g)
        - 0.006758 * np.cos(2 * g)
        + 0.000907 * np.sin(2 * g)
        - 0.002697 * np.cos(3 * g)
        + 0.00148 * np.sin(3 * g)
    )
    equation = 229.18 * (
        0.000075
        + 0.001868 * np.cos(g)
        - 0.032077 * np.sin(g)
        - 0.014615 * np.cos(2 * g)
        - 0.040849 * np.sin(2 * g)
    )
    hour, phi = np.radians((minutes + equation + 4 * lon) / 4 - 180), np.radians(lat)
    return np.degrees(np.arcsin(np.sin(phi) * np.sin(decl) + np.cos(phi) * np.cos(decl) * np.cos(hour)))


def unchanged(after_sunset, after_sunrise):
    """Hours that are dark, or light, under either clock."""
    e, r = after_sunset, after_sunrise
    return (r < -TWILIGHT) | ((r >= 60 + TWILIGHT) & (e < -TWILIGHT)) | (e >= 60 + TWILIGHT)


def window(after_sunset, after_sunrise, evening=(0, 60), morning=(0, 60)):
    """'evening', 'morning', 'unchanged' or '' (twilight) for every crash."""
    e, r = after_sunset, after_sunrise
    return np.where(
        (e >= evening[0]) & (e < evening[1]),
        "evening",
        np.where((r >= morning[0]) & (r < morning[1]), "morning", np.where(unchanged(e, r), "unchanged", "")),
    )


PARTS = {
    "late evening": "1.5 to 5.5 hours after sunset",
    "rest of the night": "from 5.5 hours after sunset to half an hour before sunrise",
    "forenoon": "1.5 to 4 hours after sunrise",
    "midday and afternoon": "from 4 hours after sunrise to half an hour before sunset",
}


def part_of_day(after_sunset, after_sunrise, win):
    """The unchanged hours in four parts."""
    e, r = (
        np.where(after_sunset < -720, after_sunset + 1440, after_sunset),
        after_sunrise,
    )  # after midnight: from the last sunset
    part = np.where(
        (e >= 90) & (e < 330) & ((r < -30) | (r > 90)),
        "late evening",
        np.where(
            (r >= 90) & (r < 240),
            "forenoon",
            np.where((r >= 240) & (e < -30), "midday and afternoon", "rest of the night"),
        ),
    )
    return np.where(np.asarray(win) == "unchanged", part, "")


DAY = {
    "around sunset": "from half an hour before to 1.5 hours after sunset",
    "late evening": "1.5 to 5.5 hours after sunset",
    "rest of the night": "from 5.5 hours after sunset to half an hour before sunrise",
    "around sunrise": "from half an hour before to 1.5 hours after sunrise",
    "forenoon": "1.5 to 4 hours after sunrise",
    "midday and afternoon": "from 4 hours after sunrise to half an hour before sunset",
}


def whole_day(after_sunset, after_sunrise):
    """Six parts that add up to the whole day."""
    e, r = np.where(after_sunset < -720, after_sunset + 1440, after_sunset), after_sunrise
    return np.select(
        [
            (e >= -30) & (e < 90),
            (r >= -30) & (r < 90),
            (e >= 90) & (e < 330) & ((r < -30) | (r > 90)),
            (r >= 90) & (r < 240),
            (r >= 240) & (e < -30),
        ],
        ["around sunset", "around sunrise", "late evening", "forenoon", "midday and afternoon"],
        "rest of the night",
    )
