<script setup>
// About: layout adapted from a teammate's design (hero with skyline, features, sources, method, tech, project info).
import { inject } from "vue";
import { fmtInt } from "../lib/theme.js";
import { PROJECT } from "../config.js";

const D = inject("data").value;
const L = D.log, S = D.summary;
const IMG = `${import.meta.env.BASE_URL}images/`;

const features = [
  { icon: "bi-bar-chart-fill", title: "Overview", description: "Headline numbers, hourly and monthly ridership, and a way into each view." },
  { icon: "bi-diagram-3", title: "Trip flows", description: "Station-to-station routes by hour, merged into areas when zoomed out, filterable by bike or pass type." },
  { icon: "bi-geo-alt-fill", title: "Reachability", description: "Walking time to the nearest dock for every nearby block group, compared across income groups." },
  { icon: "bi-people-fill", title: "Access vs use", description: "Residents within walking distance of each dock against the trips that start there." },
];
const steps = [
  ["Clean trips and stations", "Standardise dates, station IDs and coordinates; drop one-day event hubs and temporary docks; take station locations from the trip records."],
  ["Build the walking network", "Download the OpenStreetMap pedestrian network with OSMnx, keep every connected piece large enough to walk, and snap docks and block groups to it."],
  ["Compute walking time", `Shortest path from each block group to every dock within reach (Dijkstra), at ${S.walk_speed_mps} m/s, with 5, 10 and 15 minute thresholds.`],
  ["Aggregate flows", "Average trips per weekday or weekend day by start hour and station pair; group stations into walkable areas for the zoomed-out view."],
  ["Name and segment", "Assign LA Times neighborhood names to stations, areas and block groups; split trips by bike type and pass type; count trips per month and day."],
];
const tech = [
  ["Vue 3", "Interface", "vue_logo.png"], ["D3.js", "Charts", "d3_logo.png"], ["MapLibre GL", "Basemap", "maplibre_logo.png"],
  ["deck.gl", "Map layers", "deckgl_logo.png"], ["Bootstrap 5", "Layout and controls", null], ["Python", "Data pipeline", null],
];
</script>

