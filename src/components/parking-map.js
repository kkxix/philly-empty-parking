// An interactive map of Philadelphia's parking lots, built with MapLibre GL.
//
//   - a light street basemap when zoomed out, and the City's aerial photo for any year when
//     zoomed in (served live by PASDA, Pennsylvania's public imagery server)
//   - every parking lot, coloured by its peak occupancy
//   - "persistently empty" areas, outlined in magenta
//   - click a lot to see its numbers and the vehicles the detector found there, year by year
//
// Usage in a page:
//   const map = parkingMap({lots, empty, loadVehicles});   // create once
//   map.setYear(2022);                                       // switch the photo and vehicles
//   map.flyTo([lon, lat], zoom);

import maplibregl from "npm:maplibre-gl@4.7.1";

export const PHOTO_YEARS = [2018, 2019, 2020, 2022, 2023, 2024, 2025];

// The City's aerial photo for one year, as map tiles. PASDA draws each 256 px tile on request
// for the tile's bounding box. 2024 only draws without the "layers" option; the others need it.
function photoTiles(year) {
  const layers = year === 2024 ? "" : "&layers=show:0";
  return [
    `https://imagery.pasda.psu.edu/arcgis/rest/services/pasda/PhiladelphiaImagery${year}/MapServer/export` +
      `?bbox={bbox-epsg-3857}&bboxSR=3857&imageSR=3857&size=256,256&format=png&transparent=true&f=image${layers}`
  ];
}

// Peak occupancy colours: red = often full, through yellow, to blue = never more than a quarter full.
export const OCCUPANCY_COLORS = [
  [0, "#2c7bb6", "under 25%"],
  [0.25, "#abd9e9", "25–50%"],
  [0.5, "#fdae61", "50–75%"],
  [0.75, "#d7191c", "75% or more"]
];

// A vehicle is stored as its centre, size and direction. Rebuild the rotated rectangle's corners.
function vehicleBox(lon, lat, lengthM, widthM, angleDeg) {
  const metresPerDegLat = 111320;
  const metresPerDegLon = 111320 * Math.cos((lat * Math.PI) / 180);
  const a = (angleDeg * Math.PI) / 180;
  const along = [Math.cos(a), Math.sin(a)];       // direction of the vehicle's long side
  const across = [-Math.sin(a), Math.cos(a)];     // and of its short side
  const corners = [[1, 1], [1, -1], [-1, -1], [-1, 1], [1, 1]].map(([s, t]) => {
    const dx = (s * lengthM * along[0] + t * widthM * across[0]) / 2;
    const dy = (s * lengthM * along[1] + t * widthM * across[1]) / 2;
    return [lon + dx / metresPerDegLon, lat + dy / metresPerDegLat];
  });
  return {type: "Polygon", coordinates: [corners]};
}

