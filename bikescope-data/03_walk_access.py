"""Step 3: walking time from every block group to Metro Bike stations.

Outputs (data/out/):
  blockgroups.geojson  - polygons with walk_min to the nearest station + income group
  catchments.json      - per station: block groups within the largest threshold (with minutes) + population by income group per threshold
  nearest_routes.json  - walking path from every block group to its nearest dock
  routes.json          - walking paths for every (station, block group) pair inside a catchment (filter by minutes in the UI)
  summary.json         - per threshold, low vs high income: share of block groups and (approximate) share of residents within it
  compute_log.json     - network size, runtimes, scope (for the paper's Data & Method section)
"""
import json
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString

from common import write_json
from config import (GRAPH_MARGIN_M, MAX_SNAP_M, OUT, PROJECTED_CRS, RAW, STUDY_BUFFER_M,
                    THRESHOLD_MIN, THRESHOLDS_MIN, WALK_SPEED_MPS)

MIN_COMPONENT_NODES = 200  # network pieces smaller than this are treated as islands
LIMIT_M = max(THRESHOLDS_MIN) * 60 * WALK_SPEED_MPS  # catchments/routes computed up to the largest threshold
timings = {}


def tick(label, t0):
    timings[label] = round(time.time() - t0, 1)
    print(f"  [{label}] {timings[label]} s")
    return time.time()


OVERPASS_SERVERS = [
    "https://overpass-api.de/api",
    "https://overpass.private.coffee/api",
    "https://maps.mail.ru/osm/tools/overpass/api",
]
GRAPH_FILE = RAW / "walk_network.graphml"  # saved after the first successful download


def download_walk_graph(polygon_wgs84):
    """Download from OpenStreetMap, retrying with backoff and falling back to mirror servers."""
    import osmnx as ox
    ox.settings.log_console = False
    ox.settings.requests_timeout = 300
    wait = 30
    for attempt in range(3):
        for url in OVERPASS_SERVERS:
            ox.settings.overpass_url = url
            ox.settings.overpass_rate_limit = url == OVERPASS_SERVERS[0]  # only the main server has /status
            try:
                print(f"  downloading walking network from {url.split('/')[2]} ...")
                # retain_all=True: the service areas (DTLA, Westside, North Hollywood, ...) are separate
                # networks; the default keeps only the largest one and silently drops the rest.
                return ox.graph_from_polygon(polygon_wgs84, network_type="walk", simplify=True, retain_all=True)
            except Exception as e:
                print(f"    failed: {str(e).splitlines()[0][:120]}")
        if attempt < 2:
            print(f"  all servers busy; waiting {wait} s before retrying")
            time.sleep(wait)
            wait *= 2
    raise SystemExit("OpenStreetMap servers are busy. Try again in 10-15 minutes.")


def load_graph(polygon_wgs84):
    """Walking network for the study area: reuse the saved copy if it covers the area, else download."""
    import networkx as nx
    import osmnx as ox
    from shapely import wkt
    G = None
    if GRAPH_FILE.exists():
        saved = ox.load_graphml(GRAPH_FILE)
        area = saved.graph.get("bikescope_area")
        if area and wkt.loads(area).buffer(1e-6).covers(polygon_wgs84):
            print(f"  using saved walking network {GRAPH_FILE.name} (delete it to force a fresh download)")
            G = saved
    if G is None:
        G = download_walk_graph(polygon_wgs84)
        G.graph["bikescope_area"] = polygon_wgs84.wkt
        ox.save_graphml(G, GRAPH_FILE)
        print(f"  saved walking network to {GRAPH_FILE}")
    # Drop tiny islands (private paths, parking lots) so points don't snap onto a dead end.
    keep = set().union(*(c for c in nx.weakly_connected_components(G) if len(c) >= MIN_COMPONENT_NODES))
    G = G.subgraph(keep).copy()
    lonlat = {n: (d["x"], d["y"]) for n, d in G.nodes(data=True)}
    Gp = ox.project_graph(G, to_crs=PROJECTED_CRS)
    return Gp, lonlat


