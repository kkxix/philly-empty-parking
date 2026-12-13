---
title: Persistently empty parking
---

# 4. Persistently empty parking

Section 2 found the lots; section 3 found the vehicles in them, year by year. This page puts the two together: **how much of the city's parking is empty every time we look?**

```js
import {parkingMap, OCCUPANCY_COLORS, PHOTO_YEARS} from "./components/parking-map.js";

const lots = FileAttachment("data/lots_occupancy.csv").csv({typed: true});
const yearsOccupied = FileAttachment("data/years_occupied.csv").csv({typed: true});
const districts = FileAttachment("data/districts.geojson").json();
const city = FileAttachment("data/city.geojson").json();
const lotShapes = FileAttachment("data/lots.geojson").json();
const emptyShapes = FileAttachment("data/persistently_empty.geojson").json();
const u = FileAttachment("data/uncertainty.json").json();   // error ranges, from analysis/9_uncertainty.py
```

```js
const years = Object.keys(lots[0]).filter((k) => k.startsWith("veh_20")).map((k) => +k.slice(4));
const lotArea = d3.sum(lots, (d) => d.area_m2);
const emptyEveryYear = d3.sum(lots, (d) => d.empty_all_years_m2);
const openEmpty = d3.sum(lots, (d) => d.open_empty_m2);
const bigLots = lots.filter((d) => d.area_m2 >= 2000);
```

## 4.1 How "persistently empty" is measured

Each lot is divided into a grid of 1 m squares. For every year, a square counts as **occupied** if any vehicle box covers it. Adding up the years gives each square a score from 0 (never occupied) to ${years.length} (occupied in every year).

```js
Plot.plot({
  height: 240,
  x: {label: "Number of years (out of " + years.length + ") a square metre had a vehicle on it", tickFormat: "d"},
  y: {label: "↑ Share of all lot area", tickFormat: "%", grid: true},
  marks: [
    Plot.barY(yearsOccupied, {x: "years_occupied", y: "share", fill: (d) => (d.years_occupied === 0 ? "#ff00ff" : "#4269d0")}),
    Plot.text(yearsOccupied, {x: "years_occupied", y: "share", text: (d) => `${(d.share * 100).toFixed(0)}%`, dy: -8}),
    Plot.ruleY([0])
  ]
})
```

**${Math.round((emptyEveryYear / lotArea) * 100)}% of all lot area never had a vehicle on it** in any of the ${years.length} years. But that overstates the waste: every lot needs **drive aisles**, and no car ever parks in an aisle. An aisle is about 6 to 7 m wide, with parked cars on either side.

So the project counts only empty areas that are **at least 10 m wide** in every direction, too wide to be an aisle (technically, a morphological *opening* with a 10 m disc). Those are **persistently empty space**: places where whole rows of stalls sat empty in every photo.

<div class="grid grid-cols-3">
  <div class="card"><h2>All lot area</h2><span class="big">${(lotArea / 1e6).toFixed(1)} km²</span></div>
  <div class="card"><h2>Never had a vehicle (incl. aisles)</h2><span class="big">${(emptyEveryYear / 1e6).toFixed(1)} km²</span><br>${Math.round((emptyEveryYear / lotArea) * 100)}% of lot area</div>
  <div class="card"><h2>Persistently empty space (≥10 m wide)</h2><span class="big" style="color:#ff00ff">${(openEmpty / 1e6).toFixed(1)} km²</span><br>${Math.round((openEmpty / lotArea) * 100)}% of lot area · ${((openEmpty / 1e6) / 2.59).toFixed(1)} sq mi<br><span class="range">range ${u.empty_space.range_km2[0].toFixed(1)}–${u.empty_space.range_km2[1].toFixed(1)} km² (see 4.6)</span></div>
</div>

## 4.2 How full do lots get?

