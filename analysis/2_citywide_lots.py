"""Step 2: the citywide parking-lot map, summarised.

Inputs
  parking_2022.gpkg               every lot the fine-tuned SegFormer found in the 2022 imagery
  City_Limits, Planning_Districts City of Philadelphia boundaries (ArcGIS Online)

Outputs (in ../src/data/)
  districts.geojson     the 18 planning districts, with lot counts and parking share
  city.geojson          the city limit
  lot_sizes.csv         every lot's area, for the size distribution chart
"""
import urllib.parse

import geopandas as gpd
import pandas as pd

from config import CRS_METRES, DISTRICT_TABLE, LOTS_FILE, write_csv, write_geojson

ARCGIS = "https://services.arcgis.com/fLeGjb7u4uXqeF9q/arcgis/rest/services"


def arcgis_layer(name, fields="*"):
    """Download one City of Philadelphia layer from ArcGIS Online as a GeoDataFrame."""
    query = urllib.parse.urlencode({"where": "1=1", "outFields": fields, "outSR": 4326, "f": "geojson"})
    return gpd.read_file(f"{ARCGIS}/{name}/FeatureServer/0/query?{query}").to_crs(CRS_METRES)


city = arcgis_layer("City_Limits")
districts = arcgis_layer("Planning_Districts", fields="dist_name")

# The citywide notebook already counted lots per district; attach those numbers to the shapes.
by_district = pd.read_csv(DISTRICT_TABLE)
districts = districts.merge(by_district, left_on="dist_name", right_on="district")[
    ["district", "lots", "parking_ha", "district_km2", "parking_share", "geometry"]]

write_geojson(city[["geometry"]].assign(geometry=city.simplify(20)), "city.geojson", decimals=5)
write_geojson(districts.assign(geometry=districts.simplify(20)), "districts.geojson", decimals=5)

lots = gpd.read_file(LOTS_FILE, ignore_geometry=True)
write_csv(lots[["lot_id", "district", "area_m2"]], "lot_sizes.csv")

print(f"{len(lots):,} lots, {lots.area_m2.sum() / 1e6:.2f} km² of surface parking "
      f"({lots.area_m2.sum() / city.area.sum():.1%} of the city)")
