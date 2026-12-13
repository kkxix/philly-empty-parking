# Philadelphia's Empty Parking: the report site

An [Observable Framework](https://observablehq.com/framework/) site that presents the project in five pages. It has two halves:

```
report/
├── analysis/            Python: turns the model outputs into small, web-ready files
│   ├── config.py                  shared paths and settings
│   ├── 1_detection_experiments.py model comparison, fine-tuning results, validation chips
│   ├── 2_citywide_lots.py         lot map summaries, district and city boundaries
│   ├── 3_occupancy.py             vehicles per lot per year, persistently empty space
│   ├── 4_map_vehicles.py          every vehicle, packed small for the web map
│   ├── 5_hand_count_sheet.py      images and a sheet for checking the car detector by hand
│   ├── 6_example_sites.py         PlazaPOPS / The Porch footprints on the emptiest lots
│   ├── 7_training_figures.py      label close-ups, a training batch, augmentation examples
│   ├── 8_slide_figures.py         still maps and lot pictures for the slide deck (slides/images/)
│   └── 9_uncertainty.py           error ranges for the headline numbers (uncertainty.json)
└── src/                 the website: one Markdown page per section, plus the data they draw
    ├── index.md          1. The project
    ├── lots.md           2. Finding parking lots
    ├── occupancy.md      3. Counting cars
    ├── empty-parking.md  4. Persistently empty parking (charts + interactive map)
    ├── potential.md      5. What could go there
    ├── components/parking-map.js   the MapLibre maps used on pages 4 and 5
    ├── data/             files written by analysis/ (don't edit by hand, except hand_count.csv)
    └── images/           figures copied from the Kaggle runs
```

The analysis scripts do all the GIS work in Python. The pages only load the results and draw them (with Observable Plot for charts and MapLibre for maps), so every number on the site can be traced to one script.

## 1. Run the analysis (Python)

Use the `geospatial` conda environment (it has geopandas, rasterio and scipy). Run from `report/analysis/`, in order:

```bash
cd report/analysis
python 1_detection_experiments.py
python 2_citywide_lots.py
python 3_occupancy.py           # about 2 minutes
python 4_map_vehicles.py
python 5_hand_count_sheet.py    # downloads 40 images from PASDA; skips the sheet if it exists
python 6_example_sites.py       # needs 3_occupancy.py's output
python 9_uncertainty.py         # error ranges; needs 3 and the hand count
```

**Adding 2024 and 2025:** put `vehicles_2024.gpkg` and `vehicles_2025.gpkg` in `full-occupancy-results/` and re-run scripts 3, 4 and 6. Every page picks up the new years automatically.

## 2. Check the car detector by hand

Open the images in `hand-count/images/` (photo on the left, detections on the right). For each row of `report/src/data/hand_count.csv`, count **inside the yellow lot outline** only:

- `correct`: cyan boxes on a real vehicle
- `wrong`: cyan boxes on anything else (or a second box on the same vehicle)
- `missed`: vehicles with no box

Section 3.3 of the site computes precision and recall from it as you save.

## 3. Preview and publish the site

Needs Node.js 18 or newer.

```bash
cd report
npm install        # once
npm run dev        # live preview at http://127.0.0.1:3000, reloads as you edit
npm run build      # writes the finished static site to report/dist/
```

`dist/` is a plain static website, so any static host works.

### Publishing on GitHub Pages

This folder is set up to be the root of its own GitHub repository. `.github/workflows/deploy.yml` builds the site and publishes it every time you push to `main`.

1. On GitHub, create a new, empty repository (for example `philly-empty-parking`), with no README or licence, so the first push goes in cleanly.
2. From this folder, push it:
   ```bash
   cd report
   git init -b main
   git add .
   git commit -m "Philadelphia's empty parking: report site"
   git remote add origin https://github.com/<your-username>/philly-empty-parking.git
   git push -u origin main
   ```
   `.gitignore` leaves out `node_modules/`, `dist/` and the build cache. Everything the site needs (`src/`, including `src/data/`, about 37 MB) is committed.
3. On GitHub: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. Open the **Actions** tab and wait for "Deploy site to GitHub Pages" to finish (about two minutes). If the first run started before step 3 and failed, press **Re-run all jobs**.

The site is then at `https://<your-username>.github.io/philly-empty-parking/`. To update it, edit, commit and push: it rebuilds on its own.

The analysis scripts in `analysis/` read the model outputs from the full project folder, which isn't in this repository. Run them in the full project (section 1) and copy the updated `src/data/` files here before pushing.

## Notes

- The interactive maps load the City's aerial photos live from PASDA (`imagery.pasda.psu.edu`), so they need an internet connection.
- The largest data files are `lots.geojson` (11 MB), `persistently_empty.geojson` (9 MB) and `vehicles.parquet` (7 MB, loaded only when you click a lot).
