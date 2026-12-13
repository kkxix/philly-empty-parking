---
title: What could go there
---

# 5. What could go there

```js
import {sitesMap, FOOTPRINT_COLORS} from "./components/parking-map.js";

const lots = FileAttachment("data/lots_occupancy.csv").csv({typed: true});
const sites = FileAttachment("data/example_sites.geojson").json();
const footprints = FileAttachment("data/example_footprints.geojson").json();
const u = FileAttachment("data/uncertainty.json").json();   // error ranges, from analysis/9_uncertainty.py
```

```js
const years = Object.keys(lots[0]).filter((k) => k.startsWith("veh_20")).map((k) => +k.slice(4));
const openEmpty = d3.sum(lots, (d) => d.open_empty_m2);
const PORCH_M2 = 15.2 * 172.2;      // The Porch: 50 ft × 565 ft
const WEXPOPS_M2 = 13.5 * 11;       // WexPOPS: 10 parking spaces
```

Parking that sits empty in every photo is land waiting for a better use. Converting a lot permanently, to housing or a park, is slow and expensive. But there is a cheaper, faster first step that cities and community groups have already tested: **put public space on the part of the lot nobody parks on.**

## Precedents

<div class="grid grid-cols-2">
<div class="card">

### PlazaPOPS (Toronto)

A non-profit that builds temporary public plazas in **strip-mall parking lots** in Toronto's inner suburbs, where the parking lot is often the only open space within walking distance. It grew out of Daniel Rotsztain's 2018 landscape architecture thesis.

- **WexPOPS** (2019), the first: six weeks in **ten parking spaces** in the middle of Wexford Heights Plaza, Scarborough, with seating, shade, planters, and temporary speed bumps to make a safe path from the sidewalk. The team's own occupancy count found the plaza's lot **still 30% empty** with the installation in place.
- **The Squares** (2022): four sites in Albion Islington Square, Etobicoke. Three were each about **one parking space** (benches and shade), and the main one had a stage and a road mural.
- Each plaza is co-designed with a working group of residents, business owners and the local Business Improvement Area, and negotiated with the property owner.

![WexPOPS in the parking lot of Wexford Heights Plaza, Scarborough](./images/wexpops.jpg)

<p class="caption">WexPOPS ("Wexford's Green Oasis") in the parking lot of Wexford Heights Plaza, Scarborough, 2019: planter boxes and seating in ten parking spaces, with a "Please... drive slowly!" sign facing the lot. Photo: Brendan Stewart / <a href="https://plazapops.ca/">PlazaPOPS</a>.</p>

<p class="caption">Source: Yeung (2023), <a href="https://www.utsc.utoronto.ca/projects/feedingcity/wp-content/uploads/sites/31/2023/04/Christa-Yeung-Final-CIP-Report-Unlocking-the-Lot.pdf"><i>Unlocking the Lot</i></a>, University of Toronto Scarborough.</p>

</div>
<div class="card">

### The Porch (Philadelphia)

University City District turned a strip of parking outside **30th Street Station** into a plaza in **November 2011**: a **50 ft × 565 ft** space (about 28,000 sq ft) that replaced 32 parking spaces in two parking lanes and a circulating lane.

- Movable tables and chairs for up to 250 people, umbrellas, 68 planters and 38 trees.
- Programming: a farmers' market, concerts, food trucks, yoga.
- On summer days in 2012, about **1,000 people a day** lingered there.

It shows the same idea working in Philadelphia, at a much bigger scale than one strip-mall plaza.

![The Porch from the air, 2023](./images/the-porch-aerial-2023.png)

<p class="caption">The Porch from the air in 2023: the strip of red umbrellas, planters and tables along Market Street at 30th Street Station. City of Philadelphia orthophoto, via PASDA.</p>

<p class="caption">Source: Project for Public Spaces, <a href="https://www.pps.org/article/the-porch-transforming-underutilized-parking-into-premier-public-space">The Porch: transforming underutilized parking</a>.</p>

</div>
</div>

## The scale of the opportunity

Philadelphia's **${(openEmpty / 1e6).toFixed(1)} km² of persistently empty parking** (section 4) is the area of about **${Math.round(openEmpty / PORCH_M2).toLocaleString()} Porches** (range ${(Math.round(u.empty_space.range_km2[0] * 1e6 / PORCH_M2 / 100) * 100).toLocaleString()}–${(Math.round(u.empty_space.range_km2[1] * 1e6 / PORCH_M2 / 100) * 100).toLocaleString()}), or **${Math.round(openEmpty / WEXPOPS_M2).toLocaleString()} WexPOPS plazas**. Most of it doesn't need a whole lot to change hands: a plaza the size of WexPOPS needs only ten spaces that, according to ${years.length} years of aerial photos, nobody was using anyway.

## Footprints on Philadelphia's emptiest lots

Below are six of the largest persistently empty areas (magenta, dashed), each in a lot that was never more than 30% full in any year. Each project is drawn **to scale**, centred on the empty area and turned to line up with it.

