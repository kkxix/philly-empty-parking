---
title: Finding parking lots
---

# 2. Finding parking lots

The first model takes an aerial photo and marks every pixel that is surface parking. This page covers how it was chosen, how it was tested and trained on Philadelphia, and what it found citywide.

```js
// All the data this page draws. Each file is made by a script in report/analysis/.
const benchmark = FileAttachment("data/parkseg_benchmark.csv").csv({typed: true});
const zeroShot = FileAttachment("data/zero_shot_on_labels.csv").csv({typed: true});
const consistency = FileAttachment("data/year_consistency.csv").csv({typed: true});
const chips = FileAttachment("data/validation_chips.geojson").json();
const districts = FileAttachment("data/districts.geojson").json();
const city = FileAttachment("data/city.geojson").json();
const trainingLog = FileAttachment("data/training_log.csv").csv({typed: true});
const finetuneTest = FileAttachment("data/finetune_test.csv").csv({typed: true});
const lotSizes = FileAttachment("data/lot_sizes.csv").csv({typed: true});
const u = FileAttachment("data/uncertainty.json").json();   // error ranges, from analysis/9_uncertainty.py
```

## 2.1 Which imagery?

The project started with **NAIP**, the US Department of Agriculture's national aerial imagery. But NAIP flew Pennsylvania only twice since 2018 (2019 and 2022), at 60 cm. The **City of Philadelphia's own orthophotos** are flown every spring at **7.5 cm**, and seven years are online (2018–2020 and 2022–2025). At that resolution individual cars and stall lines are sharp, so the City imagery became the only source.

## 2.2 Which model?

Rather than train from scratch, the project starts from **ParkSeg** (Qiam, Devunuri & Lehe, WACV 2025), whose authors trained several segmentation models on 12,000 parking tiles from 45 US cities and released them. Four candidates were compared.

**On ParkSeg's own test tiles** (48 tiles, 30 cm), all four do well, and the big OneFormer is only slightly ahead:

```js
Inputs.table(benchmark, {
  columns: ["model", "input", "parking_iou", "miou", "seconds_per_tile"],
  header: {model: "Model", input: "Input bands", parking_iou: "Parking IoU", miou: "Mean IoU", seconds_per_tile: "Seconds per tile (laptop)"},
  format: {parking_iou: d3.format(".3f"), miou: d3.format(".3f"), seconds_per_tile: (d) => d ?? "–"},
  select: false
})
```

<div class="note" label="What is IoU?">

**IoU** (intersection over union) is the standard score for a segmentation: the overlap between the predicted parking and the true parking, divided by their combined area. 1 is perfect; 0 is no overlap.

</div>

**On Philadelphia, against the hand labels** (40 chips with parking, described in 2.3), with no training on Philadelphia at all:

```js
Plot.plot({
  marginLeft: 260,
  height: 300,
  x: {domain: [0, 1], label: "Parking IoU against hand labels →", grid: true},
  y: {label: null},
  color: {legend: true, domain: ["needs NAIP (another year, 60 cm)", "City photo only"], range: ["#bbb", "#4269d0"]},
  marks: [
    Plot.barX(zeroShot, {
      y: (d) => `${d.model} · ${d.input}`,
      x: "parking_iou",
      fill: (d) => (d.input.includes("NAIP") ? "needs NAIP (another year, 60 cm)" : "City photo only"),
      sort: {y: "-x"}
    }),
    Plot.text(zeroShot, {y: (d) => `${d.model} · ${d.input}`, x: "parking_iou", text: (d) => d.parking_iou.toFixed(2), dx: 14}),
    Plot.ruleX([0])
  ]
})
```

**And on the same lot, year after year.** A lot that barely changed between 2018 and 2025 was run through each model for all seven years. A good model should draw nearly the same outline each year; one that jumps around is reacting to shadows, lighting and how many cars are parked:

```js
Plot.plot({
  marginLeft: 180,
  height: 140,
  x: {domain: [0.7, 0.9], label: "Agreement between consecutive years (IoU) →", grid: true},
  y: {label: null},
  marks: [
    Plot.ruleY(consistency, {y: "model", x1: "worst_pair", x2: "mean_consecutive_iou", stroke: "#999"}),
    Plot.dot(consistency, {y: "model", x: "worst_pair", fill: "white", stroke: "#4269d0", r: 5, title: () => "worst pair of years"}),
    Plot.dot(consistency, {y: "model", x: "mean_consecutive_iou", fill: "#4269d0", r: 6, title: () => "average"})
  ]
})
```

<p class="caption">Filled dot: average agreement between consecutive years. Open dot: the worst pair of years.</p>

<div class="tip" label="Decision">

**SegFormer-B5, using the City photo only.** It is not the top zero-shot score (OneFormer on NAIP is 0.01 higher), but it is close behind and:

- needs **only the City photo**, so every year from 2018 to 2025 is a self-contained input. The NAIP versions borrow a near-infrared band from a different year and season;
- is the **steadiest from year to year**, which matters for a multi-year study;
- is **3 to 5 times faster** (85M parameters vs 219M), which matters for running the whole city;
- has a simple per-pixel design that is **easy to fine-tune**.

</div>

## 2.3 A hand-labelled Philadelphia validation set

To measure accuracy honestly, 80 **chips** (153.6 m squares) were sampled at random across the city and every parking lot in them was drawn by hand in QGIS, on the 7.5 cm 2022 imagery.

- **Stratified sample:** half the chips come from places where OpenStreetMap or City land-use data suggest parking, half from everywhere else (to measure false alarms). Each chip carries a weight so results can be scaled back to the whole city ("citywide" scores below).
- **Spread out:** at most one chip per 1 km block, spread across all 18 planning districts.
- **Split:** 40 chips for training and choosing settings, 40 kept aside and scored once at the end (**test**).
- **Labelling rules:** stalls and drive aisles up to the pavement edge; landscaped islands, sidewalks, streets and house driveways excluded; rooftop decks included when cars are visible. (The full rules are in `parkseg-validation/LABELING_GUIDE.md`.)

```js
Plot.plot({
  projection: {type: "transverse-mercator", rotate: [75.15, 0], domain: city},
  height: 560,
  color: {legend: true, domain: ["test", "dev"], range: ["#d7191c", "#2c7bb6"], label: "Chip use"},
  marks: [
    Plot.geo(districts, {stroke: "#bbb", strokeWidth: 0.7}),
    Plot.geo(city, {stroke: "currentColor"}),
    Plot.dot(chips.features, Plot.centroid({fill: (d) => d.properties.split, r: 5, stroke: "white", tip: true,
      title: (d) => `${d.properties.chip_id}: ${d.properties.stratum}, ${d.properties.split}`}))
  ]
})
```

<p class="caption">The 80 labelled chips. Red: test chips, never used in training. Blue: dev chips, used for training (32) and validation (8).</p>

**What the labels look like.** Four close-ups of labelled chips, the photo on top and the hand-drawn parking below:

![Close-ups of four hand-labelled chips](./images/label-examples.png)

<p class="caption">From left: a large shopping-centre lot (c017), a narrow lot along a creek plus a small one by a building (c021), an L-shaped lot wrapping a building, with the separate lot below kept as its own polygon (c029), and two small lots between buildings (c033). Each chip is 153.6 m across.</p>

## 2.4 Fine-tuning on Philadelphia

The released SegFormer-B5 was trained further on the **32 training chips** (with 8 more to decide when to stop), on Kaggle's free GPUs.

**Mixing in ParkSeg tiles.** Every training batch was half Philadelphia, half ParkSeg12k, so 32 chips couldn't make the model forget what it learned from 12,000. Each step, the model saw 8 crops of 448 × 448 pixels (134 m at 30 cm):

![One training batch: 4 Philadelphia crops and 4 ParkSeg12k tiles](./images/training-batch.png)

<p class="caption">An example batch. Blue frames: random crops of Philadelphia training chips, with your labels. Gold frames: ParkSeg12k tiles from other US cities, with ParkSeg's labels (note their looser outlines). Some crops contain little or no parking, which teaches the model what isn't a lot.</p>

