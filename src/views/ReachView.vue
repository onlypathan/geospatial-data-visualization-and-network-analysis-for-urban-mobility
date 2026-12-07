<script setup>
// Reachability (required challenge): walking time from each block group to the nearest dock.
import { inject, ref, shallowRef, reactive, computed, watch } from "vue";
import { GeoJsonLayer, IconLayer, PathLayer, ScatterplotLayer } from "@deck.gl/layers";
import MapFrame from "../components/MapFrame.vue";
import SegToggle from "../components/SegToggle.vue";
import PageHead from "../components/PageHead.vue";
import KpiTile from "../components/KpiTile.vue";
import IncomeBars from "../components/IncomeBars.vue";
import ReachCurve from "../components/ReachCurve.vue";
import Takeaway from "../components/Takeaway.vue";
import { css, rgb, isDark, themeTick, WALK_COLORS, WALK_LABELS, walkBin, fmtInt, pct } from "../lib/theme.js";
import { deckTip } from "../lib/tooltip.js";
import { walkshed } from "../lib/data.js";
import * as d3 from "d3";

const D = inject("data").value;
const S = reactive({ threshold: 10, group: "all", weight: "bg", station: null, geoid: null, click: null });
const L = reactive({ walk: true, stations: true, routes: true, outline: true, context: true });
let inst = null;

const THRESHOLDS = [5, 10, 15].map((v) => ({ value: v, label: `${v} min` }));
const GROUPS = [{ value: "all", label: "All" }, { value: "low", label: "Lower income" }, { value: "high", label: "Higher income" }];
const WEIGHTS = [{ value: "bg", label: "Block groups" }, { value: "pop", label: "Residents" }];

// Routes from a clicked point to its 10 nearest docks, coloured by distance (near = yellow, far = red).
const NEAR_K = 10;
const routeByPair = new Map();
D.routesByStation.forEach((rs) => rs.forEach((r) => routeByPair.set(`${r.station}|${r.geoid}`, r)));
const nearColor = (t) => d3.interpolateYlOrRd(0.2 + 0.75 * t);
// Red map pin (drawn here, no external icon) marking the clicked point the routes start from; its tip is the point.
const PIN = {
  url: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="64" viewBox="0 0 24 32">'
    + '<path d="M12 1C6 1 1 5.8 1 11.8 1 19.8 12 31 12 31s11-11.2 11-19.2C23 5.8 18 1 12 1z" fill="#e53935" stroke="#ffffff" stroke-width="1.5"/>'
    + '<circle cx="12" cy="11.8" r="4.2" fill="#ffffff"/></svg>'),
  width: 48, height: 64, anchorX: 24, anchorY: 62,
};
const nearRamp = `linear-gradient(to right, ${d3.range(0, 1.01, 0.1).map(nearColor).join(", ")})`;
function nearestDocks(lon, lat, geoid) {
  const ranked = D.stations
    .map((s) => ({ s, m: d3.geoDistance([lon, lat], [s.lon, s.lat]) * 6371008.8 }))
    .sort((a, b) => a.m - b.m).slice(0, NEAR_K);
  const out = ranked.map(({ s, m }, rank) => {
    const r = geoid ? routeByPair.get(`${s.id}|${geoid}`) || (D.nearestByGeoid?.get(geoid)?.station === s.id ? D.nearestByGeoid.get(geoid) : null) : null;
    return r
      ? { rank: rank + 1, station: s.id, name: s.name, path: r.path, network_m: r.network_m, minutes: r.minutes, dist: r.network_m, straight: false }
      : { rank: rank + 1, station: s.id, name: s.name, path: [[lon, lat], [s.lon, s.lat]], dist: Math.round(m), straight: true };
  });
  return colorize(out);
}
function colorize(out) {
  const [lo, hi] = d3.extent(out, (d) => d.dist);
  out.forEach((d) => { d.color = rgb(nearColor(hi > lo ? (d.dist - lo) / (hi - lo) : 0)); });
  return out.sort((a, b) => b.dist - a.dist); // draw far routes first so near ones sit on top
}

