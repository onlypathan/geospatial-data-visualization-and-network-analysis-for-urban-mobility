<script setup>
// Small static map previews for the Overview page, drawn in SVG with D3 (no WebGL, no basemap).
// kind="reach": block groups shaded by walking time + docks.
// kind="flows": the busiest area-to-area (or station) routes on weekdays at 08:00 over the study area outline.
import { ref, watch, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { WALK_COLORS, walkBin, themeTick, css } from "../lib/theme.js";

const props = defineProps({ D: Object, kind: String, hour: { type: Number, default: 8 } });
const el = ref(null);

function draw() {
  const D = props.D;
  const W = chartWidth(el.value, 420), H = Math.round(W * 0.6);
  const proj = d3.geoMercator().fitExtent([[6, 6], [W - 6, H - 6]], D.bg);
  const path = d3.geoPath(proj);
  el.value.innerHTML = "";
  const svg = d3.select(el.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img");

  if (props.kind === "reach") {
    svg.attr("aria-label", "Preview map of walking time from each block group to the nearest dock");
    svg.append("g").selectAll("path").data(D.bg.features).join("path").attr("d", path)
      .attr("fill", (f) => (f.properties.status === "ok" && f.properties.walk_min != null ? WALK_COLORS[walkBin(f.properties.walk_min)] : css("--bsc-context")))
      .attr("stroke", "var(--bsc-surface)").attr("stroke-width", 0.3);
    svg.append("g").selectAll("circle").data(D.stations).join("circle")
      .attr("cx", (s) => proj([s.lon, s.lat])[0]).attr("cy", (s) => proj([s.lon, s.lat])[1]).attr("r", 1.6)
      .attr("fill", "var(--bsc-ink)");
    return;
  }

  svg.attr("aria-label", `Preview map of the busiest trip routes on weekdays at ${props.hour}:00`);
  svg.append("g").selectAll("path").data(D.bg.features).join("path").attr("d", path)
    .attr("fill", "var(--bsc-line)").attr("stroke", "var(--bsc-surface)").attr("stroke-width", 0.3);
  const key = `weekday|${props.hour}`;
  let flows, pos, nodes;
  if (D.clusters) {
    const byId = D.clusterById;
    flows = (D.clusterBetween.get(key) || []).slice().sort((a, b) => b.avg_trips - a.avg_trips).slice(0, 40);
    pos = (id) => proj([byId.get(id).lon, byId.get(id).lat]);
    const net = new Map(D.clusters.map((c) => [c.id, 0]));
    (D.clusterBetween.get(key) || []).forEach((f) => { net.set(f.d, net.get(f.d) + f.avg_trips); net.set(f.o, net.get(f.o) - f.avg_trips); });
    nodes = D.clusters.map((c) => ({ id: c.id, v: net.get(c.id) }));
  } else {
    flows = (D.flowsByKey.get(key) || []).slice(0, 40);
    pos = (id) => { const s = D.stationById.get(id); return proj([s.lon, s.lat]); };
    nodes = [...new Set(flows.flatMap((f) => [f.o, f.d]))].map((id) => ({ id, v: 0 }));
  }
  const w = d3.scaleSqrt().domain([0, d3.max(flows, (f) => f.avg_trips) || 1]).range([0.6, 5]);
  const curve = (a, b) => {
    const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, dx = b[0] - a[0], dy = b[1] - a[1];
    return `M${a[0]},${a[1]} Q${mx - dy * 0.25},${my + dx * 0.25} ${b[0]},${b[1]}`;
  };
  svg.append("g").selectAll("path").data(flows).join("path").attr("d", (f) => curve(pos(f.o), pos(f.d)))
    .attr("fill", "none").attr("stroke", "var(--bsc-in)").attr("stroke-opacity", 0.75)
    .attr("stroke-width", (f) => w(f.avg_trips)).attr("stroke-linecap", "round");
  const col = (v) => (v > 0.1 ? "var(--bsc-in)" : v < -0.1 ? "var(--bsc-out)" : "var(--bsc-mid)");
  svg.append("g").selectAll("circle").data(nodes).join("circle")
    .attr("cx", (n) => pos(n.id)[0]).attr("cy", (n) => pos(n.id)[1]).attr("r", 2.6)
    .attr("fill", (n) => col(n.v)).attr("stroke", "var(--bsc-surface)").attr("stroke-width", 0.8);
}
onMounted(draw);
onResize(el, draw);
watch(themeTick, draw);
</script>

<template><div ref="el" class="mini-map"></div></template>
