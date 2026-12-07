<script setup>
// Trip flows (primary challenge): thousands of station-to-station trips, readable at every zoom.
// Zoomed out, stations are merged into walkable areas; zoomed in, individual routes appear.
// Only the busiest N routes are drawn, arc width = trips per day, station colour = net bikes in/out.
// A rider filter (one at a time: bike type or pass type) swaps in that group's trips.
import { inject, reactive, computed, watch, shallowRef, ref, onDeactivated, onBeforeUnmount } from "vue";
import * as d3 from "d3";
import { ArcLayer, ScatterplotLayer, TextLayer } from "@deck.gl/layers";
import MapFrame from "../components/MapFrame.vue";
import PageHead from "../components/PageHead.vue";
import KpiTile from "../components/KpiTile.vue";
import SegToggle from "../components/SegToggle.vue";
import HourChart from "../components/HourChart.vue";
import StationHourChart from "../components/StationHourChart.vue";
import TrendChart from "../components/TrendChart.vue";
import Takeaway from "../components/Takeaway.vue";
import { css, rgb, hh, fmtInt, pct } from "../lib/theme.js";
import { deckTip } from "../lib/tooltip.js";

const D = inject("data").value;
const ZOOM_SPLIT = 12.3;
const hasClusters = !!D.clusters;
const S = reactive({ hour: 8, day: "weekday", topN: 50, detail: hasClusters ? "auto" : "stations", station: null, zoom: 10, playing: false, seg: "all" });
let inst = null, timer = null;

const DAYS = [{ value: "weekday", label: "Weekdays" }, { value: "weekend", label: "Weekends" }];
const TOPN = [25, 50, 100, 200].map((v) => ({ value: v, label: String(v) }));
const DETAIL = [{ value: "auto", label: "By zoom" }, { value: "clusters", label: "Areas" }, { value: "stations", label: "Stations" }];

// ---------- rider filter
const cur = shallowRef(D.all);
const segLoading = ref(false), segError = ref("");
const segGroups = computed(() => [...d3.group(D.segments, (s) => s.group)].map(([group, items]) => ({ group, items })));
const segInfo = computed(() => D.segments.find((s) => s.id === S.seg) || null);
const segName = computed(() => (!segInfo.value ? "All riders"
  : segInfo.value.group === "Bike type" ? `${segInfo.value.label} bikes` : `${segInfo.value.label} riders`));
watch(() => S.seg, async (id) => {
  segError.value = "";
  segLoading.value = true;
  try { cur.value = await D.loadSegment(id); } catch (e) { segError.value = "This filter's data is missing; showing all trips."; cur.value = D.all; }
  segLoading.value = false;
});

const mode = computed(() => {
  if (!hasClusters) return "stations";
  if (S.station != null) return "stations";
  if (S.detail === "auto") return S.zoom < ZOOM_SPLIT ? "clusters" : "stations";
  return S.detail;
});
const key = computed(() => `${S.day}|${S.hour}`);
const nbOf = (id) => D.nbStation(id);

// ---------- station-level data
const stationFlows = computed(() => {
  const rows = (cur.value.flowsByKey.get(key.value) || []).filter((f) => D.stationById.has(f.o) && D.stationById.has(f.d));
  if (S.station != null) return rows.filter((f) => f.o === S.station || f.d === S.station).slice(0, S.topN);
  return rows.slice(0, S.topN);
});
const hourlyOf = (id) => cur.value.hourly && cur.value.hourly.get(`${id}|${S.day}`);
function stationActivity(id) {
  const r = hourlyOf(id);
  if (!r) return null;
  return { dep: r.dep[S.hour], arr: r.arr[S.hour] };
}
const stationRank = computed(() => D.stations.map((s) => {
  const a = stationActivity(s.id);
  return { id: s.id, name: s.name, nb: nbOf(s.id), v: a ? a.dep + a.arr : (s.trips_out + s.trips_in) / D.periodDays };
}).sort((a, b) => b.v - a.v));

