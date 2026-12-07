"""Step 5: extra data for the full site. Run after steps 1-4.

Outputs (data/out/):
  context.geojson       - LA County outside the study area, dissolved into one shape (no dock within ~20 min)
  station_hourly.json   - per station, average departures and arrivals per day by hour, weekday vs weekend
  clusters.json         - stations grouped into walkable clusters (for the zoomed-out flow view)
  cluster_flows.json    - trips between clusters by hour (+ trips that stay inside a cluster)
  evaluation.json       - clutter measures for each flow design (arcs drawn, crossings, share of trips shown)
"""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage

from common import load_trips, write_json
from config import OUT, PROJECTED_CRS, RAW

CLUSTER_DIAMETER_M = 1500     # stations in one cluster are at most ~1.5 km apart (complete linkage)
EVAL_HOURS = [8, 12, 17]      # weekday hours used for the clutter evaluation
EVAL_TOP_N = [25, 50, 100, 200]


def context_layer():
    bg = gpd.read_file(RAW / "blockgroups_la.gpkg")
    acs = pd.read_csv(RAW / "acs_bg.csv", dtype={"GEOID": str})
    bg = bg.merge(acs, on="GEOID", how="left")
    study = set(gpd.read_file(OUT / "blockgroups.geojson")["geoid"])
    outside = bg[~bg["GEOID"].isin(study)]
    shape = outside.to_crs(PROJECTED_CRS).union_all().simplify(80)
    out = gpd.GeoDataFrame(
        {"block_groups": [len(outside)], "pop": [int(outside["pop"].fillna(0).sum())],
         "label": ["No Metro Bike dock within about a 20-minute walk"]},
        geometry=[shape], crs=PROJECTED_CRS).to_crs(4326)
    path = OUT / "context.geojson"
    out.to_file(path, driver="GeoJSON")
    print(f"  wrote {path} ({path.stat().st_size / 1e6:.2f} MB): {len(outside):,} block groups, "
          f"{int(outside['pop'].fillna(0).sum()):,} residents outside the study area")


def add_time(trips):
    trips["hour"] = trips["start_time"].dt.hour
    trips["date"] = trips["start_time"].dt.date
    trips["day_type"] = np.where(trips["start_time"].dt.day_of_week >= 5, "weekend", "weekday")
    days = trips.groupby("day_type")["date"].nunique()
    return trips, days


def station_hourly(trips, days):
    rows = []
    dep = trips.groupby(["start_station", "day_type", "hour"]).size()
    # arrivals counted in the hour the trip started (end times are not used, to keep both sides comparable)
    arr = trips.groupby(["end_station", "day_type", "hour"]).size()
    stations = sorted(set(trips.start_station) | set(trips.end_station))
    for sid in stations:
        for dt in ("weekday", "weekend"):
            d = [round(float(dep.get((sid, dt, h), 0)) / days[dt], 3) for h in range(24)]
            a = [round(float(arr.get((sid, dt, h), 0)) / days[dt], 3) for h in range(24)]
            rows.append({"id": int(sid), "day_type": dt, "dep": d, "arr": a})
    write_json("station_hourly.json", rows)


def clusters(stations):
    st = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.lon, stations.lat), crs=4326).to_crs(PROJECTED_CRS)
    xy = np.column_stack([st.geometry.x, st.geometry.y])
    labels = fcluster(linkage(xy, method="complete"), t=CLUSTER_DIAMETER_M, criterion="distance")
    stations = stations.assign(cluster=labels, activity=stations.trips_out + stations.trips_in)
    out = []
    for c, g in stations.groupby("cluster"):
        w = g.activity.clip(lower=1)
        top = g.sort_values("activity", ascending=False).iloc[0]
        out.append({
            "id": int(c), "name": f"{top['name']} area" if len(g) > 1 else top["name"],
            "region": top["region"], "n_stations": int(len(g)),
            "lon": round(float(np.average(g.lon, weights=w)), 6), "lat": round(float(np.average(g.lat, weights=w)), 6),
            "stations": [int(i) for i in g.id],
        })
    write_json("clusters.json", {"diameter_m": CLUSTER_DIAMETER_M, "clusters": out,
                                 "station_cluster": {str(int(i)): int(c) for i, c in zip(stations.id, stations.cluster)}})
    print(f"  {len(stations)} stations grouped into {len(out)} clusters")
    return dict(zip(stations.id.astype(int), stations.cluster.astype(int)))


def cluster_flows(trips, days, st_cluster):
    t = trips.assign(oc=trips.start_station.map(st_cluster), dc=trips.end_station.map(st_cluster)).dropna(subset=["oc", "dc"])
    t[["oc", "dc"]] = t[["oc", "dc"]].astype(int)
    between = t[t.oc != t.dc].groupby(["day_type", "hour", "oc", "dc"]).size().rename("trips").reset_index()
    between["avg_trips"] = (between.trips / between.day_type.map(days)).round(3)
    inside = t[t.oc == t.dc].groupby(["day_type", "hour", "oc"]).size().rename("trips").reset_index()
    inside["avg_trips"] = (inside.trips / inside.day_type.map(days)).round(3)
    write_json("cluster_flows.json", {
        "between": [{"o": int(r.oc), "d": int(r.dc), "hour": int(r.hour), "day_type": r.day_type,
                     "trips": int(r.trips), "avg_trips": float(r.avg_trips)} for r in between.itertuples()],
        "inside": [{"c": int(r.oc), "hour": int(r.hour), "day_type": r.day_type,
                    "trips": int(r.trips), "avg_trips": float(r.avg_trips)} for r in inside.itertuples()],
    })


