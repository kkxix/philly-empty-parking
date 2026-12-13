"""Step 5: a hand check of the car detector in Philadelphia.

YOLO11-OBB's published accuracy is on DOTA (aerial images from around the world). To see how it
does here, this script picks 20 lots, one or two per planning district, and makes an image of
each in 2018 and 2023: the plain photo on the left, the detector's boxes on the right.

You look at each image and fill in three numbers in hand_count.csv:
  correct  boxes that are on a real vehicle
  wrong    boxes on something that isn't a vehicle (or a second box on the same vehicle)
  missed   vehicles in the lot with no box

The report then computes precision = correct / (correct + wrong) and
recall = correct / (correct + missed).

Outputs
  ../../hand-count/images/lot{id}_{year}.png    the 40 images to look at
  ../src/data/hand_count.csv                    the sheet (never overwritten once it exists)
"""
import io
import urllib.request

import geopandas as gpd
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from config import CRS_METRES, LOTS_FILE, PROJECT, REPORT_DATA, VEHICLE_DIR

YEARS_TO_CHECK = [2018, 2023]
N_LOTS = 20
SEED = 42
RES = 0.15            # metres per pixel, the resolution the detector ran at
PASDA = "https://imagery.pasda.psu.edu/arcgis/rest/services/pasda"
OUT_IMAGES = PROJECT / "hand-count" / "images"
OUT_IMAGES.mkdir(parents=True, exist_ok=True)
SHEET = REPORT_DATA / "hand_count.csv"


def city_photo(year, x0, y0, x1, y1):
    """The City orthophoto for a box (UTM metres) at 15 cm, as an RGB array."""
    width, height = round((x1 - x0) / RES), round((y1 - y0) / RES)
    url = (f"{PASDA}/PhiladelphiaImagery{year}/MapServer/export?bbox={x0},{y0},{x1},{y1}"
           f"&bboxSR=26918&imageSR=26918&size={width},{height}&format=png&transparent=false&f=image")
    for layers in ("&layers=show:0", ""):    # some years only draw with this option, some without
        with urllib.request.urlopen(url + layers, timeout=300) as response:
            img = Image.open(io.BytesIO(response.read())).convert("RGB")
        if np.asarray(img).std() > 1:
            return img
    raise RuntimeError(f"no imagery for {year}")


# --- 1. Pick the lots: mid-sized (counting 30 to 130 spaces is manageable), spread over districts
lots = gpd.read_file(LOTS_FILE).to_crs(CRS_METRES)
mid_sized = lots[lots.area_m2.between(1000, 4000)]
sample = (mid_sized.groupby("district", group_keys=False).apply(lambda d: d.sample(1, random_state=SEED))
          .sample(frac=1, random_state=SEED))
extra = mid_sized.drop(sample.index).sample(N_LOTS - len(sample), random_state=SEED)
sample = pd.concat([sample, extra])

# --- 2. Make the images ---------------------------------------------------------------------
rows = []
for year in YEARS_TO_CHECK:
    boxes = gpd.read_file(VEHICLE_DIR / f"vehicles_{year}.gpkg").to_crs(CRS_METRES)
    for lot in sample.itertuples():
        x0, y0, x1, y1 = lot.geometry.buffer(5).bounds
        photo = city_photo(year, x0, y0, x1, y1)

        def to_pixels(geom):   # UTM metres -> image pixel coordinates
            return [((x - x0) / RES, (y1 - y) / RES) for x, y in geom.exterior.coords]

        annotated = photo.copy()
        draw = ImageDraw.Draw(annotated)
        draw.line(to_pixels(lot.geometry), fill=(255, 220, 0), width=3)                 # the lot, yellow
        in_lot = boxes[boxes.lot_id == lot.lot_id]
        for box in in_lot.geometry:
            draw.polygon(to_pixels(box), outline=(0, 255, 255), width=2)                 # vehicles, cyan

        side_by_side = Image.new("RGB", (photo.width * 2 + 10, photo.height), "white")
        side_by_side.paste(photo, (0, 0))
        side_by_side.paste(annotated, (photo.width + 10, 0))
        side_by_side.save(OUT_IMAGES / f"lot{lot.lot_id}_{year}.png")

        rows.append({"lot_id": lot.lot_id, "year": year, "district": lot.district,
                     "image": f"hand-count/images/lot{lot.lot_id}_{year}.png",
                     "detected": len(in_lot), "correct": "", "wrong": "", "missed": "", "notes": ""})
    print(f"{year}: {len(sample)} images")

# --- 3. The sheet (kept if it already exists, so your counts are never lost) ----------------
if SHEET.exists():
    print(f"{SHEET.name} already exists: left as it is")
else:
    pd.DataFrame(rows).sort_values(["lot_id", "year"]).to_csv(SHEET, index=False)
    print(f"wrote {SHEET.name}: fill in correct / wrong / missed for each row")