// Street routes from the clicked point, from free public walking routers on OpenStreetMap data
// (Valhalla first, OSRM as a fallback). Straight lines (above) are shown at once and replaced when
// the street routes arrive. These servers are rate-limited, so each click makes only a few requests,
// spaced at least a second apart, and a newer click cancels the rest.
const VALHALLA = "https://valhalla1.openstreetmap.de";
const OSRM = "https://routing.openstreetmap.de/routed-foot";
const WALK_MPS = D.summary.walk_speed_mps || 1.33;
const NEAR_CANDIDATES = 25; // docks nearest in a straight line, re-ranked by walking distance
const nearRes = shallowRef(null); // { routes, status: "loading" | "ok" | "failed" }
let nearReq = 0;
class Stale extends Error {}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let lastCall = 0;
async function getJSON(url, id) {
  for (let attempt = 0; ; attempt++) {
    const gap = lastCall + 1100 - Date.now();
    if (gap > 0) await wait(gap);
    if (id !== nearReq) throw new Stale();
    lastCall = Date.now();
    const r = await fetch(url);
    if (r.status === 429 && attempt < 2) { await wait(2000 * (attempt + 1)); continue; }
    const j = await r.json();
    if (!r.ok || (j.code && j.code !== "Ok") || j.error) throw new Error(j.error || j.message || `HTTP ${r.status}`);
    return j;
  }
}
// Valhalla's encoded polyline (6 decimal places) to [lon, lat] pairs.
function decode6(str) {
  const out = [];
  let i = 0, lat = 0, lon = 0;
  while (i < str.length) {
    for (const k of [0, 1]) {
      let r = 0, sh = 0, b;
      do { b = str.charCodeAt(i++) - 63; r |= (b & 31) << sh; sh += 5; } while (b >= 32);
      const d = r & 1 ? ~(r >> 1) : r >> 1;
      if (k) lon += d; else lat += d;
    }
    out.push([lon / 1e6, lat / 1e6]);
  }
  return out;
}
// Both routers: walking distance (m) to each candidate, and the route to each dock.
// Routes go click -> dock 1 -> click -> dock 2 -> ... in one request; the outbound legs are kept.
const ROUTERS = [
  {
    async distances(click, docks, id) {
      const q = { sources: [{ lon: click[0], lat: click[1] }], targets: docks.map((s) => ({ lon: s.lon, lat: s.lat })), costing: "pedestrian" };
      const j = await getJSON(`${VALHALLA}/sources_to_targets?json=${encodeURIComponent(JSON.stringify(q))}`, id);
      return j.sources_to_targets[0].map((c) => (c.distance == null ? null : c.distance * 1000));
    },
    async routes(click, docks, id) {
      const out = [];
      for (let i = 0; i < docks.length; i += 5) { // at most 10 locations per Valhalla request
        const locations = docks.slice(i, i + 5).flatMap((s) => [{ lon: click[0], lat: click[1] }, { lon: s.lon, lat: s.lat }]);
        const j = await getJSON(`${VALHALLA}/route?json=${encodeURIComponent(JSON.stringify({ locations, costing: "pedestrian", directions_type: "none" }))}`, id);
        j.trip.legs.forEach((l, k) => { if (k % 2 === 0) out.push({ distance: l.summary.length * 1000, path: decode6(l.shape) }); });
      }
      return out;
    },
  },
  {
    async distances(click, docks, id) {
      const coords = [click, ...docks.map((s) => [s.lon, s.lat])].map(ll).join(";");
      return (await getJSON(`${OSRM}/table/v1/foot/${coords}?sources=0&annotations=distance`, id)).distances[0].slice(1);
    },
    async routes(click, docks, id) {
      const coords = docks.flatMap((s) => [click, [s.lon, s.lat]]).map(ll).join(";");
      const j = await getJSON(`${OSRM}/route/v1/foot/${coords}?overview=false&steps=true&geometries=geojson`, id);
      return j.routes[0].legs.filter((_, k) => k % 2 === 0)
        .map((l) => ({ distance: l.distance, path: l.steps.flatMap((st) => st.geometry.coordinates) }));
    },
  },
];
const ll = ([lon, lat]) => `${lon.toFixed(6)},${lat.toFixed(6)}`;
async function loadNear(click, geoid) {
  const id = ++nearReq;
  if (!click) { nearRes.value = null; return; }
  const [lon, lat] = click;
  nearRes.value = { routes: nearestDocks(lon, lat, geoid), status: "loading" };
  const cands = D.stations
    .map((s) => ({ s, m: d3.geoDistance([lon, lat], [s.lon, s.lat]) }))
    .sort((a, b) => a.m - b.m).slice(0, NEAR_CANDIDATES).map((d) => d.s);
  for (const router of ROUTERS) {
    try {
      const dist = await router.distances(click, cands, id);
      const best = cands.map((s, i) => ({ s, m: dist[i] })).filter((d) => d.m != null)
        .sort((a, b) => a.m - b.m).slice(0, NEAR_K).map((d) => d.s);
      const legs = await router.routes(click, best, id);
      if (id !== nearReq) return; // a newer click took over
      const routes = best.map((s, i) => ({
        station: s.id, name: s.name, network_m: Math.round(legs[i].distance), dist: legs[i].distance, straight: false,
        minutes: Math.round((legs[i].distance / WALK_MPS / 60) * 10) / 10,
        path: [click, ...legs[i].path, [s.lon, s.lat]],
      }));
      routes.sort((a, b) => a.dist - b.dist).forEach((d, i) => { d.rank = i + 1; });
      nearRes.value = { routes: colorize(routes), status: "ok" };
      return;
    } catch (e) {
      if (e instanceof Stale || id !== nearReq) return;
      console.warn("Street routing failed; trying the next router.", e);
    }
  }
  nearRes.value = { ...nearRes.value, status: "failed" };
}
watch(() => S.click, (c) => loadNear(c, S.geoid));