// ---------- area-level data
const clusterFlows = computed(() => (hasClusters && cur.value.clusterBetween ? (cur.value.clusterBetween.get(key.value) || []).slice().sort((a, b) => b.avg_trips - a.avg_trips).slice(0, S.topN) : []));
const clusterStats = computed(() => {
  if (!hasClusters) return new Map();
  const m = new Map(D.clusters.map((c) => [c.id, { inside: 0, dep: 0, arr: 0 }]));
  ((cur.value.clusterInside && cur.value.clusterInside.get(key.value)) || []).forEach((r) => { if (m.has(r.c)) m.get(r.c).inside = r.avg_trips; });
  ((cur.value.clusterBetween && cur.value.clusterBetween.get(key.value)) || []).forEach((r) => {
    if (m.has(r.o)) m.get(r.o).dep += r.avg_trips;
    if (m.has(r.d)) m.get(r.d).arr += r.avg_trips;
  });
  return m;
});
const clusterRank = computed(() => (hasClusters ? D.clusters.map((c) => {
  const s = clusterStats.value.get(c.id);
  return { id: c.id, name: c.name, n: c.n_stations, v: s.inside + s.dep + s.arr };
}).sort((a, b) => b.v - a.v) : []));

// ---------- scales: fixed across hours (so widths compare while the day plays), rebuilt per rider filter
const scales = computed(() => {
  const F = cur.value;
  const maxOf = (map, f) => (map ? d3.max([...map.values()], (rows) => d3.max(rows, f)) || 1 : 1);
  const hourlyMax = F.hourly ? d3.max([...F.hourly.values()], (r) => d3.max(r.dep.map((d, i) => d + r.arr[i]))) || 1 : 1;
  let clMax = 1;
  if (hasClusters && F.clusterInside) {
    const m = new Map();
    for (const rows of F.clusterInside.values()) rows.forEach((r) => { const k = `${r.day_type}|${r.hour}|${r.c}`; m.set(k, (m.get(k) || 0) + r.avg_trips); });
    for (const rows of F.clusterBetween.values()) rows.forEach((r) => { const k = `${r.day_type}|${r.hour}|${r.o}`; m.set(k, (m.get(k) || 0) + r.avg_trips); });
    clMax = d3.max(m.values()) || 1;
  }
  return {
    stWidth: d3.scaleSqrt().domain([0, d3.max(F.flows, (f) => f.avg_trips) || 1]).range([0.8, 14]),
    clWidth: d3.scaleSqrt().domain([0, maxOf(F.clusterBetween, (r) => r.avg_trips)]).range([1, 18]),
    stRadius: d3.scaleSqrt().domain([0, hourlyMax]).range([2.5, 13]),
    clRadius: d3.scaleSqrt().domain([0, clMax]).range([4, 34]),
  };
});

// Days in the data window by day type, recovered from the flow rows (total trips / average per day).
const DAY_COUNT = Object.fromEntries(["weekday", "weekend"].map((k) => {
  const r = D.flows.filter((f) => f.day_type === k).reduce((a, b) => (b.trips > a.trips ? b : a), { trips: 0, avg_trips: 1 });
  return [k, r.trips ? Math.round(r.trips / r.avg_trips) : 0];
}));
const yearly = (avg) => fmtInt(Math.round(avg * DAY_COUNT[S.day]));

const ON_TOP = { depthCompare: "always", depthWriteEnabled: false };

function netColor(net) {
  const mid = css("--bsc-mid"), outC = css("--bsc-out"), inC = css("--bsc-in");
  const a = Math.abs(net);
  const t = a < 0.1 ? 0 : a < 0.5 ? 0.55 : 1;
  return rgb(d3.interpolateRgb(mid, net < 0 ? outC : inC)(t), 235);
}

