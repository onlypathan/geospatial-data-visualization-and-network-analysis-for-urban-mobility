<script setup>
// Overview: the headline numbers and a way into each view. All figures are computed from the data files.
import { inject, computed } from "vue";
import * as d3 from "d3";
import HourChart from "../components/HourChart.vue";
import IncomeBars from "../components/IncomeBars.vue";
import MiniMap from "../components/MiniMap.vue";
import PageHead from "../components/PageHead.vue";
import KpiTile from "../components/KpiTile.vue";
import TrendChart from "../components/TrendChart.vue";
import { fmtInt, pct, hh, WALK_COLORS, WALK_LABELS } from "../lib/theme.js";
import { walkshed } from "../lib/data.js";

const D = inject("data").value;
const trips = d3.sum(D.stations, (s) => s.trips_out);
const sm = D.summary;
const low10 = sm.groups.low.by_threshold["10"], high10 = sm.groups.high.by_threshold["10"];
const peak = (k) => D.rides.reduce((a, b) => (b[k] > a[k] ? b : a));
const busiest = D.stations.slice().sort((a, b) => b.trips_out + b.trips_in - (a.trips_out + a.trips_in)).slice(0, 5);
const reachRows = computed(() => [
  { key: "low", label: "Lower income", v: low10.share_bg },
  { key: "high", label: "Higher income", v: high10.share_bg },
]);
const outside = D.context ? D.context.features[0].properties : null;
const studyPop = sm.groups.low.pop + sm.groups.high.pop;

// ---------- key findings, each computed from the data and linked to the tab that shows the evidence
const findings = computed(() => {
  const out = [];
  // 1. Access: who lives within a 10-minute walk
  const gap = Math.round((low10.share_bg - high10.share_bg) * 100);
  out.push({
    icon: "bi-person-walking", tab: "reach", tabName: "Reachability",
    big: `${pct(low10.share_bg)} vs ${pct(high10.share_bg)}`,
    text: `of lower- vs higher-income block groups near the network are within a 10-minute walk of a dock: access is ${Math.abs(gap)} points ${gap >= 0 ? "higher" : "lower"} for lower-income neighborhoods.`,
  });
  // 2. Use: trips per nearby resident, by neighbor income (same method as Access vs use)
  const rows = D.stations.map((st) => {
    const w = walkshed(D, st.id, 10), known = w.low + w.high;
    if (w.pop < 500 || !known) return null;
    return { g: w.low / known >= 0.5 ? "low" : "high", r: st.trips_out / D.periodDays / (w.pop / 1000) };
  }).filter(Boolean);
  const med = (g) => d3.median(rows.filter((r) => r.g === g), (r) => r.r);
  const ml = med("low"), mh = med("high");
  if (ml != null && mh != null) out.push({
    icon: "bi-people-fill", tab: "access", tabName: "Access vs use",
    big: `${ml.toFixed(2)} vs ${mh.toFixed(2)}`,
    text: `trips a day per 1,000 nearby residents at docks with mostly lower- vs higher-income neighbors. ${ml < mh ? "Being close to a dock does not by itself mean riding more." : "Docks in lower-income areas are used more per resident."}`,
  });
  // 3. Time: commute peaks vs weekend
  const wk = peak("weekday"), we = peak("weekend");
  out.push({
    icon: "bi-clock-history", tab: "flows", tabName: "Trip flows",
    big: `${hh(wk.hour)} · ${hh(we.hour)}`,
    text: `are the busiest hours on weekdays and weekends (${wk.weekday.toFixed(0)} and ${we.weekend.toFixed(0)} trips starting in that hour on an average day).`,
  });
  // 4. Clutter: what aggregation + top-N buys
  if (D.evaluation) {
    const hours = [...new Set(D.evaluation.rows.map((r) => r.hour))];
    const h = hours.reduce((a, b) => (Math.abs(b - 17) < Math.abs(a - 17) ? b : a));
    const at = D.evaluation.rows.filter((r) => r.hour === h);
    const all = at.find((r) => r.design === "all station routes"), top = at.find((r) => r.design === "top 50 area routes");
    if (all && top) out.push({
      icon: "bi-intersect", tab: "flows", tabName: "Trip flows",
      big: `${fmtInt(all.crossings)} → ${fmtInt(top.crossings)}`,
      text: `route crossings at ${hh(h)} on weekdays when drawing every station route vs the 50 busiest area routes, which still cover ${pct(top.share_of_trips)} of trips.`,
    });
  }
  // 5. Season: busiest and quietest month
  if (D.trends && D.trends.monthly.length > 1) {
    const m = D.trends.monthly, hi = m.reduce((a, b) => (b.trips > a.trips ? b : a)), lo = m.reduce((a, b) => (b.trips < a.trips ? b : a));
    const name = (x) => d3.timeFormat("%B %Y")(d3.timeParse("%Y-%m")(x.month));
    out.push({
      icon: "bi-calendar3", tab: "flows", tabName: "Trip flows",
      big: `${(hi.trips / lo.trips).toFixed(1)}×`,
      text: `more trips in the busiest month (${name(hi)}, ${fmtInt(hi.trips)}) than the quietest (${name(lo)}, ${fmtInt(lo.trips)}).`,
    });
  }
  // 6. Riders: biggest bike and pass groups
  const top = (g) => D.segments.filter((x) => x.group === g).sort((a, b) => b.share - a.share)[0];
  const bike = top("Bike type"), pass = top("Pass type");
  if (bike && pass) out.push({
    icon: "bi-bicycle", tab: "flows", tabName: "Trip flows",
    big: pct(bike.share),
    text: `of trips are on ${bike.label.toLowerCase()} bikes; the most common pass is ${pass.label} (${pct(pass.share)} of trips). Use the rider filter to compare their routes.`,
  });
  return out;
});
</script>

