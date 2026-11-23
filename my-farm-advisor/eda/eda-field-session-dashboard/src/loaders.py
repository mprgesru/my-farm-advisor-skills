# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
"""Strict runtime loaders for one field-year session dashboard.

The data-pipeline runtime is the only input area. Every path is resolved
beneath ``${DATA_PIPELINE_DATA_ROOT}/data-pipeline`` and validated before a
figure is allowed to render.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import geopandas as gpd
import pandas as pd


class InputError(RuntimeError):
    """Raised when an input is missing or too incomplete to plot honestly."""


@dataclass(frozen=True)
class FieldIdentity:
    grower: str
    farm: str
    field: str
    display_name: str
    county: str
    state: str
    acres: float
    lat: float
    lon: float
    boundary_path: Path
    field_root: Path
    farm_root: Path


@dataclass(frozen=True)
class CropSelection:
    year: int
    crop_name: str
    crop_code: int
    pct: float
    runner_up: str | None
    runner_up_pct: float | None
    table_path: Path


def runtime_root() -> Path:
    raw = os.environ.get("DATA_PIPELINE_DATA_ROOT", "").strip()
    if not raw:
        raise InputError(
            "DATA_PIPELINE_DATA_ROOT is unset. Export it to the runtime root "
            "(for example: export DATA_PIPELINE_DATA_ROOT=$HOME/my-farm-advisor-runtime)."
        )
    root = Path(raw).expanduser()
    if not root.is_absolute():
        raise InputError(f"DATA_PIPELINE_DATA_ROOT must be absolute, got: {raw}")
    if not root.is_dir():
        raise InputError(f"DATA_PIPELINE_DATA_ROOT does not exist: {root}")
    return root


def field_paths(grower: str, farm: str, field: str) -> tuple[Path, Path, Path]:
    root = runtime_root() / "data-pipeline" / "growers" / grower / "farms" / farm
    field_root = root / "fields" / field
    if not field_root.is_dir():
        raise InputError(f"Field directory not found: {field_root}")
    return root, field_root, root / "derived" / "tables"


def load_identity(grower: str, farm: str, field: str) -> FieldIdentity:
    farm_root, field_root, _ = field_paths(grower, farm, field)
    boundary = field_root / "boundary" / "field_boundary.geojson"
    if not boundary.is_file():
        raise InputError(f"Field boundary not found: {boundary}")
    meta_path = field_root / "field.json"
    meta = json.loads(meta_path.read_text()) if meta_path.is_file() else {}

    gdf = gpd.read_file(boundary)
    if gdf.empty:
        raise InputError(f"Field boundary has no features: {boundary}")
    props = gdf.iloc[0].drop(labels=[gdf.geometry.name]).to_dict()
    projected = gdf.to_crs(gdf.estimate_utm_crs())
    acres = props.get("area_acres")
    if acres in (None, ""):
        acres = float(projected.area.sum() / 4046.8564224)
    centroid = projected.geometry.union_all().centroid
    centroid_wgs = gpd.GeoSeries([centroid], crs=projected.crs).to_crs(4326).iloc[0]

    return FieldIdentity(
        grower=grower,
        farm=farm,
        field=field,
        display_name=str(meta.get("display_name") or props.get("field_id") or field),
        county=str(props.get("county_name") or props.get("county") or ""),
        state=str(props.get("state") or ""),
        acres=float(acres),
        lat=float(centroid_wgs.y),
        lon=float(centroid_wgs.x),
        boundary_path=boundary,
        field_root=field_root,
        farm_root=farm_root,
    )


def cdl_table(farm_root: Path, year: int) -> Path:
    tables = farm_root / "derived" / "tables"
    candidates = [
        path
        for path in sorted(tables.glob(f"*_{year}_cdl.csv"))
        if "composition" not in path.name
    ]
    if not candidates:
        candidates = sorted(tables.glob("*_full_composition.csv"))
    if not candidates:
        raise InputError(f"No CDL table for {year} under {tables}")
    farm_token = farm_root.name.replace("-", "_")
    preferred = [path for path in candidates if farm_token in path.name]
    return (preferred or candidates)[0]


def load_crop(identity: FieldIdentity, year: int, *, min_pct: float = 60.0) -> CropSelection:
    table = cdl_table(identity.farm_root, year)
    rows: list[dict[str, str]] = []
    with table.open(newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            row_year = str(row.get("year") or "").strip()
            if row.get("field_id") == identity.field and row_year in ("", str(year)):
                rows.append(row)
    if not rows:
        raise InputError(f"CDL table has no row for {identity.field} in {year}: {table}")
    rows.sort(key=lambda row: float(row["pct"]), reverse=True)
    top = rows[0]
    pct = float(top["pct"])
    if pct < min_pct:
        raise InputError(
            f"CDL crop is ambiguous for {identity.field} {year}: top class "
            f"{top['crop_name']} is only {pct:.1f}% of field pixels"
        )
    runner = rows[1] if len(rows) > 1 else None
    return CropSelection(
        year=year,
        crop_name=str(top["crop_name"]),
        crop_code=int(top["crop_code"]),
        pct=pct,
        runner_up=str(runner["crop_name"]) if runner else None,
        runner_up_pct=float(runner["pct"]) if runner else None,
        table_path=table,
    )


def weather_path(identity: FieldIdentity) -> Path:
    path = identity.field_root / "weather" / "daily_weather.csv"
    if not path.is_file():
        raise InputError(f"Daily weather not found: {path}")
    return path


def sentinel_manifest_path(identity: FieldIdentity) -> Path:
    path = identity.field_root / "satellite" / "sentinel" / "manifest.json"
    if not path.is_file():
        raise InputError(f"Sentinel manifest not found: {path}")
    return path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_scene_date(path: Path) -> date:
    token = path.parent.name
    try:
        return datetime.strptime(token.split("_")[1], "%Y%m%d").date()
    except (IndexError, ValueError) as exc:
        raise InputError(f"Cannot parse Sentinel scene date from {token}") from exc
