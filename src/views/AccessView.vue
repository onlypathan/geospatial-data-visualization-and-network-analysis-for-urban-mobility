<script setup>
// Access vs use: does having many residents within walking distance mean a station gets used?
// For each dock: residents within the walk threshold (from the walkshed) vs trips started per day.
import { inject, reactive, computed, watch, ref, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { GeoJsonLayer, ScatterplotLayer } from "@deck.gl/layers";
import MapFrame from "../components/MapFrame.vue";
import SegToggle from "../components/SegToggle.vue";
import PageHead from "../components/PageHead.vue";
import KpiTile from "../components/KpiTile.vue";
import Takeaway from "../components/Takeaway.vue";
import { css, rgb, themeTick, fmtInt, pct } from "../lib/theme.js";
import { deckTip, showTip, hideTip } from "../lib/tooltip.js";
import { walkshed } from "../lib/data.js";

const D = inject("data").value;
const S = reactive({ threshold: 10, station: null });
const THRESHOLDS = [5, 10, 15].map((v) => ({ value: v, label: `${v} min` }));
const MIN_POP = 500; // per-resident rates need a real denominator
let inst = null;

const rows = computed(() => D.stations.map((s) => {
  const w = walkshed(D, s.id, S.threshold);
  const perDay = s.trips_out / D.periodDays;
  const known = w.low + w.high;
  const lowShare = known ? w.low / known : null;
  return {
    id: s.id, name: s.name, nb: D.nbStation(s.id), region: s.region, lon: s.lon, lat: s.lat, perDay, pop: w.pop, geoids: w.geoids,
    lowShare, group: lowShare == null ? "unknown" : lowShare >= 0.5 ? "low" : "high",
    per1000: w.pop >= MIN_POP ? perDay / (w.pop / 1000) : null,
  };
}));
const byId = computed(() => new Map(rows.value.map((r) => [r.id, r])));
const groupColor = (g) => (g === "low" ? css("--bsc-low") : g === "high" ? css("--bsc-high") : css("--bsc-mid"));

// ---------- map
const radius = d3.scaleSqrt().domain([0, d3.max(D.stations, (s) => s.trips_out) / D.periodDays]).range([3, 16]);
function layers() {
  const surface = rgb(css("--bsc-surface"));
  const sel = S.station != null ? byId.value.get(S.station) : null;
  const inShed = new Set(sel ? sel.geoids : []);
  const trig = [S.threshold, S.station, themeTick.value];
  return [
    new GeoJsonLayer({
      id: "bg", data: D.bg, pickable: false, stroked: true, filled: true,
      getFillColor: (f) => {
        const g = f.properties.income_group;
        const a = sel ? (inShed.has(f.properties.geoid) ? 120 : 25) : 55;
        return g === "unknown" ? [...rgb(css("--bsc-mid")).slice(0, 3), a / 2] : rgb(groupColor(g), a);
      },
      getLineColor: (f) => (inShed.has(f.properties.geoid) ? rgb(css("--bsc-ink"), 200) : [...surface.slice(0, 3), 120]),
      getLineWidth: (f) => (inShed.has(f.properties.geoid) ? 1.4 : 0.5), lineWidthUnits: "pixels",
      updateTriggers: { getFillColor: trig, getLineColor: trig, getLineWidth: trig },
    }),
    new ScatterplotLayer({
      id: "stations", data: rows.value, pickable: true, radiusUnits: "pixels",
      getPosition: (r) => [r.lon, r.lat], getRadius: (r) => radius(r.perDay),
      getFillColor: (r) => (r.id === S.station ? rgb(css("--bsc-accent")) : rgb(css("--bsc-ink"), 215)),
      stroked: true, getLineColor: surface, getLineWidth: 1.5, lineWidthUnits: "pixels",
      updateTriggers: { getFillColor: trig, getLineColor: trig },
    }),
  ];
}
function tip(info) {
  const r = info.object;
  if (!r || info.layer.id !== "stations") return null;
  return rowTip(r);
}
const rowTip = (r) => `<b>${r.name}</b>${r.nb ? ` · ${r.nb}` : ""}<br>${r.perDay.toFixed(1)} trips started per day<br>${fmtInt(r.pop)} residents within ${S.threshold} min`
  + (r.lowShare != null ? `<br>${pct(r.lowShare)} of them in lower-income block groups` : "")
  + (r.per1000 != null ? `<br>${r.per1000.toFixed(1)} trips per day per 1,000 nearby residents` : "");
function redraw() { if (inst) inst.overlay.setProps({ layers: layers() }); }
function onReady(i) {
  inst = i;
  inst.overlay.setProps({
    onHover: (info) => deckTip(inst.map, info, tip(info)),
    onClick: (info) => { S.station = info.object && info.layer.id === "stations" ? info.object.id : null; },
  });
  redraw();
}
watch([() => S.threshold, () => S.station, themeTick], redraw);

// ---------- scatter: residents nearby (x) vs trips per day (y, log)
const sc = ref(null);
function drawScatter() {
  if (!sc.value) return;
  const R = rows.value.filter((r) => r.perDay > 0);
  const W = chartWidth(sc.value), H = 252, pad = { l: 40, r: 12, t: 24, b: 34 };
  const x = d3.scaleLinear().domain([0, d3.max(R, (r) => r.pop) || 1]).nice().range([pad.l, W - pad.r]);
  const y = d3.scaleLog().domain([Math.max(0.05, d3.min(R, (r) => r.perDay)), d3.max(R, (r) => r.perDay)]).nice().range([H - pad.b, pad.t]);
  sc.value.innerHTML = "";
  const svg = d3.select(sc.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img")
    .attr("aria-label", `Scatter of ${R.length} stations: residents within ${S.threshold} minutes against trips started per day`);
  const [y0, y1] = y.domain();
  const yt = [0.1, 0.3, 1, 3, 10, 30, 100].filter((t) => t >= y0 && t <= y1);
  svg.append("g").attr("class", "grid").selectAll("line").data(yt).join("line").attr("x1", pad.l).attr("x2", W - pad.r).attr("y1", (d) => y(d)).attr("y2", (d) => y(d));
  svg.append("g").selectAll("text").data(yt).join("text").attr("x", pad.l - 6).attr("y", (d) => y(d) + 4).attr("text-anchor", "end").text((d) => d3.format("~g")(d));
  svg.append("g").selectAll("text").data(x.ticks(4)).join("text").attr("x", (d) => x(d)).attr("y", H - 18).attr("text-anchor", "middle").text(d3.format("~s"));
  svg.append("text").attr("x", (pad.l + W - pad.r) / 2).attr("y", H - 2).attr("text-anchor", "middle").text(`residents within ${S.threshold} min`);
  svg.append("text").attr("x", pad.l - 34).attr("y", 10).attr("text-anchor", "start").text("trips started per day");
  const pts = R.slice().sort((a, b) => (a.id === S.station) - (b.id === S.station));
  svg.append("g").selectAll("circle").data(pts).join("circle")
    .attr("cx", (r) => x(r.pop)).attr("cy", (r) => y(Math.max(r.perDay, y.domain()[0])))
    .attr("r", (r) => (r.id === S.station ? 6.5 : 4))
    .attr("fill", (r) => groupColor(r.group)).attr("fill-opacity", (r) => (S.station == null || r.id === S.station ? 0.9 : 0.35))
    .attr("stroke", (r) => (r.id === S.station ? "var(--bsc-ink)" : "var(--bsc-surface)")).attr("stroke-width", (r) => (r.id === S.station ? 2 : 1))
    .style("cursor", "pointer")
    .on("mousemove", (ev, r) => showTip(rowTip(r), ev.clientX, ev.clientY))
    .on("mouseleave", hideTip)
    .on("click", (ev, r) => select(r.id));
}
onMounted(drawScatter);
onResize(sc, drawScatter);
watch([() => S.threshold, () => S.station, themeTick], drawScatter);

function select(id) {
  S.station = id;
  const r = byId.value.get(id);
  if (inst && r) inst.map.flyTo({ center: [r.lon, r.lat], zoom: Math.max(inst.map.getZoom(), 13.5), duration: 900 });
}

// ---------- findings computed from the data
const withRate = computed(() => rows.value.filter((r) => r.per1000 != null));
const topRate = computed(() => withRate.value.slice().sort((a, b) => b.per1000 - a.per1000).slice(0, 5));
const lowUse = computed(() => {
  const medPop = d3.median(withRate.value, (r) => r.pop);
  return withRate.value.filter((r) => r.pop >= medPop).sort((a, b) => a.per1000 - b.per1000).slice(0, 5);
});
const medians = computed(() => ["low", "high"].map((g) => {
  const rs = withRate.value.filter((r) => r.group === g);
  return { g, n: rs.length, perDay: d3.median(rs, (r) => r.perDay), per1000: d3.median(rs, (r) => r.per1000) };
}));
const takeaway = computed(() => {
  const [lo, hi] = medians.value;
  if (lo.per1000 == null || hi.per1000 == null) return "";
  const more = lo.per1000 < hi.per1000;
  return `Docks whose nearby residents are mostly lower-income start ${lo.per1000.toFixed(2)} trips a day per 1,000 neighbors, `
    + `${more ? "fewer than" : "more than"} the ${hi.per1000.toFixed(2)} at docks with mostly higher-income neighbors (medians, ${S.threshold}-minute walk).`;
});
const sel = computed(() => (S.station != null ? byId.value.get(S.station) : null));
</script>

<template>
  <section>
    <PageHead icon="bi-people-fill" title="Access vs use">
      Does access turn into use? For every dock, compare how many people live within walking distance with how many trips start there.
      Docks far above the crowd serve visitors, workers or transit riders; docks with many neighbors and few rides show untapped access.
    </PageHead>

    <div class="kpis">
      <KpiTile v-for="m in medians" :key="m.g" :icon="m.g === 'low' ? 'bi-house-door' : 'bi-buildings'" :value="m.per1000 == null ? '—' : m.per1000.toFixed(2)"
        :label="`Trips/day per 1,000 residents, docks with mostly ${m.g === 'low' ? 'lower' : 'higher'}-income neighbors`" />
      <KpiTile icon="bi-pin-map" :value="withRate.length" :label="`Docks with at least ${fmtInt(MIN_POP)} residents within ${S.threshold} min`" />
    </div>

    <div class="dash">
      <MapFrame title="Docks over neighborhood income" icon="bi-map" label="Metro Bike docks by trips per day, over block groups by income group" @ready="onReady"
        :badge="`${S.threshold}-min walk`">
        <template #controls>
          <span class="card-eyebrow">Walk threshold</span>
          <SegToggle v-model="S.threshold" name="a-th" :options="THRESHOLDS" />
          <p class="note">Click a dock to outline the block groups within this walk.</p>
        </template>
        <template #legend>
          <div class="t">Block groups</div>
          <div class="keyline mb-2"><span><i style="background: var(--bsc-low); opacity: .55"></i>Lower income</span><span><i style="background: var(--bsc-high); opacity: .55"></i>Higher income</span></div>
          <div class="t">Docks: circle size = trips started per day</div>
        </template>
      </MapFrame>

      <aside class="rail">
        <Takeaway v-if="takeaway">{{ takeaway }}</Takeaway>

        <div v-if="!sel" class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-hand-index"></i>Try this</h3>
          <ul class="howto">
            <li><b>Click a dock</b> on the map, a dot in the chart below, or a name in the lists to see its numbers and outline its walkshed.</li>
            <li><b>Change the walk threshold</b> to see whether the pattern holds at 5 or 15 minutes.</li>
          </ul>
        </div></div>

        <div class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-table"></i>Medians by neighbor income</h3>
          <div class="table-responsive">
            <table class="table table-sm table-bsc mb-0">
              <thead><tr><th>Neighbors mostly</th><th class="num">Docks</th><th class="num">Trips/day</th><th class="num">Per 1,000</th></tr></thead>
              <tbody><tr v-for="m in medians" :key="m.g"><td>{{ m.g === "low" ? "Lower income" : "Higher income" }}</td><td class="num">{{ m.n }}</td><td class="num">{{ m.perDay?.toFixed(1) }}</td><td class="num">{{ m.per1000?.toFixed(2) }}</td></tr></tbody>
            </table>
          </div>
          <p class="note">Docks with fewer than {{ fmtInt(MIN_POP) }} residents within {{ S.threshold }} min are left out of the per-resident rate.</p>
        </div></div>

        <div v-if="sel" class="panel"><div class="panel-body">
          <div class="d-flex justify-content-between align-items-start gap-2">
            <div><p class="card-eyebrow">Selected dock</p><h3 class="card-title-sm">{{ sel.name }}</h3>
              <p v-if="sel.nb" class="note"><i class="bi bi-geo-alt"></i> {{ sel.nb }}</p></div>
            <button type="button" class="btn btn-outline-bsc btn-sm" @click="S.station = null">Clear</button>
          </div>
          <dl class="kv">
            <dt>Trips started per day</dt><dd>{{ sel.perDay.toFixed(1) }}</dd>
            <dt>Residents within {{ S.threshold }} min</dt><dd>{{ fmtInt(sel.pop) }}</dd>
            <dt>In lower-income block groups</dt><dd>{{ sel.lowShare == null ? "—" : pct(sel.lowShare) }}</dd>
            <dt>Trips per day per 1,000 residents</dt><dd>{{ sel.per1000 == null ? "—" : sel.per1000.toFixed(2) }}</dd>
          </dl>
        </div></div>

        <div class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-arrow-up-circle"></i>Most trips per nearby resident</h3>
          <div class="list-group list-group-flush rank-list">
            <button v-for="(r, i) in topRate" :key="r.id" type="button" class="list-group-item list-group-item-action" @click="select(r.id)">
              <span class="num text-ink-3">{{ i + 1 }}</span><span class="nm">{{ r.name }}<span v-if="r.nb" class="text-ink-3"> · {{ r.nb }}</span></span><span class="num">{{ r.per1000.toFixed(1) }}</span></button>
          </div>
        </div></div>

        <div class="panel"><div class="panel-body">
          <h3 class="panel-title"><i class="bi bi-arrow-down-circle"></i>Many neighbors, few trips</h3>
          <div class="list-group list-group-flush rank-list">
            <button v-for="(r, i) in lowUse" :key="r.id" type="button" class="list-group-item list-group-item-action" @click="select(r.id)">
              <span class="num text-ink-3">{{ i + 1 }}</span><span class="nm">{{ r.name }} <span class="text-ink-3">· {{ r.nb || fmtInt(r.pop) + " nearby" }}</span></span><span class="num">{{ r.per1000.toFixed(2) }}</span></button>
          </div>
          <p class="note">Trips per day per 1,000 residents within {{ S.threshold }} min, among docks with more nearby residents than the median dock.</p>
        </div></div>
      </aside>
    </div>

    <div class="panel mt-3"><div class="panel-body">
      <h3 class="panel-title"><i class="bi bi-graph-up"></i>Residents nearby vs trips started, per dock</h3>
      <div ref="sc" class="chart"></div>
      <div class="keyline"><span><i class="dot" style="background: var(--bsc-low)"></i>Mostly lower-income neighbors</span><span><i class="dot" style="background: var(--bsc-high)"></i>Mostly higher-income</span><span><i class="dot" style="background: var(--bsc-mid)"></i>No estimate</span></div>
      <p class="note">Trips per day on a log scale. Hover a dot for the dock; click it to find the dock on the map.</p>
    </div></div>
  </section>
</template>