function layers() {
  const th = S.threshold;
  const shed = S.station != null ? walkshed(D, S.station, th) : null;
  const inShed = new Set(shed ? shed.geoids : []);
  const toSel = selMinutes();
  const surface = rgb(css("--bsc-surface"));
  const ink = rgb(css("--bsc-ink"));
  const out = [];

  if (L.context && D.context) out.push(new GeoJsonLayer({
    id: "context", data: D.context, pickable: true, stroked: false, filled: true,
    getFillColor: rgb(css("--bsc-context"), 150),
    updateTriggers: { getFillColor: themeTick.value },
  }));

  if (L.walk) out.push(new GeoJsonLayer({
    id: "bg", data: D.bg, pickable: true, stroked: true, filled: true,
    getFillColor: (f) => {
      const p = f.properties;
      if (p.status !== "ok" || p.walk_min == null) return isDark() ? [90, 94, 102, 170] : [175, 179, 186, 170];
      let a = p.walk_min <= th ? 215 : 70;
      if (S.group !== "all" && p.income_group !== S.group) a = 22;
      if (shed) a = inShed.has(p.geoid) ? 230 : Math.min(a, 40);
      if (S.geoid === p.geoid) a = 255;
      // With a dock selected, its walkshed is coloured by the walk to THAT dock, not to the nearest one.
      const m = shed && inShed.has(p.geoid) ? toSel.get(p.geoid) : p.walk_min;
      return rgb(WALK_COLORS[walkBin(m)], a);
    },
    getLineColor: (f) => (f.properties.geoid === S.geoid ? ink : [...surface.slice(0, 3), 150]),
    getLineWidth: (f) => (f.properties.geoid === S.geoid ? 2.5 : 0.6), lineWidthUnits: "pixels",
    updateTriggers: { getFillColor: [th, S.group, S.station, S.geoid, themeTick.value], getLineColor: [S.geoid, themeTick.value], getLineWidth: S.geoid },
  }));

  if (shed && L.outline) out.push(new GeoJsonLayer({
    id: "outline", data: { type: "FeatureCollection", features: D.bg.features.filter((f) => inShed.has(f.properties.geoid)) },
    filled: false, stroked: true, getLineColor: ink, getLineWidth: 1.6, lineWidthUnits: "pixels",
  }));

  // Route layer: only the selected dock's paths (or the clicked point's 10 nearest docks), never all of them at once.
  let paths = [];
  const near = S.station == null && S.click && nearRes.value ? nearRes.value.routes : null;
  if (S.station != null) paths = (D.routesByStation.get(S.station) || []).filter((r) => r.minutes <= th);
  else if (near) paths = near;
  if (paths.length && L.routes) {
    out.push(new PathLayer({ id: "routes-halo", data: paths, getPath: (d) => d.path, getColor: surface, getWidth: 5, widthUnits: "pixels", capRounded: true, jointRounded: true }));
    out.push(new PathLayer({ id: "routes", data: paths, pickable: true, getPath: (d) => d.path, getColor: (d) => d.color || rgb(css("--bsc-low")), getWidth: 2.2, widthUnits: "pixels", capRounded: true, jointRounded: true }));
  }
  if (near && L.routes) out.push(new IconLayer({
    id: "click-pt", data: [S.click], getPosition: (d) => d, getIcon: () => PIN, getSize: 34, sizeUnits: "pixels",
  }));

  const focus = S.station ?? (S.geoid && D.bgById.get(S.geoid)?.nearest_station);
  if (L.stations) out.push(new ScatterplotLayer({
    id: "stations", data: D.stations, pickable: true, radiusUnits: "pixels",
    getPosition: (s) => [s.lon, s.lat], getRadius: (s) => (s.id === focus ? 8 : 4.5),
    getFillColor: (s) => (s.id === focus ? rgb(css("--bsc-accent")) : ink),
    stroked: true, getLineColor: surface, getLineWidth: 1.5, lineWidthUnits: "pixels",
    updateTriggers: { getRadius: focus, getFillColor: [focus, themeTick.value], getLineColor: themeTick.value },
  }));
  return out;
}

