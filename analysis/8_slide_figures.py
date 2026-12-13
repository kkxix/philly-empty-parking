"""Step 8: still pictures for the slide deck.

The website draws its maps live in the browser; slides need them as images. Each figure here
re-uses the files the earlier steps wrote, so the slides and the website always agree.

Outputs (in ../slides/images/)
  cover.jpg            the Philadelphia Mills lot from the air, 2023
  city-lots.png        every lot the model found, citywide
  city-empty.png       persistently empty space (magenta) within the lots (grey)
  lot-two-years.png    one lot in two years, with the detector's vehicle boxes
  site-footprints.png  public-space footprints, to scale, on a strip-mall lot
"""
import io
import urllib.request

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from config import CRS_METRES, LOTS_FILE, PROJECT, REPORT_DATA, VEHICLE_DIR

OUT = PROJECT / "report" / "slides" / "images"
OUT.mkdir(parents=True, exist_ok=True)

PAPER, INK, GREY, MAGENTA, CYAN = "#F6F4EE", "#14213D", "#C9C6BC", "#D6247F", "#00E5FF"
FOOTPRINT_COLORS = {"One parking space": "#FFD400", "WexPOPS: 10 parking spaces": "#00E5FF",
                    "Basketball court": "#FF7F0E", "The Porch": "#7CFC00"}
PASDA = "https://imagery.pasda.psu.edu/arcgis/rest/services/pasda"


def aerial(year, x0, y0, x1, y1, metres_per_pixel=0.25):
    """The City orthophoto for a box in UTM metres."""
    w, h = round((x1 - x0) / metres_per_pixel), round((y1 - y0) / metres_per_pixel)
    layers = "" if year == 2024 else "&layers=show:0"
    url = (f"{PASDA}/PhiladelphiaImagery{year}/MapServer/export?bbox={x0},{y0},{x1},{y1}"
           f"&bboxSR=26918&imageSR=26918&size={w},{h}&format=png&f=image{layers}")
    return np.array(Image.open(io.BytesIO(urllib.request.urlopen(url, timeout=300).read())).convert("RGB"))


def box_around(geom, pad, aspect=None):
    """Bounds of a geometry plus padding, optionally widened to a width/height ratio."""
    x0, y0, x1, y1 = geom.buffer(pad).bounds
    if aspect:
        cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
        w, h = max(w, h * aspect), max(h, w / aspect)
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    return x0, y0, x1, y1


def save(fig, name):
    fig.savefig(OUT / name, dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"wrote slides/images/{name}")


lots = gpd.read_file(LOTS_FILE).to_crs(CRS_METRES)
empty = gpd.read_file(REPORT_DATA / "persistently_empty.geojson").to_crs(CRS_METRES)
city = gpd.read_file(REPORT_DATA / "city.geojson").to_crs(CRS_METRES)
districts = gpd.read_file(REPORT_DATA / "districts.geojson").to_crs(CRS_METRES)

# --- Cover: Philadelphia Mills, 2023 ----------------------------------------------------------
mills = lots.set_index("lot_id").geometry[7858]
x0, y0, x1, y1 = box_around(mills, 40, aspect=16 / 9)
cover = Image.fromarray(aerial(2023, x0, y0, x1, y1, 0.2))
cover.thumbnail((1920, 1080))
cover.save(OUT / "cover.jpg", quality=85)
print("wrote slides/images/cover.jpg")

# --- Citywide maps -----------------------------------------------------------------------------
for name, layers in [("city-lots.png", [(lots, INK)]), ("city-empty.png", [(lots, GREY), (empty, MAGENTA)])]:
    fig, ax = plt.subplots(figsize=(12, 12), facecolor=PAPER)
    city.plot(ax=ax, color="#ECE9E0", edgecolor="none")
    districts.boundary.plot(ax=ax, color="#B5B1A6", linewidth=0.6)
    for layer, colour in layers:
        layer.plot(ax=ax, color=colour, edgecolor=colour, linewidth=0.6)   # an outline keeps small lots visible
    city.boundary.plot(ax=ax, color=INK, linewidth=1.2)
    ax.set_axis_off()
    fig.tight_layout(pad=0)
    save(fig, name)

