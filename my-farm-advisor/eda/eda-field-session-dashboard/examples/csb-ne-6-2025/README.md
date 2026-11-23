# Field session dashboard — csb-ne-6, 2025, Corn

A committed, reproducible run of
[`eda-field-session-dashboard`](../../GUIDE.md) for **one selected field-year**:
**field `csb-ne-6`, growing season 2025, CDL crop Corn (98.5% of field
pixels)**. The four panels share one March–November axis; the annotations and
caption are generated from the same inputs as the plotted marks.

## The skill

**`eda-field-session-dashboard`** is the Assignment 3 reusable dashboard skill.
It lives at `my-farm-advisor/eda/eda-field-session-dashboard/` and is documented
in [`GUIDE.md`](../../GUIDE.md). It reads the canonical data-pipeline runtime
and joins three layers for one field-year:

- **Sentinel-2 NDVI** — field-masked scene means with p25–p75 bands.
- **NASA POWER daily weather** — precipitation, Tmax/Tmin, cumulative GDD.
- **USDA CDL** — the crop-year label, selected from the CDL table, never
  inferred from the NDVI curve.

- **Generates:** one aligned dashboard PNG, one multi-year overview PNG, scene
  and season CSV tables, and a JSON manifest carrying captions, caveats, and
  input checksums.
- **Saves to:** `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/<grower>/farms/<farm>/derived/dashboards/`.
  The copies here are the reviewed run, committed as-is.

## Selected field-year

| Attribute | Value |
| --- | --- |
| Field | **`csb-ne-6`** |
| Location | York County, Nebraska (40.818, −97.778) |
| Area | 227.8 acres (92.2 ha) |
| Growing season | **2025** |
| CDL crop | **Corn**, 98.5% of field pixels (code 1) |
| NDVI source | Sentinel-2, 9 scenes, 2 Mar–2 Nov 2025 |
| Maximum scene cloud | 0.04% |
| Weather | NASA POWER, 365/365 days, no nulls |

### Why 2025

The selection rule is data completeness first, drama second. For this field:

| Year | Scenes | Coverage | Max cloud | Min valid | CDL crop | Decision |
| --- | ---: | --- | ---: | ---: | --- | --- |
| 2021 | 8 | missing May | 3.16% | 99.8% | Corn 98.7% | partial |
| 2022 | 9 | full | 4.44% | 100% | Soybeans 97.1% | clean, but drier and heat-heavy |
| 2023 | 7 | missing Mar–Apr | 0.34% | 100% | Corn 98.4% | late start |
| 2024 | 9 | full | 16.52% | 80.2% | Corn 96.3% | one degraded scene |
| **2025** | **9** | **full** | **0.04%** | **100%** | **Corn 98.5%** | **prototype** |

2022 is the documented fallback for a soybean year. It had the lowest
March–November precipitation (422 mm) and the most heat days (94), but the
dashboard is chosen to show a clean, complete season rather than the most
dramatic one.

## Dashboard

![csb-ne-6 2025 field session dashboard](output/csb-ne-6_2025_session_dashboard.png)

Reading the four panels at the same x-position:

- **NDVI** rose from 0.11 on 2 March to a peak of **0.65 on 2 July**, then fell
  to 0.14 by 2 November. The p25–p75 band is narrow because the field is
  homogeneous; the peak is a field-mask statistic, not an off-field bbox mean.
- **Precipitation** totalled **646 mm** over March–November. The wettest day was
  **34.5 mm on 18 May**; the 7-day mean shows the late-spring wet window.
- **Temperature** recorded **66 days at or above 30 °C** and **30 frost days**;
  the maximum Tmax was **36.9 °C on 8 August**. Shading marks the heat runs and
  frost nights.
- **Cumulative GDD** (base 10 °C, mean method, from 1 January) reached
  **2,208 °C-day**; half the season total was reached on 22 July and 90% on
  28 September.

The header repeats the identity and three coverage checks: 9/9 scenes pass the
coverage gate, 365/365 weather days, and CDL Corn 98.5%. The footer caption is
generated from the same numbers; no date or total is hand-typed.

## All years for this field

`--all-years` renders one dashboard per year plus the comparison sheet below.
Coverage caveats are kept, not smoothed away:

| Year | CDL crop | Scenes | Caveat |
| --- | --- | ---: | --- |
| 2021 | Corn 98.7% | 8 | May NDVI missing |
| 2022 | Soybeans 97.1% | 9 | none |
| 2023 | Corn 98.4% | 7 | March–April NDVI missing |
| 2024 | Corn 96.3% | 9 | 16.52% max cloud; lowest scene 80% valid |
| 2025 | Corn 98.5% | 9 | none — prototype |

![csb-ne-6 multi-year overview](output/csb-ne-6_all_years_overview.png)

## Reproduce

```bash
export DATA_PIPELINE_DATA_ROOT=$HOME/my-farm-advisor-runtime
cd my-farm-advisor/eda/eda-field-session-dashboard
PY="$DATA_PIPELINE_DATA_ROOT/data-pipeline/.venv/bin/python"

# Selected field-year
"$PY" scripts/run_field_session_dashboard.py \
  --grower ne-york-grower --farm york-demo-farm \
  --field csb-ne-6 --year 2025

# All years plus the overview
"$PY" scripts/run_field_session_dashboard.py \
  --grower ne-york-grower --farm york-demo-farm \
  --field csb-ne-6 --all-years
```

Outputs go to
`${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/ne-york-grower/farms/york-demo-farm/derived/dashboards/`.
The committed PNGs and CSV summaries here are copies of that run.

## Tables

- [`tables/2025_ndvi_scene_summary.csv`](tables/2025_ndvi_scene_summary.csv) —
  every scene date, cloud cover, mean/p10/p25/p75/p90 NDVI, valid fraction,
  and field pixel count.
- [`tables/2025_season_summary.csv`](tables/2025_season_summary.csv) — the
  precipitation, temperature-extreme, and GDD totals printed in the figure.
- The all-years run writes the same two tables per year; the copies in
  `tables/` are the 2021–2025 set.

## Data sources and limits

- Sentinel-2 L2A NDVI from the cached data-pipeline archive; the NDVI rasters
  are masked to the field boundary before statistics are computed.
- NASA POWER daily weather at the field centroid — a 0.5° grid product, not an
  on-farm station.
- USDA NASS Cropland Data Layer annual classification; the dominant class is a
  field-level label at 30 m resolution.
- GDD uses the mean method, base 10 °C, accumulated from 1 January, with no
  upper temperature cap. It is not a hybrid-specific stage model.