<template>
  <section class="about-page">
    <div class="about-hero panel">
      <div class="hero-copy">
        <h1><span class="hero-icon"><i class="bi bi-info-lg"></i></span>About LA BikeScope</h1>
        <p>LA BikeScope looks at Los Angeles Metro Bike Share from two sides: how people use it through the day, and who lives close enough
          to use it at all. Every number on this site is computed from public data by the project's own pipeline.</p>
      </div>
      <div class="hero-skyline" aria-hidden="true"><img :src="`${IMG}la_skyline.png`" alt="" /></div>
    </div>

    <div class="three-cols">
      <div class="panel"><h2><i class="bi bi-stars section-icon"></i>Key features</h2>
        <div v-for="f in features" :key="f.title" class="feature"><i :class="['bi', f.icon, 'feature-icon']"></i><div><strong>{{ f.title }}</strong><p>{{ f.description }}</p></div></div>
      </div>
      <div class="panel data-sources-panel"><h2><i class="bi bi-database section-icon"></i>Data sources</h2>
        <div class="data-sources-scroll" tabindex="0" role="region" aria-label="Data sources and attribution">
          <ul class="source-list">
            <li><a href="https://bikeshare.metro.net/about/data/" target="_blank" rel="noopener">Metro Bike Share trip data</a><br /><span class="source-detail">Los Angeles County Metro. Trips from October 2025 to September 2026, used for flows, station activity, rider filters and trends.</span></li>
            <li><a href="https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html" target="_blank" rel="noopener">U.S. Census Bureau, 2024 block groups</a><br /><span class="source-detail">Cartographic boundary files for LA County block groups.</span></li>
            <li><a href="https://www.census.gov/data/developers/data-sets/acs-5year.html" target="_blank" rel="noopener">U.S. Census Bureau, 2024 ACS 5-year</a><br /><span class="source-detail">Median household income (B19013) and population (B01003) by block group. Block groups without an income estimate are left out of the income comparison.</span></li>
            <li><a href="https://stilesdata.com/la-geography/" target="_blank" rel="noopener">LA neighborhood boundaries</a><br /><span class="source-detail">Los Angeles Times Mapping L.A. neighborhoods, republished by Matt Stiles; used to name stations, areas and block groups.</span></li>
            <li><a href="https://bikeshare.metro.net/about/data/" target="_blank" rel="noopener">Station locations (derived)</a><br /><span class="source-detail">Taken from the coordinates in the trip records, with event and temporary docks removed. Not a live inventory.</span></li>
            <li><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a><br /><span class="source-detail">Pedestrian street network for walking times. Open Database License (ODbL).</span></li>
            <li><a href="https://osmnx.readthedocs.io/" target="_blank" rel="noopener">OSMnx and SciPy</a><br /><span class="source-detail">Tools, not data: network download and shortest walking paths at about 4.8 km/h.</span></li>
            <li><a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO basemap</a><br /><span class="source-detail">Dark Matter map tiles; map data © OpenStreetMap contributors.</span></li>
          </ul>
        </div>
      </div>
      <div class="panel"><h2><i class="bi bi-gear section-icon"></i>Methodology</h2>
        <div v-for="(s, i) in steps" :key="s[0]" class="method"><span class="step-num">{{ i + 1 }}</span><div><strong>{{ s[0] }}</strong><p>{{ s[1] }}</p></div></div>
      </div>
    </div>

    <div class="two-cols">
      <div class="panel"><h2><i class="bi bi-cpu section-icon"></i>Technologies</h2>
        <div class="tech-grid">
          <div v-for="t in tech" :key="t[0]" class="tech">
            <img v-if="t[2]" :src="`${IMG}${t[2]}`" :alt="`${t[0]} logo`" class="tech-logo" />
            <span v-else class="tech-fallback" aria-hidden="true"><i :class="['bi', t[0] === 'Python' ? 'bi-filetype-py' : 'bi-bootstrap-fill']"></i></span>
            <strong>{{ t[0] }}</strong><small>{{ t[1] }}</small>
          </div>
        </div>
        <p class="fine-print">Built with Vite. The pipeline uses pandas, GeoPandas, OSMnx and SciPy.</p>
      </div>
      <div class="panel"><h2><i class="bi bi-card-text section-icon"></i>Project information</h2>
        <table class="info-table"><tbody>
          <tr><th>Course</th><td>{{ PROJECT.course }}</td></tr>
          <tr><th>Project</th><td>LA BikeScope</td></tr>
          <tr><th>Period</th><td>October 2025 – September 2026 trips</td></tr>
          <tr><th>Team</th><td>{{ PROJECT.group }}<template v-if="PROJECT.members.length">: {{ PROJECT.members.join(", ") }}</template></td></tr>
          <tr><th>Coverage</th><td>{{ D.stations.length }} stations; {{ fmtInt(L.study_block_groups) }} of {{ fmtInt(L.county_block_groups) }} LA County block groups</td></tr>
          <tr v-if="PROJECT.repo"><th>Code</th><td><a :href="PROJECT.repo" target="_blank" rel="noopener">GitHub repository</a></td></tr>
        </tbody></table>
      </div>
    </div>

    <div class="two-cols">
      <div class="panel"><h2><i class="bi bi-layers section-icon"></i>Data processing &amp; coverage</h2>
        <p>Walking time is the shortest path on the OpenStreetMap pedestrian network ({{ fmtInt(L.network_nodes) }} intersections,
          {{ fmtInt(L.network_edges) }} segments) from each block group's interior point to a dock. Points more than {{ S.max_snap_m }} m from a
          walkable street have no route. The study area is the {{ fmtInt(L.study_block_groups) }} block groups whose interior point lies within
          1.6 km of an active dock.</p>
        <p>Income groups split block groups at the LA County median household income (${{ fmtInt(Math.round(S.county_median_income)) }});
          {{ S.excluded.unknown_income_block_groups }} without an estimate are excluded. Flows use trips with different start and end stations,
          averaged per weekday or weekend day by start hour.</p>
      </div>
      <div class="panel"><h2><i class="bi bi-exclamation-circle section-icon"></i>Limitations &amp; interpretation</h2>
        <ul class="source-list">
          <li>A block group's walking time is measured from one interior point, so resident counts within a threshold are approximate.</li>
          <li>Arcs connect origin and destination; they are not the streets a rider used.</li>
          <li>Bike availability at a dock is not modelled: a nearby dock may be empty.</li>
          <li>Neighborhood names come from matching locations to boundaries and can be off at the edges.</li>
          <li>Rider filters show the busiest routes for each group, so small groups have fewer routes drawn.</li>
          <li>Metro Bike serves a few parts of the county, so the income comparison covers only people living near the network.</li>
        </ul>
      </div>
    </div>
  </section>