# --- One lot in two years, with the vehicle boxes ------------------------------------------------
LOT, YEARS = 7858, [2019, 2022]
x0, y0, x1, y1 = box_around(lots.set_index("lot_id").geometry[LOT], 25)
fig, axes = plt.subplots(1, 2, figsize=(10, 8.2), facecolor=PAPER)
for ax, year in zip(axes, YEARS):
    vehicles = gpd.read_file(VEHICLE_DIR / f"vehicles_{year}.gpkg").to_crs(CRS_METRES)
    in_lot = vehicles[vehicles.lot_id == LOT]
    ax.imshow(aerial(year, x0, y0, x1, y1), extent=(x0, x1, y0, y1))
    empty[empty.lot_id == LOT].boundary.plot(ax=ax, color=MAGENTA, linewidth=2.5)
    in_lot.boundary.plot(ax=ax, color=CYAN, linewidth=1.2)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_axis_off()
    ax.set_title(f"{year}: {len(in_lot)} vehicles", fontsize=22, color=INK, loc="left")
fig.tight_layout()
save(fig, "lot-two-years.png")

# --- Footprints on a strip-mall lot ---------------------------------------------------------------
sites = gpd.read_file(REPORT_DATA / "example_sites.geojson").to_crs(CRS_METRES)
footprints = gpd.read_file(REPORT_DATA / "example_footprints.geojson").to_crs(CRS_METRES)
site = sites[sites.site.str.startswith("Frankford")].iloc[0]
x0, y0, x1, y1 = box_around(site.geometry, 30, aspect=4 / 3)
fig, ax = plt.subplots(figsize=(12, 9), facecolor=PAPER)
ax.imshow(aerial(2023, x0, y0, x1, y1), extent=(x0, x1, y0, y1))
gpd.GeoSeries([site.geometry]).boundary.plot(ax=ax, color=MAGENTA, linewidth=2.5, linestyle="--")
here = footprints[footprints.site == site.site].assign(area=lambda d: d.area).sort_values("area", ascending=False)
for fp in here.itertuples():
    gpd.GeoSeries([fp.geometry]).plot(ax=ax, color=FOOTPRINT_COLORS[fp.name], alpha=0.55,
                                      edgecolor=FOOTPRINT_COLORS[fp.name], linewidth=2)
ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_axis_off()
fig.tight_layout(pad=0)
save(fig, "site-footprints.png")

# --- Hand check: vehicles detected vs counted by hand ---------------------------------------------
import pandas as pd

check = pd.read_csv(REPORT_DATA / "hand_count.csv").dropna(subset=["correct"])
check["by_hand"] = check.correct + check.missed
fig, ax = plt.subplots(figsize=(10, 8), facecolor=PAPER)
ax.set_facecolor(PAPER)
top = check[["by_hand", "detected"]].max().max() + 5
ax.plot([0, top], [0, top], color="#9AA3B5", linestyle="--", linewidth=1.5, zorder=1)
ax.text(top * 0.97, top * 0.92, "perfect count", color="#6B7280", fontsize=18, ha="right")
for year, colour in [(2018, INK), (2023, "#E0A400")]:
    rows = check[check.year == year]
    ax.scatter(rows.by_hand, rows.detected, s=140, color=colour, edgecolor=PAPER, linewidth=1.5, label=str(year), zorder=2)
ax.set_xlim(0, top); ax.set_ylim(0, top); ax.set_aspect("equal")
ax.set_xlabel("Vehicles counted by hand", fontsize=20, color=INK)
ax.set_ylabel("Vehicles detected", fontsize=20, color=INK)
ax.tick_params(labelsize=17, colors=INK)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
ax.grid(color="#DDD8CC", linewidth=0.8)
ax.legend(fontsize=18, frameon=False, loc="upper left")
fig.tight_layout()
save(fig, "hand-check.png")
