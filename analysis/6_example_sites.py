"""Step 6: place real public-space projects, drawn to scale, on some of the emptiest lots.

Choosing the sites
  The candidates were the 30 largest persistently empty areas (2,000-30,000 m²) in lots that were
  never more than 30% full. Each was looked up in OpenStreetMap and checked on the 2023 aerial
  photo, and sorted into lots that could plausibly host a public space (shopping centres, strip
  malls, big-box stores, stadium parking) and lots that couldn't (airport, port and freight areas,
  or pavement that isn't really parking). SITES below is the result of that review.

The footprints, centred on the middle of each empty area and turned to line up with it:
  One parking space       2.7 m × 5.5 m   the small sites of PlazaPOPS' "The Squares" (Toronto, 2022)
  WexPOPS                 13.5 m × 11 m   10 parking spaces, PlazaPOPS' first plaza (Toronto, 2019)
  Basketball court        28 m × 15 m     a regulation court
  The Porch               15.2 m × 172 m  the plaza at 30th Street Station (Philadelphia, 2011), 50 ft × 565 ft

Each site is named by the two streets closest to its lot (City of Philadelphia street centerlines).

Outputs (in ../src/data/)
  example_sites.geojson       each site's empty area, with its lot's numbers
  example_footprints.geojson  every footprint at every site, and whether it fits inside
"""
import math
import re
import urllib.parse

import geopandas as gpd
import pandas as pd
from shapely import affinity
from shapely.geometry import box
from shapely.ops import polylabel

from config import CRS_METRES, LOTS_FILE, REPORT_DATA, write_geojson

# The reviewed sites: lot id -> what the lot serves.
SITES = {
    1673: "Shopping centre",       # strip of stores along Oregon Ave, South Philadelphia
    7209: "Strip mall",            # stores along Frankford Ave, Northeast
    5084: "Big-box store",         # single large store off Castor Ave
    4648: "Shopping centre",       # stores around one large lot on E Hunting Park Ave
    7858: "Regional mall",         # Philadelphia Mills
    3000: "Stadium parking",       # Lot N, South Philadelphia sports complex: full on game days
}

# Large empty candidates that were left out, and why (kept here so the choice is transparent).
EXCLUDED = {
    32: "airport area (S 88th St)",
    26: "airport area (S 88th St)",
    237: "airport area (Island Ave)",
    7085: "truck-trailer yard at a warehouse, not car parking",
    2902: "unstriped vacant pavement beside a railway, not an active lot",
    2793: "mostly under or beside I-95",
}

FOOTPRINTS = [   # name, length (m), width (m), source
    ("One parking space", 5.5, 2.7, "PlazaPOPS, The Squares (Toronto, 2022)"),
    ("WexPOPS: 10 parking spaces", 13.5, 11.0, "PlazaPOPS, Wexford Heights Plaza (Toronto, 2019)"),
    ("Basketball court", 28.0, 15.0, "Regulation court"),
    ("The Porch", 172.2, 15.2, "University City District, 30th Street Station (Philadelphia, 2011)"),
]

STREETS = "https://services.arcgis.com/fLeGjb7u4uXqeF9q/arcgis/rest/services/Street_Centerline/FeatureServer/0/query"


def cross_streets(lot_geometry, search_m=150):
    """The two nearest differently named streets to a lot, e.g. "Oregon Ave & Vare Ave".
    Only arterials and local streets (classes 2-4): no expressways or driveways. If only one
    street is within reach, look further out."""
    x0, y0, x1, y1 = lot_geometry.buffer(search_m).bounds
    query = urllib.parse.urlencode({
        "where": "class IN (2, 3, 4)", "geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope",
        "inSR": 26918, "outSR": 26918, "outFields": "stname", "f": "geojson"})
    streets = gpd.read_file(f"{STREETS}?{query}").set_crs(CRS_METRES, allow_override=True)
    streets["distance"] = streets.distance(lot_geometry)
    nearest = streets.sort_values("distance").drop_duplicates("stname").stname.head(2)
    if len(nearest) < 2 and search_m < 600:
        return cross_streets(lot_geometry, search_m * 2)
    def tidy(name):   # "S 7TH ST" -> "S 7th St"
        return re.sub(r"(\d)([A-Z])", lambda m: m.group(1) + m.group(2).lower(), name.title())
    return " & ".join(tidy(name) for name in nearest)


empty = gpd.read_file(REPORT_DATA / "persistently_empty.geojson").to_crs(CRS_METRES)
lots = pd.read_csv(REPORT_DATA / "lots_occupancy.csv")
lot_shapes = gpd.read_file(LOTS_FILE).to_crs(CRS_METRES).set_index("lot_id").geometry
empty = empty.merge(lots[["lot_id", "area_m2", "peak_occupancy", "veh_max", "capacity_est"]]
                    .rename(columns={"area_m2": "lot_area_m2"}), on="lot_id")

# The biggest persistently empty area in each chosen lot.
sites = (empty[empty.lot_id.isin(SITES)].sort_values("area_m2", ascending=False)
         .drop_duplicates("lot_id").sort_values("area_m2", ascending=False).reset_index(drop=True))
sites["lot_type"] = sites.lot_id.map(SITES)
sites["site"] = [cross_streets(lot_shapes[lot]) for lot in sites.lot_id]

footprints = []
for site in sites.itertuples():
    centre = polylabel(site.geometry, tolerance=0.5)        # the point deepest inside the empty area
    outline = site.geometry.minimum_rotated_rectangle        # gives the empty area's main direction
    corners = list(outline.exterior.coords)
    edges = [(corners[i + 1][0] - corners[i][0], corners[i + 1][1] - corners[i][1]) for i in range(2)]
    dx, dy = max(edges, key=lambda e: math.hypot(*e))
    angle = math.degrees(math.atan2(dy, dx))

    for name, length, width, source in FOOTPRINTS:
        rect = box(centre.x - length / 2, centre.y - width / 2, centre.x + length / 2, centre.y + width / 2)
        rect = affinity.rotate(rect, angle, origin=centre)
        footprints.append({"site": site.site, "name": name, "source": source,
                           "area_m2": round(length * width),
                           "fits": bool(site.geometry.buffer(1).contains(rect)),
                           "geometry": rect})

write_geojson(sites[["site", "lot_type", "lot_id", "district", "area_m2", "lot_area_m2", "capacity_est", "veh_max",
                     "peak_occupancy", "geometry"]], "example_sites.geojson")
write_geojson(gpd.GeoDataFrame(footprints, crs=CRS_METRES), "example_footprints.geojson")
print(sites[["site", "lot_type", "lot_id", "district", "area_m2", "peak_occupancy"]].to_string(index=False))


# --- Reference photo: The Porch from the air (2023 City orthophoto) --------------------------
# A 245 m × 125 m window around 30th Street Station; The Porch is the strip of red umbrellas
# along Market Street on the station's south side.
import urllib.request

from pyproj import Transformer

from config import PROJECT

station_x, station_y = Transformer.from_crs(4326, 26918, always_xy=True).transform(-75.1825, 39.9553)
x0, y0, x1, y1 = station_x - 75, station_y - 110, station_x + 170, station_y + 15
url = (f"https://imagery.pasda.psu.edu/arcgis/rest/services/pasda/PhiladelphiaImagery2023/MapServer/export"
       f"?bbox={x0},{y0},{x1},{y1}&bboxSR=26918&imageSR=26918&size=980,500&format=png&f=image&layers=show:0")
(PROJECT / "report" / "src" / "images" / "the-porch-aerial-2023.png").write_bytes(urllib.request.urlopen(url).read())
print("wrote the-porch-aerial-2023.png")
