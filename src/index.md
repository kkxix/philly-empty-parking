---
title: The project
toc: false
---

```js
// Headline numbers, computed from the analysis outputs (so they update if the data change).
const lots = FileAttachment("data/lots_occupancy.csv").csv({typed: true});
const yearsOccupied = FileAttachment("data/years_occupied.csv").csv({typed: true});
const u = FileAttachment("data/uncertainty.json").json();   // error ranges, from analysis/9_uncertainty.py
```

```js
const years = Object.keys(lots[0]).filter((k) => k.startsWith("veh_20")).map((k) => +k.slice(4));
const lotAreaKm2 = d3.sum(lots, (d) => d.area_m2) / 1e6;
const openEmptyKm2 = d3.sum(lots, (d) => d.open_empty_m2) / 1e6;
const neverOccupiedShare = yearsOccupied.find((d) => d.years_occupied === 0).share;
```

# How much of Philadelphia's parking is never used?

<p class="lead" style="max-width: 720px;">Surface parking covers a large share of American cities, but a lot of it remains empty even during peak hours. Projects like <a href="https://parkingreform.org/resources/parking-lot-map/">Parking Lot Reform</a> have mapped center city parking lots, but I wanted to see if it is possible to use AI and aerial imagery to map surface parking across the whole city across multiple years. This project maps every surface parking lot in Philadelphia from aerial photos, counts the cars in each one across ${years.length} years of City imagery, and finds the parking that sits empty year after year: land that could be plazas, parks, housing or trees.</p>

<div class="grid grid-cols-4">
  <div class="card"><h2>Surface parking lots found</h2><span class="big">${lots.length.toLocaleString()}</span></div>
  <div class="card"><h2>Area of surface parking</h2><span class="big">${lotAreaKm2.toFixed(1)} km²</span><br>about 4% of the city<br><span class="range">95% range ${u.lot_area.km2_95[0].toFixed(1)}–${u.lot_area.km2_95[1].toFixed(1)} km²</span></div>
  <div class="card"><h2>Lot area with no car in any year</h2><span class="big">${Math.round(neverOccupiedShare * 100)}%</span><br>including drive aisles</div>
  <div class="card"><h2>Open, persistently empty space</h2><span class="big">${openEmptyKm2.toFixed(1)} km²</span><br>areas at least 10 m wide<br><span class="range">range ${u.empty_space.range_km2[0].toFixed(1)}–${u.empty_space.range_km2[1].toFixed(1)} km²</span></div>
</div>

## The pipeline

The project has three models in a row. Each step's output is the next step's input.

```mermaid
flowchart LR
  A["City of Philadelphia<br>aerial photos<br>2018–2025, 7.5 cm"] --> B["<b>1. Find the lots</b><br>SegFormer-B5, fine-tuned<br>on hand-labelled chips"]
  B --> C["7,970 parking lots<br>(2022 map)"]
  C --> D["<b>2. Count the cars</b><br>YOLO11-OBB, pretrained<br>on aerial imagery"]
  A --> D
  D --> E["Vehicles in every lot,<br>every year"]
  E --> F["<b>3. Find the empty space</b><br>square metres with no car<br>in any year"]
  F --> G["Persistently empty<br>parking"]
```

| Section | What it covers |
|---|---|
| [2. Finding parking lots](./lots) | Which segmentation model to use, the hand-labelled validation set, fine-tuning, and the citywide lot map |
| [3. Counting cars](./occupancy) | Why a pretrained oriented-box detector, its published and local accuracy, and vehicles per year |
| [4. Persistently empty parking](./empty-parking) | Citywide statistics and an interactive map to explore every lot yourself |
| [5. What could go there](./potential) | Parking-lot plazas like Toronto's PlazaPOPS, drawn to scale on Philadelphia's emptiest lots |

## Data

| Source | Used for |
|---|---|
| **City of Philadelphia orthophotos** (2018, 2019, 2020, 2022, 2023, 2024, 2025), 3-inch (7.5 cm) resolution, flown in spring, served by [PASDA](https://www.pasda.psu.edu/) | Everything: finding lots (resampled to 30 cm) and counting cars (15 cm) |
| **ParkSeg12k** (Qiam, Devunuri & Lehe, WACV 2025): 12,000 labelled parking tiles from 45 US cities, and the authors' released models | Starting point for the lot model |
| **DOTA** aerial object-detection benchmark, through Ultralytics' pretrained YOLO11-OBB | The car detector |
| **80 hand-labelled chips** of Philadelphia, drawn for this project in QGIS | Training and testing the lot model |
| **City limits and planning districts**, City of Philadelphia (OpenDataPhilly) | Summaries by district |

## How to read the results

- **"Empty" means empty when the plane flew over.** The City flies on spring days, once a year. Five snapshots can't measure average occupancy, but an area that is empty in all of them was very unlikely to be heavily used. If the snapshots were independent, an area empty in all ${years.length} has a daytime occupancy below about ${Math.round((1 - Math.pow(0.05, 1 / years.length)) * 100)}% (95% confidence). They aren't fully independent (the same weekday-ish timing, the same season), so treat this as a screen for likely-underused space, not a measurement.
- **One lot map for every year.** Lots were mapped once, from 2022 imagery, and the same outlines are used for every year.
- **Two models' errors add up.** The lot model misses some lots and includes some non-parking pavement; the car detector misses some cars. Sections 2 and 3 measure both.
- **Every headline number has a range.** The small grey ranges come from the project's own checks: the 40 hand-labelled test chips (lot area), the 20 hand-checked lots (vehicle counts) and a sensitivity analysis (empty space). [Section 4.6](./empty-parking#4-6-how-sure-are-we) explains them.

<style>
.lead { font-size: 1.15rem; line-height: 1.5; }
.big { font-size: 2rem; font-weight: 700; }
.range { color: var(--theme-foreground-muted); font-size: 0.85rem; }
</style>