def to_csgraph(Gp):
    nodes = list(Gp.nodes)
    idx = {n: i for i, n in enumerate(nodes)}
    u, v, w = zip(*((idx[a], idx[b], d.get("length", 0.0)) for a, b, d in Gp.edges(data=True)))
    e = pd.DataFrame({"a": np.minimum(u, v), "b": np.maximum(u, v), "w": np.maximum(w, 0.01)})
    e = e[e.a != e.b].groupby(["a", "b"], as_index=False)["w"].min()
    A = csr_matrix((e.w.values, (e.a.values, e.b.values)), shape=(len(nodes), len(nodes)))
    xy = np.array([(Gp.nodes[n]["x"], Gp.nodes[n]["y"]) for n in nodes])
    return A, nodes, xy, len(e)


def snap(xy, px, py):
    """Nearest graph node for each point + straight-line snap distance (m)."""
    from scipy.spatial import cKDTree
    d, i = cKDTree(xy).query(np.column_stack([px, py]))
    return i, d


def path_coords(pred, target, source, nodes, lonlat):
    out, cur = [target], target
    while cur != source:
        cur = pred[cur]
        if cur < 0:
            return None
        out.append(cur)
    return [lonlat[nodes[i]] for i in out if i < len(nodes)]  # drop the virtual station node


def simplify_line(coords):
    if len(coords) < 2:
        return [[round(x, 5), round(y, 5)] for x, y in coords]
    line = LineString(coords).simplify(0.00003)
    return [[round(x, 5), round(y, 5)] for x, y in line.coords]


def weighted_median(values, weights):
    """Population-weighted median (minutes for the typical resident, not the typical block group)."""
    if len(values) == 0 or weights.sum() == 0:
        return None
    order = np.argsort(values)
    cum = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(cum, cum[-1] / 2)])


