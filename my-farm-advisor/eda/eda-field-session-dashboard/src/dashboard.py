# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
"""Render the four-panel, shared-time-axis field session dashboard."""

from __future__ import annotations

import textwrap
from datetime import date, datetime, time, timedelta
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import style
from .captions import build_captions, build_caveats, short_date
from .loaders import CropSelection, FieldIdentity
from .ndvi import NdviSeries
from .weather import WeatherSeries


def _dt(value: date) -> datetime:
    return datetime.combine(value, time.min)


def _spans(dates: list[date], mask: list[bool]) -> list[tuple[date, date]]:
    spans: list[tuple[date, date]] = []
    start: date | None = None
    previous: date | None = None
    for day, active in zip(dates, mask):
        if active and start is None:
            start = day
        if not active and start is not None and previous is not None:
            spans.append((start, previous))
            start = None
        previous = day
    if start is not None and previous is not None:
        spans.append((start, previous))
    return spans


def _panel_heading(ax, title: str, stat: str) -> None:
    ax.text(
        0.0,
        1.03,
        title,
        transform=ax.transAxes,
        fontsize=style.PANEL_TITLE,
        fontweight="bold",
        va="bottom",
        color=style.INK,
    )
    ax.text(
        1.0,
        1.03,
        stat,
        transform=ax.transAxes,
        fontsize=style.PANEL_STAT,
        va="bottom",
        ha="right",
        color=style.MUTED,
    )


