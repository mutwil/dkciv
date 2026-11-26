// The Almanac: what every number means and exactly where it comes from (dkciv — Danmark).
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { parseHex, luminance } from "../color.js";
import { icon, glyph } from "./icon.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
const inkOn = (hex) => {
  try { return /^#[0-9a-f]{6}$/i.test(hex || "") && luminance(parseHex(hex)) > 0.4 ? "#1c1710" : "#f8f0d8"; } catch { return "#f8f0d8"; }
};
const CATEGORY = { energy: "Energy & Wind", mineral: "Minerals & Energy Hubs", agri: "Agriculture" };

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;

  const pages = {
    "About this map": () => `
      ${h2("pedia", "📖", "About this map")}
      <p>This is the real <b>Danmark</b>, drawn like a 4X strategy game. Nothing is invented: every hex, city,
      wind park, port, lens and statistic comes from official public Danish and European datasets, listed under <i>Sources</i>.</p>
      <h4>How it's built</h4>
      <p>Denmark — Jutland, Funen, Zealand, Lolland-Falster, the islands and <b>Bornholm</b> in its true Baltic Sea position — is projected
      (Albers equal-area conic centred on 11.2°E, 56.1°N) and cut into ${data.world.grid.cols}×${data.world.grid.rows}
      hexes, each ${data.world.grid.radius * 2} km corner to corner (~16.2 km²). Each hex belongs to the Province (<i>Landsdel</i>)
      and Municipality (<i>Kommune</i>) under its centre. Terrain comes from NOAA ETOPO1 elevation/bathymetry and ESA WorldCover 10 m satellite imagery.</p>
      <p><b>Cities</b> represent 82 urban centres covering all 98 Danish municipalities: Greater Copenhagen (<i>Storkøbenhavn</i>, uniting the 17 core municipalities of Byen København &amp; Københavns omegn) plus 81 municipal centres anchored at their principal town. Faroe Islands and Greenland (<i>Rigsfællesskabet</i>) lie outside the mainland map.</p>
      <h4>Controls</h4>
      <p>Drag or arrow keys / WASD to pan · scroll, +/– or double-click to zoom · click a city or a province to open it ·
      / or ⌘K to search · L to cycle lenses · R to show or hide resources · ? for all shortcuts · Esc to close.</p>
      <p>Built on the MIT-licensed <i>usaciv</i> map engine, adapted for Danmark with real StatBank Denmark, Energinet, ESA WorldCover and Natural Earth data.</p>`,
    Yields: () => `
      ${h2("y-production", "⚙️", "Yields")}
      <p>Strategy-game yields mapped onto real StatBank Denmark measures. Job-based yields count <i>residents</i> employed in an industry
      (StatBank PEND102 night population). <b>Gold is GDP</b>: annual output in current Danish kroner (DKK) from StatBank NRHP / NRBP10.</p>
      <table>${data.nation.yields.map((y) => `<tr><td class="ic" style="color:${esc(y.color)}">${glyph(y, 26)}</td><td><b style="color:${esc(y.color)}">${esc(y.label)}${y.key === "gold" ? " (GDP)" : ""}</b><br>${esc(y.description)}</td></tr>`).join("")}</table>
      <h4>Prosperity &amp; housing</h4>
      <p>Unemployment = full-time unemployed ÷ labour force (StatBank AULP01). Disposable income = average annual disposable income per resident 15+ (INDKP101). Residential value = average market value of houses &amp; flats (EJDFOE1).</p>`,
    Provinces: () => `
      ${h2("terrain", "🗺️", "Provinces (Landsdele)")}
      <p>Click any land hex without a city to open its Province (<i>Landsdel</i>). Denmark has <b>11 official statistical provinces</b> (NUTS-3) used by Statistics Denmark for regional GDP (NRHP / NRBP10), regional freight flows (NVG23 / SKIB481), and cultural statistics.</p>
      <p><b>Ranks</b> ("#3 of 11") compare all 11 provinces — Byen København, Københavns omegn, Nordsjælland, Bornholm, Østsjælland, Vest- og Sydsjælland, Fyn, Sydjylland, Østjylland, Vestjylland and Nordjylland (1 = largest).</p>
      <p>All 98 individual <b>Municipalities (<i>Kommuner</i>)</b> are mapped in every lens and explorable individually in the <b>Explorer</b> advisor.</p>`,
    Terrain: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", "Terrain")}
      <p>Each hex averages full 1-arcminute NOAA ETOPO1 elevation and bathymetry samples inside it. Relief thresholds are calibrated to Denmark's glacial moraine landscape (from coastal lowlands up to Møllehøj 171 m, Himmelbjerget, Møns Klint and Bornholm's granite ridges).</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} Land cover (ESA WorldCover 2021)</h4>
      ${hasCover
        ? `<p>The base colour of each Danish hex comes from Sentinel-2 10 m satellite land cover sampled across 19 points per hex: golden farmland (~60% of Denmark), beech woodlands, West Jutland conifer plantations &amp; heaths, coastal dunes, Wadden Sea marshes and cities.</p>
           <table>${t.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
        : `<p class="muted">This data build has no land-cover layer yet.</p>`}
      <h4>Relief</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} Water</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>Beyond the borders</h4>
      <p class="muted">Neighbouring land (Skåne / southern Sweden, Schleswig-Holstein / northern Germany, and southern Norway) is drawn under soft cartographic fog for geographic context.</p>`;
    },
    Lenses: () => `
      ${h2("layers", "▤", "Lenses")}
      <p>Lenses recolour the map by one real indicator across all 98 Danish municipalities (${esc(data.lenses.vintage)}). Each hex is sampled at 7 points against official DAGI municipal boundaries and weighted by population.</p>
      <p>The legend histogram shows how many hexes fall at each value. Hover or drag on it to isolate a range on the map.</p>
      ${(data.lenses.groups || [{ id: null, name: "" }]).map((g) => {
        const ls = data.lenses.lenses.filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description)}<br>
          <i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
          <span class="muted">Scale: ${esc(l.scale)}, ${l.domain[0].toLocaleString()}–${l.domain[1].toLocaleString()} ${esc(l.unit)}${
            l.higher_is === "good" ? " · higher is better" : l.higher_is === "bad" ? " · higher is worse" : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span></p></div></div>`).join("")}`;
      }).join("")}`,
    Resources: () => {
      const r = data.resources;
      if (!r?.types?.length) return `${h2("resources", "⛏️", "Resources")}<p class="muted">This data build has no resources layer.</p>`;
      const count = new Map();
      for (const it of r.items || []) count.set(it.type, (count.get(it.type) || 0) + 1);
      const cats = [...new Set(r.types.map((t) => t.category || "other"))];
      return `
      ${h2("resources", "⛏️", "Resources")}
      <p>Resources mark Denmark's offshore wind parks (Horns Rev, Kriegers Flak, Anholt, Vesterhav, Rødsand), municipal onshore wind &amp; solar clusters (Energi Data Service live register), biomass &amp; waste CHP stations, geothermal plants, North Sea oil/gas hubs and chalk/moler/salt/granite quarries. Press <b>R</b> to toggle them.</p>
      ${cats.map((c) => `<h4>${esc(CATEGORY[c] || c)}</h4><table class="res-table">
        <tr><th></th><th>Type</th><th>What counts</th><th>Sites</th></tr>
        ${r.types.filter((t) => (t.category || "other") === c).map((t) => `<tr>
          <td class="ic"><span class="res-ic" style="background:${esc(t.color || "#24384f")};color:${inkOn(t.color)}">${glyph(t, 20)}</span></td>
          <td class="nm"><b>${esc(t.name)}</b>${t.unit ? `<br><span class="muted">value in ${esc(t.unit)}</span>` : ""}</td>
          <td>${esc(t.description || "")}<br><span class="muted">Source: ${esc(srcName(t.source))}</span></td>
          <td class="num">${count.get(t.id) || 0}</td></tr>`).join("")}</table>`).join("")}`;
    },
    Sources: () => `
      ${h2("pedia", "📖", "Sources")}
      ${data.sources.map((s) => `
        <h4>${esc(s.title)}</h4>
        <p>${esc(s.description)}<br>
        <span class="muted">${esc(s.publisher)} · ${esc(s.license)}${s.vintage ? " · " + esc(s.vintage) : ""} ·
        <a href="${esc(s.homepage)}" target="_blank" rel="noopener">homepage</a></span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.file || f.url)}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(2)} MB</td></tr>`).join("")}</table>`).join("")}`,
  };

  const show = (name) => {
    if (name === "States") name = "Provinces";
    if (!pages[name]) name = "About this map";
    body.innerHTML = pages[name]();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">Almanac</div>` + Object.keys(pages).map((p) => `<button data-page="${esc(p)}">${esc(p)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = "About this map") {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