A lot's **peak occupancy** is its highest vehicle count across the years, divided by its rough capacity (lot area ÷ 30 m² per space). Even at its fullest, a lot at 40% peak occupancy had more than half its spaces empty.

```js
Plot.plot({
  height: 260,
  x: {label: "Peak occupancy: the fullest the lot was in any year →", tickFormat: "%", domain: [0, 1.5]},
  y: {label: "↑ Number of lots (2,000 m² or more)", grid: true},
  color: {type: "threshold", domain: OCCUPANCY_COLORS.slice(1).map((d) => d[0]), range: OCCUPANCY_COLORS.map((d) => d[1])},
  marks: [
    Plot.rectY(bigLots, Plot.binX({y: "count"}, {x: (d) => Math.min(d.peak_occupancy, 1.49), fill: (d) => Math.min(d.peak_occupancy, 1.49), thresholds: 30})),
    Plot.ruleX([d3.median(bigLots, (d) => d.peak_occupancy)], {stroke: "currentColor", strokeDasharray: "4,3"}),
    Plot.text([d3.median(bigLots, (d) => d.peak_occupancy)], {x: (d) => d, frameAnchor: "top", text: (d) => `median ${Math.round(d * 100)}%`, dx: 6, textAnchor: "start"}),
    Plot.ruleY([0])
  ]
})
```

Of the **${bigLots.length.toLocaleString()} lots of 2,000 m² or more** (about 65 spaces and up), **${Math.round(d3.mean(bigLots, (d) => d.peak_occupancy < 0.5) * 100)}% were never more than half full**, and ${Math.round(d3.mean(bigLots, (d) => d.peak_occupancy < 0.25) * 100)}% never more than a quarter full. (Values above 100% happen where the 30 m² rule underestimates capacity, for example in tightly packed dealer or fleet lots.)

## 4.3 Where is it?

```js
const emptyByDistrict = d3.rollups(lots, (v) => d3.sum(v, (d) => d.open_empty_m2) / 1e4, (d) => d.district)
  .map(([district, ha]) => ({district, ha}));
const emptyHa = new Map(emptyByDistrict.map((d) => [d.district, d.ha]));
```

<div class="grid grid-cols-2">
<div>

```js
Plot.plot({
  height: 470,
  marginLeft: 140,
  x: {label: "Persistently empty space (hectares) →", grid: true},
  y: {label: null},
  marks: [
    Plot.barX(emptyByDistrict, {y: "district", x: "ha", fill: "#ff00ff", sort: {y: "-x"}}),
    Plot.text(emptyByDistrict, {y: "district", x: "ha", text: (d) => d.ha.toFixed(0), dx: 12}),
    Plot.ruleX([0])
  ]
})
```

</div>
<div>

```js
Plot.plot({
  projection: {type: "transverse-mercator", rotate: [75.15, 0], domain: city},
  height: 470,
  color: {scheme: "purples", legend: true, label: "Persistently empty space (ha)"},
  marks: [
    Plot.geo(districts, {fill: (d) => emptyHa.get(d.properties.district), stroke: "white", tip: true,
      title: (d) => `${d.properties.district}: ${emptyHa.get(d.properties.district).toFixed(0)} ha`}),
    Plot.geo(city, {stroke: "currentColor"})
  ]
})
```

</div>
</div>

**Lower South** stands out. It holds the sports complex (Lincoln Financial Field, Citizens Bank Park, the Wells Fargo Center), the Navy Yard and the port. The stadium lots are **event parking**: built for game days, so they are almost always empty on a weekday spring morning. That's a real finding about land use (a very large area for a few dozen days a year), but a different policy question from an underused shopping-centre lot. The table and map below let you separate the two.

## 4.4 The emptiest large lots

```js
const districtChoice = view(Inputs.select(["All districts", ...d3.sort(new Set(lots.map((d) => d.district)))], {label: "District"}));
```