function layers() {
  const ink = rgb(css("--bsc-ink")), surface = rgb(css("--bsc-surface"));
  // Arcs run from red at the origin to blue at the destination, matching the station colours
  // (red = more bikes leave, blue = more arrive).
  const arcFrom = rgb(css("--bsc-out"), 150), arcTo = rgb(css("--bsc-in"), 230);
  const { stWidth, clWidth, stRadius, clRadius } = scales.value;
  const trig = [S.hour, S.day, S.topN, S.station, mode.value, cur.value];
  if (mode.value === "clusters") {
    const st = clusterStats.value;
    // Label the busiest areas. Each label is a box sized to its text (about 7 px per character, 18 px tall,
    // drawn above the circle); a label is skipped if its box would touch one already placed.
    const placed = [], top = new Set();
    for (const c of clusterRank.value) {
      if (top.size >= 7 || !inst) break;
      const cl = D.clusterById.get(c.id);
      const p = inst.map.project([cl.lon, cl.lat]);
      const w = cl.name.length * 7 + 12;
      const box = { x0: p.x - w / 2, x1: p.x + w / 2, y0: p.y - 18 - 13, y1: p.y - 18 + 13 };
      if (placed.every((b) => box.x1 < b.x0 || box.x0 > b.x1 || box.y1 < b.y0 || box.y0 > b.y1)) { placed.push(box); top.add(c.id); }
    }
    return [
      new ArcLayer({
        id: "c-arcs", data: clusterFlows.value, pickable: true,
        getSourcePosition: (f) => { const c = D.clusterById.get(f.o); return [c.lon, c.lat]; },
        getTargetPosition: (f) => { const c = D.clusterById.get(f.d); return [c.lon, c.lat]; },
        getSourceColor: arcFrom, getTargetColor: arcTo,
        getWidth: (f) => clWidth(f.avg_trips), widthUnits: "pixels", getHeight: 0.4, updateTriggers: { getWidth: trig },
      }),
      new ScatterplotLayer({
        id: "clusters", data: D.clusters, pickable: true, radiusUnits: "pixels",
        getPosition: (c) => [c.lon, c.lat],
        getRadius: (c) => clRadius(st.get(c.id).inside + st.get(c.id).dep),
        getFillColor: (c) => { const s = st.get(c.id); return [...netColor(s.arr - s.dep).slice(0, 3), 200]; },
        stroked: true, getLineColor: surface, getLineWidth: 2, lineWidthUnits: "pixels", parameters: ON_TOP,
        updateTriggers: { getRadius: trig, getFillColor: trig },
      }),
      new TextLayer({
        id: "c-labels", data: D.clusters.filter((c) => top.has(c.id)),
        getPosition: (c) => [c.lon, c.lat], getText: (c) => c.name,
        getSize: 12, getColor: ink, getPixelOffset: [0, -20], fontFamily: "Public Sans, Arial, sans-serif", fontWeight: 600,
        characterSet: "auto", background: true, getBackgroundColor: [...surface.slice(0, 3), 235],
        backgroundPadding: [5, 2, 5, 2], getBorderColor: rgb(css("--bsc-line-strong")), getBorderWidth: 1,
        // The map is tilted, so arcs rise above the ground; draw labels on top regardless of depth.
        parameters: ON_TOP,
        updateTriggers: { getText: trig },
      }),
    ];
  }
  const flows = stationFlows.value;
  const active = new Set(flows.flatMap((f) => [f.o, f.d]));
  return [
    new ArcLayer({
      id: "arcs", data: flows, pickable: true,
      getSourcePosition: (f) => { const s = D.stationById.get(f.o); return [s.lon, s.lat]; },
      getTargetPosition: (f) => { const s = D.stationById.get(f.d); return [s.lon, s.lat]; },
      getSourceColor: arcFrom, getTargetColor: arcTo,
      getWidth: (f) => stWidth(f.avg_trips), widthUnits: "pixels", widthMinPixels: 1, getHeight: 0.35,
      updateTriggers: { getWidth: trig },
    }),
    new ScatterplotLayer({
      id: "stations", data: D.stations, pickable: true, radiusUnits: "pixels",
      getPosition: (s) => [s.lon, s.lat],
      getRadius: (s) => { const a = stationActivity(s.id); return s.id === S.station ? 11 : a ? stRadius(a.dep + a.arr) : 2.5; },
      getFillColor: (s) => {
        if (s.id === S.station) return rgb(css("--bsc-accent"));
        const a = stationActivity(s.id);
        const c = a ? netColor(a.arr - a.dep) : [...ink.slice(0, 3), 200];
        return active.has(s.id) || S.station == null ? c : [...c.slice(0, 3), 60];
      },
      stroked: true, getLineColor: surface, getLineWidth: 1, lineWidthUnits: "pixels",
      updateTriggers: { getRadius: trig, getFillColor: trig },
    }),
  ];
}

