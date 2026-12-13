"""Step 3: how full is each parking lot, year by year?

Inputs
  parking_2022.gpkg      the lots found by the fine-tuned SegFormer (one polygon per lot)
  vehicles_{year}.gpkg   the vehicles YOLO11-OBB found inside those lots, one file per year

Method
  1. Count the vehicles in each lot each year. A lot's "peak occupancy" is its highest count
     divided by a rough capacity (lot area / 30 m² per space).
  2. On a 1 m grid over each lot, count in how many years each square metre was under a vehicle.
  3. Squares under no vehicle in any year are "empty every year". Much of that is drive aisle,
     which is never parked on, so we keep only empty areas at least 10 m wide (wider than an
     aisle): "persistently empty space".

Outputs (in ../src/data/)
  lots_occupancy.csv          one row per lot
  lots.geojson                lot outlines with the main numbers, for the map
  persistently_empty.geojson  empty-every-year areas at least 10 m wide and 200 m²
  years_occupied.csv          citywide: share of lot area occupied in 0, 1, 2 ... of the years
  vehicles_by_year.csv        citywide and per-district vehicle counts per year
"""
import math

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import shape

from config import CRS_METRES, LOTS_FILE, M2_PER_SPACE, VEHICLE_DIR, YEARS, write_csv, write_geojson

CELL = 1.0              # grid size, metres
MIN_OPEN_WIDTH = 10.0   # an empty area must be at least this wide to count (drive aisles are ~7 m)
MIN_EMPTY_M2 = 200      # and at least this big (about 7 parking spaces)

print(f"years: {YEARS}")

# --- 1. Load the lots and the vehicles ------------------------------------------------------
lots = gpd.read_file(LOTS_FILE).to_crs(CRS_METRES)[["lot_id", "area_m2", "district", "geometry"]]
lots["capacity_est"] = (lots.area_m2 / M2_PER_SPACE).round().clip(lower=1).astype(int)

vehicles = {}   # year -> GeoDataFrame of vehicle boxes, each tagged with the lot it's in
for year in YEARS:
    vehicles[year] = gpd.read_file(VEHICLE_DIR / f"vehicles_{year}.gpkg").to_crs(CRS_METRES)
    print(f"{year}: {len(vehicles[year]):,} vehicles in lots")

# --- 2. Vehicle counts per lot --------------------------------------------------------------
for year in YEARS:
    counts = vehicles[year].lot_id.value_counts()
    lots[f"veh_{year}"] = lots.lot_id.map(counts).fillna(0).astype(int)

veh_cols = [f"veh_{y}" for y in YEARS]
lots["veh_max"] = lots[veh_cols].max(axis=1)
lots["veh_mean"] = lots[veh_cols].mean(axis=1).round(1)
lots["peak_occupancy"] = (lots.veh_max / lots.capacity_est).round(3)
lots["mean_occupancy"] = (lots.veh_mean / lots.capacity_est).round(3)

# --- 3. Years occupied, square metre by square metre ----------------------------------------
# For speed, group each year's boxes by lot once.
boxes_by_lot = {year: vehicles[year].groupby("lot_id").geometry.apply(list).to_dict() for year in YEARS}

open_disk = math.ceil(MIN_OPEN_WIDTH / CELL / 2)
yy, xx = np.mgrid[-open_disk:open_disk + 1, -open_disk:open_disk + 1]
DISK = (xx ** 2 + yy ** 2) <= open_disk ** 2          # a 10 m wide circle, as a grid of cells

area_by_years = np.zeros(len(YEARS) + 1)              # citywide m² occupied in k of the years
empty_rows, empty_pieces = [], []

for lot in lots.itertuples():
    # A 1 m grid that just covers this lot
    x0, y0, x1, y1 = lot.geometry.bounds
    x0, y0 = math.floor(x0) - 1, math.floor(y0) - 1
    width, height = math.ceil(x1) + 1 - x0, math.ceil(y1) + 1 - y0
    transform = from_origin(x0, y0 + height, CELL, CELL)
    grid = dict(out_shape=(height, width), transform=transform)

    in_lot = rasterize([lot.geometry], **grid).astype(bool)
    years_occupied = np.zeros((height, width), "uint8")
    for year in YEARS:
        boxes = boxes_by_lot[year].get(lot.lot_id, [])
        if boxes:
            years_occupied += rasterize(boxes, all_touched=True, **grid).astype("uint8")

    area_by_years += np.bincount(years_occupied[in_lot], minlength=len(YEARS) + 1)[: len(YEARS) + 1] * CELL ** 2

    empty_every_year = in_lot & (years_occupied == 0)
    open_empty = ndimage.binary_opening(empty_every_year, structure=DISK)   # drop strips narrower than 10 m
    empty_rows.append({"lot_id": lot.lot_id,
                       "empty_all_years_m2": int(empty_every_year.sum() * CELL ** 2),
                       "open_empty_m2": int(open_empty.sum() * CELL ** 2)})
    for geom, _ in shapes(open_empty.astype("uint8"), mask=open_empty, transform=transform):
        piece = shape(geom)
        if piece.area >= MIN_EMPTY_M2:
            empty_pieces.append({"lot_id": lot.lot_id, "district": lot.district,
                                 "area_m2": round(piece.area), "geometry": piece})

lots = lots.merge(pd.DataFrame(empty_rows), on="lot_id")
lots["empty_all_years_share"] = (lots.empty_all_years_m2 / lots.area_m2).clip(upper=1).round(3)
lots["open_empty_share"] = (lots.open_empty_m2 / lots.area_m2).clip(upper=1).round(3)

# --- 4. Write the outputs -------------------------------------------------------------------
write_csv(lots.drop(columns="geometry"), "lots_occupancy.csv")

map_lots = lots[["lot_id", "district", "area_m2", "capacity_est", *veh_cols, "peak_occupancy",
                 "open_empty_m2", "open_empty_share", "geometry"]].copy()
map_lots["area_m2"] = map_lots.area_m2.round()
map_lots["geometry"] = map_lots.geometry.simplify(0.5)
write_geojson(map_lots, "lots.geojson")

empty = gpd.GeoDataFrame(empty_pieces, crs=CRS_METRES)
empty["geometry"] = empty.geometry.simplify(0.5)
write_geojson(empty, "persistently_empty.geojson")

write_csv(pd.DataFrame({"years_occupied": range(len(YEARS) + 1),
                        "area_m2": area_by_years.round(),
                        "share": (area_by_years / area_by_years.sum()).round(4)}), "years_occupied.csv")

by_district = pd.concat([vehicles[y].merge(lots[["lot_id", "district"]], on="lot_id")
                         .groupby("district").size().rename("vehicles").reset_index().assign(year=y)
                         for y in YEARS])
citywide = by_district.groupby("year").vehicles.sum().reset_index().assign(district="Citywide")
write_csv(pd.concat([citywide, by_district])[["year", "district", "vehicles"]], "vehicles_by_year.csv")

print(f"\nlot area: {lots.area_m2.sum() / 1e6:.2f} km²; empty every year: {lots.empty_all_years_m2.sum() / 1e6:.2f} km²; "
      f"of which at least {MIN_OPEN_WIDTH:.0f} m wide: {lots.open_empty_m2.sum() / 1e6:.2f} km² in {len(empty):,} pieces")