def render_dashboard(
    identity: FieldIdentity,
    crop: CropSelection,
    ndvi: NdviSeries,
    weather: WeatherSeries,
    out: Path,
    *,
    dpi: int = 170,
) -> Path:
    style.apply_rc()
    stats = weather.stats
    year = weather.year

    fig = plt.figure(figsize=(13.4, 15.2))
    grid = fig.add_gridspec(
        4,
        1,
        height_ratios=[2.5, 1.3, 1.5, 1.5],
        left=0.085,
        right=0.975,
        top=0.835,
        bottom=0.175,
        hspace=0.18,
    )
    ax_ndvi = fig.add_subplot(grid[0])
    ax_rain = fig.add_subplot(grid[1], sharex=ax_ndvi)
    ax_temp = fig.add_subplot(grid[2], sharex=ax_ndvi)
    ax_gdd = fig.add_subplot(grid[3], sharex=ax_ndvi)

    scene_dates = [_dt(day) for day in ndvi.dates]
    means = np.array(ndvi.means)
    p25 = np.array([scene.ndvi_p25 for scene in ndvi.scenes])
    p75 = np.array([scene.ndvi_p75 for scene in ndvi.scenes])

    # --- NDVI ---------------------------------------------------------------
    ax_ndvi.fill_between(
        scene_dates,
        p25,
        p75,
        color=style.NDVI_FILL,
        alpha=0.55,
        linewidth=0,
        label="p25-p75",
    )
    ax_ndvi.plot(
        scene_dates,
        means,
        color=style.NDVI,
        linewidth=2.2,
        marker="o",
        markersize=5.2,
        markerfacecolor="white",
        markeredgewidth=1.4,
        label="field mean",
    )
    peak = max(ndvi.scenes, key=lambda scene: scene.ndvi_mean)
    ax_ndvi.scatter(
        [_dt(peak.scene_date)],
        [peak.ndvi_mean],
        s=110,
        marker="*",
        color=style.ACCENT,
        zorder=5,
        label="season peak",
    )
    ax_ndvi.annotate(
        f"peak {peak.ndvi_mean:.2f}\n{short_date(peak.scene_date)}",
        xy=(_dt(peak.scene_date), peak.ndvi_mean),
        xytext=(10, 18),
        textcoords="offset points",
        fontsize=9.5,
        color=style.INK,
        arrowprops=dict(arrowstyle="-", color=style.MUTED, linewidth=0.8),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=style.GRID),
    )
    first, last = ndvi.scenes[0], ndvi.scenes[-1]
    ax_ndvi.annotate(
        f"{first.ndvi_mean:.2f}\n{short_date(first.scene_date)}",
        xy=(_dt(first.scene_date), first.ndvi_mean),
        xytext=(8, 12),
        textcoords="offset points",
        fontsize=9,
        color=style.MUTED,
    )
    ax_ndvi.annotate(
        f"{last.ndvi_mean:.2f}\n{short_date(last.scene_date)}",
        xy=(_dt(last.scene_date), last.ndvi_mean),
        xytext=(-8, 12),
        textcoords="offset points",
        fontsize=9,
        color=style.MUTED,
        ha="right",
    )
    upper = max(0.9, float(np.nanmax(p75)) + 0.08)
    ax_ndvi.set_ylim(0.0, upper)
    ax_ndvi.legend(loc="lower right", ncol=3, fontsize=8.8, handlelength=1.6)
    style.style_panel(ax_ndvi, ylabel="NDVI")
    _panel_heading(
        ax_ndvi,
        "NDVI - Sentinel-2 field mean with p25-p75 band",
        f"{len(ndvi.scenes)} scenes | max cloud {ndvi.max_cloud:.2f}%",
    )

    # --- Precipitation ------------------------------------------------------
    rain_dates = weather.season["date"].dt.date.tolist()
    rain_values = weather.season["PRECTOTCORR"].to_numpy()
    ax_rain.bar(
        [_dt(day) for day in rain_dates],
        rain_values,
        width=0.85,
        color=style.RAIN,
        alpha=0.82,
        linewidth=0,
        label="daily total",
    )
    rolling = weather.season["PRECTOTCORR"].rolling(7, min_periods=3).mean()
    ax_rain.plot(
        [_dt(day) for day in rain_dates],
        rolling,
        color=style.RAIN_DARK,
        linewidth=1.2,
        label="7-day mean",
    )
    ax_rain.annotate(
        f"wettest {stats.wettest_mm:.1f} mm\n{short_date(stats.wettest_day)}",
        xy=(_dt(stats.wettest_day), stats.wettest_mm),
        xytext=(10, 14),
        textcoords="offset points",
        fontsize=9,
        color=style.INK,
        arrowprops=dict(arrowstyle="-", color=style.MUTED, linewidth=0.8),
    )
    ax_rain.set_ylim(0, max(5.0, float(np.nanmax(rain_values)) * 1.28))
    ax_rain.legend(loc="upper right", ncol=2, fontsize=8.8)
    style.style_panel(ax_rain, ylabel="mm day$^{-1}$")
    _panel_heading(
        ax_rain,
        "Precipitation - daily total and 7-day mean",
        f"Mar-Nov total {stats.precip_total_mm:.0f} mm",
    )

    # --- Temperature and extremes ------------------------------------------
    temp_dates = weather.season["date"].dt.date.tolist()
    tmax = weather.season["T2M_MAX"].to_numpy()
    tmin = weather.season["T2M_MIN"].to_numpy()
    tmean = weather.season["tmean"].to_numpy()
    heat_mask = (tmax >= 30.0).tolist()
    frost_mask = (tmin <= 0.0).tolist()
    for start, end in _spans(temp_dates, heat_mask):
        ax_temp.axvspan(
            _dt(start),
            _dt(end) + timedelta(days=1),
            color=style.HEAT,
            alpha=0.07,
            linewidth=0,
        )
    for start, end in _spans(temp_dates, frost_mask):
        ax_temp.axvspan(
            _dt(start),
            _dt(end) + timedelta(days=1),
            color=style.FROST,
            alpha=0.07,
            linewidth=0,
        )
    ax_temp.fill_between(
        [_dt(day) for day in temp_dates],
        tmin,
        tmax,
        color="#b0b8b2",
        alpha=0.35,
        linewidth=0,
        label="Tmin-Tmax",
    )
    ax_temp.plot([_dt(day) for day in temp_dates], tmax, color=style.TMAX, linewidth=1.0, label="Tmax")
    ax_temp.plot([_dt(day) for day in temp_dates], tmin, color=style.TMIN, linewidth=1.0, label="Tmin")
    ax_temp.plot([_dt(day) for day in temp_dates], tmean, color=style.TMEAN, linewidth=1.6, label="Tmean")
    ax_temp.annotate(
        f"max {stats.max_tmax_c:.1f} °C\n{short_date(stats.max_tmax_date)}",
        xy=(_dt(stats.max_tmax_date), stats.max_tmax_c),
        xytext=(10, 10),
        textcoords="offset points",
        fontsize=9,
        color=style.INK,
        arrowprops=dict(arrowstyle="-", color=style.MUTED, linewidth=0.8),
    )
    ax_temp.set_ylim(float(np.nanmin(tmin)) - 2.5, float(np.nanmax(tmax)) + 3.0)
    ax_temp.legend(loc="lower left", ncol=4, fontsize=8.5, handlelength=1.4, frameon=True, facecolor="white", framealpha=0.85)
    style.style_panel(ax_temp, ylabel="°C")
    _panel_heading(
        ax_temp,
        "Temperature - daily Tmax, Tmean, Tmin with heat and frost shading",
        f"{stats.heat_days} d ≥30 °C | {stats.frost_days} frost d",
    )

    # --- Cumulative GDD -----------------------------------------------------
    gdd_dates = [_dt(day) for day in weather.season["date"].dt.date.tolist()]
    gdd_values = weather.season["gdd_cum"].to_numpy()
    ax_gdd.plot(gdd_dates, gdd_values, color=style.GDD, linewidth=2.2)
    ax_gdd.fill_between(gdd_dates, 0, gdd_values, color=style.GDD, alpha=0.12, linewidth=0)
    for fraction, label in ((0.5, "50%"), (0.9, "90%")):
        hit = weather.season[weather.season["gdd_cum"] >= stats.gdd_total * fraction]
        if hit.empty:
            continue
        when = hit["date"].iloc[0].date()
        ax_gdd.axvline(_dt(when), color=style.GDD, linestyle=":", linewidth=1.0, alpha=0.7)
        ax_gdd.annotate(
            f"{label}\n{short_date(when)}",
            xy=(_dt(when), stats.gdd_total * fraction),
            xytext=(6, 6),
            textcoords="offset points",
            fontsize=8.5,
            color=style.GDD,
        )
    ax_gdd.annotate(
        f"{stats.gdd_total:,.0f} °C-day",
        xy=(gdd_dates[-1], gdd_values[-1]),
        xytext=(-8, 10),
        textcoords="offset points",
        ha="right",
        fontsize=9.5,
        color=style.GDD,
        fontweight="bold",
    )
    ax_gdd.set_ylim(0, stats.gdd_total * 1.12)
    style.style_panel(ax_gdd, show_xlabels=True, ylabel="°C-day")
    _panel_heading(
        ax_gdd,
        "Cumulative GDD - base 10 °C, mean method",
        f"season total {stats.gdd_total:,.0f} °C-day",
    )

    # --- Shared time axis ---------------------------------------------------
    start = _dt(date(year, 3, 1))
    end = _dt(date(year, 12, 1))
    for ax in (ax_ndvi, ax_rain, ax_temp, ax_gdd):
        ax.set_xlim(start, end)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax_gdd.set_xlabel(f"{year} field session (month)", fontsize=style.AXIS_LABEL, color=style.MUTED)

    # --- Header -------------------------------------------------------------
    fig.text(
        0.085,
        0.974,
        "FIELD SESSION DASHBOARD",
        fontsize=21,
        fontweight="bold",
        color=style.INK,
        va="top",
    )
    fig.text(
        0.975,
        0.972,
        "My Farm Advisor | eda-field-session-dashboard",
        fontsize=9,
        color=style.MUTED,
        ha="right",
        va="top",
    )
    fig.text(
        0.085,
        0.943,
        f"{identity.display_name} | {identity.county} County, {identity.state} | "
        f"{identity.acres:,.1f} ac | {year} | CDL crop: {crop.crop_name} ({crop.pct:.1f}%)",
        fontsize=12.5,
        color=style.INK,
        va="top",
    )
    fig.text(
        0.085,
        0.921,
        f"{len(ndvi.scenes)} Sentinel-2 scenes | {short_date(first.scene_date)}-"
        f"{short_date(last.scene_date)} {year} | max scene cloud {ndvi.max_cloud:.2f}% | "
        f"weather {stats.observed_days}/{stats.expected_days} days",
        fontsize=10.2,
        color=style.MUTED,
        va="top",
    )
    chips = [
        (f"{len(ndvi.scenes)}/{len(ndvi.scenes)} scenes pass coverage", "#e8f5e9", "#2f7d32"),
        (f"weather {stats.observed_days}/{stats.expected_days} days", "#e3f2fd", "#1f6fa8"),
        (f"CDL {crop.crop_name} {crop.pct:.1f}%", "#fff8e1", "#b9770e"),
    ]
    x = 0.085
    for label, face, edge in chips:
        fig.text(
            x,
            0.893,
            label,
            fontsize=9,
            color=edge,
            va="center",
            bbox=dict(boxstyle="round,pad=0.35", fc=face, ec=edge, linewidth=0.7, alpha=0.95),
        )
        x += 0.018 + len(label) * 0.0062

    # --- Footer -------------------------------------------------------------
    captions = build_captions(identity, crop, ndvi, weather)
    caveats = build_caveats(identity, crop, ndvi, weather)
    caption_text = "\n\n".join(captions)
    if caveats:
        caption_text += "\n\nCaveats: " + " ".join(caveats)
    wrapped = textwrap.fill(caption_text, width=132)
    fig.text(
        0.085,
        0.120,
        wrapped,
        fontsize=style.CAPTION,
        color=style.INK,
        va="top",
        linespacing=1.42,
    )
    fig.text(
        0.085,
        0.018,
        "Sources: Sentinel-2 L2A NDVI (field-masked), NASA POWER daily weather, USDA NASS CDL. "
        "GDD = max(0, (Tmax+Tmin)/2 - 10), accumulated from 1 Jan; no upper temperature cap. "
        "All numbers are recomputed from the runtime files listed in the manifest.",
        fontsize=style.PROVENANCE,
        color=style.MUTED,
        va="bottom",
    )

    return style.save_figure(fig, out, dpi=dpi)