const stName = (s) => { const nb = nbOf(s.id); return nb ? `${s.name} <span class="text-ink-3">· ${nb}</span>` : s.name; };
function tip(info) {
  const o = info.object;
  if (!o) return null;
  const per = S.day === "weekday" ? "weekday" : "weekend day";
  const who = S.seg === "all" ? "" : `<br><span class="text-ink-3">${segName.value} only</span>`;
  const id = info.layer.id;
  if (id === "arcs" || id === "c-arcs") {
    const by = id === "arcs" ? D.stationById : D.clusterById;
    const a = by.get(o.o), b = by.get(o.d);
    const an = id === "arcs" ? stName(a) : a.name, bn = id === "arcs" ? stName(b) : b.name;
    return `<b>${an}</b> → <b>${bn}</b><br><b>${fmtInt(o.trips)} trips</b> starting ${hh(S.hour)} on ${S.day}s over 12 months<br>(${o.avg_trips.toFixed(2)} per ${per})${who}`;
  }
  if (id === "stations") {
    const a = stationActivity(o.id);
    const line = a ? `<br>At ${hh(S.hour)} on ${S.day}s over 12 months: <b>${yearly(a.dep)} departures · ${yearly(a.arr)} arrivals</b>`
      + `<br>(${a.dep.toFixed(2)} and ${a.arr.toFixed(2)} per ${per})` : "";
    return `<b>${stName(o)}</b>${line}${who}<br>Click for its routes`;
  }
  if (id === "clusters") {
    const s = clusterStats.value.get(o.id);
    return `<b>${o.name}</b> (${o.n_stations} stations)<br>At ${hh(S.hour)} on ${S.day}s over 12 months: <b>${yearly(s.inside)} stay inside · ${yearly(s.dep)} leave · ${yearly(s.arr)} arrive</b>`
      + `<br>(${s.inside.toFixed(1)}, ${s.dep.toFixed(1)} and ${s.arr.toFixed(1)} per ${per})${who}<br>Click to zoom in`;
  }
  return null;
}

function redraw() { if (inst) inst.overlay.setProps({ layers: layers() }); }
function fitCluster(c) {
  const pts = c.stations.map((i) => D.stationById.get(i)).filter(Boolean);
  inst.map.fitBounds([[d3.min(pts, (p) => p.lon), d3.min(pts, (p) => p.lat)], [d3.max(pts, (p) => p.lon), d3.max(pts, (p) => p.lat)]],
    { padding: 80, maxZoom: 14.5, minZoom: ZOOM_SPLIT + 0.4, duration: 900 });
}
function onReady(i) {
  inst = i;
  S.zoom = inst.map.getZoom();
  inst.map.on("moveend", () => { S.zoom = inst.map.getZoom(); if (mode.value === "clusters") redraw(); });
  inst.overlay.setProps({
    onHover: (info) => deckTip(inst.map, info, tip(info)),
    onClick: (info) => {
      const o = info.object;
      if (o && info.layer.id === "stations") S.station = o.id;
      else if (o && info.layer.id === "clusters") fitCluster(o);
      else S.station = null;
    },
  });
  redraw();
}
watch([() => S.hour, () => S.day, () => S.topN, () => S.station, () => S.zoom, mode, cur], redraw);