def crossings(seg):
    """Number of pairs of straight segments that properly cross (pairs sharing an endpoint are ignored).
    seg: array (n, 4) of x1, y1, x2, y2 in metres. A deck.gl arc seen from above is this straight segment."""
    n = len(seg)
    if n < 2:
        return 0
    p, r = seg[:, :2], seg[:, 2:] - seg[:, :2]
    total = 0
    for i in range(0, n - 1, 400):
        a = slice(i, min(i + 400, n))
        pi, ri = p[a, None, :], r[a, None, :]
        qp = p[None, :, :] - pi
        denom = ri[..., 0] * r[None, :, 1] - ri[..., 1] * r[None, :, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (qp[..., 0] * r[None, :, 1] - qp[..., 1] * r[None, :, 0]) / denom
            u = (qp[..., 0] * ri[..., 1] - qp[..., 1] * ri[..., 0]) / denom
        hit = (np.abs(denom) > 1e-9) & (t > 1e-6) & (t < 1 - 1e-6) & (u > 1e-6) & (u < 1 - 1e-6)
        idx = np.arange(a.start, a.stop)[:, None]
        hit &= np.arange(n)[None, :] > idx  # count each pair once
        total += int(hit.sum())
    return total


def evaluation(trips, stations, st_cluster, clusters_xy):
    st = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.lon, stations.lat), crs=4326).to_crs(PROJECTED_CRS)
    sxy = {int(i): (g.x, g.y) for i, g in zip(st.id, st.geometry)}
    od = trips[(trips.start_station != trips.end_station) & (trips.day_type == "weekday")]
    results = []
    for h in EVAL_HOURS:
        pairs = od[od.hour == h].groupby(["start_station", "end_station"]).size().sort_values(ascending=False)
        pairs = pairs[[o in sxy and d in sxy for o, d in pairs.index]]
        total = int(pairs.sum())

        def seg_of(idx, xy):
            return np.array([[*xy[o], *xy[d]] for o, d in idx], dtype=float)

        def row(design, n_arcs, segs, shown):
            return {"hour": h, "design": design, "arcs": int(n_arcs), "crossings": crossings(segs),
                    "share_of_trips": round(shown / total, 4) if total else None}

        results.append(row("all station routes", len(pairs), seg_of(pairs.index, sxy), total))
        for n in EVAL_TOP_N:
            top = pairs.head(n)
            results.append(row(f"top {n} station routes", len(top), seg_of(top.index, sxy), int(top.sum())))
        c = od[od.hour == h].assign(oc=lambda x: x.start_station.map(st_cluster), dc=lambda x: x.end_station.map(st_cluster))
        c = c.dropna(subset=["oc", "dc"])
        between = c[c.oc != c.dc].groupby(["oc", "dc"]).size().sort_values(ascending=False)
        inside = int((c.oc == c.dc).sum())  # trips within an area: drawn as the area's circle, not as arcs
        idx = [(int(o), int(d)) for o, d in between.index]
        results.append(row("all area routes", len(idx), seg_of(idx, clusters_xy), int(between.sum()) + inside))
        for n in EVAL_TOP_N:
            top = between.head(n)
            tidx = [(int(o), int(d)) for o, d in top.index]
            results.append(row(f"top {n} area routes", len(tidx), seg_of(tidx, clusters_xy), int(top.sum()) + inside))
    write_json("evaluation.json", {"day_type": "weekday", "note": "crossings counted between straight origin-destination "
                                   "segments (an arc seen from above); cluster routes also represent trips within a "
                                   "cluster as the cluster's circle size", "rows": results})
    df = pd.DataFrame(results)
    print(df.to_string(index=False))


def main():
    print("== context layer"); context_layer()
    trips, days = add_time(load_trips())
    stations = pd.read_json(OUT / "stations.json")
    trips = trips[trips.start_station.isin(stations.id) & trips.end_station.isin(stations.id)]
    print("== station hourly"); station_hourly(trips, days)
    print("== clusters"); st_cluster = clusters(stations)
    cl = json.load(open(OUT / "clusters.json"))["clusters"]
    cg = gpd.GeoSeries(gpd.points_from_xy([c["lon"] for c in cl], [c["lat"] for c in cl]), crs=4326).to_crs(PROJECTED_CRS)
    clusters_xy = {c["id"]: (p.x, p.y) for c, p in zip(cl, cg)}
    print("== cluster flows"); cluster_flows(trips, days, st_cluster)
    print("== evaluation"); evaluation(trips, stations, st_cluster, clusters_xy)


if __name__ == "__main__":
    main()