</template>

<style scoped>
.about-page { display: grid; gap: 16px; }
.about-page .panel { padding: 20px 22px; }
.about-hero { display: flex; align-items: center; justify-content: space-between; min-height: 185px; overflow: hidden; gap: 18px; }
.hero-copy { max-width: 690px; }
.hero-copy h1 { font-size: clamp(23px, 2.5vw, 32px); font-weight: 800; margin: 0 0 12px; display: flex; align-items: center; gap: 15px; text-wrap: balance; }
.hero-copy p { font-size: clamp(14px, 1.2vw, 17px); line-height: 1.55; margin: 0; color: var(--bsc-ink-2); }
.hero-icon { background: var(--bsc-brand); color: #1a0d00; border-radius: 50%; width: 43px; height: 43px; display: inline-grid; place-items: center; flex: none; font-size: 24px; }
.hero-skyline { flex: 1; min-width: 180px; align-self: stretch; display: flex; align-items: flex-end; overflow: hidden; }
.hero-skyline img { display: block; width: 100%; height: 100%; max-height: 190px; object-fit: cover; }
.three-cols { display: grid; grid-template-columns: 1.05fr 0.95fr 1.05fr; gap: 16px; }
.two-cols { display: grid; grid-template-columns: 1.3fr 1fr; gap: 16px; }
h2 { font-size: clamp(18px, 1.6vw, 22px); font-weight: 700; margin: 0 0 16px; display: flex; align-items: center; gap: 12px; }
.section-icon { color: var(--bsc-accent); font-size: 26px; line-height: 1; }
.feature, .method { display: flex; gap: 14px; margin: 0 0 16px; align-items: flex-start; }
.feature:last-child, .method:last-child { margin-bottom: 0; }
.feature-icon { font-size: 22px; color: var(--bsc-accent); min-width: 32px; text-align: center; }
.feature strong, .method strong { font-size: 15px; }
.feature p, .method p { margin: 3px 0 0; color: var(--bsc-ink-2); font-size: 13.5px; line-height: 1.45; }
.step-num { display: grid; place-items: center; flex: none; background: var(--bsc-brand); color: #1a0d00; border-radius: 50%; width: 30px; height: 30px; font-weight: 800; }
.data-sources-panel { display: flex; flex-direction: column; min-height: 0; }
.data-sources-scroll { max-height: 330px; overflow-y: auto; padding-right: 10px; scrollbar-width: thin; scrollbar-color: var(--bsc-line-strong) transparent; }
.source-detail { font-size: 13px; color: var(--bsc-ink-3); }
.source-list { margin: 0; padding-left: 20px; display: grid; gap: 11px; font-size: 14px; line-height: 1.5; color: var(--bsc-ink-2); }
.source-list a { color: var(--bsc-accent); text-underline-offset: 3px; }
.fine-print { font-size: 12px; line-height: 1.5; color: var(--bsc-ink-3); margin: 14px 0 0; }
.tech-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.tech { border: 1px solid var(--bsc-line); border-radius: 10px; display: flex; flex-direction: column; align-items: center; text-align: center; padding: 16px 6px; gap: 4px; background: var(--bsc-surface); }
.tech-logo { width: 56px; height: 56px; object-fit: contain; margin-bottom: 5px; }
.tech-fallback { display: grid; place-items: center; width: 56px; height: 56px; border-radius: 12px; background: #7844bc; color: #fff; font-size: 32px; margin-bottom: 5px; }
.tech strong { color: var(--bsc-ink); font-size: 15px; }
.tech small { color: var(--bsc-ink-3); font-size: 12px; }
.info-table { width: 100%; border-collapse: collapse; font-size: 14px; }
.info-table th, .info-table td { border-top: 1px solid var(--bsc-line); padding: 10px 12px; text-align: left; vertical-align: top; }
.info-table th { width: 28%; color: var(--bsc-ink-2); font-weight: 600; background: rgba(255, 255, 255, 0.03); }
.two-cols p { font-size: 14px; line-height: 1.65; color: var(--bsc-ink-2); }
@media (max-width: 900px) { .three-cols, .two-cols { grid-template-columns: 1fr 1fr; } .three-cols > .panel:last-child { grid-column: 1 / -1; } .hero-skyline { display: none; } }
@media (max-width: 620px) { .about-page .panel { padding: 16px; } .three-cols, .two-cols { grid-template-columns: 1fr; } .three-cols > .panel:last-child { grid-column: auto; } .tech-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
