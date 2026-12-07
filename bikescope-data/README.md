# LA BikeScope — data pipeline

Turns public data into the static files the website reads. Run it once on a laptop;
the site only loads the JSON it produces.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Inputs you download by hand (Metro)

From https://bikeshare.metro.net/about/data/ :

1. **Trip data**: download the most recent 4 quarters, unzip, and put the CSVs in `data/raw/trips/`.
2. **Station table**: save it as `data/raw/stations.csv` (optional, gives station names).

## Run, in order

```bash
python 01_get_census.py   # LA County block groups + ACS median income and population (auto-download)
python 02_stations.py     # stations.json
python 03_walk_access.py  # walking times, catchments, routes (downloads the OSM walk network; 10-30 min)
python 04_flows.py        # flows by hour, rides by hour, top routes
python 05_extras.py       # county context, station hourly, clusters, cluster flows, clutter evaluation
python 06_names_filters_trends.py  # neighborhood names, rider filters (bike/pass type), monthly + daily trends
```

Step 6 needs `data/ref/la_neighborhoods.geojson` (LA Times Mapping L.A. boundaries, republished at
stilesdata.com/la-geography); it is committed with the repo.

Outputs land in `data/out/`. Copy them into the web app's `public/data/` folder:
`cp -R data/out/* ../public/data/` (step 6 adds a `segments/` folder, so keep `-R`)

**Teammates without real data yet:** `python make_sample_data.py` writes fake files in the
same format to `data/sample/` in a few seconds (no internet needed). Do not use them in the paper.

## Method (what each number means)

- **Reachability measure:** shortest walking time along the OpenStreetMap pedestrian network from each
  block group's interior point to a Metro Bike station, plus the straight-line distance from each point
  to its nearest street node at both ends. Speed 1.33 m/s (about 4.8 km/h). Thresholds 5, 10 (default) and 15 minutes.
- **Unreachable:** a block group or station more than 250 m from any walkable street, or on a disconnected
  piece of network, gets no walking time (`status: "unreachable"`) instead of a made-up one, and is counted as excluded.
- **Unit:** 2020 Census block group, LA County.
- **Scope:** block groups whose interior point is within 1.6 km (about 20 min) of an active station.
  The ideal map covers all of LA County; `compute_log.json` records the county total, the study-area
  count, network size and runtimes, to justify the cut.
- **Comparison:** block groups below vs at-or-above the LA County median household income (ACS 5-year).
  Block groups without an income estimate are `unknown` and left out of the comparison.
- **Catchment of a station:** every block group within 15 minutes' walk of it (not only those for which it
  is the nearest station), with its minutes, so the UI can show 5, 10 or 15.
- **Two shares, reported separately:** `share_bg` = share of block groups whose representative point is within
  the threshold (the direct measure); `share_pop` = residents of those block groups (an approximation that
  assumes everyone in a block group has its point's walking time). Say this in the paper.
- **Flows:** station-to-station trips (round trips excluded), averaged per weekday or weekend day, top 200
  per hour.

All settings are in `config.py`.

## Output files and their format

| File | Used by | Shape |
|---|---|---|
| `stations.json` | both maps | `[{id, name, region, lat, lon, trips_out, trips_in}]` |
| `blockgroups.geojson` | walking-time map (GeoJsonLayer) | features with `{geoid, pop, income, income_group: "low"\|"high"\|"unknown", status: "ok"\|"unreachable", walk_min, network_m, snap_m, nearest_station}` |
| `catchments.json` | click a station; bar chart | `{"<station id>": {geoids: [...], minutes: [...], pop_low: {"5","10","15"}, pop_high: {"5","10","15"}}}` |
| `routes.json` | route layer (PathLayer), filter by `station` on click | `[{station, geoid, minutes, network_m, path: [[lon, lat], ...]}]`; show only `minutes <= threshold` |
| `summary.json` | bar chart; paper table | `{thresholds_min, default_threshold_min, excluded: {...}, groups: {low, high}}`; each group has `block_groups, pop, median_walk_min_bg, median_walk_min_pop, by_threshold: {"5"\|"10"\|"15": {bg_within, share_bg, pop_within, share_pop}}` |
| `flows_by_hour.json` | flow map (ArcLayer) | `[{o, d, hour, day_type: "weekday"\|"weekend", trips, avg_trips}]`; look up coordinates in `stations.json` |
| `rides_by_hour.json` | line chart | `[{hour, weekday, weekend}]` (average rides per day) |
| `top_routes.csv` | paper table | from, to, trips, share_of_trips_pct |
| `nearest_routes.json` | click a block group | `[{geoid, station, minutes, network_m, path}]`: path to its nearest dock |
| `context.geojson` | reachability map | rest of LA County (no dock within ~20 min), one shape with block-group and resident counts |
| `station_hourly.json` | flow map colours, station chart | `[{id, day_type, dep: [24], arr: [24]}]` average per day |
| `clusters.json` | zoomed-out flow map | stations grouped into clusters at most 1.5 km across |
| `cluster_flows.json` | zoomed-out flow map | `{between: [{o, d, hour, day_type, trips, avg_trips}], inside: [{c, hour, day_type, trips, avg_trips}]}` |
| `evaluation.json` | flow clutter table; paper | arcs drawn, crossings and share of trips shown for each flow design |
| `compute_log.json` | paper (Data & Method) | scope, block group counts, network nodes/edges/area, seconds per step |

## Data sources and licenses

- Metro Bike Share trip data and station table — published by LA Metro at bikeshare.metro.net/about/data (check the page's terms of use and cite it).
- U.S. Census Bureau, 2024 cartographic boundary block groups and ACS 2020–2024 5-year estimates (tables B19013, B01003) — U.S. government work, public domain.
- OpenStreetMap contributors, walking network via OSMnx — Open Database License (ODbL); credit "© OpenStreetMap contributors" on the map.
