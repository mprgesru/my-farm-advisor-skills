# pyright: reportMissingImports=false, reportAttributeAccessIssue=false
"""Sentinel-2 NDVI scene discovery and field-masked statistics."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask

from .loaders import (
    FieldIdentity,
    InputError,
    parse_scene_date,
    sentinel_manifest_path,
)


@dataclass(frozen=True)
class SceneStats:
    scene_date: date
    scene_id: str
    cloud_cover: float | None
    ndvi_mean: float
    ndvi_p25: float
    ndvi_p75: float
    ndvi_p10: float
    ndvi_p90: float
    valid_fraction: float
    pixel_count: int
    tif_path: Path


@dataclass(frozen=True)
class NdviSeries:
    year: int
    scenes: list[SceneStats]
    coverage_months: list[int]
    missing_months: list[int]
    manifest_status: str

    @property
    def dates(self) -> list[date]:
        return [scene.scene_date for scene in self.scenes]

    @property
    def means(self) -> list[float]:
        return [scene.ndvi_mean for scene in self.scenes]

    @property
    def max_cloud(self) -> float:
        values = [scene.cloud_cover for scene in self.scenes if scene.cloud_cover is not None]
        return max(values) if values else 0.0

    @property
    def min_valid_fraction(self) -> float:
        return min(scene.valid_fraction for scene in self.scenes)


def _manifest_year(identity: FieldIdentity, year: int) -> dict:
    path = sentinel_manifest_path(identity)
    manifest = json.loads(path.read_text())
    for item in manifest.get("years", []):
        if int(item.get("year", -1)) == year:
            return item
    raise InputError(f"Sentinel manifest has no year {year}: {path}")


def _scene_stats(identity: FieldIdentity, tif: Path, cloud: float | None) -> SceneStats:
    scene_date = parse_scene_date(tif)
    boundary = gpd.read_file(identity.boundary_path)
    with rasterio.open(tif) as src:
        geom = boundary.to_crs(src.crs).geometry.union_all()
        inside = geometry_mask(
            [geom],
            out_shape=(src.height, src.width),
            transform=src.transform,
            invert=True,
        )
        if not inside.any():
            raise InputError(f"Field boundary does not overlap NDVI scene: {tif}")
        arr = src.read(1, masked=True)
        data = np.asarray(arr.data, dtype="float64")
        mask = np.ma.getmaskarray(arr)
        valid = inside & ~mask & np.isfinite(data)
        if valid.sum() < 10:
            raise InputError(f"NDVI scene has fewer than 10 valid field pixels: {tif}")
        values = data[valid]
        p10, p25, p75, p90 = np.percentile(values, [10, 25, 75, 90])
        return SceneStats(
            scene_date=scene_date,
            scene_id=tif.parent.name,
            cloud_cover=cloud,
            ndvi_mean=float(values.mean()),
            ndvi_p25=float(p25),
            ndvi_p75=float(p75),
            ndvi_p10=float(p10),
            ndvi_p90=float(p90),
            valid_fraction=float(valid.sum() / inside.sum()),
            pixel_count=int(valid.sum()),
            tif_path=tif,
        )


def load_ndvi(identity: FieldIdentity, year: int, *, min_valid_fraction: float = 0.5) -> NdviSeries:
    entry = _manifest_year(identity, year)
    cloud_by_date: dict[str, float | None] = {}
    for scene in entry.get("scenes", []):
        cloud_by_date[str(scene.get("scene_date"))] = scene.get("cloud_cover")

    root = identity.field_root / "satellite" / "sentinel" / str(year)
    if not root.is_dir():
        raise InputError(f"Sentinel year directory not found: {root}")
    tifs = sorted(root.glob("sentinel_*/sentinel_*_ndvi.tif"))
    if not tifs:
        raise InputError(f"No Sentinel NDVI rasters found under {root}")

    scenes = [
        _scene_stats(identity, tif, cloud_by_date.get(parse_scene_date(tif).isoformat()))
        for tif in tifs
    ]
    scenes.sort(key=lambda scene: scene.scene_date)

    weak = [scene for scene in scenes if scene.valid_fraction < min_valid_fraction]
    if weak:
        names = ", ".join(
            f"{scene.scene_date.isoformat()} ({scene.valid_fraction:.0%})" for scene in weak
        )
        raise InputError(
            f"NDVI scenes below the {min_valid_fraction:.0%} field-coverage gate: {names}"
        )

    return NdviSeries(
        year=year,
        scenes=scenes,
        coverage_months=[int(month) for month in entry.get("coverage_months", [])],
        missing_months=[int(month) for month in entry.get("missing_months", [])],
        manifest_status=str(entry.get("coverage_status") or entry.get("status") or ""),
    )