// Walking minutes from each block group to the selected dock (from its catchment).
function selMinutes() {
  const c = S.station != null ? D.catchments[S.station] : null;
  return new Map(c ? c.geoids.map((g, i) => [g, c.minutes[i]]) : []);
}

function tip(info) {
  const o = info.object;
  if (!o) return null;
  const id = info.layer.id;
  if (id === "stations") return `<b>${o.name || "Dock " + o.id}</b>${D.nbStation(o.id) ? " · " + D.nbStation(o.id) : ""}<br>${fmtInt(o.trips_out)} trips started in 12 months<br>Click to see its walkshed`;
  if (id === "routes" && o.rank) return `<b>#${o.rank} nearest dock</b> · ${o.name || "Dock " + o.station}<br>${o.straight ? `${fmtInt(o.dist)} m in a straight line (no street path computed)` : `Walking path · ${o.minutes} min · ${fmtInt(o.network_m)} m`}`;
  if (id === "routes") return `Walking path · ${o.minutes} min · ${fmtInt(o.network_m)} m`;
  if (id === "context") return `<b>Rest of LA County</b><br>${fmtInt(o.properties.block_groups)} block groups, ${fmtInt(o.properties.pop)} residents<br>No Metro Bike dock within about a 20-minute walk`;
  if (id === "bg") {
    const p = o.properties;
    const grp = { low: "lower income", high: "higher income", unknown: "no income estimate" }[p.income_group];
    const nb = D.nbBlockgroup(p.geoid);
    const head = nb ? `<b>${nb}</b> · block group ${p.geoid}` : `Block group ${p.geoid}`;
    if (p.status !== "ok") return `${head}<br>No walking route: more than 250 m from a walkable street`;
    const st = D.stationById.get(p.nearest_station);
    const inc = p.income == null ? "no estimate" : "$" + fmtInt(Math.round(p.income));
    const toSel = S.station != null ? selMinutes().get(p.geoid) : null;
    const selLine = toSel != null ? `<br><b>${toSel} min</b> walk to the selected dock` : "";
    return `${head}${selLine}<br><b>${p.walk_min} min</b> walk (${fmtInt(p.network_m)} m) to ${st ? st.name : "dock " + p.nearest_station}<br>Median household income ${inc} (${grp})<br>${fmtInt(p.pop)} residents · click for its path`;
  }
  return null;
}

