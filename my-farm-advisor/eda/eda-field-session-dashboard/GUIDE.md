---
name: eda-field-session-dashboard
description: Build one aligned, reusable field-session dashboard from Sentinel-2 NDVI, daily NASA POWER weather, and a CDL crop-year table — four stacked panels on a shared time axis, with generated annotations and captions.
version: 1.0.0
author: mprgesru
tags: [eda, dashboard, ndvi, sentinel-2, weather, gdd, cdl, matplotlib, field]
---

# Workflow: eda-field-session-dashboard

## Description

Build a single static PNG that answers what happened in **one field in one
growing season**:

1. **NDVI** — how the canopy developed (Sentinel-2 field-masked scene means).
2. **Precipitation** — when water arrived (daily NASA POWER totals).
3. **Temperature and extremes** — heat and frost exposure (daily Tmax/Tmin).
4. **Cumulative GDD** — how heat accumulated through the season.

The four panels share one March–November time axis, so a rain event, a heat
run, and an NDVI step can be read at the same x-position. Interpretation lives
in plot annotations and a short generated caption, not a long essay. Every
number in the header, annotations, caption, tables, and manifest is recomputed
from the same loaded inputs.

The prototype for this workflow is **`csb-ne-6`, 2025, Corn** in York County,
Nebraska. See [`examples/csb-ne-6-2025/`](examples/csb-ne-6-2025/README.md).

## When to use this workflow

- You have one field boundary and want a season-level view, not a scene browser.
- You need NDVI, weather, and the CDL crop label in one aligned image.
- You want a reusable script that can render every year for the same field.
- You want captions and annotations that survive review because they are
  generated from the plotted values.

Do **not** use it for multi-field comparison, yield prediction, soil analysis,
or management prescriptions. Those are separate workflows.

## Prerequisites

Run with the data-pipeline virtual environment:

```bash
export DATA_PIPELINE_DATA_ROOT=$HOME/my-farm-advisor-runtime
PY="$DATA_PIPELINE_DATA_ROOT/data-pipeline/.venv/bin/python"
```

Required runtime inputs for one field-year:

```text
${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/<grower>/farms/<farm>/
  fields/<field>/
    field.json
    boundary/field_boundary.geojson
    weather/daily_weather.csv
    satellite/sentinel/manifest.json
    satellite/sentinel/<year>/sentinel_<YYYYMMDD>/sentinel_<YYYYMMDD>_ndvi.tif
  derived/tables/<farm>_<year>_cdl.csv
```

- **Sentinel** is the recommended NDVI source and is the only satellite source
  this workflow reads.
- **CDL** is the required crop-year source. The crop is selected from the CDL
  table for the requested field-year, never inferred from NDVI.
- Daily weather must cover the calendar year (at least 360 of 365/366 days).

## Quick start

```bash
cd my-farm-advisor/eda/eda-field-session-dashboard

# One selected field-year
"$PY" scripts/run_field_session_dashboard.py \
  --grower ne-york-grower --farm york-demo-farm \
  --field csb-ne-6 --year 2025

# Every year for the same field plus a comparison sheet
"$PY" scripts/run_field_session_dashboard.py \
  --grower ne-york-grower --farm york-demo-farm \
  --field csb-ne-6 --all-years
```

Default output is `<farm>/derived/dashboards/` under the runtime. Use `--out`
to write elsewhere. The committed example is a reviewed copy, not the runtime
working directory.

## Choosing the prototype field-year

Choose for **data completeness first**, not for the most dramatic anomaly.
The loader enforces these gates; the operator still chooses among clean years.

| Check | Gate |
| --- | --- |
| Sentinel scenes | At least one per month, ideally Mar–Nov; every scene ≥50% valid field pixels (default) |
| Cloud | Lowest maximum scene cloud among otherwise complete years |
| Weather | ≥360 daily rows, no nulls in Tmax/Tmin/precipitation |
| CDL | Dominant crop ≥60% of field pixels (default) |
| Boundary | Present and overlapping every NDVI scene |

For `csb-ne-6`, the candidates were:

| Year | Scenes | Coverage | Max cloud | Min valid | CDL crop | Decision |
| --- | ---: | --- | ---: | ---: | --- | --- |
| 2021 | 8 | missing May | 3.16% | 99.8% | Corn 98.7% | partial |
| 2022 | 9 | full | 4.44% | 100% | Soybeans 97.1% | clean alternative, but drier and more heat-heavy |
| 2023 | 7 | missing Mar–Apr | 0.34% | 100% | Corn 98.4% | late start |
| 2024 | 9 | full | 16.52% | 80.2% | Corn 96.3% | one degraded scene |
| **2025** | **9** | **full** | **0.04%** | **100%** | **Corn 98.5%** | **prototype** |

The selected prototype is therefore `csb-ne-6` / 2025 / Corn. 2022 is the
documented fallback if a soybean year is wanted; it is deliberately not chosen
just because it had the lowest rainfall and most heat days.

## Panel contract

| Panel | Data | Marks | Annotations |
| --- | --- | --- | --- |
| NDVI | Field-masked mean and p25–p75 per Sentinel scene | Line + scene dots + band | First/last values, peak date and value |
| Precipitation | Daily `PRECTOTCORR` | Bars + 7-day mean | Season total, wettest day |
| Temperature | Daily `T2M_MAX`, `T2M_MIN`, mean | Tmax/Tmin lines with band, Tmean line, heat/frost shading | Heat-day count, frost-day count, maximum Tmax |
| Cumulative GDD | `max(0, (Tmax+Tmin)/2 − 10)` accumulated from 1 Jan | One curve | Season total, dates at 50% and 90% |

Rules:

- **Shared time axis** — all four panels use the same March–November x-limits
  and month ticks; only the bottom panel labels the months.
- **No invented data** — NDVI is plotted only at scene dates; the line is a
  guide between observations, not an interpolation product.
- **No unsourced stage claims** — GDD is labelled base 10 °C, mean method,
  accumulated from 1 January, with no upper temperature cap. Hybrid-specific
  stage thresholds are out of scope unless a source is supplied.
- **Annotations are computed** — no hand-typed dates or totals.

## Outputs

For one field-year, the workflow writes:

```text
<out>/
  <field>_<year>_session_dashboard.png
  <field>_<year>_session_dashboard.json
  <year>_ndvi_scene_summary.csv
  <year>_season_summary.csv
```

With `--all-years` it also writes:

```text
<out>/
  <field>_<all-year>_session_dashboard.png   # one per year
  <field>_all_years_overview.png             # NDVI + GDD small multiples
  <field>_all_years_summary.json             # crop, coverage, caveats per year
```

The manifest carries the field identity, CDL crop and purity, scene dates,
cloud cover, valid-field fraction, weather statistics, captions, caveats, and
SHA-256 fingerprints of every input. Runtime paths are absolute in the live
manifest; committed examples should copy only the PNG and CSV tables, because
the skill tree forbids absolute machine paths.

## Validation

The workflow fails closed instead of drawing an empty or misleading panel:

- fewer than 360 weather days, or nulls in Tmax/Tmin/precipitation;
- no Sentinel NDVI rasters for the year;
- a scene below the valid-field-fraction gate;
- no CDL row for the field-year, or a dominant crop below 60%;
- no boundary overlap with a scene.

`--min-valid-fraction` and `--min-crop-pct` expose the gates. `--all-years`
records a caveat and still renders a year that is usable but incomplete; years
that fail the hard gates are skipped with a message.

Before committing a figure, run the repository five-point review in
[`../../../CONTRIBUTING.md`](../../../CONTRIBUTING.md): no empty panels, aligned
shared axis, legible labels, consistent units, and numbers matching the source.

## Limitations

- Weather is NASA POWER at the field centroid, not an on-farm station.
- CDL is a 30 m annual classification; the dominant class is a field-level
  label, not a per-pixel prescription.
- Sentinel scenes can miss a month even when the manifest says "complete";
  the manifest's `coverage_months` and `missing_months` drive the caveat text.
- The dashboard is a presentation of cached runtime layers; it does not fetch
  new imagery or weather.
