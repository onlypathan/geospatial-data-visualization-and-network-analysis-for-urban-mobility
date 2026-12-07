// Loads the static files produced by bikescope-data/ (copied into public/data/).
// Core files (steps 1-4) are required; files from steps 5 and 6 are optional, so the site
// still works if those steps have not been run yet.
import * as d3 from "d3";

const BASE = `${import.meta.env.BASE_URL}data/`;

async function get(name, { optional = false, csv = false } = {}) {
  const res = await fetch(BASE + name);
  if (!res.ok) {
    if (optional) return null;
    throw new Error(`Could not load data/${name} (HTTP ${res.status}).`);
  }
  const text = await res.text();
  // Some dev servers answer a missing file with index.html instead of a 404.
  if (text.trimStart().startsWith("<")) {
    if (optional) return null;
    throw new Error(`Could not load data/${name}: the file is missing.`);
  }
  return csv ? d3.csvParse(text, d3.autoType) : JSON.parse(text);
}

const byKey = (rows) => d3.group(rows || [], (f) => `${f.day_type}|${f.hour}`);

// A "flow set" is everything the Trip flows page draws for one group of trips
// (all trips, or one rider filter such as electric bikes).
function flowSet({ flows, between, inside, hourly, rides, trends, trips }) {
  const hourlyMap = new Map();
  (hourly || []).forEach((r) => hourlyMap.set(`${r.id}|${r.day_type}`, r));
  return {
    flows, flowsByKey: byKey(flows),
    clusterBetween: between ? byKey(between) : null,
    clusterInside: inside ? byKey(inside) : null,
    hourly: hourly ? hourlyMap : null,
    rides, trends, trips,
  };
}

export async function loadAll() {
  const [stations, bg, catchments, routes, nearestRoutes, summary, flows, rides, log, topRoutes,
    context, stationHourly, clusters, clusterFlows, evaluation, names, trends, segments] = await Promise.all([
    get("stations.json"),
    get("blockgroups.geojson"),
    get("catchments.json"),
    get("routes.json"),
    get("nearest_routes.json", { optional: true }),
    get("summary.json"),
    get("flows_by_hour.json"),
    get("rides_by_hour.json"),
    get("compute_log.json"),
    get("top_routes.csv", { optional: true, csv: true }),
    get("context.geojson", { optional: true }),
    get("station_hourly.json", { optional: true }),
    get("clusters.json", { optional: true }),
    get("cluster_flows.json", { optional: true }),
    get("evaluation.json", { optional: true }),
    get("names.json", { optional: true }),
    get("trends.json", { optional: true }),
    get("segments.json", { optional: true }),
  ]);

  const stationById = new Map(stations.map((s) => [s.id, s]));
  const bgById = new Map(bg.features.map((f) => [f.properties.geoid, f.properties]));
  const periodDays = 365; // station trip totals cover the 12-month window

  // Neighborhood names (LA Times Mapping L.A.), when step 6 has been run.
  const nbStation = (id) => (names && names.station[String(id)]) || "";
  const nbBlockgroup = (geoid) => (names && names.blockgroup[geoid]) || "";

  let clusterList = null, clusterById = null, stationCluster = null;
  if (clusters && clusterFlows) {
    clusterList = clusters.clusters.map((c) => ({
      ...c, stationName: c.name, name: (names && names.area[String(c.id)]) || c.name,
    }));
    clusterById = new Map(clusterList.map((c) => [c.id, c]));
    stationCluster = new Map(Object.entries(clusters.station_cluster).map(([k, v]) => [+k, v]));
  }

  const all = flowSet({
    flows, between: clusterFlows && clusterFlows.between, inside: clusterFlows && clusterFlows.inside,
    hourly: stationHourly, rides, trends, trips: d3.sum(stations, (s) => s.trips_out),
  });
  const segCache = new Map([["all", all]]);
  async function loadSegment(id) {
    if (!segCache.has(id)) {
      const s = await get(`segments/${id}.json`);
      segCache.set(id, flowSet({
        flows: s.flows, between: clusterFlows ? s.cluster_between : null, inside: clusterFlows ? s.cluster_inside : null,
        hourly: s.station_hourly, rides: s.rides_by_hour, trends: s.trends, trips: s.trips,
      }));
    }
    return segCache.get(id);
  }

  return {
    stations, stationById, bg, bgById, catchments, summary, rides, log, topRoutes, context, evaluation,
    routesByStation: d3.group(routes, (r) => r.station),
    nearestByGeoid: nearestRoutes ? new Map(nearestRoutes.map((r) => [r.geoid, r])) : null,
    flows, flowsByKey: all.flowsByKey,
    hourly: all.hourly,
    clusters: clusterList, clusterById, stationCluster, clusterBetween: all.clusterBetween, clusterInside: all.clusterInside,
    trends, segments: segments ? segments.segments : [], all, loadSegment,
    names, nbStation, nbBlockgroup,
    periodDays,
  };
}

// Residents and income mix of a station's walkshed at a threshold, from block-group populations.
export function walkshed(D, stationId, threshold) {
  const c = D.catchments[stationId];
  const out = { geoids: [], pop: 0, low: 0, high: 0, unknown: 0 };
  if (!c) return out;
  c.geoids.forEach((g, i) => {
    if (c.minutes[i] > threshold) return;
    const p = D.bgById.get(g);
    if (!p) return;
    out.geoids.push(g);
    out.pop += p.pop;
    out[p.income_group] += p.pop;
  });
  return out;
}

// "7th & Flower · Downtown" when the neighborhood is known.
export const stationLabel = (D, s) => {
  const nb = D.nbStation(s.id);
  return nb ? `${s.name} · ${nb}` : s.name;
};
