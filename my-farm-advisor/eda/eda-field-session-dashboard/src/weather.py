# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
"""Daily NASA POWER weather, cumulative GDD, and season extremes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .loaders import InputError, weather_path


@dataclass(frozen=True)
class WeatherStats:
    year: int
    expected_days: int
    observed_days: int
    season_start: date
    season_end: date
    precip_total_mm: float
    wettest_day: date
    wettest_mm: float
    heat_days: int
    frost_days: int
    max_tmax_c: float
    max_tmax_date: date
    min_tmin_c: float
    min_tmin_date: date
    gdd_total: float
    gdd_50_date: date | None
    gdd_90_date: date | None


@dataclass(frozen=True)
class WeatherSeries:
    year: int
    daily: pd.DataFrame
    season: pd.DataFrame
    stats: WeatherStats


def load_weather(identity, year: int) -> WeatherSeries:
    path: Path = weather_path(identity)
    frame = pd.read_csv(path, parse_dates=["date"]).sort_values("date")
    frame["year"] = frame["date"].dt.year
    frame = frame[frame["year"] == year].copy()
    if frame.empty:
        raise InputError(f"Weather file has no rows for {year}: {path}")

    required = ["T2M_MAX", "T2M_MIN", "PRECTOTCORR"]
    missing_cols = [col for col in required if col not in frame.columns]
    if missing_cols:
        raise InputError(f"Weather file is missing columns {missing_cols}: {path}")
    if frame[required].isna().any().any():
        raise InputError(f"Weather file has nulls in {required} for {year}: {path}")

    expected_days = (date(year + 1, 1, 1) - date(year, 1, 1)).days
    observed_days = int(frame["date"].nunique())
    if observed_days < expected_days - 5:
        raise InputError(
            f"Weather record is incomplete for {year}: {observed_days}/{expected_days} days"
        )

    frame["tmean"] = (frame["T2M_MAX"] + frame["T2M_MIN"]) / 2.0
    frame["gdd_daily"] = np.clip(frame["tmean"] - 10.0, 0.0, None)
    frame["gdd_cum"] = frame["gdd_daily"].cumsum()

    season = frame[
        (frame["date"] >= pd.Timestamp(year=year, month=3, day=1))
        & (frame["date"] <= pd.Timestamp(year=year, month=11, day=30))
    ].copy()
    if season.empty:
        raise InputError(f"No March-November weather rows for {year}: {path}")

    gdd_end = float(season["gdd_cum"].iloc[-1])
    if gdd_end <= 0:
        raise InputError(f"GDD total is zero for {year}; cannot render a cumulative panel")

    def crossing(fraction: float) -> date | None:
        target = gdd_end * fraction
        hit = season[season["gdd_cum"] >= target]
        return hit["date"].iloc[0].date() if not hit.empty else None

    wettest = season.loc[season["PRECTOTCORR"].idxmax()]
    hottest = season.loc[season["T2M_MAX"].idxmax()]
    coldest = season.loc[season["T2M_MIN"].idxmin()]

    stats = WeatherStats(
        year=year,
        expected_days=expected_days,
        observed_days=observed_days,
        season_start=date(year, 3, 1),
        season_end=date(year, 11, 30),
        precip_total_mm=float(season["PRECTOTCORR"].sum()),
        wettest_day=wettest["date"].date(),
        wettest_mm=float(wettest["PRECTOTCORR"]),
        heat_days=int((season["T2M_MAX"] >= 30.0).sum()),
        frost_days=int((season["T2M_MIN"] <= 0.0).sum()),
        max_tmax_c=float(hottest["T2M_MAX"]),
        max_tmax_date=hottest["date"].date(),
        min_tmin_c=float(coldest["T2M_MIN"]),
        min_tmin_date=coldest["date"].date(),
        gdd_total=gdd_end,
        gdd_50_date=crossing(0.5),
        gdd_90_date=crossing(0.9),
    )
    return WeatherSeries(year=year, daily=frame, season=season, stats=stats)