**Augmentation.** Each Philadelphia crop was changed at random every time it was used, so 32 chips looked like many more. Geometric changes (crop position, rotation in 90° steps, flip) are safe for aerial photos, which have no "up". Colour changes (brightness and contrast ±15%, colour balance ±5% per channel) imitate the differences between flight years: sun angle, haze and camera.

![Each augmentation applied to the same chip](./images/augmentations.png)

<p class="caption">Each augmentation on its own, at the edge of its range. In training they were combined at random: a crop might be rotated, flipped, slightly darker and slightly warmer all at once.</p>

**Early stopping.** The 8 validation chips were scored every 100 steps, and the best checkpoint was kept.

```js
Plot.plot({
  height: 220,
  x: {label: "Training step →"},
  y: {domain: [0.4, 0.7], label: "↑ Validation IoU", grid: true},
  marks: [
    Plot.ruleY([trainingLog[0].val_iou], {stroke: "#999", strokeDasharray: "4,3"}),
    Plot.text([trainingLog[0]], {x: 1200, y: "val_iou", text: () => "before fine-tuning", dy: -8, fill: "#888", textAnchor: "end"}),
    Plot.line(trainingLog, {x: "step", y: "val_iou", stroke: "#4269d0"}),
    Plot.dot(trainingLog, {x: "step", y: "val_iou", fill: "#4269d0", tip: true}),
    Plot.dot(trainingLog.filter((d) => d.val_iou === d3.max(trainingLog, (e) => e.val_iou)), {x: "step", y: "val_iou", r: 7, stroke: "#d7191c"})
  ]
})
```

<p class="caption">Validation is only 8 chips, so the curve is noisy. The best checkpoint (circled, step 600) was kept.</p>

**Test results.** Scored once on the 40 test chips, both models at a 0.5 threshold. "Sample" treats every chip equally; "citywide" uses the sampling weights to estimate performance across the whole city, where most land has no parking (so false alarms count more).

```js
const metricNames = {"parking IoU": "Parking IoU", precision: "Precision", recall: "Recall", "lot recall": "Lots found", "lot precision": "Lots that are real"};
const testLong = finetuneTest.flatMap((row) =>
  Object.entries(metricNames).map(([key, label]) => ({weighting: row.weighting, model: row.model, metric: label, value: row[key]}))
);
```

```js
Plot.plot({
  height: 300,
  marginBottom: 40,
  fx: {label: null, domain: Object.values(metricNames)},
  x: {axis: null, domain: ["zero-shot", "fine-tuned"]},
  y: {domain: [0, 1], grid: true, label: "↑ Score"},
  color: {legend: true, domain: ["zero-shot", "fine-tuned"], range: ["#bbb", "#4269d0"]},
  marks: [
    Plot.barY(testLong.filter((d) => d.weighting === "citywide"), {fx: "metric", x: "model", y: "value", fill: "model"}),
    Plot.text(testLong.filter((d) => d.weighting === "citywide"), {fx: "metric", x: "model", y: "value", text: (d) => d.value.toFixed(2), dy: -7}),
    Plot.ruleY([0])
  ]
})
```

```js
Inputs.table(finetuneTest, {
  columns: ["weighting", "model", "parking IoU", "IoU 95% CI", "precision", "recall", "area error"],
  header: {weighting: "Weighting", model: "Model", "parking IoU": "Parking IoU", "IoU 95% CI": "95% interval", precision: "Precision", recall: "Recall", "area error": "Total area error"},
  format: {"parking IoU": d3.format(".3f"), precision: d3.format(".2f"), recall: d3.format(".2f"), "area error": d3.format("+.0%")},
  select: false
})
```

What fine-tuning changed:

- **Parking IoU rose from 0.42 to 0.57 citywide** (0.53 to 0.67 on the sample). A paired bootstrap over test chips puts the citywide gain at +0.10 (95% interval −0.01 to +0.19; the sample gain, +0.07, has an interval of +0.02 to +0.13).
- **False alarms fell sharply:** precision went from 0.43 to 0.72. Out of the box the model called roofs, roads and truck yards parking; fine-tuning taught it Philadelphia's look and this project's labelling rules.
- **The total parking area is now almost exactly right:** the fine-tuned model's total is within about 1.5% of the hand-labelled total (zero-shot: more than double), which is what matters for measuring how much parking a city has. With only 40 test chips that figure is uncertain: resampling them puts the true citywide area between ${Math.round((1 - u.lot_area.ratio_95[0]) * 100)}% below and ${Math.round((u.lot_area.ratio_95[1] - 1) * 100)}% above the mapped total (95%).
- **The cost is some missed lots:** recall fell from 0.92 to 0.73, mostly small lots and lot edges.

![Test chips where fine-tuning helped most (top) and least (bottom)](./images/finetune-gains-and-losses.png)

<p class="caption">Test chips with the biggest gains (top) and losses (bottom). Yellow: hand labels. Blue: before fine-tuning. Red: after.</p>

## 2.5 The citywide map

The fine-tuned model was run over the whole city on the 2022 imagery, in 1,093 overlapping tiles of 614 m, on Kaggle (about an hour). Pixels above 0.5 probability became lot polygons; polygons under 100 m² were dropped.

```js
const totalArea = d3.sum(lotSizes, (d) => d.area_m2);
```

<div class="grid grid-cols-3">
  <div class="card"><h2>Lots</h2><span class="big">${lotSizes.length.toLocaleString()}</span></div>
  <div class="card"><h2>Surface parking</h2><span class="big">${(totalArea / 1e6).toFixed(1)} km²</span><br>${(totalArea / 1e4).toFixed(0)} hectares<br><span class="range">95% range ${u.lot_area.km2_95[0].toFixed(1)}–${u.lot_area.km2_95[1].toFixed(1)} km²</span></div>
  <div class="card"><h2>Median lot</h2><span class="big">${Math.round(d3.median(lotSizes, (d) => d.area_m2)).toLocaleString()} m²</span><br>about ${Math.round(d3.median(lotSizes, (d) => d.area_m2) / 30)} spaces</div>
</div>

```js
Plot.plot({
  projection: {type: "transverse-mercator", rotate: [75.15, 0], domain: city},
  height: 560,
  color: {type: "linear", scheme: "oranges", legend: true, label: "Share of district land that is surface parking", tickFormat: "%"},
  marks: [
    Plot.geo(districts, {fill: (d) => d.properties.parking_share, stroke: "white", tip: true,
      title: (d) => `${d.properties.district}\n${d.properties.lots} lots, ${d.properties.parking_ha.toFixed(0)} ha\n${(d.properties.parking_share * 100).toFixed(1)}% of the district`}),
    Plot.geo(city, {stroke: "currentColor"})
  ]
})
```

```js
Plot.plot({
  height: 220,
  x: {type: "log", label: "Lot size (m², log scale) →", tickFormat: "~s"},
  y: {label: "↑ Number of lots", grid: true},
  marks: [Plot.rectY(lotSizes, Plot.binX({y: "count"}, {x: "area_m2", thresholds: d3.ticks(2, 6, 40).map((d) => 10 ** d), fill: "#4269d0"})), Plot.ruleY([0])]
})
```

<p class="caption">Most lots are small (a few dozen spaces), but a few giants, such as the sports-complex lots in South Philadelphia, hold a large share of the total area.</p>

<div class="warning" label="Known weaknesses of the lot map">

On the test chips, 3 to 4 in 10 labelled lots are missed or less than half covered (lot recall 0.61 citywide, 0.71 sample), and 2 to 3 in 10 predicted lots are not real parking (lot precision 0.74 citywide, 0.82 sample): truck yards, loading areas, wide private driveways. Spot checks also suggest the model may **miss lots that are completely empty**, if parked cars are one of its cues. That would make this project's estimate of empty parking an *under*count.

</div>

<style>
.big { font-size: 2rem; font-weight: 700; }
.range { color: var(--theme-foreground-muted); font-size: 0.85rem; }
.caption { color: var(--theme-foreground-muted); font-size: 0.9rem; margin-top: -0.5rem; }
</style>
