"""Step 9: how sure are we? Error ranges for the headline numbers.

Each range comes from the project's own checks:

  Lot area        The fine-tuned model's area error on the 40 test chips (hand labels), with the
                  chips' sampling weights. Bootstrap over chips -> 95% range for the true area.
  Vehicles        The hand check of the detector (20 lots x 2 years). Bootstrap over lots ->
                  95% range for the true/detected ratio, applied to each year's count.
  Occupancy       Vehicles (with the detector's range) over capacity, inside the mapped lots.
                  Capacity assumes 30 m² of lot per space; 25 and 35 m² bracket that assumption.
  Empty space     Not a statistical interval (no ground truth for it): a sensitivity range.
                  (a) the 10 m width rule re-run at 8 and 12 m, (b) the most area the detector's
                  missed cars could take out of it, (c) the lot-area range from above.

Output: ../src/data/uncertainty.json
"""
import json
import math

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage

from config import CRS_METRES, FINETUNE_DIR, LOTS_FILE, PROJECT, REPORT_DATA, VEHICLE_DIR, YEARS

N_BOOT = 5000
rng = np.random.default_rng(0)


def interval(samples):
    return [float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))]


# --- 1. Lot area ------------------------------------------------------------------------------
# Predicted and hand-labelled parking pixels on each test chip, at 30 cm, fine-tuned model at 0.5.
probs = np.load(FINETUNE_DIR / "test_probs.npz")
chips = pd.read_csv(PROJECT / "finetune-package" / "chips.csv")
labels15 = np.load(PROJECT / "finetune-package" / "chips.npz")["label"]
test = chips.set_index("chip_id").loc[probs["chip_id"]]
label30 = labels15[test.index.map(chips.reset_index().set_index("chip_id")["index"])]
label30 = label30.reshape(len(test), 512, 2, 512, 2).mean(axis=(2, 4)) >= 0.5     # same 2x2 rule as training
predicted = (probs["finetuned"] > 0.5).reshape(len(test), -1).sum(1)
true = label30.reshape(len(test), -1).sum(1)
w = test.weight.to_numpy()

ratio = (w * true).sum() / (w * predicted).sum()          # true area per mapped area, citywide-weighted
boot = []
for _ in range(N_BOOT):
    i = rng.integers(0, len(w), len(w))
    boot.append((w[i] * true[i]).sum() / (w[i] * predicted[i]).sum())
mapped_km2 = gpd.read_file(LOTS_FILE, ignore_geometry=True).area_m2.sum() / 1e6
lot_area = {"mapped_km2": mapped_km2, "ratio": float(ratio), "ratio_95": interval(boot),
            "km2_95": [mapped_km2 * r for r in interval(boot)]}
print(f"lot area: mapped {mapped_km2:.2f} km²; true/mapped {ratio:.3f} (95%: {lot_area['ratio_95'][0]:.2f}-{lot_area['ratio_95'][1]:.2f})"
      f" -> {lot_area['km2_95'][0]:.1f}-{lot_area['km2_95'][1]:.1f} km²")

# --- 2. Vehicles -----------------------------------------------------------------------------
check = pd.read_csv(REPORT_DATA / "hand_count.csv")
per_lot = check.assign(by_hand=check.correct + check.missed).groupby("lot_id")[["detected", "by_hand"]].sum()
v_ratio = per_lot.by_hand.sum() / per_lot.detected.sum()
boot = []
for _ in range(N_BOOT):
    s = per_lot.sample(len(per_lot), replace=True, random_state=int(rng.integers(1e9)))
    boot.append(s.by_hand.sum() / s.detected.sum())
v_95 = interval(boot)
counts = pd.read_csv(REPORT_DATA / "vehicles_by_year.csv").query("district == 'Citywide'").set_index("year").vehicles
vehicles = {"ratio": float(v_ratio), "ratio_95": v_95,
            "by_year": {int(y): {"detected": int(n), "estimate": n * v_ratio, "estimate_95": [n * v_95[0], n * v_95[1]]}
                        for y, n in counts.items()}}