<template>
  <section>
    <div class="panel overview-hero mb-3">
      <div class="panel-body">
        <p class="card-eyebrow">Los Angeles Metro Bike Share · 12 months of trips</p>
        <h1 class="hero-q mb-1">When and where does LA ride Metro Bike, and who can walk to one?</h1>
        <p class="hero-sub mb-0">LA BikeScope maps {{ fmtInt(trips) }} trips between {{ D.stations.length }} stations and the walking time from
          {{ fmtInt(D.log.study_block_groups) }} neighborhoods to the nearest dock, computed on the city's street network.</p>
      </div>
    </div>

    <div class="kpis">
      <KpiTile icon="bi-bicycle" :value="fmtInt(trips)" label="Trips, Oct 2025 – Sep 2026" />
      <KpiTile icon="bi-pin-map-fill" :value="D.stations.length" label="Active docking stations" />
      <KpiTile icon="bi-signpost" :value="fmtInt(D.log.study_block_groups)" label="Block groups within reach of the network" />
      <KpiTile icon="bi-clock" :value="hh(peak('weekday').hour)" :label="`Weekday peak hour · ${peak('weekday').weekday.toFixed(0)} rides a day`" />
    </div>

    <div class="dash-row mt-0">
      <a href="#flows" class="panel challenge-card text-decoration-none text-reset">
        <div class="panel-bar"><h2 class="panel-title"><i class="bi bi-diagram-3"></i>Trip flows <span class="sub">primary challenge</span></h2><span class="note">Open <i class="bi bi-arrow-right"></i></span></div>
        <div class="panel-body">
          <p class="text-ink-2 mb-0">Station-to-station trips drawn as arcs, merged into areas when zoomed out and filtered to the busiest routes,
            with an hour slider and rider filters.</p>
          <MiniMap :D="D" kind="flows" :hour="8" />
          <p class="note">Busiest routes on weekdays at 08:00. Blue areas gain bikes, red areas lose them.</p>
        </div>
      </a>
      <a href="#reach" class="panel challenge-card text-decoration-none text-reset">
        <div class="panel-bar"><h2 class="panel-title"><i class="bi bi-geo-alt-fill"></i>Reachability <span class="sub">walking access</span></h2><span class="note">Open <i class="bi bi-arrow-right"></i></span></div>
        <div class="panel-body">
          <p class="text-ink-2 mb-0">Walking time along real streets from every block group near the network to its nearest dock, compared across income groups.</p>
          <MiniMap :D="D" kind="reach" />
          <div class="swatch-row"><div v-for="(c, i) in WALK_COLORS" :key="c"><i :style="{ background: c }"></i>{{ WALK_LABELS[i] }}</div><div class="text-ink-3 align-self-end ms-1">minutes to the nearest dock</div></div>
        </div>
      </a>
    </div>

    <div class="dash-row">
      <div class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-clock-history"></i>Rides per day, by hour</h3>
        <HourChart :rides="D.rides" :hour="peak('weekday').hour" day="weekday" @pick="() => {}" />
        <div class="keyline"><span><i class="line" style="background: var(--bsc-weekday)"></i>Weekdays</span><span><i class="line" style="background: var(--bsc-weekend)"></i>Weekends</span></div>
      </div></div>
      <div v-if="D.trends" class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-calendar3"></i>Trips per month</h3>
        <TrendChart :trends="D.trends" />
      </div></div>
      <div class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-person-walking"></i>Within a 10-minute walk</h3>
        <IncomeBars :rows="reachRows" />
        <p class="note">Share of block groups within a 10-minute walk of a dock, split at the LA County median household income. <a href="#access">See whether access turns into use →</a></p>
      </div></div>
    </div>

    <div class="dash-row">
      <div class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-trophy"></i>Busiest stations</h3>
        <ul class="list-group list-group-flush rank-list">
          <li v-for="(s, i) in busiest" :key="s.id" class="list-group-item"><span class="num text-ink-3">{{ i + 1 }}</span><span class="nm">{{ s.name }} <span class="text-ink-3">· {{ D.nbStation(s.id) || s.region }}</span></span><span class="num">{{ fmtInt(s.trips_out + s.trips_in) }}</span></li>
        </ul>
        <p class="note">Trips started plus ended over 12 months.</p>
      </div></div>
      <div class="panel"><div class="panel-body">
        <h3 class="panel-title"><i class="bi bi-signpost-split"></i>Busiest routes</h3>
        <ul v-if="D.topRoutes" class="list-group list-group-flush rank-list">
          <li v-for="(r, i) in D.topRoutes.slice(0, 5)" :key="i" class="list-group-item"><span class="num text-ink-3">{{ i + 1 }}</span><span class="nm">{{ r.from }} → {{ r.to }}</span><span class="num">{{ fmtInt(r.trips) }}</span></li>
        </ul>
        <p class="note">Trips over 12 months.</p>
      </div></div>
    </div>

    <div class="panel mt-3"><div class="panel-body">
      <h2 class="panel-title"><i class="bi bi-lightbulb"></i>Key findings <span class="sub">each links to the tab with the evidence</span></h2>
      <div class="findings">
        <a v-for="f in findings" :key="f.text" :href="`#${f.tab}`" class="finding">
          <i :class="['bi', f.icon]" aria-hidden="true"></i>
          <div class="min-w-0">
            <div class="big">{{ f.big }}</div>
            <p>{{ f.text }}</p>
            <span class="go">See it in {{ f.tabName }} <i class="bi bi-arrow-right"></i></span>
          </div>
        </a>
      </div>
    </div></div>

    <p class="note mt-3">Study area: {{ fmtInt(D.log.study_block_groups) }} of {{ fmtInt(D.log.county_block_groups) }} LA County block groups
      ({{ fmtInt(studyPop) }} residents with an income estimate) lie within about a 20-minute walk of a dock<template v-if="outside">;
      the other {{ fmtInt(outside.block_groups) }}, home to {{ fmtInt(outside.pop) }} people, do not</template>.</p>
  </section>
</template>