def render_overview(
    identity: FieldIdentity,
    years: dict[int, dict],
    out: Path,
    *,
    dpi: int = 170,
) -> Path:
    """Small-multiple comparison of every available year for one field."""

    style.apply_rc()
    fig, (ax_ndvi, ax_gdd) = plt.subplots(
        2,
        1,
        figsize=(11.5, 8.2),
        sharex=True,
        gridspec_kw={"height_ratios": [1.2, 1.0]},
    )
    colors = plt.get_cmap("tab10")(np.linspace(0, 1, max(3, len(years))))
    month_ticks = [60, 91, 121, 152, 182, 213, 244, 274, 305, 335]
    month_labels = ["Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    for color, (year, payload) in zip(colors, sorted(years.items())):
        ndvi: NdviSeries = payload["ndvi"]
        weather: WeatherSeries = payload["weather"]
        crop: CropSelection = payload["crop"]
        label = f"{year} {crop.crop_name}"
        if payload["caveats"]:
            label += " *"
        width = 2.6 if year == max(years) else 1.6
        x_ndvi = [day.timetuple().tm_yday for day in ndvi.dates]
        ax_ndvi.plot(
            x_ndvi,
            ndvi.means,
            color=color,
            linewidth=width,
            marker="o",
            markersize=4.0,
            label=label,
        )
        season = weather.season
        x_gdd = season["date"].dt.day_of_year.to_numpy()
        ax_gdd.plot(x_gdd, season["gdd_cum"].to_numpy(), color=color, linewidth=width)

    ax_ndvi.set_ylabel("NDVI", fontsize=style.AXIS_LABEL, color=style.MUTED)
    ax_ndvi.set_title(
        "Field-mean NDVI by year - line weight marks the 2025 prototype",
        loc="left",
        fontsize=style.PANEL_TITLE,
        fontweight="bold",
    )
    ax_ndvi.legend(loc="upper left", fontsize=8.5, ncol=2, title="Year + CDL crop")
    ax_ndvi.set_ylim(0.0, max(0.9, max(max(payload["ndvi"].means) for payload in years.values()) + 0.08))
    ax_ndvi.grid(axis="both", color=style.GRID, linewidth=0.6, alpha=0.8)

    ax_gdd.set_ylabel("Cumulative GDD (°C-day)", fontsize=style.AXIS_LABEL, color=style.MUTED)
    ax_gdd.set_title(
        "Cumulative GDD (base 10 °C, mean method) by year",
        loc="left",
        fontsize=style.PANEL_TITLE,
        fontweight="bold",
    )
    ax_gdd.set_xlim(55, 340)
    ax_gdd.set_xticks(month_ticks)
    ax_gdd.set_xticklabels(month_labels)
    ax_gdd.set_xlabel("Month (shared field-session axis)", fontsize=style.AXIS_LABEL, color=style.MUTED)
    ax_gdd.grid(axis="both", color=style.GRID, linewidth=0.6, alpha=0.8)

    for ax in (ax_ndvi, ax_gdd):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=style.TICK, colors=style.MUTED)

    fig.suptitle(
        f"{identity.display_name} - multi-year field session overview",
        x=0.012,
        ha="left",
        fontsize=18,
        fontweight="bold",
        color=style.INK,
    )
    fig.text(
        0.012,
        0.925,
        f"{identity.county} County, {identity.state} | {identity.acres:,.1f} ac | "
        "one curve per year, CDL crop named in the legend; * = coverage caveat",
        fontsize=10,
        color=style.MUTED,
        ha="left",
    )
    fig.text(
        0.012,
        0.012,
        "NDVI is the field-masked Sentinel-2 scene mean; GDD is accumulated from 1 Jan. "
        "Coverage caveats are recorded in the per-year manifests.",
        fontsize=8.5,
        color=style.MUTED,
        ha="left",
    )
    fig.subplots_adjust(left=0.085, right=0.98, top=0.89, bottom=0.10, hspace=0.22)
    return style.save_figure(fig, out, dpi=dpi)
