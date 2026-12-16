# <p align="center"> LA BikeScope: Geospatial Data Visualization and Street Network Analysis for Urban Mobility </p>

<p align="center">
  <img alt="JavaScript" src="https://img.shields.io/badge/JavaScript-F7DF1E?style=flat-square&logo=javascript&logoColor=black">
  <img alt="Python" src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Vue.js" src="https://img.shields.io/badge/Vue.js-42B883?style=flat-square&logo=vuedotjs&logoColor=white">
  <img alt="D3.js" src="https://img.shields.io/badge/D3.js-F9A03C?style=flat-square&logo=d3&logoColor=white">
  <img alt="deck.gl" src="https://img.shields.io/badge/deck.gl-1685B5?style=flat-square">
  <img alt="MapLibre GL" src="https://img.shields.io/badge/MapLibre_GL-396CB2?style=flat-square&logo=maplibre&logoColor=white">
  <img alt="Bootstrap" src="https://img.shields.io/badge/Bootstrap-7952B3?style=flat-square&logo=bootstrap&logoColor=white">
  <img alt="Vite" src="https://img.shields.io/badge/Vite-646CFF?style=flat-square&logo=vite&logoColor=white">
  <img alt="GeoPandas" src="https://img.shields.io/badge/GeoPandas-139C5A?style=flat-square&logo=geopandas&logoColor=white">
  <img alt="pandas" src="https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white">
  <img alt="NumPy" src="https://img.shields.io/badge/NumPy-013243?style=flat-square&logo=numpy&logoColor=white">
  <img alt="SciPy" src="https://img.shields.io/badge/SciPy-8CAAE6?style=flat-square&logo=scipy&logoColor=white">
  <img alt="OSMnx" src="https://img.shields.io/badge/OSMnx-00897B?style=flat-square">
  <img alt="NetworkX" src="https://img.shields.io/badge/NetworkX-34495E?style=flat-square">
  <img alt="OpenStreetMap" src="https://img.shields.io/badge/OpenStreetMap-568C35?style=flat-square&logo=openstreetmap&logoColor=white">
  <img alt="Geospatial Analytics" src="https://img.shields.io/badge/Geospatial_Analytics-006699?style=flat-square">
  <img alt="Data Visualization" src="https://img.shields.io/badge/Data_Visualization-673AB7?style=flat-square">
  <img alt="Data Engineering" src="https://img.shields.io/badge/Data_Engineering-00796B?style=flat-square">
  <img alt="Network Analysis" src="https://img.shields.io/badge/Network_Analysis-486581?style=flat-square">
  <img alt="GeoJSON" src="https://img.shields.io/badge/GeoJSON-E25A1C?style=flat-square">
</p>