function redraw() { if (inst) inst.overlay.setProps({ layers: layers() }); }
function onReady(i) {
  inst = i;
  inst.overlay.setProps({
    onHover: (info) => deckTip(inst.map, info, tip(info)),
    onClick: (info) => {
      const o = info.object;
      if (o && info.layer.id === "stations") { S.station = o.id; S.geoid = null; S.click = null; }
      else if (info.coordinate) {
        // Anywhere else on the map (block groups, unreachable ones, the rest of the county): 10 nearest docks.
        S.geoid = o && info.layer.id === "bg" ? o.properties.geoid : null;
        S.station = null;
        S.click = [info.coordinate[0], info.coordinate[1]];
      }
      else { S.station = null; S.geoid = null; S.click = null; }
    },
  });
  redraw();
}
watch([S, L, themeTick, nearRes], redraw);

// ---- side panels
const sm = D.summary;
const thKey = computed(() => String(S.threshold));
const summaryRows = computed(() => ["low", "high"].map((k) => {
  const g = sm.groups[k], t = g.by_threshold[thKey.value];
  return { key: k, label: k === "low" ? "Lower income" : "Higher income", v: t.share_bg, v2: t.share_pop, sub: `${t.bg_within} of ${g.block_groups}` };
}));
const station = computed(() => (S.station != null ? D.stationById.get(S.station) : null));
const shed = computed(() => (S.station != null ? walkshed(D, S.station, S.threshold) : null));
const shedRows = computed(() => shed.value && [
  { key: "low", label: "Lower income", v: shed.value.low },
  { key: "high", label: "Higher income", v: shed.value.high },
]);
const bgSel = computed(() => (S.geoid ? D.bgById.get(S.geoid) : null));
const gapPts = computed(() => {
  const t = sm.groups.low.by_threshold[thKey.value].share_bg - sm.groups.high.by_threshold[thKey.value].share_bg;
  return Math.round(t * 100);
});
const clear = () => { S.station = null; S.geoid = null; S.click = null; };
const takeaway = computed(() => {
  const lo = sm.groups.low.by_threshold[thKey.value], hi = sm.groups.high.by_threshold[thKey.value];
  let t = `Within ${S.threshold} minutes' walk of a dock: ${pct(lo.share_bg)} of lower-income and ${pct(hi.share_bg)} of higher-income block groups.`;
  if (D.context) t += ` Another ${fmtInt(D.context.features[0].properties.pop)} county residents live more than about 20 minutes from any dock.`;
  return t;
});
</script>

