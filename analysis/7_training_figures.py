"""Step 7: pictures for section 2 (how the lot model was trained).

Outputs (in ../src/images/)
  label-examples.png     close-ups of hand-labelled chips: the photo, and the labels drawn on it
  training-batch.png     one training batch: 4 Philadelphia crops + 4 ParkSeg12k tiles
  augmentations.png      each augmentation applied to the same Philadelphia crop

The augmentation settings are copied from parkseg-finetune.ipynb (section 2.1), so the pictures
show exactly what the model saw during training.
"""
import io
import json
import urllib.request

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio as rio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from PIL import Image
from rasterio.features import rasterize

from config import PROJECT, VALIDATION_DIR

IMAGES = PROJECT / "report" / "src" / "images"
CROP = 448                      # training crop at 30 cm, as in the notebook
YELLOW = "#ffd400"
rng = np.random.default_rng(3)

chips = gpd.read_file(VALIDATION_DIR / "labels" / "reference.gpkg", layer="chips")
roles = pd.read_csv(PROJECT / "finetune-package" / "chips.csv")[["chip_id", "role"]]
chips = chips.merge(roles, on="chip_id")
labels = gpd.read_file(VALIDATION_DIR / "labels" / "parking_labels.gpkg", layer="parking_2022").to_crs(chips.crs)
labels["geometry"] = labels.geometry.make_valid()


def chip_photo_and_labels(chip_id, factor=4):
    """A chip's 2022 photo, averaged from 7.5 cm down by `factor` (4 -> 30 cm), and its labels on that grid."""
    with rio.open(VALIDATION_DIR / "chips" / chip_id / "city2022_fine.tif") as src:
        rgb = src.read([1, 2, 3]).transpose(1, 2, 0).astype("float32")
        transform = src.transform
    h, w = rgb.shape[0] // factor, rgb.shape[1] // factor
    rgb = rgb[: h * factor, : w * factor].reshape(h, factor, w, factor, 3).mean(axis=(1, 3))
    shapes = labels.clip(chips.loc[chips.chip_id == chip_id, "geometry"].iloc[0]).geometry
    lab = rasterize(shapes, out_shape=(h, w), transform=transform * transform.scale(factor)).astype(bool) \
        if len(shapes) else np.zeros((h, w), bool)
    return rgb.astype("uint8"), lab


def show(ax, rgb, lab=None, title=None):
    """Draw a photo, with the parking label as a yellow outline and light fill."""
    ax.imshow(rgb.astype("uint8"))
    if lab is not None and lab.any():
        ax.contour(lab, levels=[0.5], colors=YELLOW, linewidths=1.6)
        ax.imshow(np.ma.masked_where(~lab, lab), cmap=ListedColormap([YELLOW]), alpha=0.3)
    ax.set_xticks([]); ax.set_yticks([])
    if title:
        ax.set_title(title, fontsize=10)


# --- 1. Close-ups of the hand labels ------------------------------------------------------
examples = ["c017", "c021", "c029", "c033"]   # chosen by eye: a big lot, a narrow lot, an L-shaped lot, small lots

fig, axes = plt.subplots(2, len(examples), figsize=(4 * len(examples), 9))
for col, chip_id in enumerate(examples):
    rgb, lab = chip_photo_and_labels(chip_id, factor=2)          # 15 cm, sharper for close-ups
    show(axes[0, col], rgb, title=f"{chip_id}: the photo")
    show(axes[1, col], rgb, lab, title=f"{chip_id}: hand labels")
fig.legend(handles=[Patch(facecolor=YELLOW, alpha=0.5, edgecolor=YELLOW, label="parking (hand-drawn)")],
           loc="lower center", frameon=False)
fig.tight_layout(rect=(0, 0.03, 1, 1), h_pad=2)
fig.savefig(IMAGES / "label-examples.png", dpi=110)
plt.close(fig)
print("wrote label-examples.png")