export function parkingMap({lots, empty, loadVehicles, years, height = 620, center = [-75.13, 40.0], zoom = 10.3}) {
  const container = document.createElement("div");
  container.style = `height: ${height}px; border-radius: 6px; overflow: hidden;`;

  let currentYear = 2022;
  let selectedLotVehicles = [];   // GeoJSON features for the clicked lot, all years

  const map = new maplibregl.Map({
    container,
    center,
    zoom,
    attributionControl: {compact: true},
    style: {
      version: 8,
      sources: {
        streets: {
          type: "raster",
          tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"],
          tileSize: 256,
          maxzoom: 16,
          attribution: "Basemap: Esri, HERE, Garmin, © OpenStreetMap contributors"
        },
        photo: {
          type: "raster",
          tiles: photoTiles(currentYear),
          tileSize: 256,
          minzoom: 14,
          attribution: "Aerial photos: City of Philadelphia, via PASDA"
        },
        lots: {type: "geojson", data: lots},
        empty: {type: "geojson", data: empty},
        vehicles: {type: "geojson", data: {type: "FeatureCollection", features: []}}
      },
      layers: [
        {id: "streets", type: "raster", source: "streets"},
        {id: "photo", type: "raster", source: "photo", minzoom: 14},
        {
          id: "lots-fill",
          type: "fill",
          source: "lots",
          paint: {
            "fill-color": ["step", ["get", "peak_occupancy"], ...OCCUPANCY_COLORS.flatMap(([v, c], i) => (i === 0 ? [c] : [v, c]))],
            "fill-opacity": ["interpolate", ["linear"], ["zoom"], 11, 0.8, 15, 0.15]
          }
        },
        {id: "lots-line", type: "line", source: "lots", minzoom: 13, paint: {"line-color": "#ffd400", "line-width": 1.5}},
        {id: "empty-fill", type: "fill", source: "empty", minzoom: 12, paint: {"fill-color": "#ff00ff", "fill-opacity": 0.15}},
        {id: "empty-line", type: "line", source: "empty", minzoom: 12, paint: {"line-color": "#ff00ff", "line-width": 2}},
        {
          id: "vehicles",
          type: "line",
          source: "vehicles",
          filter: ["==", ["get", "year"], currentYear],
          paint: {"line-color": "#00ffff", "line-width": 1.5}
        }
      ]
    }
  });
  map.addControl(new maplibregl.NavigationControl(), "top-right");
  map.addControl(new maplibregl.ScaleControl({unit: "metric"}), "bottom-left");
  const ready = new Promise((resolve) => map.once("load", resolve));   // the style and sources are set up

  // Clicking a lot: show its numbers, and draw the vehicles found there.
  map.on("click", "lots-fill", async (event) => {
    const lot = event.features[0].properties;
    const counts = years.map((y) => `<tr><td>${y}</td><td style="text-align:right">${lot[`veh_${y}`]}</td></tr>`).join("");
    new maplibregl.Popup({maxWidth: "260px"})
      .setLngLat(event.lngLat)
      .setHTML(
        `<b>Lot ${lot.lot_id}</b> · ${lot.district}<br>
         ${Math.round(lot.area_m2).toLocaleString()} m², room for about ${lot.capacity_est} cars<br>
         Peak occupancy: <b>${Math.round(lot.peak_occupancy * 100)}%</b><br>
         Empty in every year (≥10 m wide): <b>${Math.round(lot.open_empty_share * 100)}%</b>
         <table style="margin-top:4px;font-size:12px"><tr><th>Year</th><th>Vehicles</th></tr>${counts}</table>`
      )
      .addTo(map);
    selectedLotVehicles = await vehiclesForLot(lot.lot_id);
    map.getSource("vehicles").setData({type: "FeatureCollection", features: selectedLotVehicles});
  });
  map.on("mouseenter", "lots-fill", () => (map.getCanvas().style.cursor = "pointer"));
  map.on("mouseleave", "lots-fill", () => (map.getCanvas().style.cursor = ""));

  // All ~780,000 vehicles are in one Parquet file, loaded the first time a lot is clicked.
  let vehicleTable = null;
  async function vehiclesForLot(lotId) {
    vehicleTable ??= await loadVehicles();
    const column = (name) => vehicleTable.getChild(name).toArray();
    const [ids, yearCol, lon, lat, len, wid, ang] = ["lot_id", "year", "lon", "lat", "length_dm", "width_dm", "angle_deg"].map(column);
    const features = [];
    for (let i = 0; i < ids.length; i++) {
      if (ids[i] !== lotId) continue;
      features.push({
        type: "Feature",
        properties: {year: yearCol[i]},
        geometry: vehicleBox(lon[i] / 1e7, lat[i] / 1e7, len[i] / 10, wid[i] / 10, ang[i])
      });
    }
    return features;
  }

  // Resize with the page, and clean up when the page is left.
  new ResizeObserver(() => map.resize()).observe(container);

  return {
    element: container,
    map,
    setYear(year) {
      currentYear = year;
      const update = () => {
        map.getSource("photo").setTiles(photoTiles(year));
        map.setFilter("vehicles", ["==", ["get", "year"], year]);
      };
      ready.then(update);
    },
    flyTo(lonLat, zoom = 17) {
      map.flyTo({center: lonLat, zoom});
    }
  };
}

// A smaller map for section 5: one example site at a time, on the aerial photo, with
// public-space footprints drawn to scale on top.
export const FOOTPRINT_COLORS = {
  "One parking space": "#ffd400",
  "WexPOPS: 10 parking spaces": "#00e5ff",
  "Basketball court": "#ff7f0e",
  "The Porch": "#7CFC00"
};

export function sitesMap({sites, footprints, height = 520, year = 2023}) {
  const container = document.createElement("div");
  container.style = `height: ${height}px; border-radius: 6px; overflow: hidden;`;
  const map = new maplibregl.Map({
    container,
    center: [-75.13, 40.0],
    zoom: 16,
    attributionControl: {compact: true},
    style: {
      version: 8,
      sources: {
        photo: {type: "raster", tiles: photoTiles(year), tileSize: 256, attribution: "Aerial photos: City of Philadelphia, via PASDA"},
        sites: {type: "geojson", data: sites},
        footprints: {type: "geojson", data: footprints}
      },
      layers: [
        {id: "photo", type: "raster", source: "photo"},
        {id: "site-line", type: "line", source: "sites", paint: {"line-color": "#ff00ff", "line-width": 2.5, "line-dasharray": [2, 1]}},
        {
          id: "footprint-fill",
          type: "fill",
          source: "footprints",
          layout: {"fill-sort-key": ["-", 0, ["get", "area_m2"]]},   // draw small footprints on top of big ones
          paint: {"fill-color": ["match", ["get", "name"], ...Object.entries(FOOTPRINT_COLORS).flat(), "#fff"], "fill-opacity": 0.45}
        },
        {
          id: "footprint-line",
          type: "line",
          source: "footprints",
          paint: {"line-color": ["match", ["get", "name"], ...Object.entries(FOOTPRINT_COLORS).flat(), "#fff"], "line-width": 2}
        }
      ]
    }
  });
  map.addControl(new maplibregl.NavigationControl(), "top-right");
  map.addControl(new maplibregl.ScaleControl({unit: "metric"}), "bottom-left");
  const ready = new Promise((resolve) => map.once("load", resolve));   // the style and sources are set up
  new ResizeObserver(() => map.resize()).observe(container);

  return {
    element: container,
    // Show one site and the chosen footprints, and zoom to fit the site.
    show(siteName, footprintNames, bounds) {
      const apply = () => {
        map.setFilter("site-line", ["==", ["get", "site"], siteName]);
        const filter = ["all", ["==", ["get", "site"], siteName], ["in", ["get", "name"], ["literal", footprintNames]]];
        map.setFilter("footprint-fill", filter);
        map.setFilter("footprint-line", filter);
        map.fitBounds(bounds, {padding: 40, duration: 800});
      };
      ready.then(apply);
    }
  };
}
