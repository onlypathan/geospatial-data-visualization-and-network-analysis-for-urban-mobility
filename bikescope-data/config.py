"""Shared settings for the LA BikeScope data pipeline."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"          # downloaded inputs
TRIPS_DIR = RAW / "trips"            # unzipped Metro quarterly trip CSVs go here
STATION_TABLE = RAW / "stations.csv" # Metro station table (optional, for names/regions)
OUT = ROOT / "data" / "out"          # files the website reads (copy to public/data/)

# --- Census ---------------------------------------------------------------
ACS_YEAR = 2024                      # ACS 5-year 2020-2024
STATE_FIPS = "06"                    # California
COUNTY_FIPS = "037"                  # Los Angeles County
BG_URLS = [
    f"https://www2.census.gov/geo/tiger/GENZ{ACS_YEAR}/shp/cb_{ACS_YEAR}_{STATE_FIPS}_bg_500k.zip",
    f"https://www2.census.gov/geo/tiger/TIGER{ACS_YEAR}/BG/tl_{ACS_YEAR}_{STATE_FIPS}_bg.zip",
]
CENSUS_API_KEY = os.environ.get("CENSUS_API_KEY")  # optional, avoids rate limits

# --- Reachability -----------------------------------------------------------
WALK_SPEED_MPS = 1.33        # ~4.8 km/h, a common pedestrian planning speed
THRESHOLD_MIN = 10           # default "short walk" cutoff shown first
THRESHOLDS_MIN = [5, 10, 15] # thresholds the UI can switch between
MAX_SNAP_M = 250             # a point farther than this from any walkable street is "unreachable"
STUDY_BUFFER_M = 1600        # block groups whose centre is within ~20 min of any station
GRAPH_MARGIN_M = 800         # extra street network around the study area so paths aren't cut
PROJECTED_CRS = "EPSG:32611" # UTM zone 11N, metres

# --- Trips --------------------------------------------------------------------
MIN_TRIP_MIN = 1             # drop trips shorter than 1 minute (false starts)
VIRTUAL_STATION_IDS = {3000} # Metro's "virtual station" for dockless/smart-bike trips
# One-day event hubs and temporary docks are not permanent access points; drop them and their trips.
EXCLUDE_STATION_NAME_PATTERNS = ["ciclavia", "open streets", "temporary"]
TOP_FLOWS_PER_HOUR = 200     # routes kept per hour per day type (top-N for the flow map)