def main():
    t = time.time()
    stations = pd.read_json(OUT / "stations.json")
    st = gpd.GeoDataFrame(stations, geometry=gpd.points_from_xy(stations.lon, stations.lat), crs=4326).to_crs(PROJECTED_CRS)

    bg = gpd.read_file(RAW / "blockgroups_la.gpkg").to_crs(PROJECTED_CRS)
    acs = pd.read_csv(RAW / "acs_bg.csv", dtype={"GEOID": str})
    bg = bg.merge(acs, on="GEOID", how="left")
    county_median = json.load(open(RAW / "acs_county.json"))["county_median_income"]
    county_bg_count = len(bg)

    study = st.buffer(STUDY_BUFFER_M).union_all()
    bg["pt"] = bg.geometry.representative_point()
    bg = bg[bg["pt"].within(study)].reset_index(drop=True)
    print(f"  study area: {len(bg):,} of {county_bg_count:,} LA County block groups")
    t = tick("load_inputs", t)

    graph_poly = gpd.GeoSeries([study.buffer(GRAPH_MARGIN_M)], crs=PROJECTED_CRS)
    graph_area_km2 = graph_poly.area.iloc[0] / 1e6
    Gp, lonlat = load_graph(graph_poly.to_crs(4326).iloc[0])
    t = tick("download_network", t)

    A, nodes, xy, n_edges = to_csgraph(Gp)
    print(f"  walking network: {len(nodes):,} nodes, {n_edges:,} edges, {graph_area_km2:,.0f} km2")
    st_node, st_snap = snap(xy, st.geometry.x.values, st.geometry.y.values)
    bg_node, bg_snap = snap(xy, bg["pt"].x.values, bg["pt"].y.values)
    t = tick("build_graph", t)

    # Each station becomes a virtual node joined to its nearest street node by its snap
    # distance, so all walking times include the last few metres to the dock.
    # A station farther than MAX_SNAP_M from any walkable street is left unconnected.
    n, k_st = len(nodes), len(st_node)
    st_ok = st_snap <= MAX_SNAP_M
    A = A.tolil()
    A.resize((n + k_st, n + k_st))
    for k in np.where(st_ok)[0]:
        A[n + k, st_node[k]] = max(st_snap[k], 0.01)
    A = A.tocsr()
    st_virtual = n + np.arange(k_st)
    if (~st_ok).any():
        print(f"  {int((~st_ok).sum())} stations are > {MAX_SNAP_M} m from a walkable street and were excluded:")
        for k in np.where(~st_ok)[0]:
            r = stations.iloc[k]
            print(f"    id {r['id']} '{r['name']}' at ({r['lat']}, {r['lon']}), {st_snap[k]:,.0f} m from the network, {r['trips_out']} trips")

    # Nearest station for every block group (one multi-source Dijkstra)
    dist, pred_all, src = dijkstra(A, directed=False, indices=st_virtual[st_ok], return_predecessors=True, min_only=True)
    nearest_k = np.where(src[bg_node] >= n, src[bg_node] - n, -1)
    meters = dist[bg_node] + bg_snap
    reachable = np.isfinite(meters) & (bg_snap <= MAX_SNAP_M) & (nearest_k >= 0)
    bg["status"] = np.where(reachable, "ok", "unreachable")
    bg["snap_m"] = bg_snap.round(0)
    bg["network_m"] = np.where(reachable, meters, np.nan).round(0)
    bg["walk_min"] = np.where(reachable, meters / WALK_SPEED_MPS / 60, np.nan).round(1)
    bg["nearest_station"] = np.where(reachable, st["id"].values[np.maximum(nearest_k, 0)], -1)
    bg["income_group"] = np.select(
        [bg["income"].isna(), bg["income"] < county_median], ["unknown", "low"], default="high")
    t = tick("nearest_station", t)

    # Catchment of every station: block groups within the largest threshold, with their walking paths
    catchments, routes = {}, []
    pts_ll = gpd.GeoSeries(bg["pt"], crs=PROJECTED_CRS).to_crs(4326)
    bg_ll = list(zip(pts_ll.x.values, pts_ll.y.values))

    # Path from every reachable block group to its nearest dock (for "click a neighborhood")
    nearest_routes = []
    for j in np.where(reachable)[0]:
        k = int(nearest_k[j])
        coords = path_coords(pred_all, bg_node[j], st_virtual[k], nodes, lonlat)
        if coords is None:
            continue
        nearest_routes.append({
            "geoid": bg["GEOID"].iloc[j], "station": int(st["id"].values[k]),
            "minutes": float(bg["walk_min"].iloc[j]), "network_m": round(float(meters[j])),
            "path": simplify_line([bg_ll[j]] + coords + [(stations.lon.iloc[k], stations.lat.iloc[k])]),
        })
    bg_ok = (bg_snap <= MAX_SNAP_M)
    for k, sid in enumerate(st["id"].values):
        if not st_ok[k]:
            continue
        d, pred = dijkstra(A, directed=False, indices=st_virtual[k], return_predecessors=True, limit=LIMIT_M)
        total = d[bg_node] + bg_snap
        inside = np.where((total <= LIMIT_M) & bg_ok)[0]
        mins = total[inside] / WALK_SPEED_MPS / 60
        sub = bg.iloc[inside]
        catchments[int(sid)] = {
            "geoids": sub["GEOID"].tolist(),
            "minutes": [round(float(m), 1) for m in mins],
            "pop_low": {str(th): int(sub.loc[(sub.income_group == "low").values & (mins <= th), "pop"].sum()) for th in THRESHOLDS_MIN},
            "pop_high": {str(th): int(sub.loc[(sub.income_group == "high").values & (mins <= th), "pop"].sum()) for th in THRESHOLDS_MIN},
        }
        st_ll = (stations.lon.iloc[k], stations.lat.iloc[k])
        for j, m in zip(inside, mins):
            coords = path_coords(pred, bg_node[j], st_virtual[k], nodes, lonlat)
            if coords is None:
                continue
            routes.append({
                "station": int(sid),
                "geoid": bg["GEOID"].iloc[j],
                "minutes": round(float(m), 1),
                "network_m": round(float(total[j])),
                "path": simplify_line([bg_ll[j]] + coords + [st_ll]),
            })
    t = tick("catchments_and_routes", t)

    # Summary for the bar chart and the paper table.
    # share_bg  = block-group representative points within the threshold (the direct measure)
    # share_pop = residents of those block groups (an approximation: assumes everyone in a
    #             block group has its representative point's walking time)
    summary = {
        "thresholds_min": THRESHOLDS_MIN, "default_threshold_min": THRESHOLD_MIN,
        "walk_speed_mps": WALK_SPEED_MPS, "max_snap_m": MAX_SNAP_M,
        "county_median_income": county_median,
        "income_split": "block-group ACS median household income below vs at/above the LA County median",
        "excluded": {
            "unknown_income_block_groups": int((bg.income_group == "unknown").sum()),
            "unreachable_block_groups": int((bg.status == "unreachable").sum()),
            "excluded_stations": int((~st_ok).sum()),
        },
        "groups": {},
    }
    for g in ["low", "high"]:
        s = bg[(bg.income_group == g) & (bg.status == "ok")]
        pop = int(s["pop"].sum())
        summary["groups"][g] = {
            "block_groups": int(len(s)),
            "unreachable_block_groups": int(((bg.income_group == g) & (bg.status == "unreachable")).sum()),
            "pop": pop,
            "median_walk_min_bg": float(s.walk_min.median()) if len(s) else None,
            "median_walk_min_pop": weighted_median(s.walk_min.values, s["pop"].values),
            "by_threshold": {},
        }
        for th in THRESHOLDS_MIN:
            inn = s.walk_min <= th
            summary["groups"][g]["by_threshold"][str(th)] = {
                "bg_within": int(inn.sum()),
                "share_bg": round(inn.mean(), 4) if len(s) else None,
                "pop_within": int(s.loc[inn, "pop"].sum()),
                "share_pop": round(s.loc[inn, "pop"].sum() / pop, 4) if pop else None,
            }

    # Write outputs
    out = bg[["GEOID", "pop", "income", "income_group", "status", "walk_min", "network_m", "snap_m", "nearest_station", "geometry"]].rename(columns={"GEOID": "geoid"})
    out = out.to_crs(4326)
    out["geometry"] = shapely.set_precision(out.geometry.simplify(0.0001, preserve_topology=True).values, 1e-5)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_file(OUT / "blockgroups.geojson", driver="GeoJSON")
    print(f"  wrote {OUT / 'blockgroups.geojson'} ({(OUT / 'blockgroups.geojson').stat().st_size / 1e6:.2f} MB)")
    write_json("catchments.json", catchments)
    write_json("routes.json", routes)
    write_json("nearest_routes.json", nearest_routes)
    write_json("summary.json", summary)
    write_json("compute_log.json", {
        "scope": "LA County block groups whose centre lies within "
                 f"{STUDY_BUFFER_M} m of an active Metro Bike station",
        "county_block_groups": county_bg_count,
        "study_block_groups": int(len(bg)),
        "stations": int(len(st)),
        "network_nodes": int(len(nodes)),
        "network_edges": int(n_edges),
        "network_area_km2": round(graph_area_km2, 1),
        "routes": len(routes),
        "max_snap_m": MAX_SNAP_M,
        "excluded": summary["excluded"],
        "excluded_stations": [{"id": int(stations.id.iloc[k]), "name": stations.name.iloc[k],
                               "snap_m": round(float(st_snap[k]))} for k in np.where(~st_ok)[0]],
        "seconds": timings,
    })
    tick("write_outputs", t)
    print(f"Done. Share of block groups within {THRESHOLD_MIN} min:",
          {g: v["by_threshold"][str(THRESHOLD_MIN)]["share_bg"] for g, v in summary["groups"].items()})


if __name__ == "__main__":
    main()