**Project Lead:** Rizwan Ahasan Pathan  
**Team:** Rizwan Ahasan Pathan, Aayush Chamria, Aryan Maheshwari, Arpit Sutaria  
**Affiliation:** M.S. in Applied Data Science, University of Southern California (USC)  
**Project Type:** Data Visualization · Geospatial Analytics · Data Engineering  
**Focus Areas:** Interactive Data Visualization, Spatial Analysis, Graph Algorithms, Street Network Analysis, Urban Mobility, Accessibility and Mobility Equity  
**Developed Web Application:** [LA BikeScope](https://onlypathan.github.io/geospatial-data-visualization-and-network-analysis-for-urban-mobility/)  
**Final Report:** [Research Report](research-paper.pdf)

---

## System Architecture Pipeline

<p align="center">
  <img src="public/images/LA-BikeScope-Mobility-Pipeline.webp" alt="LA BikeScope System Architecture Pipeline" width="70%">
</p>


## Selected Results


<p align="center">
  <img src="public/images/Dataset-Summary-and-Selected-Results.png" alt="Dataset Summary and Accessibility Analysis Results" width="80%">
</p>
The results are derived from the processed dataset (`public/data/summary.json`) and reflect bike-share accessibility across the study area. The analysis highlights differences in walking accessibility between income groups without implying causal relationships.

LA BikeScope is an interactive visualization of Los Angeles Metro Bike Share. It answers two questions: **when and where do people ride**, and **who lives close enough to a dock to ride at all**. It maps 377,007 trips (October 2025 – September 2026) between 237 stations, and the walking time along the real street network from every nearby census block group to its nearest dock, compared across lower- and higher-income neighborhoods.

Built with **Vue 3** and **Bootstrap 5**, with **deck.gl + MapLibre GL** maps and **D3** charts. The data is prepared by a Python pipeline (pandas, GeoPandas, OSMnx, SciPy).

**Live site:** https://onlypathan.github.io/geospatial-data-visualization-and-network-analysis-for-urban-mobility/

## Application Features

| Tab | What it does |
|---|---|
| **Overview** | Headline numbers, rides by hour, trips per month, walking access by income, busiest stations and routes, and six key findings that each link to the tab with the evidence. |
| **Trip flows** | Station-to-station trips as arcs from red (start) to blue (end), width = trips per day. Drawing every route gives thousands of overlapping lines, so the map shows only the busiest N routes for the selected hour, merges nearby stations into walkable areas when zoomed out, and colours each station by net bikes in or out. Controls: rider filter (bike type or pass type), hour slider with *Play the day*, weekday/weekend, routes shown, detail level. Also: busiest routes and stations, a station's hourly departures and arrivals, trips per month with a daily drill-down, and a table measuring how much clutter each design draws. |
| **Reachability** | Walking time along the OpenStreetMap street network from each census block group to the nearest dock, with 5/10/15-minute thresholds and a lower- vs higher-income comparison. Click a dock to see its walkshed (coloured by the walk to that dock) and walking paths; click anywhere else (any block group, including grey ones with no route, or the rest of LA County) for street walking routes to the 10 nearest docks, coloured from yellow (nearest) to red (farthest). Layer toggles, a cumulative "share reached by minutes walked" chart, and the rest of LA County shown as having no dock within about 20 minutes. |
| **Accessibility vs. Usage** | For each dock, residents within walking distance vs trips started per day, by the income mix of its neighbors: map, scatter plot, rankings and group medians. |
| **About** | Features, data sources and licenses, method, technologies, project information and limitations. |

Station, area and block-group names include their LA Times "Mapping L.A." neighborhood.

## How to Use

- Use the tabs at the top (or the menu on a phone) to switch views. Each map has jump buttons (All areas, Downtown, Westside, North Hollywood) and a collapsible legend.
- Controls float on the map's top-right corner. A "What this shows" box beside each map states what the current selection shows.
- Hover anything on a map or chart for details; click docks, areas, block groups, list items or chart points to select them. **Clear** resets a selection.

### Street Network Reachability Analysis

<p align="center">
  <img src="public/images/LA-BikeScope-Reachability-Analysis.png" alt="Interactive Street Network Reachability and Walking Route Analysis" width="90%">
</p>

<p align="center">
  <em>Interactive Street Network Reachability and Walking Route Analysis</em>
</p>

Clicking anywhere on the Reachability map except a dock draws walking routes from that point to the 10 nearest
docks. A red map pin marks the clicked point the routes start from. The routes are fetched live in the browser from free public walking routers on OpenStreetMap data:
[Valhalla](https://valhalla1.openstreetmap.de) first, with [OSRM](https://routing.openstreetmap.de) as a fallback.

- The page first asks the router for the walking distance to the 25 docks closest in a straight line, keeps the 10
  closest on foot, then fetches their routes. Each click makes about 3 requests, spaced at least 1 second apart.
  If a server says to slow down, the page waits and retries, and a new click cancels any requests still pending.
- Colours run from yellow (nearest) to red (farthest) by walking distance. Hover a route for its rank, dock, distance
  and walking time (at the site's 1.33 m/s walking speed).
- **What you'll see:** straight lines appear instantly with "loading street routes…" in the legend. About 2–4 seconds
  later they turn into street routes. If both servers fail, the straight lines stay and the legend says "street
  routing unavailable, straight lines".
- Needs an internet connection, and the public servers are rate-limited (fair use). Their routes can differ slightly
  from the walking times on the map, which come from the project's own street-network calculation in step 3.

## 	How to Run (Locally)

Requires Node.js 20 or newer and npm.

```bash
npm install
npm run dev        # http://localhost:5173
```

`npm run build` writes the production site to `dist/`; `npm run preview` serves that build.

## Deploy to GitHub Pages

```bash
npm install
npm run build
npx gh-pages -d dist --add
```

This builds the site and pushes `dist/` to the `gh-pages` branch (`--add` keeps any other files already on that
branch). In the repository's **Settings → Pages**, the source is *Deploy from a branch*, `gh-pages` / `(root)`.
The site updates within a minute or two.

---

## Data Engineering Pipeline

The site reads static files in `public/data/`, produced by the Python pipeline in `bikescope-data/`
(details in `bikescope-data/README.md`).

```bash
cd bikescope-data
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export CENSUS_API_KEY=...            # free key: https://api.census.gov/data/key_signup.html
python 01_get_census.py              # block groups + ACS income and population
python 02_stations.py                # stations (event and temporary docks removed)
python 03_walk_access.py             # walking network, walking times, walksheds, paths (slowest step)
python 04_flows.py                   # trips by route and hour
python 05_extras.py                  # county context, station hourly, areas, clutter evaluation
python 06_names_filters_trends.py    # neighborhood names, rider filters, monthly and daily trends
cp -R data/out/* ../public/data/
```

Put the Metro quarterly trip CSVs in `bikescope-data/data/raw/trips/` and the station table at
`bikescope-data/data/raw/stations.csv` (both from https://bikeshare.metro.net/about/data/). The neighborhood
boundaries (`bikescope-data/data/ref/la_neighborhoods.geojson`) are included in the repository.

Key settings: walking speed 1.33 m/s (about 4.8 km/h); thresholds 5, 10 and 15 minutes; a block group more than
250 m from a walkable street has no route; areas group stations at most 1.5 km apart.

## Repository Structure

```
index.html, vite.config.js, package.json   Vue app at the repository root
src/
  App.vue              header, tab routing (#overview, #flows, #reach, #access, #about), data loading
  views/               one component per tab
  components/          MapFrame (MapLibre + deck.gl), D3 charts, page header, number tiles, toggles
  lib/                 data loading, map setup, colours, tooltip
  config.js            team names shown on the About page
  style.css            theme and layout
public/data/           pipeline output read by the site
public/images/         images and logos used on the About page
bikescope-data/        Python data pipeline (steps 01–06)
```
## Data Sources and Licenses

### Primary Data Sources

- **LA Metro Bike Share:** [Trip Data and Station Information](https://bikeshare.metro.net/about/data/)
- **U.S. Census Bureau:** [American Community Survey (ACS) 5-Year Data](https://www.census.gov/data/developers/data-sets/acs-5year.html)
- **U.S. Census Bureau:** [Cartographic Boundary Files](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html)
- **LA Neighborhood Boundaries:** [Mapping L.A. — Neighborhood Geography](https://stilesdata.com/la-geography/)
- **OpenStreetMap:** [Street Network Data and Licensing](https://www.openstreetmap.org/copyright)

### Mapping and Routing Services

- **Valhalla:** [Pedestrian Routing Service](https://valhalla1.openstreetmap.de)
- **OSRM:** [Alternative Pedestrian Routing Service](https://routing.openstreetmap.de/routed-foot)
- **MapLibre GL:** [Interactive Mapping Framework](https://maplibre.org/)
- **CARTO:** [Basemap Attribution](https://carto.com/attributions)

### Data Licensing

- U.S. Census Bureau data: Public domain.
- OpenStreetMap data: Open Database License (ODbL).
- Basemap: © CARTO, © OpenStreetMap contributors.
- Metro Bike Share data and neighborhood boundaries are subject to their respective source terms.
