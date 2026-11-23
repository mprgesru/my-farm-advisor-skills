# pyright: reportMissingImports=false
"""Deterministic captions and caveats generated from the plotted numbers."""

from __future__ import annotations

from datetime import date

from .loaders import CropSelection, FieldIdentity
from .ndvi import NdviSeries
from .weather import WeatherSeries


def short_date(value: date) -> str:
    return f"{value.day} {value.strftime('%b')}"


def build_captions(
    identity: FieldIdentity,
    crop: CropSelection,
    ndvi: NdviSeries,
    weather: WeatherSeries,
) -> list[str]:
    first = ndvi.scenes[0]
    last = ndvi.scenes[-1]
    peak = max(ndvi.scenes, key=lambda scene: scene.ndvi_mean)
    stats = weather.stats
    half = short_date(stats.gdd_50_date) if stats.gdd_50_date else "not reached"

    return [
        (
            f"Sentinel-2 supplied {len(ndvi.scenes)} scenes from {short_date(first.scene_date)} "
            f"to {short_date(last.scene_date)}; the maximum scene cloud was "
            f"{ndvi.max_cloud:.2f}% and every scene passed the field-coverage gate. "
            f"Field-mean NDVI moved from {first.ndvi_mean:.2f} to a peak of "
            f"{peak.ndvi_mean:.2f} on {short_date(peak.scene_date)} and back to "
            f"{last.ndvi_mean:.2f} by {short_date(last.scene_date)}."
        ),
        (
            f"The March-November window recorded {stats.precip_total_mm:.0f} mm of "
            f"precipitation (wettest day {stats.wettest_mm:.1f} mm on "
            f"{short_date(stats.wettest_day)}), {stats.heat_days} days at or above "
            f"30 °C and {stats.frost_days} frost days. Cumulative GDD (base 10 °C, "
            f"mean method) reached {stats.gdd_total:.0f} °C-day; half the season total "
            f"was reached by {half}."
        ),
        (
            f"CDL identifies the {crop.year} crop as {crop.crop_name} on {crop.pct:.1f}% of "
            f"field pixels, so the season is interpreted as a {crop.crop_name.lower()} "
            f"field-year rather than a generic vegetation curve."
        ),
    ]


def build_caveats(
    identity: FieldIdentity,
    crop: CropSelection,
    ndvi: NdviSeries,
    weather: WeatherSeries,
) -> list[str]:
    caveats: list[str] = []
    if ndvi.missing_months:
        months = ", ".join(date(2000, month, 1).strftime("%b") for month in ndvi.missing_months)
        caveats.append(f"Sentinel coverage is missing {months}.")
    if ndvi.max_cloud > 5.0:
        caveats.append(f"Maximum scene cloud is {ndvi.max_cloud:.2f}%.")
    if ndvi.min_valid_fraction < 0.95:
        caveats.append(
            f"Lowest field-coverage scene is {ndvi.min_valid_fraction:.0%} valid."
        )
    if weather.stats.observed_days < weather.stats.expected_days:
        caveats.append(
            f"Weather record covers {weather.stats.observed_days}/"
            f"{weather.stats.expected_days} days."
        )
    if crop.runner_up and (crop.runner_up_pct or 0.0) >= 5.0:
        caveats.append(
            f"CDL includes {crop.runner_up_pct:.1f}% {crop.runner_up} alongside "
            f"{crop.crop_name}."
        )
    return caveats
