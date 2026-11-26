// Culture advisor ("Keeper of Wonders"): wonders by published rule (wonders.json), the Faith and Amenities lenses with
// their caveats (counties.json columns), and disasters (disasters.json: FEMA declarations, NOAA billion-dollar events).
import { esc, fin, el as mk, colorScale } from "../core/util.js";
import { int, pct, money, count3 } from "../core/fmt.js";
import { barList, shareBar, histogram } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { section, tiles, segmented, mapPicker, sourcesHtml } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { frameBox, focusPoint } from "../core/frame.js";

const KIND = {
  natural: { label: "Nature", color: "#6aa84f" },
  university: { label: "Universities", color: "#4a86d6" },
  landmark: { label: "Landmarks", color: "#e0b54c" },
};
const kindGroup = (k) => (k === "coastal" || k === "recreation" ? "natural" : k);
const RULE_TITLE = { national_park: "National parks", park_unit: "Nature monuments", research_university: "Research universities", landmark: "UNESCO & landmarks" };
const DIS_COLOR = { hurricane: "#4f9ad6", flood: "#2fa4b8", fire: "#e8774a", severe_storm: "#9a7bc9", winter: "#c9dcef", other: "#9a9aa8" };

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const disastersP = app.loadData("disasters").catch(() => null); // lazy: only this advisor needs it
  const won = await app.loadData("wonders");
  const { states: stLevel, counties } = data.levels;
  const lensFaith = app.lensById?.get("faith"), lensTrad = app.lensById?.get("faith_tradition");
  const lensAmen = app.lensById?.get("amenities"), lensDis = app.lensById?.get("disasters");

  // --- headline -------------------------------------------------------------------------------------------------
  const wonders = (won?.wonders || []).map((w) => ({ ...w, key: w.id }));
  const byKind = (k) => wonders.filter((w) => kindGroup(w.kind) === k).length;
  let adherents = null;
  if (counties) {
    let a = 0, p = 0;
    for (const r of counties.rows) if (fin(r.v.faith) && fin(r.v.population)) { a += (r.v.faith / 100) * r.v.population; p += r.v.population; }
    adherents = p ? (a / p) * 100 : null;
  }
  const tileEl = mk("div");
  el.appendChild(tileEl);
  const drawTiles = (dis) => {
    tileEl.innerHTML = tiles([
      { label: "Wonders", value: int(wonders.length), sub: (() => { const byRule = (...ids) => wonders.filter((w) => ids.includes(w.rule)).length; return `${byRule("national_park", "park_unit")} parks & nature · ${byRule("research_university")} unis · ${byRule("landmark")} landmarks`; })() },
      { label: "Park visits", value: count3(won?.national?.park_visits), sub: `10 nature sites, ${won?.national?.park_visits_year || ""}` },
      dis?.noaa?.national
        ? { label: "Stormflod & storms", value: int(dis.noaa.national.events), sub: `${dis.noaa.years?.join("–") || ""} · ${money(dis.noaa.national.cost_usd)}` }
        : { label: "Folkekirken", value: fin(adherents) ? `${adherents.toFixed(1)}%` : "–", sub: "of residents (StatBank KM6)" },
    ]);
  };
  drawTiles(null);

  // --- map colour -----------------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: "terrain",
    options: [
      { value: "terrain", label: "Terrain", lens: () => null },
      ...(lensFaith ? [{ value: "faith", label: "Folkekirken", lens: () => "faith" }] : []),
      ...(lensTrad ? [{ value: "trad", label: "Tiers", lens: () => "faith_tradition" }] : []),
      ...(lensAmen ? [{ value: "amen", label: "Wellbeing", lens: () => "amenities" }] : []),
      ...(lensDis ? [{ value: "dis", label: "Storms", lens: () => "disasters" }] : []),
    ],
  });

  // --- wonders --------------------------------------------------------------------------------------------------
  let wonderBars = [];
  const bubbles = ctx.bubbles("wonders", {
    rMax: 9, minR: 9, alpha: 0.28,
    tip: (b) => `<b>${esc(b.it.name)}</b><br>${esc(RULE_TITLE[b.it.rule] || b.it.kind)} #${b.it.rank} · ${esc(metricText(b.it))}${b.it.curated ? `<br><span class="sub">UNESCO / national heritage</span>` : ""}`,
    onHover: (b) => { for (const w of wonderBars) w.setHot(b ? b.key : null); },
    onClick: (b) => flyTo(b.it),
  });
  if (won && wonders.length) {
    const wBody = section(el, { title: "Wonders", kicker: "Each chosen by a published rule", note: "Hover a wonder to find it on the map; click to fly there. All 5 Danish national parks, 5 major nature monuments, all 8 Danish research universities, and 15 UNESCO & national landmarks." });
    let kind = "all";
    segmented(wBody, {
      label: "Kind", value: kind,
      options: [{ value: "all", label: "All" }, ...Object.entries(KIND).filter(([k]) => byKind(k)).map(([k, v]) => ({ value: k, label: v.label }))],
      onChange: (v) => { kind = v; drawWonders(); },
    });
    const wHost = mk("div");
    wBody.appendChild(wHost);
    function drawWonders() {
      wHost.innerHTML = "";
      wonderBars = [];
      const vis = wonders.filter((w) => kind === "all" || kindGroup(w.kind) === kind);
      for (const rule of won.rules || []) {
        const list = vis.filter((w) => w.rule === rule.id);
        if (!list.length) continue;
        wHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${esc(RULE_TITLE[rule.id] || rule.id)}</h4><p class="adv-note adv-rule">${esc(rule.text)}</p>`);
        const host = mk("div");
        wHost.appendChild(host);
        const val = (w) => (w.kind === "university" ? w.metrics?.rd_usd : kindGroup(w.kind) === "natural" ? w.metrics?.visits : null);
        wonderBars.push(barList(host, {
          rank: !rule.curated, compact: true, ariaLabel: RULE_TITLE[rule.id] || rule.id,
          rows: list.map((w) => ({ key: w.key, label: w.short || w.name, full: w.name, sub: w.state, value: val(w), text: metricText(w), color: KIND[kindGroup(w.kind)]?.color })),
          onHover: (r) => {
            const w = r ? wonders.find((x) => x.key === r.key) : null;
            link.hover(w ? { cells: new Set(w.cells && w.cells.length ? w.cells : w.cell != null ? [w.cell] : []), label: w.short || w.name } : null);
            bubbles.setHot(w ? w.key : null);
          },
          onClick: (r) => flyTo(wonders.find((x) => x.key === r.key)),
        }));
      }
      bubbles.set(vis.filter((w) => fin(w.x) && fin(w.y)).map((w) => ({ key: w.key, x: w.x, y: w.y, value: 1, color: KIND[kindGroup(w.kind)]?.color || "#ccc", it: w })), { vMax: 1 });
    }
    drawWonders();
    wBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Map markers: <i class="dot" style="background:${KIND.natural.color}"></i>nature · <i class="dot" style="background:${KIND.university.color}"></i>university · <i class="dot" style="background:${KIND.landmark.color}"></i>landmark.</p>`);
  } else el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">wonders.json is not built.</p>`);
  function flyTo(w) {
    if (!w) return;
    if (w.cells && w.cells.length > 2) {
      const b = app.highlightBounds({ cells: new Set(w.cells) });
      if (b) return frameBox(app, b, { pad: 60 });
    }
    focusPoint(app, w.x, w.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.2)));
  }

  // --- faith (Folkekirken) --------------------------------------------------------------------------------------
  let faithStates = null;
  if (counties && lensTrad) {
    const fBody = section(el, { title: "Folkekirken (Church of Denmark)", kicker: "StatBank Denmark KM6" });
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(lensTrad.note || lensFaith?.note || "Official membership of the Evangelical Lutheran Church in Denmark per municipality.")}</p>`);
    const cats = lensTrad.categories || [];
    const catByName = new Map(cats.map((c) => [c.name, c]));
    const popBy = new Map();
    for (const r of counties.rows) {
      const c = catByName.get(r.v.faith_tradition);
      if (c && fin(r.v.population)) popBy.set(c.id, (popBy.get(c.id) || 0) + r.v.population);
    }
    fBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Residents by municipal Folkekirken membership tier</h4>`);
    const tradRows = (id) => counties.rows.filter((r) => catByName.get(r.v.faith_tradition)?.id === id);
    shareBar(fBody, {
      parts: cats.map((c) => ({ key: c.id, label: c.name, value: popBy.get(c.id) || 0, color: c.color, text: `${count3(popBy.get(c.id) || 0)} people` })),
      onHover: (p) => link.hover(p ? rowsHighlight(counties, tradRows(p.key), { dim: true, label: p.label }) : null),
      onClick: () => picker.set("trad"),
    });
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Click to colour the map by membership tier.</p>`);
    let order = "most";
    const sRow = mk("div", "adv-row");
    fBody.appendChild(sRow);
    sRow.insertAdjacentHTML("beforeend", `<span class="adv-note" style="margin:0">Provinces by Folkekirken members per 100</span>`);
    segmented(sRow, { label: "Order", value: order, options: [{ value: "most", label: "Highest" }, { value: "fewest", label: "Lowest" }], onChange: (v) => { order = v; drawFaith(); } });
    const sHost = mk("div");
    fBody.appendChild(sHost);
    const fColor = colorScale({ type: "seq", domain: [45, 90], ramp: lensFaith?.ramp });
    function drawFaith() {
      sHost.innerHTML = "";
      const list = stLevel.rows.filter((r) => fin(r.v.faith)).sort((a, b) => (order === "most" ? b.v.faith - a.v.faith : a.v.faith - b.v.faith)).slice(0, 11);
      faithStates = barList(sHost, {
        rank: true, compact: true, max: 100, ariaLabel: "Provinces by Folkekirken membership",
        rows: list.map((r) => ({ key: r.key, label: r.name, value: Math.min(100, r.v.faith), text: `${r.v.faith.toFixed(1)}%`, color: fColor(r.v.faith) })),
        onHover: (x) => link.hover(x ? rowsHighlight(stLevel, [stLevel.byKey.get(x.key)], { dim: true }) : null),
        onClick: (x) => { picker.set("faith"); stLevel.focus(stLevel.byKey.get(x.key)); },
      });
    }
    drawFaith();
    fBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Province figures are population-weighted shares of official municipal Folkekirken membership (StatBank KM6).</p>`);
  }

  // --- wellbeing (life expectancy & safety) ---------------------------------------------------------------------
  let amenHist = null, amenTable = null;
  if (counties && lensAmen) {
    const aBody = section(el, { title: "Wellbeing & life expectancy", kicker: "StatBank HISBK & STRAF11" });
    aBody.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">${esc(lensAmen.note || "")}</p><p class="adv-note">${esc(lensAmen.description || "")}</p>`);
    const rows = counties.rows.filter((r) => fin(r.v.amenities));
    const aColor = colorScale({ type: "seq", domain: lensAmen.domain || [85, 115], ramp: lensAmen.ramp });
    amenHist = histogram(aBody, {
      values: rows.map((r) => ({ key: r.key, v: r.v.amenities })), bins: 24, domain: lensAmen.domain ? [lensAmen.domain[0] - 8, lensAmen.domain[1] + 8] : undefined,
      fmt: (v) => v.toFixed(0), unitLabel: "municipalities", label: "Histogram of municipal Wellbeing index",
      colorOf: (v) => aColor(v), markers: [{ v: 100, label: "average kommune" }],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    amenTable = createTable(aBody, {
      caption: "Municipalities by Wellbeing index", rank: true, maxHeight: 240, search: "Search municipalities",
      rows: rows.filter((r) => (r.v.population || 0) >= 15000),
      columns: [
        { key: "name", label: "Municipality", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "amenities", label: "Index", value: (r) => r.v.amenities, text: (r) => r.v.amenities.toFixed(1), bar: { max: 125, color: "rgba(126,207,142,.3)" } },
        { key: "life_exp", label: "Life exp.", value: (r) => r.v.life_exp, text: (r) => (fin(r.v.life_exp) ? `${r.v.life_exp.toFixed(1)}y` : "–"), title: "Life expectancy at birth, 2021–2025 (StatBank HISBK)" },
        { key: "crime_rate", label: "Crime / 1K", value: (r) => r.v.crime_rate, text: (r) => (fin(r.v.crime_rate) ? r.v.crime_rate.toFixed(1) : "–"), title: "Reported criminal code offences per 1,000 residents (StatBank STRAF11)", hideBelow: 400 },
      ],
      sort: { key: "amenities", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    aBody.insertAdjacentHTML("beforeend", `<p class="adv-note">Municipalities of 15,000+ residents. Index = 100 combines standardised life expectancy (HISBK) and inverse reported crime rate (STRAF11).</p>`);
  }

  // --- disasters (Stormflod & windstorms) -----------------------------------------------------------------------
  const dSec = section(el, { title: "Storm surges & windstorms", kicker: "Naturskaderådet · Stormrådet · DMI" });
  dSec.innerHTML = `<p class="adv-loading">Reading the storm records…</p>`;
  const srcEl = mk("div");
  el.appendChild(srcEl);
  const drawSources = (dis) => {
    srcEl.innerHTML = sourcesHtml(data, ["dk_sites", "dst_demographics"], [
      `Folkekirken: official church membership share per municipality (StatBank Denmark KM6).`,
      `Wellbeing index: composite of official municipal life expectancy (HISBK, 2021–2025) and reported crime rate (STRAF11, 2025).`,
      "Storm surges (stormflod) and severe windstorms follow Naturskaderådet / Stormrådet official declarations and Forsikring & Pension insured damage records (1999–2025).",
      "National parks and nature monuments follow Naturstyrelsen & VisitDenmark visitor records; all 8 Danish research universities are ranked by published annual R&D expenditure (DKK).",
    ]);
  };
  drawSources(null);
  let dState = null, dCounty = null;
  disastersP.then((dis) => {
    if (!active()) return;
    if (!dis) dSec.innerHTML = `<p class="adv-empty">disasters.json is not built.</p>`;
    else drawDisasters(dis);
    drawTiles(dis);
    drawSources(dis);
  });

  function drawDisasters(D) {
    dSec.innerHTML = "";
    const fema = D.fema || {}, noaa = D.noaa || {};
    dSec.insertAdjacentHTML("beforeend", `<p class="adv-callout adv-caveat">Official storm surge (stormflod) and hurricane-force windstorm declarations affecting Danish municipalities (1999–2025).</p><p class="adv-note">${esc(fema.rule || "")}</p>`);
    const cols = fema.counties?.columns || [];
    const ci = Object.fromEntries(cols.map((k, j) => [k, j]));
    const cRows = new Map((fema.counties?.rows || []).map((r) => [r[ci.geoid], r]));
    const types = fema.types || [];
    const nat = {};
    for (const s of Object.values(fema.states || {})) for (const [k, v] of Object.entries(s.by_type || {})) nat[k] = (nat[k] || 0) + (v || 0);
    const natTotal = Object.values(fema.states || {}).reduce((a, s) => a + (s.total || 0), 0);
    dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">${int(natTotal)} province-event declarations since ${esc((fema.window || [])[0]?.slice(0, 4) || "1999")}, by hazard</h4>`);
    const typeCounties = (id) => counties ? counties.rows.filter((r) => { const x = cRows.get(r.key); return x && x[ci[id]] > 0; }) : [];
    shareBar(dSec, {
      parts: types.map((t) => ({ key: t.id, label: t.name, value: nat[t.id] || 0, color: DIS_COLOR[t.id] || "#999", text: int(nat[t.id] || 0) })),
      onHover: (p) => link.hover(p ? rowsHighlight(counties, typeCounties(p.key), { dim: true, label: `Municipalities hit by ${p.label.toLowerCase()}` }) : null),
      onClick: () => picker.set("dis"),
    });

    // Provinces
    const abbrs = [...new Set([...Object.keys(fema.states || {}), ...Object.keys(noaa.states || {})])];
    const sum = (o) => Object.values(o || {}).reduce((a, v) => a + (fin(v) ? v : 0), 0);
    const sRows = abbrs.map((a) => {
      const f = fema.states?.[a], n = noaa.states?.[a], row = stLevel.byKey.get(a);
      return { key: a, name: row?.name || a, row, fema: f?.total ?? null, nEvents: n ? sum(n.count) : null, nCost: n ? sum(n.cost_usd) : null, n };
    });
    dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">By province</h4>`);
    dState = createTable(dSec, {
      caption: "Storm events by province", rank: true, maxHeight: 240, search: "Search provinces",
      rows: sRows,
      columns: [
        { key: "name", label: "Province", align: "l", width: "minmax(0,1.4fr)", value: (r) => r.name, html: (r) => esc(r.name) },
        { key: "fema", label: "Events", value: (r) => r.fema, text: (r) => (fin(r.fema) ? int(r.fema) : "–") },
        { key: "nEvents", label: "Major", value: (r) => r.nEvents, text: (r) => (fin(r.nEvents) ? int(r.nEvents) : "–") },
        { key: "nCost", label: "Est. damage", value: (r) => r.nCost, text: (r) => money(r.nCost), bar: { max: Math.max(...sRows.map((r) => r.nCost || 0), 1), color: "rgba(232,119,74,.3)" } },
      ],
      sort: { key: "nCost", dir: "desc" },
      onHover: (r) => link.hover(r?.row ? rowsHighlight(stLevel, [r.row], { dim: true }) : null),
      onClick: (r) => { if (r.row) stLevel.focus(r.row); },
    });

    // Municipalities with the most declarations.
    if (counties) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Most-affected municipalities</h4>`);
      const rows = counties.rows.filter((r) => cRows.has(r.key)).map((r) => ({ ...r, dx: cRows.get(r.key) }));
      dCounty = createTable(dSec, {
        caption: "Municipalities by major storm events", rank: true, maxHeight: 240, search: "Search municipalities", rows,
        columns: [
          { key: "name", label: "Municipality", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
          { key: "total", label: "Events", value: (r) => r.dx[ci.total], text: (r) => int(r.dx[ci.total]), bar: { max: Math.max(...rows.map((r) => r.dx[ci.total] || 0), 1), color: "rgba(207,106,74,.3)" } },
          { key: "top", label: "Mostly", align: "l", width: "minmax(0,1fr)", hideBelow: 380, value: (r) => topType(r.dx), text: (r) => types.find((t) => t.id === topType(r.dx))?.name.split(/[ ,&]/)[0] || "–" },
          { key: "last", label: "Last", align: "l", width: "78px", value: (r) => r.dx[ci.last_date], text: (r) => r.dx[ci.last_date] || "–" },
        ],
        sort: { key: "total", dir: "desc" },
        onHover: (r) => link.hover(r ? rowsHighlight(counties, [counties.byKey.get(r.key)]) : null),
        onClick: (r) => counties.focus(counties.byKey.get(r.key)),
      });
      function topType(x) {
        let best = null, bv = 0;
        for (const t of types) if ((x[ci[t.id]] || 0) > bv) { bv = x[ci[t.id]]; best = t.id; }
        return best;
      }
    }

    // Major historical events
    const recent = fema.recent || [];
    if (recent.length) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Notable declared events (${esc((fema.window || []).join("–"))})</h4>`);
      createTable(dSec, {
        caption: "Declared storm surges & windstorms", maxHeight: 220, rowKey: (r) => r.disaster,
        rows: recent,
        columns: [
          { key: "date", label: "Date", align: "l", width: "78px", value: (r) => r.date, text: (r) => r.date },
          { key: "state", label: "Prov.", align: "l", width: "44px", value: (r) => r.state, text: (r) => r.state },
          { key: "type", label: "Event", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.title, html: (r) => `<i class="dot" style="background:${DIS_COLOR[r.type] || "#999"}"></i>${esc(r.title)}`, tip: (r) => `${r.incident_type} · ${r.title}` },
          { key: "areas", label: "Kommuner", value: (r) => r.areas, text: (r) => (r.statewide ? "nationwide" : int(r.areas)) },
        ],
        sort: { key: "date", dir: "desc" },
        onHover: (r) => {
          if (!r) return link.hover(null);
          const rows = counties ? (r.counties || []).map((g) => counties.byKey.get(g)).filter(Boolean) : [];
          const i = stLevel.byKey.get(r.state)?.ref;
          link.hover(rows.length ? rowsHighlight(counties, rows, { dim: true, label: r.title }) : i != null ? { states: new Set([i]), dimOthers: true, label: r.state } : null);
        },
        onClick: (r) => {
          const rows = counties ? (r.counties || []).map((g) => counties.byKey.get(g)).filter(Boolean) : [];
          const b = rows.length ? app.highlightBounds(counties.highlight(rows)) : null;
          if (b) frameBox(app, b, { pad: 50 });
        },
      });
    }

    const years = noaa.national?.by_year || [];
    if (years.length) {
      dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Major events per year, ${(noaa.years || []).join("–")}</h4>`);
      dSec.appendChild(columnChart(years, (y) => y.events, (y) => `${y.year}: ${y.events} events, ${money(y.cost_usd)}`));
      const worst = noaa.national?.costliest || [];
      if (worst.length) {
        dSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Costliest Danish storms</h4><ol class="adv-olist">${worst.map((e) => `<li><b>${esc(e.name)}</b> <span class="sub">${money(e.cost_usd)}${fin(e.deaths) ? ` · ${int(e.deaths)} deaths` : ""}</span></li>`).join("")}</ol>`);
      }
    }
  }

  const api = {
    onMapHover(h) {
      const owner = h.cell >= 0 ? app.w.raw.owner[h.cell] : -1;
      const sr = owner >= 0 ? stLevel.rows[owner] : null;
      faithStates?.setHot(sr ? sr.key : null);
      dState?.setHot(sr ? sr.key : null, false);
      const c = h.cell >= 0 && counties ? counties.rowAtCell(h.cell) : null;
      amenHist?.setHot(c && amenHist.binOf ? amenHist.binOf(c.v.amenities)?.i ?? null : null);
      amenTable?.setHot(c ? c.key : null, false);
      dCounty?.setHot(c ? c.key : null, false);
      if (h.item?.kind === "wonder") for (const w of wonderBars) w.setHot(h.item.data?.id ?? null);
    },
    onMapClick(ev) {
      if (ev.item?.kind !== "wonder") return false;
      flyTo(wonders.find((w) => w.id === ev.item.data?.id));
      return true;
    },
  };
  return api;

  function active() { return el.isConnected; }
}