function selectStation(id) {
  S.station = id;
  const s = D.stationById.get(id);
  if (inst && s) inst.map.flyTo({ center: [s.lon, s.lat], zoom: Math.max(inst.map.getZoom(), 13.2), duration: 900 });
}
const selectCluster = (id) => inst && fitCluster(D.clusterById.get(id));

function togglePlay() {
  if (S.playing) { clearInterval(timer); timer = null; S.playing = false; return; }
  S.playing = true;
  timer = setInterval(() => { S.hour = (S.hour + 1) % 24; }, 1000);
}
const stop = () => { if (timer) clearInterval(timer); timer = null; S.playing = false; };
onDeactivated(stop);
onBeforeUnmount(stop);

// ---------- panels
const station = computed(() => (S.station != null ? D.stationById.get(S.station) : null));
// Trips started/ended at the selected station over 12 months, for the current rider filter:
// average per day x number of weekdays/weekend days, summed over hours.
const stTotals = computed(() => {
  if (S.station == null) return null;
  if (S.seg === "all") return { out: station.value.trips_out, in: station.value.trips_in };
  let out = 0, inn = 0, any = false;
  for (const dt of ["weekday", "weekend"]) {
    const r = cur.value.hourly && cur.value.hourly.get(`${S.station}|${dt}`);
    if (!r) continue;
    any = true;
    out += d3.sum(r.dep) * DAY_COUNT[dt];
    inn += d3.sum(r.arr) * DAY_COUNT[dt];
  }
  return any ? { out: Math.round(out), in: Math.round(inn) } : { out: 0, in: 0 };
});
const perDay = (v) => (v >= 1 ? v.toFixed(1) : v.toFixed(2));
const stHourly = computed(() => (S.station != null ? hourlyOf(S.station) : null));
const stRankPos = computed(() => (S.station != null ? stationRank.value.findIndex((r) => r.id === S.station) + 1 : null));
const topList = computed(() => (mode.value === "clusters"
  ? clusterFlows.value.slice(0, 8).map((f) => ({ from: D.clusterById.get(f.o).name, to: D.clusterById.get(f.d).name, v: f.avg_trips }))
  : stationFlows.value.slice(0, 8).map((f) => ({ from: D.stationById.get(f.o).name, to: D.stationById.get(f.d).name, v: f.avg_trips }))));
const totalShown = computed(() => (mode.value === "clusters" ? clusterFlows.value.length : stationFlows.value.length));

const ridesThisHour = computed(() => cur.value.rides[S.hour][S.day]);
const peak = computed(() => {
  const r = cur.value.rides.reduce((a, b) => (b[S.day] > a[S.day] ? b : a));
  return r.hour;
});

const evalHour = computed(() => {
  if (!D.evaluation) return null;
  const hours = [...new Set(D.evaluation.rows.map((r) => r.hour))];
  return hours.reduce((a, b) => (Math.abs(b - S.hour) < Math.abs(a - S.hour) ? b : a));
});
const evalRows = computed(() => (D.evaluation ? D.evaluation.rows.filter((r) => r.hour === evalHour.value) : []));
const evalGroups = computed(() => [
  { name: "Station to station", rows: evalRows.value.filter((r) => !/area/.test(r.design)) },
  { name: "Area to area (shown when zoomed out)", rows: evalRows.value.filter((r) => /area/.test(r.design)) },
].filter((g) => g.rows.length));