<template>
  <section>
    <PageHead icon="bi-geo-alt-fill" title="Reachability">
      Who can walk to a bike? Each block group is shaded by the walking time from its centre to the nearest Metro Bike dock, along the
      OpenStreetMap street network. Click a dock to see its walkshed and paths, or a neighborhood to see its route to the nearest dock.
    </PageHead>

    <div class="kpis">
      <KpiTile icon="bi-house-door" :value="pct(sm.groups.low.by_threshold[thKey].share_bg)" :label="`Lower-income block groups within ${S.threshold} min`" />
      <KpiTile icon="bi-buildings" :value="pct(sm.groups.high.by_threshold[thKey].share_bg)" :label="`Higher-income block groups within ${S.threshold} min`" />
      <KpiTile icon="bi-arrow-left-right" :value="`${gapPts >= 0 ? '+' : ''}${gapPts} pts`" label="Gap, lower minus higher income" />
      <KpiTile icon="bi-signpost" :value="fmtInt(D.log.study_block_groups)" :label="`Block groups studied, of ${fmtInt(D.log.county_block_groups)} in LA County`" />
    </div>

    <div class="dash">
      <MapFrame :title="S.station != null ? 'Walking time to the selected dock' : 'Walking time to the nearest dock'" icon="bi-person-walking" label="Walking time to the nearest Metro Bike dock" :regions="['all', 'dtla', 'west', 'noho', 'county']" @ready="onReady"
        :badge="`${S.threshold} min · ${GROUPS.find((g) => g.value === S.group).label}`">
        <template #controls>
          <span class="card-eyebrow">Walking threshold</span>
          <SegToggle v-model="S.threshold" name="r-th" :options="THRESHOLDS" label="Walking-time threshold" />
          <span class="card-eyebrow">Neighborhoods</span>
          <SegToggle v-model="S.group" name="r-grp" :options="GROUPS" label="Income group" />
          <span class="card-eyebrow">Layers</span>
          <div class="d-flex flex-column gap-1 small">
            <div class="form-check form-switch"><input id="r-l-walk" v-model="L.walk" class="form-check-input" type="checkbox" role="switch" /><label class="form-check-label" for="r-l-walk">Walking time</label></div>
            <div class="form-check form-switch"><input id="r-l-st" v-model="L.stations" class="form-check-input" type="checkbox" role="switch" /><label class="form-check-label" for="r-l-st">Docks</label></div>
            <div class="form-check form-switch"><input id="r-l-rt" v-model="L.routes" class="form-check-input" type="checkbox" role="switch" /><label class="form-check-label" for="r-l-rt">Walking paths</label></div>
            <div class="form-check form-switch"><input id="r-l-ol" v-model="L.outline" class="form-check-input" type="checkbox" role="switch" /><label class="form-check-label" for="r-l-ol">Walkshed outline</label></div>
            <div v-if="D.context" class="form-check form-switch"><input id="r-l-cx" v-model="L.context" class="form-check-input" type="checkbox" role="switch" /><label class="form-check-label" for="r-l-cx">Rest of LA County</label></div>
          </div>
          <p class="note">Paths are drawn only for the selected dock or neighborhood, so thousands of lines never overlap.</p>
        </template>
        <template #legend>
          <div class="t">{{ S.station != null ? "Walk to the selected dock (minutes)" : "Walk to nearest dock (minutes)" }}</div>
          <div class="swatch-row">
            <div v-for="(c, i) in WALK_COLORS" :key="c"><i :style="{ background: c }"></i>{{ WALK_LABELS[i] }}</div>
            <div><i style="background: var(--bsc-context)"></i>no dock<br /></div>
          </div>
          <template v-if="S.click && S.station == null && L.routes">
            <div class="t mt-1">Routes to the 10 nearest docks{{ nearRes?.status === "loading" ? " · loading street routes…" : nearRes?.status === "failed" ? " · street routing unavailable, straight lines" : "" }}</div>
            <div :style="{ background: nearRamp, height: '10px', borderRadius: '2px', width: '100%', minWidth: '160px' }"></div>
            <div class="d-flex justify-content-between small"><span>nearer</span><span>farther</span></div>
          </template>
        </template>
      </MapFrame>

      <aside class="rail">
        <Takeaway>{{ takeaway }}</Takeaway>

        <div v-if="!station && !bgSel" class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-hand-index"></i>Try this</h3>
          <ul class="howto">
            <li><b>Click a dock</b> (white dot) to see every block group within the walk time, coloured by the walk to that dock, with the walking paths.</li>
            <li><b>Click a block group</b> to see its walking path to the nearest dock.</li>
            <li><b>Change the threshold</b> or pick an income group in the panel on the map.</li>
          </ul>
        </div></div>

        <div v-if="station" class="panel"><div class="panel-body">
          <div class="d-flex justify-content-between align-items-start gap-2">
            <div><p class="card-eyebrow">Selected dock</p><h3 class="card-title-sm">{{ station.name }}</h3>
              <p v-if="D.nbStation(station.id)" class="note"><i class="bi bi-geo-alt"></i> {{ D.nbStation(station.id) }}</p></div>
            <button type="button" class="btn btn-outline-bsc btn-sm" @click="clear">Clear</button>
          </div>
          <dl class="kv">
            <dt>Trips started (12 months)</dt><dd>{{ fmtInt(station.trips_out) }}</dd>
            <dt>Block groups within {{ S.threshold }} min</dt><dd>{{ shed.geoids.length }}</dd>
            <dt>Residents within {{ S.threshold }} min</dt><dd>{{ fmtInt(shed.pop) }}</dd>
          </dl>
          <p class="card-eyebrow mt-1">Residents within {{ S.threshold }} min, by income</p>
          <IncomeBars :rows="shedRows" :share="false" />
          <p class="note">Residents of block groups whose centre is within the walk time. {{ fmtInt(shed.unknown) }} residents in block groups without an income estimate are not split.</p>
        </div></div>

        <div v-else-if="bgSel" class="panel"><div class="panel-body">
          <div class="d-flex justify-content-between align-items-start gap-2">
            <div><p class="card-eyebrow">Selected neighborhood</p><h3 class="card-title-sm">{{ D.nbBlockgroup(bgSel.geoid) || "Block group" }}</h3>
              <p class="note">Block group {{ bgSel.geoid }}</p></div>
            <button type="button" class="btn btn-outline-bsc btn-sm" @click="clear">Clear</button>
          </div>
          <dl class="kv" v-if="bgSel.status === 'ok'">
            <dt>Walk to nearest dock</dt><dd>{{ bgSel.walk_min }} min</dd>
            <dt>Network distance</dt><dd>{{ fmtInt(bgSel.network_m) }} m</dd>
            <dt>Nearest dock</dt><dd>{{ D.stationById.get(bgSel.nearest_station)?.name }}</dd>
            <dt>Median household income</dt><dd>{{ bgSel.income == null ? "no estimate" : "$" + fmtInt(Math.round(bgSel.income)) }}</dd>
            <dt>Residents</dt><dd>{{ fmtInt(bgSel.pop) }}</dd>
          </dl>
          <p v-else class="note">No walking route: this block group's centre is more than 250 m from a walkable street.</p>
        </div></div>

        <div class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-bar-chart"></i>Within {{ S.threshold }} min of a dock</h3>
          <IncomeBars :rows="summaryRows" />
          <div class="keyline"><span><i style="background: var(--bsc-ink-2)"></i>Block groups</span><span><i style="background: var(--bsc-ink-2); opacity: .35"></i>Residents (approximate)</span></div>
          <p class="note">The share is <b>{{ Math.abs(gapPts) }} percentage points {{ gapPts >= 0 ? "higher" : "lower" }}</b> for lower-income block groups.
            Split at the LA County median household income (${{ fmtInt(Math.round(sm.county_median_income)) }}).</p>
        </div></div>
        <div class="panel"><div class="panel-body">
          <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap">
            <h3 class="panel-title"><i class="bi bi-graph-up"></i>Share reached, by minutes walked</h3>
            <SegToggle v-model="S.weight" name="r-wt" :options="WEIGHTS" label="Count block groups or residents" />
          </div>
          <ReachCurve :features="D.bg.features" :threshold="S.threshold" :weight="S.weight" @pick="(t) => (S.threshold = t)" />
          <div class="keyline"><span><i class="line" style="background: var(--bsc-low)"></i>Lower income</span><span><i class="line" style="background: var(--bsc-high)"></i>Higher income</span></div>
          <p class="note">The shaded gap shows the difference at every threshold. Residents assumes everyone in a block group has its centre's walking time.</p>
        </div></div>

      </aside>
    </div>

    <div class="panel mt-3"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-gear"></i>Method</h3>
        <p class="note">Shortest walking path on the OpenStreetMap pedestrian network ({{ fmtInt(D.log.network_nodes) }} intersections,
          {{ fmtInt(D.log.network_edges) }} street segments) at {{ sm.walk_speed_mps }} m/s (about 4.8 km/h). Study area:
          <b>{{ fmtInt(D.log.study_block_groups) }} of {{ fmtInt(D.log.county_block_groups) }}</b> LA County block groups, those within
          1.6 km of an active dock. Excluded: {{ sm.excluded.unknown_income_block_groups }} without an income estimate,
          {{ sm.excluded.unreachable_block_groups }} with no walking route.</p>
    </div></div>
  </section>
</template>
