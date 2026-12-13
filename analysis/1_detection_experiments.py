"""Step 1: the experiments that picked the parking-lot model.

Inputs
  parkseg-validation/   the 80 hand-labelled chips: labels, sampling weights, and each released
                        ParkSeg model's cached probability map for every chip
  finetune-results/     metrics and training log from the Kaggle fine-tuning run

Outputs (in ../src/data/)
  parkseg_benchmark.csv     released models on ParkSeg12k's own test tiles (from parkseg-*.ipynb)
  year_consistency.csv      how steady each model's mask is from year to year on one lot
  zero_shot_on_labels.csv   every released model scored against the hand labels (no training)
  finetune_test.csv         zero-shot vs fine-tuned SegFormer-B5 on the 40 test chips
  training_log.csv          fine-tuning curve
  validation_chips.geojson  where the 80 labelled chips are
"""
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio as rio
from rasterio.features import rasterize

from config import FINETUNE_DIR, VALIDATION_DIR, write_csv, write_geojson

THRESHOLD = 0.5   # a pixel is "parking" when the model's probability is above this

# --- 1. Results copied from the exploration notebooks ---------------------------------------
# parkseg-baseline.ipynb and parkseg-rgb-vs-nir.ipynb, section 2: 48 ParkSeg12k test tiles.
write_csv(pd.DataFrame([
    {"model": "OneFormer-L", "input": "RGB + NIR", "parking_iou": 0.812, "miou": 0.865, "seconds_per_tile": 27.6},
    {"model": "OneFormer-L", "input": "RGB",       "parking_iou": 0.810, "miou": 0.862, "seconds_per_tile": 15.0},
    {"model": "SegFormer-B5", "input": "RGB",      "parking_iou": 0.802, "miou": 0.859, "seconds_per_tile": 4.9},
    {"model": "Mask2Former-T", "input": "RGB + NIR", "parking_iou": 0.764, "miou": 0.829, "seconds_per_tile": None},
]), "parkseg_benchmark.csv")

# parkseg-rgb-vs-nir.ipynb, section 3.1: one lot that barely changed, City imagery 2018-2025.
# Agreement (IoU) between consecutive years' masks: higher = steadier.
write_csv(pd.DataFrame([
    {"model": "OneFormer-L (RGB + NIR)", "mean_consecutive_iou": 0.821, "worst_pair": 0.759, "area_range_ha": 1.024},
    {"model": "OneFormer-L (RGB)",       "mean_consecutive_iou": 0.817, "worst_pair": 0.763, "area_range_ha": 1.574},
    {"model": "SegFormer-B5 (RGB)",      "mean_consecutive_iou": 0.876, "worst_pair": 0.817, "area_range_ha": 0.555},
]), "year_consistency.csv")

# --- 2. Score every released model against the hand labels ---------------------------------
# The released models were run (parkseg-validation.ipynb) on the 40 "likely parking" chips only,
# so this comparison uses those 40: 20 dev and 20 test. Every model sees exactly the same chips.
all_chips = gpd.read_file(VALIDATION_DIR / "labels" / "reference.gpkg", layer="chips")
chips = all_chips[all_chips.stratum == "likely parking"]
labels = gpd.read_file(VALIDATION_DIR / "labels" / "parking_labels.gpkg", layer="parking_2022").to_crs(chips.crs)
labels["geometry"] = labels.geometry.make_valid()

RUNS = {   # cached file name in each chip folder -> (model, input)
    "prob_OneFormer-L_input_city2022.tif":       ("OneFormer-L", "City RGB + NAIP NIR"),
    "prob_OneFormer-L_input_naip2022.tif":       ("OneFormer-L", "NAIP RGB + NIR"),
    "prob_Mask2Former-T_input_city2022.tif":     ("Mask2Former-T", "City RGB + NAIP NIR"),
    "prob_Mask2Former-T_input_naip2022.tif":     ("Mask2Former-T", "NAIP RGB + NIR"),
    "prob_OneFormer-L_RGB_input_city2022.tif":   ("OneFormer-L", "City RGB, 30 cm"),
    "prob_OneFormer-L_RGB_city2022_15cm.tif":    ("OneFormer-L", "City RGB, 15 cm"),
    "prob_SegFormer-B5_RGB_input_city2022.tif":  ("SegFormer-B5", "City RGB, 30 cm"),
    "prob_SegFormer-B5_RGB_city2022_15cm.tif":   ("SegFormer-B5", "City RGB, 15 cm"),
}

rows = []   # one row per chip and run: true positive, false positive and false negative pixels
for chip in chips.itertuples():
    folder = VALIDATION_DIR / "chips" / chip.chip_id
    truth = None
    for file, (model, source) in RUNS.items():
        with rio.open(folder / file) as src:
            predicted = src.read(1) / 255 > THRESHOLD
            if truth is None:   # rasterise the hand labels onto the same 30 cm grid, once per chip
                shapes = labels.clip(chip.geometry).geometry
                truth = rasterize(shapes, out_shape=src.shape, transform=src.transform).astype(bool) \
                        if len(shapes) else np.zeros(src.shape, bool)
        rows.append({"chip_id": chip.chip_id, "model": model, "input": source,
                     "tp": int((predicted & truth).sum()),
                     "fp": int((predicted & ~truth).sum()),
                     "fn": int((~predicted & truth).sum())})
pixels = pd.DataFrame(rows)


def scores(group):
    """Parking IoU, precision and recall, pooling the pixels of all chips in the group."""
    tp, fp, fn = group.tp.sum(), group.fp.sum(), group.fn.sum()
    return pd.Series({"parking_iou": tp / (tp + fp + fn), "precision": tp / (tp + fp), "recall": tp / (tp + fn)})


zero_shot = (pixels.groupby(["model", "input"]).apply(scores, include_groups=False)
             .reset_index().round(3).sort_values("parking_iou", ascending=False))
write_csv(zero_shot, "zero_shot_on_labels.csv")
print(zero_shot.to_string(index=False))

# --- 3. Fine-tuning results -----------------------------------------------------------------
test = pd.read_csv(FINETUNE_DIR / "test_metrics.csv")
test = test[test.model.str.contains("@ 0.5")]          # report both models at the same 0.5 threshold
test["model"] = test.model.str.split(" @").str[0]
write_csv(test, "finetune_test.csv")
write_csv(pd.read_csv(FINETUNE_DIR / "training_log.csv"), "training_log.csv")

write_geojson(all_chips[["chip_id", "split", "stratum", "district", "weight", "geometry"]], "validation_chips.geojson")