// One sentence describing the selected hour and filter, computed from the data.
const takeaway = computed(() => {
  const when = `At ${hh(S.hour)} on ${S.day === "weekday" ? "weekdays" : "weekends"}`;
  const who = S.seg === "all" ? "" : ` (${segName.value} only)`;
  let net = null;
  if (hasClusters) {
    const rows = D.clusters.map((c) => { const s = clusterStats.value.get(c.id); return { name: c.name, v: s.arr - s.dep }; });
    net = { gain: rows.reduce((a, b) => (b.v > a.v ? b : a)), loss: rows.reduce((a, b) => (b.v < a.v ? b : a)) };
  }
  const top = (cur.value.flowsByKey.get(key.value) || [])[0];
  let txt = `${when}${who}, about ${Math.round(ridesThisHour.value)} trips start in that hour on an average day.`;
  if (net && net.gain.v > 0.05) txt += ` ${net.gain.name} gains the most bikes (+${net.gain.v.toFixed(1)} a day) and ${net.loss.name} loses the most (${net.loss.v.toFixed(1)}).`;
  if (top) txt += ` Busiest route: ${D.stationById.get(top.o)?.name} → ${D.stationById.get(top.d)?.name}.`;
  return txt;
});
const legendWidths = computed(() => (mode.value === "clusters" ? [0.5, 2, 8] : [0.1, 0.5, 2])
  .map((v) => ({ v, w: (mode.value === "clusters" ? scales.value.clWidth : scales.value.stWidth)(v) })));
</script>