```js
const ranked = d3.sort(bigLots.filter((d) => districtChoice === "All districts" || d.district === districtChoice), (d) => -d.open_empty_m2);
const picked = view(Inputs.table(ranked, {
  columns: ["lot_id", "district", "area_m2", "capacity_est", ...years.map((y) => `veh_${y}`), "peak_occupancy", "open_empty_m2", "open_empty_share"],
  header: {lot_id: "Lot", district: "District", area_m2: "Area (m²)", capacity_est: "≈ Spaces",
    ...Object.fromEntries(years.map((y) => [`veh_${y}`, `${y}`])),
    peak_occupancy: "Peak full", open_empty_m2: "Empty space (m²)", open_empty_share: "Empty share"},
  format: {lot_id: String, area_m2: d3.format(",.0f"), open_empty_m2: d3.format(",.0f"), peak_occupancy: d3.format(".0%"), open_empty_share: d3.format(".0%")},
  multiple: false,
  rows: 12
}));
```

<p class="caption">Lots of 2,000 m² or more, emptiest first. The year columns are vehicle counts. <b>Select a row to fly the map to that lot.</b></p>

## 4.5 Explore the map

Zoomed out, lots are coloured by peak occupancy. **Zoom in** to see the City's aerial photo, pick a **year** below, and **click any lot** to see its numbers and the vehicles the detector found that year (cyan boxes). Magenta areas are persistently empty space.

```js
const year = view(Inputs.radio(PHOTO_YEARS, {label: "Aerial photo year", value: 2022, format: String}));
```

<div class="legend">
${OCCUPANCY_COLORS.map(([, color, label]) => html`<span><i style="background:${color}"></i>${label} peak occupancy</span>`)}
<span><i style="background:#ff00ff55; border:2px solid #ff00ff"></i>persistently empty space</span>
<span><i style="border:2px solid #00ffff"></i>vehicle detected</span>
</div>

```js
const lotMap = parkingMap({
  lots: lotShapes,
  empty: emptyShapes,
  years,
  loadVehicles: () => FileAttachment("data/vehicles.parquet").parquet()
});
display(lotMap.element);
```

```js
lotMap.setYear(year);
if (!years.includes(year)) display(html`<p class="caption">No vehicle detections for ${year} yet: the photo is shown without boxes.</p>`);
```

```js
// When a table row is selected, fly the map to that lot.
if (picked) {
  const feature = lotShapes.features.find((f) => f.properties.lot_id === picked.lot_id);
  const [lon, lat] = d3.geoCentroid(feature);
  lotMap.flyTo([lon, lat], picked.area_m2 > 20000 ? 16 : 17.5);
}
```

## 4.6 How sure are we?

Every headline number in this report rests on two models, each with its own error. This table gives each number a range, using the project's own checks.

```js
const fmt1 = (x) => x.toFixed(1);
const ranges = [
  {figure: "Surface parking area", estimate: `${fmt1(u.lot_area.mapped_km2)} km²`,
   range: `${fmt1(u.lot_area.km2_95[0])}–${fmt1(u.lot_area.km2_95[1])} km²`, kind: "95% interval",
   from: "Area error on the 40 hand-labelled test chips, resampled with their sampling weights"},
  {figure: "Vehicles on a flight day", estimate: `${Math.round(d3.mean(Object.values(u.vehicles.by_year), (v) => v.estimate) / 1000)},000`,
   range: `${Math.round(d3.mean(Object.values(u.vehicles.by_year), (v) => v.estimate_95[0]) / 1000)},000–${Math.round(d3.mean(Object.values(u.vehicles.by_year), (v) => v.estimate_95[1]) / 1000)},000`, kind: "95% interval",
   from: "Detector undercount from the 20 hand-checked lots, resampled"},
  {figure: "How full the lots are", estimate: `${Math.round(u.occupancy["30"].estimate * 100)}%`,
   range: `${Math.round(u.occupancy.overall_range[0] * 100)}–${Math.round(u.occupancy.overall_range[1] * 100)}%`, kind: "assumption range",
   from: "A parking space taking 25 to 35 m² of lot, aisles included (the detector adds under a point)"},
  {figure: "Persistently empty space", estimate: `${fmt1(u.empty_space.km2)} km²`,
   range: `${fmt1(u.empty_space.range_km2[0])}–${fmt1(u.empty_space.range_km2[1])} km²`, kind: "sensitivity range",
   from: "8–12 m width rule, every missed car, and the lot-area range"}
];
```

