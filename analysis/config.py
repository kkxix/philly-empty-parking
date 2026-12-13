"""Shared settings for the analysis scripts.

Every script in this folder reads the model outputs from the project folder, does one piece of
analysis, and writes small, web-ready files into ../src/data/, which the report pages draw.
"""
import os
from pathlib import Path

from shapely.geometry import MultiPolygon
from shapely.geometry.polygon import orient

# rasterio and pyproj can disagree about which PROJ database to use when a conda env sets these
# variables (see parkseg_utils.py). Dropping them lets each library use its own copy.
for var in ("PROJ_DATA", "PROJ_LIB", "GDAL_DATA"):
    os.environ.pop(var, None)

PROJECT = Path(__file__).resolve().parents[2]          # final_project/
REPORT_DATA = PROJECT / "report" / "src" / "data"      # what the web pages read
REPORT_DATA.mkdir(parents=True, exist_ok=True)

# Model outputs downloaded from Kaggle
LOTS_FILE = PROJECT / "full-citywide-results" / "results" / "parking_2022.gpkg"
DISTRICT_TABLE = PROJECT / "full-citywide-results" / "results" / "parking_by_district_2022.csv"
VEHICLE_DIR = PROJECT / "full-occupancy-results"
FINETUNE_DIR = PROJECT / "finetune-results"
VALIDATION_DIR = PROJECT / "parkseg-validation"

# Every year we have vehicle detections for. Adding vehicles_2024.gpkg and vehicles_2025.gpkg to
# VEHICLE_DIR and re-running the scripts updates every number in the report.
YEARS = sorted(int(p.stem.split("_")[1]) for p in VEHICLE_DIR.glob("vehicles_20??.gpkg"))

CRS_METRES = "EPSG:26918"   # UTM zone 18N: the projection every model output uses
CRS_WEB = "EPSG:4326"       # longitude / latitude, for the web map

# One parking space, including its share of the drive aisle, takes roughly 30 m² (about 320 sq ft).
M2_PER_SPACE = 30


def clockwise(geom):
    """D3 (which draws the report's charts) expects polygon outlines to run clockwise; otherwise it
    fills the whole world *except* the polygon. Web maps don't mind either way."""
    if geom.geom_type == "Polygon":
        return orient(geom, sign=-1.0)
    if geom.geom_type == "MultiPolygon":
        return MultiPolygon([orient(p, sign=-1.0) for p in geom.geoms])
    return geom


def write_geojson(gdf, name, decimals=6):
    """Write a GeoDataFrame as compact GeoJSON in longitude/latitude for the web map."""
    path = REPORT_DATA / name
    gdf = gdf.to_crs(CRS_WEB)
    gdf["geometry"] = gdf.geometry.apply(clockwise)
    # RFC7946=NO keeps GDAL from rewinding the outlines back to anticlockwise.
    gdf.to_file(path, driver="GeoJSON", COORDINATE_PRECISION=decimals, RFC7946="NO")
    print(f"wrote {path.relative_to(PROJECT)}  ({path.stat().st_size / 1e6:.1f} MB, {len(gdf):,} features)")


def write_csv(df, name):
    path = REPORT_DATA / name
    df.to_csv(path, index=False)
    print(f"wrote {path.relative_to(PROJECT)}  ({len(df):,} rows)")
