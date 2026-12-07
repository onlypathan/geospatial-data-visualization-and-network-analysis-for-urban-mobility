"""Step 6: neighborhood names, rider filters and trip trends. Run after steps 1-5.

Outputs (data/out/):
  names.json             - LA Times "Mapping L.A." neighborhood for every block group, station and area
  trends.json            - trips per month and per day, all trips
  segments.json          - list of rider filters (bike type, pass type) with trip counts
  segments/<id>.json     - for one filter: station flows, area flows, station hours, rides by hour, trends

Neighborhood boundaries: data/ref/la_neighborhoods.geojson (LA Times Mapping L.A. boundaries,
republished by Matt Stiles at stilesdata.com/la-geography).
"""
import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd

from common import load_trips, write_json
from config import OUT, PROJECTED_CRS, ROOT

NEIGHBORHOODS = ROOT / "data" / "ref" / "la_neighborhoods.geojson"
MIN_SEGMENT_SHARE = 0.02      # a filter value needs at least 2% of trips to get its own option
TOP_STATION_FLOWS = 100       # per hour and day type, per filter
TOP_AREA_FLOWS = 200


# ----------------------------------------------------------------------------- names
def neighborhood_of(points: gpd.GeoDataFrame, nb: gpd.GeoDataFrame) -> pd.Series:
    """Neighborhood containing each point; points outside every polygon get the nearest one (within 500 m)."""
    j = gpd.sjoin(points, nb[["name", "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated(keep="first")]
    miss = j["name"].isna()
    if miss.any():
        near = gpd.sjoin_nearest(points[miss], nb[["name", "geometry"]], how="left", max_distance=500)
        near = near[~near.index.duplicated(keep="first")]
        j.loc[miss, "name"] = near["name"]
    return j["name"]


def names():
    nb = gpd.read_file(NEIGHBORHOODS).to_crs(PROJECTED_CRS)
    bg = gpd.read_file(OUT / "blockgroups.geojson").to_crs(PROJECTED_CRS)
    bg_pts = gpd.GeoDataFrame(bg[["geoid"]], geometry=bg.geometry.representative_point(), crs=PROJECTED_CRS)
    st = pd.read_json(OUT / "stations.json")
    st_pts = gpd.GeoDataFrame(st[["id"]], geometry=gpd.points_from_xy(st.lon, st.lat), crs=4326).to_crs(PROJECTED_CRS)

    bg_name = dict(zip(bg_pts.geoid, neighborhood_of(bg_pts, nb)))
    st_name = dict(zip(st_pts.id.astype(int), neighborhood_of(st_pts, nb)))

    # Area name: the neighborhood holding most of the area's trips; if two areas share it,
    # the busiest station is added in brackets so every area name is unique.
    out_cl = {}
    cl_path = OUT / "clusters.json"
    if cl_path.exists():
        clusters = json.load(open(cl_path))["clusters"]
        activity = dict(zip(st.id.astype(int), st.trips_out + st.trips_in))
        base = {}
        for c in clusters:
            w = pd.Series({sid: activity.get(sid, 0) for sid in c["stations"]})
            by_nb = w.groupby([st_name.get(s) or "Unnamed" for s in w.index]).sum()
            base[c["id"]] = (by_nb.idxmax(), w.idxmax())
        counts = pd.Series([b[0] for b in base.values()]).value_counts()
        st_label = dict(zip(st.id.astype(int), st.name))
        for c in clusters:
            nbn, top = base[c["id"]]
            out_cl[str(c["id"])] = nbn if counts[nbn] == 1 else f"{nbn} ({st_label.get(top, top)})"

    missing = sum(v is None or (isinstance(v, float) and np.isnan(v)) for v in bg_name.values())
    clean = lambda d: {str(k): (v if isinstance(v, str) else None) for k, v in d.items()}
    write_json("names.json", {"source": "LA Times Mapping L.A. neighborhoods (via stilesdata.com/la-geography)",
                              "blockgroup": clean(bg_name), "station": clean(st_name), "area": out_cl})
    print(f"  {len(nb)} neighborhoods; {len(bg_name) - missing} of {len(bg_name)} block groups named; "
          f"{len(set(v for v in st_name.values() if isinstance(v, str)))} neighborhoods have docks")


# ----------------------------------------------------------------------------- trends + filters
def add_time(trips):
    trips["hour"] = trips["start_time"].dt.hour
    trips["date"] = trips["start_time"].dt.strftime("%Y-%m-%d")
    trips["month"] = trips["start_time"].dt.strftime("%Y-%m")
    trips["day_type"] = np.where(trips["start_time"].dt.day_of_week >= 5, "weekend", "weekday")
    return trips


def trends_of(t, all_dates):
    monthly = t.groupby("month").size()
    daily = t.groupby("date").size().reindex(all_dates, fill_value=0)
    return {"monthly": [{"month": m, "trips": int(v)} for m, v in monthly.items()],
            "daily": [{"date": d, "trips": int(v)} for d, v in daily.items()]}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def segment_payload(t, days, st_cluster, all_dates):
    od = t[t.start_station != t.end_station]
    f = od.groupby(["day_type", "hour", "start_station", "end_station"]).size().rename("trips").reset_index()
    f["avg_trips"] = (f.trips / f.day_type.map(days)).round(3)
    f = f.sort_values("trips", ascending=False).groupby(["day_type", "hour"]).head(TOP_STATION_FLOWS)
    flows = [{"o": int(r.start_station), "d": int(r.end_station), "hour": int(r.hour), "day_type": r.day_type,
              "trips": int(r.trips), "avg_trips": float(r.avg_trips)} for r in f.itertuples()]

    c = t.assign(oc=t.start_station.map(st_cluster), dc=t.end_station.map(st_cluster)).dropna(subset=["oc", "dc"])
    c[["oc", "dc"]] = c[["oc", "dc"]].astype(int)
    b = c[c.oc != c.dc].groupby(["day_type", "hour", "oc", "dc"]).size().rename("trips").reset_index()
    b["avg_trips"] = (b.trips / b.day_type.map(days)).round(3)
    b = b.sort_values("trips", ascending=False).groupby(["day_type", "hour"]).head(TOP_AREA_FLOWS)
    i = c[c.oc == c.dc].groupby(["day_type", "hour", "oc"]).size().rename("trips").reset_index()
    i["avg_trips"] = (i.trips / i.day_type.map(days)).round(3)

    dep = t.groupby(["start_station", "day_type", "hour"]).size()
    arr = t.groupby(["end_station", "day_type", "hour"]).size()
    hourly = []
    for sid in sorted(set(t.start_station) | set(t.end_station)):
        for dt in ("weekday", "weekend"):
            hourly.append({"id": int(sid), "day_type": dt,
                           "dep": [round(float(dep.get((sid, dt, h), 0)) / days[dt], 3) for h in range(24)],
                           "arr": [round(float(arr.get((sid, dt, h), 0)) / days[dt], 3) for h in range(24)]})

    rides = t.groupby(["day_type", "hour"]).size()
    rides_by_hour = [{"hour": h, **{dt: round(float(rides.get((dt, h), 0)) / days[dt], 2) for dt in ("weekday", "weekend")}}
                     for h in range(24)]
    return {
        "trips": int(len(t)),
        "flows": flows,
        "cluster_between": [{"o": int(r.oc), "d": int(r.dc), "hour": int(r.hour), "day_type": r.day_type,
                             "trips": int(r.trips), "avg_trips": float(r.avg_trips)} for r in b.itertuples()],
        "cluster_inside": [{"c": int(r.oc), "hour": int(r.hour), "day_type": r.day_type,
                            "trips": int(r.trips), "avg_trips": float(r.avg_trips)} for r in i.itertuples()],
        "station_hourly": hourly,
        "rides_by_hour": rides_by_hour,
        "trends": trends_of(t, all_dates),
    }


def filters_and_trends():
    stations = pd.read_json(OUT / "stations.json")
    trips = add_time(load_trips())
    trips = trips[trips.start_station.isin(stations.id) & trips.end_station.isin(stations.id)]
    days = trips.groupby("day_type")["date"].nunique()
    all_dates = pd.date_range(trips.start_time.min().normalize(), trips.start_time.max().normalize()).strftime("%Y-%m-%d")
    write_json("trends.json", trends_of(trips, all_dates))

    st_cluster = {}
    if (OUT / "clusters.json").exists():
        st_cluster = {int(k): v for k, v in json.load(open(OUT / "clusters.json"))["station_cluster"].items()}

    seg_dir = OUT / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    index = []
    for col, label in (("bike_type", "Bike type"), ("passholder_type", "Pass type")):
        if col not in trips.columns:
            print(f"  no {col} column in the trip files; skipping that filter")
            continue
        vals = trips[col].astype(str).str.strip()
        counts = vals.value_counts()
        for v, n in counts.items():
            if v.lower() in ("nan", "", "testing") or n / len(trips) < MIN_SEGMENT_SHARE:
                continue
            sid = f"{'bike' if col == 'bike_type' else 'pass'}-{slug(v)}"
            payload = segment_payload(trips[vals == v], days, st_cluster, all_dates)
            path = seg_dir / f"{sid}.json"
            with open(path, "w") as fh:
                json.dump(payload, fh, separators=(",", ":"))
            index.append({"id": sid, "group": label, "label": v[:1].upper() + v[1:], "trips": int(n),
                          "share": round(n / len(trips), 4)})
            print(f"  {label}: {v} ({n:,} trips, {n / len(trips):.0%}) -> segments/{sid}.json "
                  f"({path.stat().st_size / 1e6:.2f} MB)")
    write_json("segments.json", {"total_trips": int(len(trips)), "segments": index})


def main():
    print("== neighborhood names"); names()
    print("== trends and rider filters"); filters_and_trends()


if __name__ == "__main__":
    main()
