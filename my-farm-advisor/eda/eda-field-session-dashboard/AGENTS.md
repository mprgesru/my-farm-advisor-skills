# Local Instructions

## Purpose

This folder owns the **field-session dashboard** workflow: one aligned
four-panel PNG for one field and one growing season, built from Sentinel NDVI,
daily NASA POWER weather, and a CDL crop-year table. Interpretation lives in
computed annotations and a short generated caption, not a long essay.

## Safe edit scope

Edits should stay in this folder and its children unless the user explicitly
asks for a broader skill change. Do not change parent `SKILL.md`, sibling EDA
workflows, or root policy from a subskill task unless explicitly requested.

## Layout

```
eda-field-session-dashboard/
  GUIDE.md                        # workflow, selection rules, panel contract
  AGENTS.md                       # this file
  scripts/run_field_session_dashboard.py
  src/
    loaders.py                    # runtime paths, identity, CDL crop selection
    ndvi.py                       # scene discovery + field-masked statistics
    weather.py                    # daily series, GDD, extremes
    captions.py                   # deterministic captions and caveats
    dashboard.py                  # four-panel layout + multi-year overview
    style.py                      # palette, typography, save helpers
    cli.py                        # arguments, tables, manifests
  examples/csb-ne-6-2025/
    README.md                     # selected field, year, CDL crop, rationale
    output/                       # reviewed dashboard + overview PNGs
    tables/                       # committed scene/season summaries
```

Do **not** add a nested `SKILL.md` or a top-level Skill heading here; the EDA
index routes to `GUIDE.md`.

## Read nearby docs first

Read `GUIDE.md` first. For routing context, read `../INDEX.md` and
`../../SKILL.md`. For the data-pipeline contract, read
`../../data-pipeline/README.md` and `../../data-pipeline/AGENTS.md`.

## Data contract

- Read only canonical runtime paths under
  `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/<grower>/farms/<farm>/`.
- Sentinel is the only satellite source for NDVI; CDL is the only crop-year
  source. Never infer a crop from an NDVI curve.
- Weather is NASA POWER at the field centroid, not a station observation.
- NDVI statistics are computed after masking to the field boundary. Do not use
  the unmasked bbox mean; off-field vegetation dilutes it.
- The workflow must fail closed on missing weather days, missing scenes, a
  below-gate scene, or an ambiguous CDL crop. Do not silently render a blank
  panel.

## Local validation

```bash
export DATA_PIPELINE_DATA_ROOT=$HOME/my-farm-advisor-runtime
cd my-farm-advisor/eda/eda-field-session-dashboard
"$DATA_PIPELINE_DATA_ROOT/data-pipeline/.venv/bin/python" \
  scripts/run_field_session_dashboard.py \
  --grower ne-york-grower --farm york-demo-farm \
  --field csb-ne-6 --year 2025
```

Then run `./scripts/validate.sh` from the repository root.

## Figure review gate

Every committed PNG is a gallery figure under `examples/**/output/` and must
pass the five-point review in `../../../CONTRIBUTING.md` before commit:

1. no empty or under-covered panels;
2. shared time axis actually aligned across all four panels;
3. field-masked NDVI, no off-field halo presented as field data;
4. units and color semantics stated (NDVI unitless, mm/day, °C, °C-day);
5. legible labels at README size and numbers matching the tables.

Record the verdict in the commit message.

## Local-delta-only reminder

This nested AGENTS.md only records instructions that differ from the parent or
root files. Do not duplicate root-wide asset, vendor, or validation policy here
except this pointer to `../../../AGENTS.md`.