**How the sites were chosen.** The 30 largest candidates were looked up in OpenStreetMap and checked on the aerial photos. Lots that would be unlikely to host a public space were left out: **airport parking** (three of the top candidates, near S 88th St and Island Ave), a **truck-trailer yard** that the lot model mistook for parking, **vacant unstriped pavement** beside a railway, and a lot mostly **under I-95**. The six kept are the kinds of lot where PlazaPOPS-style projects happen: shopping centres, a strip mall, a big-box store, a regional mall, and one **stadium lot** as a contrast (empty on a weekday morning, full on game days). The reviewed list, with reasons, is in `analysis/6_example_sites.py`.

```js
const siteNames = sites.features.map((f) => f.properties.site);
const site = view(Inputs.select(siteNames, {label: "Site", value: siteNames.find((n) => n.startsWith("Frankford")) ?? siteNames[0], format: (n) => `${n} (${sites.features.find((f) => f.properties.site === n).properties.lot_type})`}));
const shown = view(Inputs.checkbox(Object.keys(FOOTPRINT_COLORS), {label: "Show", value: Object.keys(FOOTPRINT_COLORS)}));
```

```js
const siteFeature = sites.features.find((f) => f.properties.site === site);
const s = siteFeature.properties;
const siteFootprints = footprints.features.filter((f) => f.properties.site === site);

// The card beside the map: the site's numbers, and which footprints fit.
const siteCard = html`<div>
  <p><b>${s.site}</b><br>${s.lot_type} · ${s.district}</p>
  <p>Lot ${s.lot_id}: ${Math.round(s.lot_area_m2).toLocaleString()} m², room for about ${s.capacity_est} cars.</p>
  <p>At its fullest: <b>${s.veh_max} vehicles</b> (${Math.round(s.peak_occupancy * 100)}%).</p>
  <p>Empty in all ${years.length} years: <b>${s.area_m2.toLocaleString()} m²</b> (magenta).</p>
  <table style="font-size: 0.85rem">${siteFootprints.map((f) => html`<tr>
    <td><i style="display:inline-block; width:10px; height:10px; background:${FOOTPRINT_COLORS[f.properties.name]}"></i> ${f.properties.name}</td>
    <td>${f.properties.area_m2.toLocaleString()} m²</td>
    <td>${f.properties.fits ? "fits" : "too long"}</td>
  </tr>`)}</table>
</div>`;
```

<div class="grid grid-cols-4" style="grid-auto-rows: auto;">
<div class="card" style="grid-column: span 1;">${siteCard}</div>
<div style="grid-column: span 3;">

```js
const siteView = sitesMap({sites, footprints});
display(siteView.element);
```

</div>
</div>

```js
const [[west, south], [east, north]] = d3.geoBounds(siteFeature);
siteView.show(site, shown, [[west, south], [east, north]]);
```

<p class="caption">Aerial photo: 2023. Footprints: one parking space (yellow, PlazaPOPS' smallest sites), WexPOPS' ten spaces (cyan), a regulation basketball court (orange), and The Porch (green). The Porch is shown even where it doesn't fit, for scale.</p>

These sites are where the data point. Whether any of them *should* become public space depends on things aerial photos can't see: who owns the lot and what its lease requires, whether it fills up at night, on weekends or on game days, and, above all, whether the neighbourhood wants it. PlazaPOPS' own lesson is that the hard part isn't the furniture; it's the partnerships with owners, business associations and the City.

## Conclusion

- **Mapping parking from the air works.** A segmentation model fine-tuned on just 32 hand-labelled chips found ${lots.length.toLocaleString()} lots and measured Philadelphia's total surface parking area to within about 1.5% on the test chips.
- **Counting cars needs no training.** An off-the-shelf aerial detector, YOLO11-OBB, counts parked cars across the whole city for any year with City imagery. A hand check of 40 lot-years found 99% of its boxes were real vehicles and it found 96% of the vehicles there.
- **A lot of parking is empty most of the time.** On a typical flight day the lots were about ${Math.round(u.occupancy["30"].estimate * 100)}% full (${Math.round(u.occupancy.overall_range[0] * 100)}–${Math.round(u.occupancy.overall_range[1] * 100)}%, depending on how much lot a space takes), and ${(openEmpty / 1e6).toFixed(1)} km² of lot area (range ${u.empty_space.range_km2[0].toFixed(1)}–${u.empty_space.range_km2[1].toFixed(1)}), outside the drive aisles, had no vehicle in any of the ${years.length} years.
- **Next steps:** add 2024 and 2025 (two more snapshots tighten the bound on occupancy); map lots for every year rather than only 2022; label more test chips to narrow the lot-area range (section 4.6); validate the lot map in other years; and compare against ground counts, such as the Philadelphia Parking Authority's or a few field visits at different times of day.

<style>
.caption { color: var(--theme-foreground-muted); font-size: 0.9rem; }
</style>

<link rel="stylesheet" href="npm:maplibre-gl@4.7.1/dist/maplibre-gl.css">
