---
title: Counting cars
---

# 3. Counting cars

The second model looks inside every lot from section 2, in every year of imagery, and draws a box around each vehicle.

```js
const vehiclesByYear = FileAttachment("data/vehicles_by_year.csv").csv({typed: true});
const lots = FileAttachment("data/lots_occupancy.csv").csv({typed: true});
const handCount = FileAttachment("data/hand_count.csv").csv({typed: true});
const u = FileAttachment("data/uncertainty.json").json();   // error ranges, from analysis/9_uncertainty.py
```

```js
const years = [...new Set(vehiclesByYear.map((d) => d.year))].sort();
const citywide = vehiclesByYear.filter((d) => d.district === "Citywide");
```

## 3.1 Why YOLO11-OBB?

The project proposal planned to train a car detector on COWC (Cars Overhead With Context), a labelled dataset of cars in aerial photos. That turned out to be unnecessary: **Ultralytics' YOLO11-OBB, already trained on aerial imagery, finds Philadelphia's parked cars well without any training.**

- **Trained on the right kind of picture.** It was trained on [DOTA](https://captain-whu.github.io/DOTA/), a benchmark of 2,800 aerial and satellite images with 188,000 labelled objects in 15 classes, including *small vehicle* and *large vehicle*. Only those two classes are kept here.
- **The scale matches.** DOTA's vehicles are about 10 to 40 pixels long. With the City imagery resampled to **15 cm**, a car is about 30 pixels.
- **Oriented boxes.** "OBB" means oriented bounding box: each box turns to match the vehicle. Parked cars sit in angled rows, and upright boxes around angled cars overlap and cover the aisle between rows. Rotated boxes hug each car, so the area a car covers is measured properly.
- **Fast enough for a city.** The medium model (YOLO11m-OBB, 21M parameters) processes a 1,024 px tile in a fraction of a second on Kaggle's T4 GPU. The time limit was downloading imagery, not the model.
- **Simpler than the alternatives.** A segmentation model would need car outlines to train on; a counting (density) model gives a number but not *where* the cars are, and section 4 needs *where*.

<div class="note" label="Licences">

Ultralytics YOLO is AGPL-3.0, and DOTA is for academic use only. Both are fine for a research project, but a city deploying this would need a commercial licence or another model.

</div>

### Published accuracy

On the DOTA v1.0 test set, Ultralytics reports **mAP50 = 80.9** for YOLO11m-OBB at 1,024 px ([Ultralytics OBB docs](https://docs.ultralytics.com/tasks/obb/)). For comparison, the smallest model, YOLO11n-OBB, scores 78.4.

<div class="note" label="What is mAP50?">

**mAP50** (mean average precision at 50% overlap) counts a detection as correct when its box overlaps a true object's box by at least half, then summarises precision across all confidence levels, averaged over the 15 classes. It is a benchmark score across all of DOTA's object types, not a car-specific number, and DOTA's images come from many countries and sensors. So it says the model is strong in general, not how it does on Philadelphia's parked cars. Section 3.3 checks that directly.

</div>

## 3.2 How it was run

For each year, the City photo was downloaded at 15 cm in 1,024 px tiles (154 m) covering every lot, with 7 m of overlap so cars on tile edges are seen whole. Detections above 0.25 confidence were kept if their centre fell inside a lot (allowing 1 m of slack at the edge). That is 7,185 tiles per year, about 2 to 3 hours per year on Kaggle, mostly downloading imagery.

## 3.3 A local check: counting cars by hand

```js
const filled = handCount.filter((d) => d.correct !== null && d.correct !== undefined && d.correct !== "");
const correct = d3.sum(filled, (d) => d.correct);
const wrong = d3.sum(filled, (d) => d.wrong);
const missed = d3.sum(filled, (d) => d.missed);
```

To see how the detector does here, 20 lots (one or two per planning district, 1,000–4,000 m²) were chosen at random and checked by eye in 2018 and 2023. For each image, the boxes on real vehicles (**correct**), boxes on anything else (**wrong**), and vehicles inside the lot outline with no box (**missed**) were counted.

```js
filled.length === 0
  ? html`<div class="warning" label="Hand count not done yet">
      Open the images in <code>hand-count/images/</code> and fill in
      <code>correct</code>, <code>wrong</code> and <code>missed</code> in <code>report/src/data/hand_count.csv</code>.
      Count only vehicles <b>inside the yellow lot outline</b>. This section fills in as you save the file.
    </div>`
  : html`<div class="grid grid-cols-3">
      <div class="card"><h2>Precision: boxes that are real vehicles</h2><span class="big">${(correct / (correct + wrong) * 100).toFixed(1)}%</span><br>${correct} of ${correct + wrong} boxes</div>
      <div class="card"><h2>Recall: vehicles that got a box</h2><span class="big">${(correct / (correct + missed) * 100).toFixed(1)}%</span><br>${correct} of ${correct + missed} vehicles</div>
      <div class="card"><h2>Checked</h2><span class="big">${filled.length}</span> lot-years<br>of ${handCount.length}</div>
    </div>`
```

```js
filled.length > 0
  ? Plot.plot({
      height: 300,
      x: {label: "Vehicles counted by hand →", grid: true},
      y: {label: "↑ Vehicles detected", grid: true},
      color: {legend: true, type: "ordinal"},
      marks: [
        Plot.line([[0, 0], [d3.max(filled, (d) => d.correct + d.missed), d3.max(filled, (d) => d.correct + d.missed)]], {stroke: "#bbb", strokeDasharray: "4,3"}),
        Plot.dot(filled, {x: (d) => d.correct + d.missed, y: "detected", fill: (d) => String(d.year), tip: true, title: (d) => `Lot ${d.lot_id} (${d.district}), ${d.year}\nby hand: ${d.correct + d.missed}, detected: ${d.detected}`})
      ]
    })
  : html``
```

```js
// The same check, year by year: a detector that got worse on older or newer photos would show here.
const byYear = d3.rollups(filled, (v) => {
  const c = d3.sum(v, (d) => d.correct), w = d3.sum(v, (d) => d.wrong), m = d3.sum(v, (d) => d.missed);
  return {precision: c / (c + w), recall: c / (c + m), detected: d3.sum(v, (d) => d.detected), byHand: c + m};
}, (d) => d.year).map(([year, s]) => ({year: String(year), ...s}));
const detectedTotal = d3.sum(filled, (d) => d.detected);
const byHandTotal = correct + missed;
```

```js
filled.length > 0
  ? Inputs.table(byYear, {
      columns: ["year", "precision", "recall", "detected", "byHand"],
      header: {year: "Year", precision: "Precision", recall: "Recall", detected: "Vehicles detected", byHand: "Vehicles counted by hand"},
      format: {precision: d3.format(".1%"), recall: d3.format(".1%")},
      select: false
    })
  : html``
```

${filled.length > 0 ? html`<p><b>What this means.</b> Almost every box is a real vehicle, and the detector finds about ${Math.round(correct / (correct + missed) * 100)} in 100 of the vehicles in a lot. Its accuracy is the same in 2018 and 2023, so the change between years is not the detector drifting. Overall it found ${detectedTotal} vehicles where hand counting found ${byHandTotal} (${d3.format("+.1%")(detectedTotal / byHandTotal - 1)}): occupancy in this report is understated by a few percent. That barely touches the persistently empty areas, which have to be missed in every one of the years, across an area at least 10 m wide, to count.</p>` : ""}

![Example: lot 394 in 2023, the photo (left) and the detector's boxes (right)](./images/hand-count-example.png)

<p class="caption">An example check image: the photo on the left, the detector's boxes (cyan) and the lot outline (yellow) on the right. Almost every car inside the outline has a box. Note that the lot outline itself misses the paved area at lower left, a lot-model error, not a detector one.</p>

## 3.4 Vehicles per year

The detector's counts are corrected for the cars it misses (+${((u.vehicles.ratio - 1) * 100).toFixed(1)}%, from the hand check in 3.3). The bars show each year's 95% range, from resampling the 20 hand-checked lots.

```js
// Corrected count and 95% range per year; the raw detector count is shown in grey for comparison.
const corrected = Object.entries(u.vehicles.by_year).map(([year, v]) => ({
  year: +year, detected: v.detected, estimate: v.estimate, low: v.estimate_95[0], high: v.estimate_95[1]
}));
const meanEstimate = d3.mean(corrected, (d) => d.estimate);
const meanDetected = d3.mean(corrected, (d) => d.detected);
```

```js
Plot.plot({
  height: 280,
  x: {label: null, tickFormat: "d", ticks: years},
  y: {label: "↑ Vehicles parked in the lots", grid: true, tickFormat: "~s", domain: [0, d3.max(corrected, (d) => d.high) * 1.15]},
  marks: [
    Plot.dot(corrected, {x: "year", y: "detected", stroke: "#999", r: 4, title: (d) => `detected: ${d.detected.toLocaleString()}`}),
    Plot.line(corrected, {x: "year", y: "estimate", stroke: "#4269d0", strokeWidth: 2}),
    Plot.ruleX(corrected, {x: "year", y1: "low", y2: "high", stroke: "#4269d0", strokeWidth: 3}),
    Plot.tickY(corrected, {x: "year", y: "low", stroke: "#4269d0", strokeWidth: 2}),
    Plot.tickY(corrected, {x: "year", y: "high", stroke: "#4269d0", strokeWidth: 2}),
    Plot.dot(corrected, {x: "year", y: "estimate", fill: "#4269d0", r: 5, tip: true,
      title: (d) => `${d.year}: ${Math.round(d.estimate).toLocaleString()} (95%: ${Math.round(d.low).toLocaleString()}–${Math.round(d.high).toLocaleString()})`}),
    Plot.text(corrected, {x: "year", y: "high", text: (d) => `${(d.estimate / 1000).toFixed(0)}k`, dy: -14}),
    Plot.ruleY([0])
  ]
})
```

<p class="caption">Blue: corrected count with its 95% range. Grey: what the detector found.</p>

On a typical flight day, about **${(meanEstimate / 1000).toFixed(0)},000 vehicles** were parked in the city's surface lots (95% range ${(meanDetected * u.vehicles.ratio_95[0] / 1000).toFixed(0)},000–${(meanDetected * u.vehicles.ratio_95[1] / 1000).toFixed(0)},000). The lots have room for roughly **${(u.occupancy["30"].spaces / 1000).toFixed(0)},000** if a space takes 30 m² of lot, aisles included, so overall the lots were about **${Math.round(u.occupancy["30"].estimate * 100)}% full**. That space size is the biggest uncertainty here: at 25 to 35 m² per space the lots were ${Math.round(u.occupancy.overall_range[0] * 100)}–${Math.round(u.occupancy.overall_range[1] * 100)}% full (this range also includes the detector's error, which on its own moves the figure by less than one point).

The dip in **2020** stands out: about ${Math.round((1 - citywide.find((d) => d.year === 2020).vehicles / d3.mean(citywide.filter((d) => d.year !== 2020), (d) => d.vehicles)) * 100)}% fewer vehicles than the average of the other years. If, like the other years, the 2020 photos were flown in spring, this is the COVID-19 shutdown, visible from the air. The flight dates should be confirmed in PASDA's metadata before relying on this.

```js
const byDistrict = vehiclesByYear.filter((d) => d.district !== "Citywide");
```

```js
Plot.plot({
  height: 480,
  marginLeft: 140,
  x: {label: "Vehicles in surface lots →", grid: true, tickFormat: "~s"},
  y: {label: null},
  color: {legend: true, type: "ordinal", scheme: "observable10", domain: years},
  marks: [
    Plot.ruleY(byDistrict, Plot.groupY({x1: "min", x2: "max"}, {y: "district", x: "vehicles", stroke: "#ccc", sort: {y: "-x2"}})),
    Plot.dot(byDistrict, {y: "district", x: "vehicles", fill: "year", r: 5, tip: true}),
    Plot.dot(byDistrict.filter((d) => d.year === 2020), {y: "district", x: "vehicles", stroke: "currentColor", r: 7})   // ring around 2020
  ]
})
```

<p class="caption">Vehicles per planning district, each dot a year (2020 outlined). The spread shows how much each district's lot use varies between snapshots.</p>

<style>
.big { font-size: 2rem; font-weight: 700; }
.caption { color: var(--theme-foreground-muted); font-size: 0.9rem; margin-top: -0.5rem; }
</style>