mean_detected = counts.mean()
print(f"vehicles: true/detected {v_ratio:.3f} (95%: {v_95[0]:.3f}-{v_95[1]:.3f}); mean year {mean_detected * v_ratio:,.0f}")

# --- 3. Occupancy ----------------------------------------------------------------------------
# Occupancy is measured inside the mapped lots (their cars over their capacity), so the lot-area
# error doesn't enter it. What does: the detector's undercount, and the 30 m² per space rule.
lot_m2 = pd.read_csv(REPORT_DATA / "lots_occupancy.csv").area_m2.sum()
occupancy = {}
for m2 in (25, 30, 35):
    spaces = lot_m2 / m2
    occupancy[m2] = {"spaces": spaces, "estimate": mean_detected * v_ratio / spaces,
                     "range": [mean_detected * v / spaces for v in v_95]}
    print(f"occupancy at {m2} m²/space: {occupancy[m2]['estimate']:.1%} "
          f"({occupancy[m2]['range'][0]:.1%}-{occupancy[m2]['range'][1]:.1%})")
occupancy["overall_range"] = [occupancy[25]["range"][0], occupancy[35]["range"][1]]

# --- 4. Persistently empty space: sensitivity --------------------------------------------------
lots = gpd.read_file(LOTS_FILE).to_crs(CRS_METRES)
boxes_by_lot, box_area = {}, []
for year in YEARS:
    v = gpd.read_file(VEHICLE_DIR / f"vehicles_{year}.gpkg").to_crs(CRS_METRES)
    box_area.append(v.area.median())
    boxes_by_lot[year] = v.groupby("lot_id").geometry.apply(list).to_dict()

WIDTHS = (8, 10, 12)
disks = {}
for width in WIDTHS:
    r = math.ceil(width / 2)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disks[width] = (xx ** 2 + yy ** 2) <= r ** 2
open_m2 = dict.fromkeys(WIDTHS, 0)
for lot in lots.itertuples():
    x0, y0, x1, y1 = lot.geometry.bounds
    x0, y0 = math.floor(x0) - 1, math.floor(y0) - 1
    width_px, height_px = math.ceil(x1) + 1 - x0, math.ceil(y1) + 1 - y0
    grid = dict(out_shape=(height_px, width_px), transform=from_origin(x0, y0 + height_px, 1, 1))
    in_lot = rasterize([lot.geometry], **grid).astype(bool)
    occupied = np.zeros_like(in_lot)
    for year in YEARS:
        boxes = boxes_by_lot[year].get(lot.lot_id, [])
        if boxes:
            occupied |= rasterize(boxes, all_touched=True, **grid).astype(bool)
    empty = in_lot & ~occupied
    for width in WIDTHS:
        open_m2[width] += int(ndimage.binary_opening(empty, structure=disks[width]).sum())

# The most the missed cars could remove: every missed car in every year landing in open empty space.
missed_per_detected = check.missed.sum() / check.detected.sum()
worst_missed_m2 = counts.sum() * missed_per_detected * float(np.median(box_area))

base = open_m2[10] / 1e6
low = (open_m2[12] / 1e6 - worst_missed_m2 / 1e6) * lot_area["ratio_95"][0]
high = open_m2[8] / 1e6 * lot_area["ratio_95"][1]
empty_space = {"km2": base, "by_width_km2": {w_: m / 1e6 for w_, m in open_m2.items()},
               "worst_missed_cars_km2": worst_missed_m2 / 1e6, "range_km2": [low, high]}
print(f"empty space: {base:.2f} km² at 10 m; 8 m {open_m2[8] / 1e6:.2f}, 12 m {open_m2[12] / 1e6:.2f}; "
      f"missed cars at most {worst_missed_m2 / 1e6:.2f} km² -> range {low:.1f}-{high:.1f} km²")

out = REPORT_DATA / "uncertainty.json"
out.write_text(json.dumps({"lot_area": lot_area, "vehicles": vehicles, "occupancy": occupancy,
                           "empty_space": empty_space}, indent=1))
print(f"wrote {out.name}")