```js
Inputs.table(ranges, {
  columns: ["figure", "estimate", "range", "kind", "from"],
  header: {figure: "Figure", estimate: "Estimate", range: "Range", kind: "Kind of range", from: "Where the range comes from"},
  width: {figure: 190, estimate: 90, range: 150, kind: 130},
  select: false,
  layout: "auto"
})
```

**Lot area has the widest range.** The model's total was within 1.5% of the hand labels on the 40 test chips, but 40 chips is a small sample, and a handful of heavily weighted chips decide the citywide estimate. Labelling more test chips is the cheapest way to narrow it.

**Vehicle counts are tight.** The detector found 96% of vehicles in the hand check, the same in 2018 and 2023, so the counts are corrected up by ${((u.vehicles.ratio - 1) * 100).toFixed(1)}% with a 95% range of ${((u.vehicles.ratio_95[0] - 1) * 100).toFixed(1)}% to ${((u.vehicles.ratio_95[1] - 1) * 100).toFixed(1)}%.

**Persistently empty space has no ground truth**, so its range is a sensitivity analysis rather than a confidence interval. It changes the choices and shows how much the answer moves:

```js
const byWidth = Object.entries(u.empty_space.by_width_km2).map(([width, km2]) => ({width: `${width} m`, km2}));
```

```js
Plot.plot({
  height: 180,
  marginLeft: 70,
  x: {label: "Persistently empty space (km²) →", grid: true, domain: [0, d3.max(byWidth, (d) => d.km2) * 1.15]},
  y: {label: "Width rule", domain: byWidth.map((d) => d.width)},
  marks: [
    Plot.barX(byWidth, {y: "width", x: "km2", fill: (d) => (d.width === "10 m" ? "#ff00ff" : "#e7a3e7")}),
    Plot.text(byWidth, {y: "width", x: "km2", text: (d) => d.km2.toFixed(1), dx: 16}),
    Plot.ruleX([0])
  ]
})
```

- **Width rule:** counting empty areas at least 8, 10 or 12 m wide gives ${fmt1(u.empty_space.by_width_km2["8"])}, ${fmt1(u.empty_space.by_width_km2["10"])} and ${fmt1(u.empty_space.by_width_km2["12"])} km².
- **Missed cars:** even if every car the detector missed, in every year, had sat in persistently empty space, they would cover at most ${u.empty_space.worst_missed_cars_km2.toFixed(2)} km².
- **Lot area:** scaling by the lot-area range above widens the range to **${fmt1(u.empty_space.range_km2[0])}–${fmt1(u.empty_space.range_km2[1])} km²**. Even the low end is several square kilometres of parking that never had a car.

<p class="caption">Ranges are computed by <code>analysis/9_uncertainty.py</code>.</p>

<link rel="stylesheet" href="npm:maplibre-gl@4.7.1/dist/maplibre-gl.css">

<style>
.big { font-size: 2rem; font-weight: 700; }
.range { color: var(--theme-foreground-muted); font-size: 0.85rem; }
.caption { color: var(--theme-foreground-muted); font-size: 0.9rem; margin-top: -0.5rem; }
.legend { display: flex; flex-wrap: wrap; gap: 0.4rem 1.2rem; font-size: 0.85rem; margin: 0.5rem 0; }
.legend i { display: inline-block; width: 14px; height: 14px; margin-right: 5px; vertical-align: -2px; }
.maplibregl-popup-content { color: #222; }
</style>