function metricText(w) {
  const m = w.metrics || {};
  if (w.kind === "university") return fin(m.rd_usd) ? `${money(m.rd_usd)} R&D` : "–";
  if (kindGroup(w.kind) === "natural") return fin(m.visits) ? `${count3(m.visits)} visits` : "–";
  if (fin(m.visits)) return `${count3(m.visits)} visits`;
  return fin(m.designated) ? `since ${m.designated}` : "landmark";
}

const titleCase = (s) => String(s || "").toLowerCase().replace(/\b([a-z])/g, (c) => c.toUpperCase()).replace(/\b(And|Of|The|In)\b/g, (w) => w.toLowerCase());

/** A small SVG column chart (one column per item). */
function columnChart(items, val, label) {
  const W = 400, H = 110, m = { l: 4, r: 4, t: 6, b: 18 };
  const max = Math.max(1, ...items.map(val));
  const bw = (W - m.l - m.r) / items.length;
  const div = document.createElement("div");
  div.className = "adv-hist adv-cols-chart";
  const first = items[0]?.year, last = items[items.length - 1]?.year;
  div.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="none" role="img" aria-label="Events per year">
    ${items.map((it, i) => { const h = (val(it) / max) * (H - m.t - m.b); return `<g class="bin"><rect class="hit" x="${(m.l + i * bw).toFixed(2)}" y="${m.t}" width="${bw.toFixed(2)}" height="${H - m.t - m.b}"/><rect class="bar" x="${(m.l + i * bw + 0.4).toFixed(2)}" y="${(H - m.b - h).toFixed(2)}" width="${Math.max(0.5, bw - 0.8).toFixed(2)}" height="${h.toFixed(2)}" fill="#cf6a4a"/><title>${esc(label(it))}</title></g>`; }).join("")}
    <line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b + 0.5}" y2="${H - m.b + 0.5}" class="axis"/>
    <text x="${m.l}" y="${H - 5}" class="tick">${first ?? ""}</text><text x="${W - m.r}" y="${H - 5}" text-anchor="end" class="tick">${last ?? ""}</text>
    <text x="${m.l + 2}" y="${m.t + 9}" class="tick">${max} max</text>
  </svg>`;
  return div;
}