# --- 2. One training batch: 4 Philadelphia + 4 ParkSeg12k --------------------------------
def random_crop(rgb, lab, size=CROP):
    y, x = rng.integers(0, rgb.shape[0] - size + 1, size=2)
    return rgb[y:y + size, x:x + size], lab[y:y + size, x:x + size]


def parkseg_tiles(n):
    """A few ParkSeg12k training tiles, through Hugging Face's dataset viewer (no 200 MB download)."""
    url = f"https://datasets-server.huggingface.co/rows?dataset=UTEL-UIUC/parkseg12k&config=default&split=train&offset=40&length={n}"
    rows = json.load(urllib.request.urlopen(url))["rows"]
    get = lambda src: np.array(Image.open(io.BytesIO(urllib.request.urlopen(src).read())))
    return [(get(r["row"]["rgb"]["src"])[..., :3], get(r["row"]["mask"]["src"]) > 127) for r in rows]


# Training chips with at least 5% parking, so the example batch has something to see.
chips["share"] = [chip_photo_and_labels(c, 8)[1].mean() for c in chips.chip_id]
train_ids = chips[(chips.role == "train") & (chips.share > 0.05)].chip_id.tolist()
philly = [random_crop(*chip_photo_and_labels(c)) for c in rng.choice(train_ids, 4, replace=False)]
parkseg = [random_crop(rgb, lab.squeeze() if lab.ndim == 2 else lab[..., 0]) for rgb, lab in parkseg_tiles(4)]

fig, axes = plt.subplots(1, 8, figsize=(16, 2.6))
for i, (rgb, lab) in enumerate(philly + parkseg):
    show(axes[i], rgb, lab)
    for spine in axes[i].spines.values():
        spine.set_edgecolor("#4269d0" if i < 4 else "#efb118"); spine.set_linewidth(4)
fig.text(0.26, 0.92, "4 Philadelphia chips (City photo, hand labels)", ha="center", fontsize=12, color="#4269d0", weight="bold")
fig.text(0.75, 0.92, "4 ParkSeg12k tiles (45 other US cities)", ha="center", fontsize=12, color="#c58b00", weight="bold")
fig.tight_layout(rect=(0, 0, 1, 0.9))
fig.savefig(IMAGES / "training-batch.png", dpi=100)
plt.close(fig)
print("wrote training-batch.png")


# --- 3. Each augmentation on the same crop ------------------------------------------------
# The notebook applies these at random to every Philadelphia crop; here each is shown on its
# own, at the edge of its range so the effect is visible.
rgb, lab = chip_photo_and_labels("c017")
full = rgb.astype("float32")
y0, x0 = 30, 50
crop, crop_lab = full[y0:y0 + CROP, x0:x0 + CROP], lab[y0:y0 + CROP, x0:x0 + CROP]


def contrast(img, k):
    m = img.mean()
    return np.clip((img - m) * k + m, 0, 255)


panels = [
    ("Original chip (153.6 m)", full, lab),
    ("Random crop (134 m)", crop, crop_lab),
    ("Rotate 90°", np.rot90(crop), np.rot90(crop_lab)),
    ("Flip", crop[:, ::-1], crop_lab[:, ::-1]),
    ("Brighter (×1.15)", np.clip(crop * 1.15, 0, 255), None),
    ("Darker (×0.85)", crop * 0.85, None),
    ("Lower contrast (×0.85)", contrast(crop, 0.85), None),
    ("Warmer colour (R ×1.05, B ×0.95)", np.clip(crop * np.array([1.05, 1.0, 0.95]), 0, 255), None),
]
fig, axes = plt.subplots(2, 4, figsize=(14, 7.4))
for ax, (title, img, img_lab) in zip(axes.flat, panels):
    show(ax, img, img_lab, title)
fig.text(0.5, 0.01, "Geometric changes (top) move the labels with the photo. Colour changes (bottom) change the photo only.",
         ha="center", fontsize=11, color="#555")
fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=2.5)
fig.savefig(IMAGES / "augmentations.png", dpi=100)
plt.close(fig)
print("wrote augmentations.png")
