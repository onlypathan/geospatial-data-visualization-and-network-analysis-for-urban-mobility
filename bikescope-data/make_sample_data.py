"""Build FAKE data in the exact output format, for teammates to develop against
before the real data is ready. Also serves as an end-to-end test of steps 2-4.

    python make_sample_data.py    ->  data/sample/*.json  (clearly fake, downtown LA area)

No internet needed: it fakes the trips, block groups, income and a street grid.
"""
import importlib
import json
import shutil
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import box

import config

rng = np.random.default_rng(554)
BASE = Path(__file__).resolve().parent / "data" / "_sample_work"
SAMPLE_OUT = Path(__file__).resolve().parent / "data" / "sample"
X0, Y0, SPACING, N = 383000, 3766000, 80, 60  # ~4.8 km street grid in UTM 11N around downtown LA
to_ll = Transformer.from_crs(config.PROJECTED_CRS, "EPSG:4326", always_xy=True)


def fake_graph():
    G = nx.MultiDiGraph(crs=config.PROJECTED_CRS)
    lonlat = {}
    for i in range(N):
        for j in range(N):
            n = i * N + j
            x, y = X0 + i * SPACING, Y0 + j * SPACING
            G.add_node(n, x=x, y=y)
            lonlat[n] = to_ll.transform(x, y)
    for i in range(N):
        for j in range(N):
            n = i * N + j
            for di, dj in ((1, 0), (0, 1)):
                if i + di < N and j + dj < N and rng.random() > 0.08:  # a few missing blocks
                    m = (i + di) * N + (j + dj)
                    G.add_edge(n, m, length=SPACING)
                    G.add_edge(m, n, length=SPACING)
    return G, lonlat


def write_inputs():
    raw = BASE / "raw"
    (raw / "trips").mkdir(parents=True, exist_ok=True)

    # stations
    n_st = 30
    sx = X0 + rng.uniform(600, (N - 8) * SPACING, n_st)
    sy = Y0 + rng.uniform(600, (N - 8) * SPACING, n_st)
    lon, lat = to_ll.transform(sx, sy)
    ids = np.arange(3005, 3005 + n_st)
    pd.DataFrame({"Kiosk ID": ids, "Kiosk Name": [f"Sample Station {k}" for k in range(n_st - 1)] + ["CicLAvia Sample Hub"],
                  "Region": "DTLA"}).to_csv(raw / "stations.csv", index=False)

    # trips with commute peaks
    n = 40000
    hours = rng.choice(24, n, p=np.array([1, 1, 1, 1, 1, 2, 4, 8, 10, 6, 5, 6, 7, 6, 6, 7, 9, 11, 9, 6, 4, 3, 2, 1]) / 117)
    day = rng.integers(0, 91, n)
    start = pd.Timestamp("2026-04-01") + pd.to_timedelta(day, "D") + pd.to_timedelta(hours, "h") + pd.to_timedelta(rng.integers(0, 60, n), "m")
    weights = rng.pareto(1.5, n_st) + 0.2
    weights /= weights.sum()
    o = rng.choice(n_st, n, p=weights)
    d = rng.choice(n_st, n, p=weights)
    pd.DataFrame({
        "trip_id": np.arange(n), "duration": rng.integers(2, 45, n),
        "start_time": start.strftime("%Y-%m-%d %H:%M:%S"), "end_time": "",
        "start_station": ids[o], "start_lat": lat[o], "start_lon": lon[o],
        "end_station": ids[d], "end_lat": lat[d], "end_lon": lon[d],
        "bike_id": 0, "plan_duration": 30, "trip_route_category": "One Way",
        "passholder_type": rng.choice(["Monthly Pass", "Walk-up", "Annual Pass", "One Day Pass"], n, p=[.55, .25, .12, .08]),
        "bike_type": rng.choice(["electric", "standard"], n, p=[.6, .4]),
    }).to_csv(raw / "trips" / "sample_trips.csv", index=False)

    # block groups: 400 m tiles
    tiles, geoids = [], []
    step = 400
    for a, x in enumerate(range(X0, X0 + N * SPACING - step, step)):
        for b, y in enumerate(range(Y0, Y0 + N * SPACING - step, step)):
            tiles.append(box(x, y, x + step, y + step))
            geoids.append(f"0603799{a:02d}{b:02d}{a % 10}")
    bg = gpd.GeoDataFrame({"GEOID": geoids}, geometry=tiles, crs=config.PROJECTED_CRS).to_crs(4326)
    bg.to_file(raw / "blockgroups_la.gpkg", driver="GPKG")
    inc = rng.lognormal(np.log(75000), 0.6, len(bg)).round(-2)
    inc[rng.random(len(bg)) < 0.03] = np.nan
    pd.DataFrame({"GEOID": geoids, "income": inc, "pop": rng.integers(400, 3000, len(bg))}).to_csv(raw / "acs_bg.csv", index=False)
    json.dump({"county_median_income": 76000, "acs_year": "FAKE"}, open(raw / "acs_county.json", "w"))
    return raw


def main():
    shutil.rmtree(BASE, ignore_errors=True)
    raw = write_inputs()
    config.RAW, config.TRIPS_DIR, config.STATION_TABLE = raw, raw / "trips", raw / "stations.csv"
    config.OUT = SAMPLE_OUT
    shutil.rmtree(SAMPLE_OUT, ignore_errors=True)

    print("== stations"); importlib.import_module("02_stations").main()
    print("== walk access")
    walk = importlib.import_module("03_walk_access")
    walk.load_graph = lambda _poly: fake_graph()
    walk.main()
    print("== flows"); importlib.import_module("04_flows").main()
    print("== extras"); importlib.import_module("05_extras").main()
    print("== names, filters, trends"); importlib.import_module("06_names_filters_trends").main()
    (SAMPLE_OUT / "README.txt").write_text("FAKE DATA for development only. Same format as data/out/. Do not use in the paper.\n")
    shutil.rmtree(BASE, ignore_errors=True)


if __name__ == "__main__":
    main()
