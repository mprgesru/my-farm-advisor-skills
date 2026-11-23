# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
"""CLI for the reusable field-session dashboard workflow."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import dashboard
from .captions import build_captions, build_caveats
from .loaders import (
    InputError,
    field_paths,
    load_crop,
    load_identity,
    runtime_root,
    sentinel_manifest_path,
    sha256,
    weather_path,
)
from .ndvi import load_ndvi
from .weather import load_weather


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Render one aligned field-session dashboard from Sentinel NDVI, "
            "daily NASA POWER weather, and a CDL crop-year table."
        )
    )
    parser.add_argument("--grower", required=True, help="Grower slug in the runtime tree")
    parser.add_argument("--farm", required=True, help="Farm slug in the runtime tree")
    parser.add_argument("--field", required=True, help="Field slug in the runtime tree")
    parser.add_argument(
        "--year",
        type=int,
        help="Growing season year to render. Required unless --all-years is set.",
    )
    parser.add_argument(
        "--all-years",
        action="store_true",
        help="Render every year present in the Sentinel manifest plus a comparison sheet.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output directory. Defaults to <farm>/derived/dashboards in the runtime.",
    )
    parser.add_argument("--dpi", type=int, default=170, help="PNG resolution (default 170)")
    parser.add_argument(
        "--min-valid-fraction",
        type=float,
        default=0.5,
        help="Minimum valid field-pixel fraction for an NDVI scene (default 0.5)",
    )
    parser.add_argument(
        "--min-crop-pct",
        type=float,
        default=60.0,
        help="Minimum dominant-crop share required for a crop-year call (default 60)",
    )
    return parser


def _manifest_years(identity) -> list[int]:
    manifest = json.loads(sentinel_manifest_path(identity).read_text())
    return sorted(int(item["year"]) for item in manifest.get("years", []) if "year" in item)


def _build_manifest(identity, crop, ndvi, weather, out_png: Path, tables: dict[str, Path]) -> dict:
    inputs = {
        "boundary": identity.boundary_path,
        "weather": weather_path(identity),
        "sentinel_manifest": sentinel_manifest_path(identity),
        "cdl": crop.table_path,
    }
    for scene in ndvi.scenes:
        inputs[f"ndvi_{scene.scene_date.isoformat()}"] = scene.tif_path
    return {
        "skill": "eda-field-session-dashboard",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "field": {
            "grower": identity.grower,
            "farm": identity.farm,
            "field": identity.field,
            "display_name": identity.display_name,
            "county": identity.county,
            "state": identity.state,
            "acres": round(identity.acres, 2),
            "lat": round(identity.lat, 6),
            "lon": round(identity.lon, 6),
        },
        "year": weather.year,
        "crop": {
            "name": crop.crop_name,
            "code": crop.crop_code,
            "pct": round(crop.pct, 2),
            "runner_up": crop.runner_up,
            "runner_up_pct": round(crop.runner_up_pct, 2) if crop.runner_up_pct else None,
            "table": str(crop.table_path),
        },
        "coverage": {
            "scene_count": len(ndvi.scenes),
            "first_scene": ndvi.scenes[0].scene_date.isoformat(),
            "last_scene": ndvi.scenes[-1].scene_date.isoformat(),
            "max_scene_cloud_pct": round(ndvi.max_cloud, 3),
            "min_valid_fraction": round(ndvi.min_valid_fraction, 4),
            "coverage_months": ndvi.coverage_months,
            "missing_months": ndvi.missing_months,
            "manifest_status": ndvi.manifest_status,
            "weather_days": weather.stats.observed_days,
            "weather_expected_days": weather.stats.expected_days,
        },
        "stats": asdict(weather.stats),
        "captions": build_captions(identity, crop, ndvi, weather),
        "caveats": build_caveats(identity, crop, ndvi, weather),
        "inputs": {name: {"path": str(path), "sha256": sha256(path)} for name, path in inputs.items()},
        "outputs": {
            "dashboard_png": str(out_png),
            "tables": {name: str(path) for name, path in tables.items()},
        },
    }


def _write_tables(ndvi, weather, tables_dir: Path) -> dict[str, Path]:
    tables_dir.mkdir(parents=True, exist_ok=True)
    scene_rows = [
        {
            "scene_date": scene.scene_date.isoformat(),
            "scene_id": scene.scene_id,
            "cloud_cover_pct": scene.cloud_cover,
            "ndvi_mean": round(scene.ndvi_mean, 4),
            "ndvi_p10": round(scene.ndvi_p10, 4),
            "ndvi_p25": round(scene.ndvi_p25, 4),
            "ndvi_p75": round(scene.ndvi_p75, 4),
            "ndvi_p90": round(scene.ndvi_p90, 4),
            "valid_fraction": round(scene.valid_fraction, 4),
            "pixel_count": scene.pixel_count,
        }
        for scene in ndvi.scenes
    ]
    scene_path = tables_dir / f"{ndvi.year}_ndvi_scene_summary.csv"
    pd.DataFrame(scene_rows).to_csv(scene_path, index=False)

    stats = weather.stats
    season_row = {
        "year": stats.year,
        "season_start": stats.season_start.isoformat(),
        "season_end": stats.season_end.isoformat(),
        "precip_total_mm": round(stats.precip_total_mm, 2),
        "wettest_day": stats.wettest_day.isoformat(),
        "wettest_mm": round(stats.wettest_mm, 2),
        "heat_days_tmax_ge_30c": stats.heat_days,
        "frost_days_tmin_le_0c": stats.frost_days,
        "max_tmax_c": round(stats.max_tmax_c, 2),
        "max_tmax_date": stats.max_tmax_date.isoformat(),
        "min_tmin_c": round(stats.min_tmin_c, 2),
        "min_tmin_date": stats.min_tmin_date.isoformat(),
        "gdd_total_c_day": round(stats.gdd_total, 1),
        "gdd_50_date": stats.gdd_50_date.isoformat() if stats.gdd_50_date else None,
        "gdd_90_date": stats.gdd_90_date.isoformat() if stats.gdd_90_date else None,
    }
    season_path = tables_dir / f"{ndvi.year}_season_summary.csv"
    pd.DataFrame([season_row]).to_csv(season_path, index=False)
    return {"ndvi_scenes": scene_path, "season": season_path}


def _default_out(identity) -> Path:
    return identity.farm_root / "derived" / "dashboards"


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if not args.all_years and args.year is None:
        raise SystemExit("Provide --year or --all-years")

    try:
        runtime_root()
        identity = load_identity(args.grower, args.farm, args.field)
        out_dir = (args.out or _default_out(identity)).expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)

        years = _manifest_years(identity) if args.all_years else [int(args.year)]
        rendered: list[dict] = []
        payloads: dict[int, dict] = {}
        for year in years:
            try:
                crop = load_crop(identity, year, min_pct=args.min_crop_pct)
                ndvi = load_ndvi(identity, year, min_valid_fraction=args.min_valid_fraction)
                weather = load_weather(identity, year)
            except InputError as exc:
                print(f"[skip] {year}: {exc}", file=sys.stderr)
                continue

            png = out_dir / f"{identity.field}_{year}_session_dashboard.png"
            dashboard.render_dashboard(identity, crop, ndvi, weather, png, dpi=args.dpi)
            tables = _write_tables(ndvi, weather, out_dir)
            manifest = _build_manifest(identity, crop, ndvi, weather, png, tables)
            manifest_path = out_dir / f"{identity.field}_{year}_session_dashboard.json"
            manifest_path.write_text(json.dumps(manifest, indent=2, default=str) + "\n")
            rendered.append(manifest)
            payloads[year] = {
                "ndvi": ndvi,
                "weather": weather,
                "crop": crop,
                "caveats": manifest["caveats"],
            }
            caveat = "; ".join(manifest["caveats"]) or "none"
            print(f"[ok] {year} {crop.crop_name} {crop.pct:.1f}% -> {png} (caveats: {caveat})")

        if not rendered:
            raise InputError(f"No year could be rendered for {identity.field}")

        if args.all_years and len(payloads) >= 2:
            overview = out_dir / f"{identity.field}_all_years_overview.png"
            dashboard.render_overview(identity, payloads, overview, dpi=args.dpi)
            summary = out_dir / f"{identity.field}_all_years_summary.json"
            summary.write_text(
                json.dumps(
                    {
                        "skill": "eda-field-session-dashboard",
                        "generated_at": datetime.now(timezone.utc).isoformat(),
                        "field": identity.field,
                        "years": [
                            {
                                "year": item["year"],
                                "crop": item["crop"]["name"],
                                "crop_pct": item["crop"]["pct"],
                                "scenes": item["coverage"]["scene_count"],
                                "max_scene_cloud_pct": item["coverage"]["max_scene_cloud_pct"],
                                "min_valid_fraction": item["coverage"]["min_valid_fraction"],
                                "caveats": item["caveats"],
                            }
                            for item in sorted(rendered, key=lambda item: item["year"])
                        ],
                        "overview_png": str(overview),
                    },
                    indent=2,
                    default=str,
                )
                + "\n"
            )
            print(f"[ok] multi-year overview -> {overview}")

        print(f"Rendered {len(rendered)} dashboard(s) under {out_dir}")
        return 0
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
