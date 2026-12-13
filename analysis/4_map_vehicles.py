"""Step 4: every detected vehicle, in a compact file the web map can load.

About 780,000 vehicle boxes are too many for GeoJSON (it would be over 100 MB), so each box is
stored as five numbers in a Parquet file: its centre, length, width and angle. The map rebuilds
the rotated rectangle from those when you click a lot.

Output (in ../src/data/)
  vehicles.parquet   lot_id, year, lon, lat (both × 10^7, as integers), length_dm, width_dm, angle_deg
"""
import geopandas as gpd
import numpy as np
import pandas as pd

from config import CRS_METRES, CRS_WEB, REPORT_DATA, VEHICLE_DIR, YEARS

parts = []
for year in YEARS:
    boxes = gpd.read_file(VEHICLE_DIR / f"vehicles_{year}.gpkg").to_crs(CRS_METRES)

    # Each box is a rotated rectangle: corners 0-1-2-3. Measure its two side lengths and the
    # direction of the long side (in metres, before converting to longitude/latitude).
    corners = np.array([np.asarray(g.exterior.coords)[:4] for g in boxes.geometry])    # (n, 4, 2)
    side_a = corners[:, 1] - corners[:, 0]
    side_b = corners[:, 2] - corners[:, 1]
    len_a, len_b = np.hypot(*side_a.T), np.hypot(*side_b.T)
    long_side = np.where((len_a >= len_b)[:, None], side_a, side_b)
    angle = np.degrees(np.arctan2(long_side[:, 1], long_side[:, 0]))   # degrees anticlockwise from east

    centres = gpd.GeoSeries(boxes.geometry.centroid, crs=CRS_METRES).to_crs(CRS_WEB)
    parts.append(pd.DataFrame({
        "lot_id": boxes.lot_id.astype("int32"),
        "year": np.int16(year),
        "lon": np.round(centres.x * 1e7).astype("int32"),
        "lat": np.round(centres.y * 1e7).astype("int32"),
        "length_dm": np.round(np.maximum(len_a, len_b) * 10).astype("int16"),
        "width_dm": np.round(np.minimum(len_a, len_b) * 10).astype("int16"),
        "angle_deg": np.round(angle).astype("int16"),
    }))
    print(f"{year}: {len(boxes):,} vehicles")

vehicles = pd.concat(parts).sort_values(["lot_id", "year"])
path = REPORT_DATA / "vehicles.parquet"
vehicles.to_parquet(path, index=False, compression="zstd")
print(f"wrote {path.name}: {len(vehicles):,} vehicles, {path.stat().st_size / 1e6:.1f} MB")