<template>
  <section>
    <PageHead icon="bi-diagram-3" title="Trip flows">
      Where do riders go, and when? Arcs run from red at a trip's start to blue at its end; thicker arcs carry more trips per day.
      Zoomed out, nearby stations merge into areas so the map stays readable. Only the busiest routes are drawn.
    </PageHead>

    <div class="kpis">
      <KpiTile icon="bi-bicycle" :value="fmtInt(cur.trips)" :label="S.seg === 'all' ? 'Trips, Oct 2025 – Sep 2026' : `${segInfo.label} trips · ${pct(segInfo.share)} of all`" />
      <KpiTile icon="bi-clock" :value="Math.round(ridesThisHour)" :label="`Trips starting ${hh(S.hour)} on an average ${S.day === 'weekday' ? 'weekday' : 'weekend day'}`" />
      <KpiTile icon="bi-graph-up-arrow" :value="hh(peak)" :label="`Busiest hour on ${S.day === 'weekday' ? 'weekdays' : 'weekends'}`" />
      <KpiTile icon="bi-signpost-split" :value="totalShown" :label="`${mode === 'clusters' ? 'Area-to-area' : 'Station-to-station'} routes drawn`" />
    </div>

    <div class="dash">
      <MapFrame title="Trips between stations" icon="bi-diagram-3" label="Trip flows between Metro Bike stations" :pitch="35" :bearing="-10" @ready="onReady"
        :badge="`${mode === 'clusters' ? 'Areas' : 'Stations'} · ${hh(S.hour)} · ${S.day === 'weekday' ? 'weekdays' : 'weekends'}`">
        <template #bar><span class="note">{{ segName }}<span v-if="segLoading"> · loading…</span></span></template>
        <template #controls>
          <label class="d-flex flex-column gap-1">
            <span class="card-eyebrow">Riders</span>
            <select v-model="S.seg" class="form-select form-select-sm" aria-label="Rider filter">
              <option value="all">All riders</option>
              <optgroup v-for="g in segGroups" :key="g.group" :label="g.group">
                <option v-for="s in g.items" :key="s.id" :value="s.id">{{ s.label }} · {{ pct(s.share) }}</option>
              </optgroup>
            </select>
          </label>
          <p v-if="segError" class="note text-warning">{{ segError }}</p>
          <div class="d-flex justify-content-between align-items-center">
            <span class="card-eyebrow">Hour</span>
            <span class="mono">{{ hh(S.hour) }}</span>
          </div>
          <input v-model.number="S.hour" type="range" class="form-range" min="0" max="23" step="1" aria-label="Hour of day" />
          <button type="button" class="btn btn-outline-bsc btn-sm" @click="togglePlay"><i :class="['bi', S.playing ? 'bi-pause-fill' : 'bi-play-fill']"></i> {{ S.playing ? "Pause" : "Play the day" }}</button>
          <span class="card-eyebrow">Days</span>
          <SegToggle v-model="S.day" name="f-day" :options="DAYS" />
          <span class="card-eyebrow">Routes shown</span>
          <SegToggle v-model="S.topN" name="f-top" :options="TOPN" />
          <template v-if="hasClusters">
            <span class="card-eyebrow">Detail</span>
            <SegToggle v-model="S.detail" name="f-detail" :options="DETAIL" />
          </template>
        </template>
        <template #legend>
          <div class="t">Trips per day on a route</div>
          <div class="keyline mb-1"><span><svg width="34" height="8" aria-hidden="true"><defs><linearGradient id="arcgrad"><stop offset="0" stop-color="var(--bsc-out)" /><stop offset="1" stop-color="var(--bsc-in)" /></linearGradient></defs><rect width="34" height="6" y="1" rx="3" fill="url(#arcgrad)" /></svg>start → end of trip</span></div>
          <div class="d-flex gap-3 align-items-center mb-2">
            <span v-for="l in legendWidths" :key="l.v" class="d-inline-flex align-items-center gap-1">
              <svg width="26" height="14" aria-hidden="true"><line x1="3" x2="23" y1="7" y2="7" stroke="var(--bsc-ink)" :stroke-width="Math.min(l.w, 12)" stroke-linecap="round" /></svg>
              <span class="num">{{ l.v }}</span>
            </span>
          </div>
          <div class="t">{{ mode === "clusters" ? "Area" : "Station" }} colour: bikes in vs out this hour</div>
          <div class="keyline">
            <span><i class="dot" style="background: var(--bsc-out)"></i>More leave</span>
            <span><i class="dot" style="background: var(--bsc-mid)"></i>Balanced</span>
            <span><i class="dot" style="background: var(--bsc-in)"></i>More arrive</span>
          </div>
        </template>
      </MapFrame>

      <aside class="rail">
        <Takeaway>{{ takeaway }}</Takeaway>

        <div v-if="station" class="panel"><div class="panel-body">
          <div class="d-flex justify-content-between align-items-start gap-2">
            <div><p class="card-eyebrow">Selected station<span v-if="S.seg !== 'all'"> · {{ segName }}</span><span v-if="stRankPos"> · #{{ stRankPos }} busiest at {{ hh(S.hour) }}</span></p>
              <h3 class="card-title-sm">{{ station.name }}</h3>
              <p v-if="nbOf(station.id)" class="note"><i class="bi bi-geo-alt"></i> {{ nbOf(station.id) }}</p></div>
            <button type="button" class="btn btn-outline-bsc btn-sm" @click="S.station = null">Clear</button>
          </div>
          <template v-if="stHourly">
            <StationHourChart :row="stHourly" :hour="S.hour" />
            <div class="keyline"><span><i class="line" style="background: var(--bsc-out)"></i>Departures</span><span><i class="line" style="background: var(--bsc-in)"></i>Arrivals</span><span class="text-ink-3">per {{ S.day === "weekday" ? "weekday" : "weekend day" }}</span></div>
          </template>
          <dl class="kv"><dt>Trips started, 12 months</dt><dd>{{ S.seg === "all" ? "" : "≈ " }}{{ fmtInt(stTotals.out) }}</dd><dt>Trips ended, 12 months</dt><dd>{{ S.seg === "all" ? "" : "≈ " }}{{ fmtInt(stTotals.in) }}</dd></dl>
          <p v-if="S.seg !== 'all'" class="note">Chart and totals show <b>{{ segName.toLowerCase() }}</b> only. All riders: {{ fmtInt(station.trips_out) }} started, {{ fmtInt(station.trips_in) }} ended.</p>
          <p class="note">Routes shown are this station's routes among the {{ S.topN }} busiest at {{ hh(S.hour) }}.</p>
        </div></div>

        <div class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-trophy"></i>Busiest {{ mode === "clusters" ? "area-to-area" : "" }} routes <span class="sub">at {{ hh(S.hour) }}</span></h3>
          <ul class="list-group list-group-flush rank-list">
            <li v-for="(r, i) in topList" :key="i" class="list-group-item"><span class="num text-ink-3">{{ i + 1 }}</span><span class="nm" :title="`${r.from} → ${r.to}`">{{ r.from }} → {{ r.to }}</span><span class="num">{{ perDay(r.v) }}/day</span></li>
            <li v-if="!topList.length" class="list-group-item"><span></span><span class="note">No routes in the top list at this hour.</span><span></span></li>
          </ul>
        </div></div>

        <div class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-pin-map"></i>Busiest {{ mode === "clusters" ? "areas" : "stations" }} <span class="sub">at {{ hh(S.hour) }}</span></h3>
          <div class="list-group list-group-flush rank-list">
            <template v-if="mode === 'clusters'">
              <button v-for="(c, i) in clusterRank.slice(0, 8)" :key="c.id" type="button" class="list-group-item list-group-item-action" @click="selectCluster(c.id)">
                <span class="num text-ink-3">{{ i + 1 }}</span><span class="nm">{{ c.name }} <span class="text-ink-3">({{ c.n }})</span></span><span class="num">{{ perDay(c.v) }}/day</span></button>
            </template>
            <template v-else>
              <button v-for="(s, i) in stationRank.slice(0, 8)" :key="s.id" type="button" class="list-group-item list-group-item-action" @click="selectStation(s.id)">
                <span class="num text-ink-3">{{ i + 1 }}</span><span class="nm" :title="s.nb">{{ s.name }}<span v-if="s.nb" class="text-ink-3"> · {{ s.nb }}</span></span><span class="num">{{ perDay(s.v) }}/day</span></button>
            </template>
          </div>
          <p class="note">Departures plus arrivals per day in this hour{{ mode === "clusters" ? ", including trips that stay inside an area" : "" }}. Click to zoom in.</p>
        </div></div>
      </aside>
    </div>

    <div class="dash-row two">
      <div class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-clock-history"></i>Rides per day, by hour <span class="sub">{{ segName }}</span></h3>
        <HourChart :rides="cur.rides" :hour="S.hour" :day="S.day" @pick="(h) => (S.hour = h)" />
        <div class="keyline"><span><i class="line" style="background: var(--bsc-weekday)"></i>Weekdays</span><span><i class="line" style="background: var(--bsc-weekend)"></i>Weekends</span></div>
        <p class="note">Click the chart to jump to an hour.</p>
      </div></div>

      <div v-if="cur.trends" class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-calendar3"></i>Trips per month <span class="sub">{{ segName }}</span></h3>
        <TrendChart :trends="cur.trends" />
      </div></div>
    </div>

    <div v-if="D.evaluation" class="panel mt-3"><div class="panel-body">
      <h3 class="panel-title"><i class="bi bi-intersect"></i>How much clutter each design draws <span class="sub">all riders, weekdays at {{ hh(evalHour) }}</span></h3>
      <p class="note">Crossings count pairs of routes whose lines cross when seen from above. Area designs count trips that stay inside an area as shown, because they set the area's circle size.</p>
      <div class="eval-split">
        <div v-for="g in evalGroups" :key="g.name" class="table-responsive">
          <p class="t">{{ g.name }}</p>
          <table class="table table-sm table-bsc mb-0">
            <thead><tr><th>Design</th><th class="num">Arcs</th><th class="num">Crossings</th><th class="num">Trips shown</th></tr></thead>
            <tbody><tr v-for="r in g.rows" :key="r.design"><td>{{ r.design }}</td><td class="num">{{ fmtInt(r.arcs) }}</td><td class="num">{{ fmtInt(r.crossings) }}</td><td class="num">{{ pct(r.share_of_trips) }}</td></tr></tbody>
          </table>
        </div>
      </div>
    </div></div>
  </section>
</template>
