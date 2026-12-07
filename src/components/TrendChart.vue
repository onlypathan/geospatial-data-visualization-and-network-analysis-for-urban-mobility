<script setup>
// Trips per month (bars). Click a month to see its days; "All months" goes back.
import { ref, watch, onMounted } from "vue";
import * as d3 from "d3";
import { chartWidth, onResize } from "../lib/chartSize.js";
import { fmtInt } from "../lib/theme.js";
import { showTip, hideTip } from "../lib/tooltip.js";

const props = defineProps({ trends: Object });
const el = ref(null);
const month = ref(null); // "2026-05" when drilled in
const monthLabel = (m) => d3.timeFormat("%b %Y")(d3.timeParse("%Y-%m")(m));

function draw() {
  if (!el.value || !props.trends) return;
  const W = chartWidth(el.value, 520), H = 200, pad = { l: 46, r: 10, t: 10, b: 26 };
  el.value.innerHTML = "";
  const svg = d3.select(el.value).append("svg").attr("viewBox", `0 0 ${W} ${H}`).attr("role", "img");

  if (!month.value) {
    const rows = props.trends.monthly;
    svg.attr("aria-label", `Trips per month: ${rows.map((r) => `${monthLabel(r.month)} ${r.trips}`).join(", ")}`);
    const x = d3.scaleBand().domain(rows.map((r) => r.month)).range([pad.l, W - pad.r]).padding(0.22);
    const y = d3.scaleLinear().domain([0, d3.max(rows, (r) => r.trips) || 1]).nice().range([H - pad.b, pad.t]);
    svg.append("g").attr("class", "grid").selectAll("line").data(y.ticks(4)).join("line")
      .attr("x1", pad.l).attr("x2", W - pad.r).attr("y1", (d) => y(d)).attr("y2", (d) => y(d));
    svg.append("g").selectAll("text").data(y.ticks(4)).join("text").attr("x", pad.l - 6).attr("y", (d) => y(d) + 4)
      .attr("text-anchor", "end").text(d3.format("~s"));
    const step = Math.max(1, Math.ceil(rows.length / Math.floor((W - pad.l) / 46)));
    svg.append("g").selectAll("text").data(rows.filter((r, i) => i % step === 0)).join("text")
      .attr("x", (r) => x(r.month) + x.bandwidth() / 2).attr("y", H - 8).attr("text-anchor", "middle")
      .text((r) => d3.timeFormat("%b")(d3.timeParse("%Y-%m")(r.month)));
    const peak = d3.max(rows, (r) => r.trips);
    svg.append("g").selectAll("rect").data(rows).join("rect")
      .attr("x", (r) => x(r.month)).attr("width", x.bandwidth())
      .attr("y", (r) => y(r.trips)).attr("height", (r) => y(0) - y(r.trips)).attr("rx", 3)
      .attr("fill", (r) => (r.trips === peak ? "var(--bsc-accent)" : "#3a6f97"))
      .style("cursor", "pointer")
      .on("mousemove", (ev, r) => showTip(`<b>${monthLabel(r.month)}</b><br>${fmtInt(r.trips)} trips<br>Click to see each day`, ev.clientX, ev.clientY))
      .on("mouseleave", hideTip)
      .on("click", (ev, r) => { hideTip(); month.value = r.month; });
    return;
  }

  const days = props.trends.daily.filter((d) => d.date.startsWith(month.value)).map((d) => ({ ...d, t: d3.timeParse("%Y-%m-%d")(d.date) }));
  svg.attr("aria-label", `Trips per day in ${monthLabel(month.value)}`);
  const x = d3.scaleBand().domain(days.map((d) => d.date)).range([pad.l, W - pad.r]).padding(0.15);
  const y = d3.scaleLinear().domain([0, d3.max(days, (d) => d.trips) || 1]).nice().range([H - pad.b, pad.t]);
  svg.append("g").attr("class", "grid").selectAll("line").data(y.ticks(4)).join("line")
    .attr("x1", pad.l).attr("x2", W - pad.r).attr("y1", (d) => y(d)).attr("y2", (d) => y(d));
  svg.append("g").selectAll("text").data(y.ticks(4)).join("text").attr("x", pad.l - 6).attr("y", (d) => y(d) + 4)
    .attr("text-anchor", "end").text(d3.format("~s"));
  svg.append("g").selectAll("text").data(days.filter((d) => [1, 8, 15, 22, 29].includes(d.t.getDate()))).join("text")
    .attr("x", (d) => x(d.date) + x.bandwidth() / 2).attr("y", H - 8).attr("text-anchor", "middle").text((d) => d.t.getDate());
  const weekend = (d) => d.t.getDay() === 0 || d.t.getDay() === 6;
  svg.append("g").selectAll("rect").data(days).join("rect")
    .attr("x", (d) => x(d.date)).attr("width", x.bandwidth())
    .attr("y", (d) => y(d.trips)).attr("height", (d) => y(0) - y(d.trips)).attr("rx", 2)
    .attr("fill", (d) => (weekend(d) ? "var(--bsc-weekend)" : "var(--bsc-weekday)"))
    .on("mousemove", (ev, d) => showTip(`<b>${d3.timeFormat("%a %b %-d")(d.t)}</b><br>${fmtInt(d.trips)} trips`, ev.clientX, ev.clientY))
    .on("mouseleave", hideTip);
}
onMounted(draw);
onResize(el, draw);
watch(() => [props.trends, month.value], draw);
</script>

<template>
  <div class="d-flex flex-column gap-2">
    <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap">
      <span class="note">{{ month ? `Each day in ${monthLabel(month)}` : "Click a month to see each day" }}</span>
      <button v-if="month" type="button" class="btn btn-outline-bsc btn-sm" @click="month = null"><i class="bi bi-arrow-left"></i> All months</button>
    </div>
    <div ref="el" class="chart"></div>
    <div v-if="month" class="keyline"><span><i style="background: var(--bsc-weekday)"></i>Weekday</span><span><i style="background: var(--bsc-weekend)"></i>Weekend</span></div>
  </div>
</template>
