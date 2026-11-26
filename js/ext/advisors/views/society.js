// Crime & Facts advisor ("Chief Constable & Chronicler"):
// Real StatBank crime breakdown & 2015–2025 trends (STRAF11), Fascinating Denmark computed record cards,
// Pigs & Livestock vs Humans (HDYR07), and interactive municipal leaderboards (tax, summer houses, libraries,
// voter turnout, first-time mothers, life expectancy & green power per person).
import { esc, fin, el as mk, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { pct, int, count3, signedPct, fmtShort } from "../core/fmt.js";
import { barList, shareBar, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { frameBox } from "../core/frame.js";

const TREND_METRICS = [
  { key: "criminal_code", label: "Penal Code", color: "#d65a5a" },
  { key: "burglary", label: "Burglaries", color: "#c95b7a" },
  { key: "bicycle_theft", label: "Bikes", color: "#4a86d6" },
  { key: "fraud", label: "Fraud", color: "#d98a2b" },
  { key: "violent", label: "Violent", color: "#e07655" },
];

const CURIOUS_BOARDS = [
  { id: "tax_rate", label: "Tax %", lens: "tax_rate", fmt: (v) => `${v.toFixed(2)}%`, note: "2026 municipal income tax rate (kommuneskat %, StatBank PSKAT). Lower = lighter local income tax." },
  { id: "summer_houses", label: "Cottages", lens: "summer_houses", fmt: (v) => pct(v, 1), note: "Holiday cottages (sommerhuse) as a share of all dwellings (StatBank BOL101 2026)." },
  { id: "library_visits", label: "Libraries", lens: "library_visits", fmt: (v) => `${v.toFixed(1)}/res`, note: "Annual public library visits per resident in 2025 (StatBank BIB2B; 33.4M nationwide)." },
  { id: "voter_turnout", label: "Turnout", lens: "voter_turnout", fmt: (v) => pct(v, 1), note: "Voter turnout in Denmark's November 2025 municipal elections (StatBank KVRES)." },
  { id: "first_mother_age", label: "1st Mothers", lens: "first_mother_age", fmt: (v) => `${v.toFixed(1)} yrs`, note: "Average age of first-time mothers by municipality in 2025 (StatBank FOD111)." },
  { id: "life_exp", label: "Life exp.", lens: "life_exp", fmt: (v) => `${v.toFixed(1)} yrs`, note: "Life expectancy at birth, 2021–2025 average (StatBank HISBK)." },
  { id: "green_kw_pc", label: "Green kW", lens: "green_kw_pc", fmt: (v) => `${v.toFixed(1)} kW`, note: "Installed onshore wind, offshore wind & solar PV capacity per resident (Energinet EDS 2026)." },
];

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const soc = await app.loadData("society").catch(() => null);
  const { states: stLevel, counties } = data.levels;

  if (!soc) {
    el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">society.json is not built.</p>`);
    return {};
  }

  const cn = soc.crime?.national || {};
  const lv = soc.livestock?.national || {};

  // --- Headline tiles -------------------------------------------------------------------------------------------
  el.insertAdjacentHTML("beforeend", tiles([
    {
      label: "Penal Code rate",
      value: fin(cn.penal_per_1k) ? `${cn.penal_per_1k.toFixed(1)} / 1K` : "–",
      sub: `${int(cn.criminal_code)} in 2025 · ${signedPct(cn.penal_chg_10y, 0)} vs 2015`,
      color: "#f09a7f",
    },
    {
      label: "Stolen bicycles",
      value: `${count3(cn.bicycle_theft)}/yr`,
      sub: `${cn.bike_per_day}/day · burglaries ${signedPct(cn.burglary_chg_10y, 0)}`,
      color: "#7aaef5",
    },
    {
      label: "Pigs per Dane",
      value: fin(lv.pigs_per_person) ? `${lv.pigs_per_person.toFixed(2)}×` : "–",
      sub: `${count3(lv.pigs)} pigs · ${count3(lv.cattle)} cattle`,
      color: "#e8c77a",
    },
  ]));

  // --- Map colour picker ----------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  const hasL = (id) => app.lensById?.has(id);
  const picker = mapPicker(ctx, mapRow, {
    value: hasL("crime_rate") ? "crime_rate" : "terrain",
    options: [
      ...(hasL("crime_rate") ? [{ value: "crime_rate", label: "Crime", lens: () => "crime_rate" }] : []),
      ...(hasL("violent_crime") ? [{ value: "violent_crime", label: "Violent", lens: () => "violent_crime" }] : []),
      ...(hasL("bike_theft") ? [{ value: "bike_theft", label: "Bikes", lens: () => "bike_theft" }] : []),
      ...(hasL("burglary_rate") ? [{ value: "burglary_rate", label: "Burglaries", lens: () => "burglary_rate" }] : []),
      ...(hasL("tax_rate") ? [{ value: "tax_rate", label: "Tax", lens: () => "tax_rate" }] : []),
      ...(hasL("summer_houses") ? [{ value: "summer_houses", label: "Cottages", lens: () => "summer_houses" }] : []),
      ...(hasL("voter_turnout") ? [{ value: "voter_turnout", label: "Turnout", lens: () => "voter_turnout" }] : []),
      ...(hasL("green_kw_pc") ? [{ value: "green_kw_pc", label: "Green kW", lens: () => "green_kw_pc" }] : []),
      { value: "terrain", label: "Terrain", lens: () => null },
    ],
  });

  // --- Section 1: Fascinating Denmark (Record-Holder Fact Cards) ------------------------------------------------
  const facts = soc.facts || [];
  if (facts.length) {
    const fSec = section(el, {
      title: "Fascinating Denmark",
      kicker: "12 real record-holders from Danish public data",
      note: "Hover any card to outline the place on the map; click to switch to its map lens and fly straight there.",
    });
    const grid = mk("div", "adv-facts");
    fSec.appendChild(grid);
    grid.innerHTML = facts.map((f, i) => `
      <button type="button" class="adv-fact-card" data-fi="${i}">
        <span class="adv-fact-top"><span class="adv-fact-tag">${esc(f.tag)}</span><span class="adv-fact-src">${esc(f.source)}</span></span>
        <b class="adv-fact-stat">${esc(f.stat)}</b>
        <span class="adv-fact-title">${esc(f.title)}</span>
        <span class="adv-fact-detail">${esc(f.detail)}</span>
      </button>
    `).join("");

    const factRow = (f) => {
      if (f.geoid && counties) {
        const r = counties.byKey.get(f.geoid);
        if (r) return { level: counties, row: r };
      }
      if (f.state_abbr && stLevel) {
        const s = stLevel.byKey.get(f.state_abbr);
        if (s) return { level: stLevel, row: s };
      }
      return null;
    };

    grid.addEventListener("pointerover", (e) => {
      const b = e.target.closest("[data-fi]");
      if (!b) return;
      const f = facts[+b.dataset.fi];
      const hit = factRow(f);
      link.hover(hit ? rowsHighlight(hit.level, [hit.row], { dim: true, label: f.title }) : null);
    });
    grid.addEventListener("pointerleave", () => link.hover(null));
    grid.addEventListener("click", (e) => {
      const b = e.target.closest("[data-fi]");
      if (!b) return;
      const f = facts[+b.dataset.fi];
      if (f.lens && app.lensById?.has(f.lens)) ctx.setLens(f.lens);
      const hit = factRow(f);
      if (hit) hit.level.focus(hit.row);
    });
  }

  // --- Section 2: Crime in Denmark (STRAF11) --------------------------------------------------------------------
  const cSec = section(el, {
    title: "Crime in Denmark (2025)",
    kicker: "StatBank Denmark STRAF11",
    note: `${int(cn.all_offences)} total reported offences in 2025: ${int(cn.criminal_code)} Penal Code (Straffeloven) + ${int(cn.special_acts)} special acts. Homicides: ${int(cn.homicide)} nationwide (${cn.homicide_per_100k} per 100,000 residents).`,
  });

  const cats = soc.crime?.categories || [];
  if (cats.length) {
    cSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">2025 Penal Code offences by category</h4>`);
    shareBar(cSec, {
      parts: cats.map((c) => ({ key: c.key, label: c.label, value: c.count, color: c.color, text: int(c.count) })),
      onClick: (p) => {
        if (p?.key === "bicycle_theft") picker.set("bike_theft");
        else if (p?.key === "burglary") picker.set("burglary_rate");
        else if (p?.key === "violent") picker.set("violent_crime");
        else picker.set("crime_rate");
      },
    });
  }

  // 10-year trend (2015–2025)
  const trend = soc.crime?.trend || [];
  if (trend.length) {
    cSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Ten-year national trend (${trend[0].year}–${trend.at(-1).year})</h4>`);
    let tKey = "burglary";
    const tCtrl = mk("div", "adv-row");
    cSec.appendChild(tCtrl);
    const tChartHost = mk("div");
    cSec.appendChild(tChartHost);
    const tCaption = mk("p", "adv-note");
    cSec.appendChild(tCaption);
    segmented(tCtrl, {
      label: "Series", value: tKey,
      options: TREND_METRICS.map((m) => ({ value: m.key, label: m.label })),
      onChange: (v) => { tKey = v; drawTrend(); },
    });
    function drawTrend() {
      const m = TREND_METRICS.find((x) => x.key === tKey) || TREND_METRICS[0];
      tChartHost.innerHTML = "";
      tChartHost.appendChild(trendColumns(trend, (y) => y[m.key] || 0, (y) => `${y.year}: ${int(y[m.key])} ${m.label.toLowerCase()}`, m.color));
      const v0 = trend[0][m.key] || 0, v1 = trend.at(-1)[m.key] || 0;
      const ch = v0 ? (v1 - v0) / v0 : 0;
      tCaption.innerHTML = `<b>${esc(m.label)}</b>: ${int(v0)} (${trend[0].year}) → <b>${int(v1)}</b> (${trend.at(-1).year}), a <b class="${ch <= 0 ? "good" : "bad"}">${signedPct(ch, 1)}</b> decade change.`;
    }
    drawTrend();
  }

  // Municipal crime table + scatter
  let crimeTable = null;
  let scatter = null;
  const clearSelRef = { fn: null };
  if (counties) {
    cSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">All 98 municipalities (per 1,000 residents, 2025)</h4>`);
    const cRows = counties.rows.filter((r) => fin(r.v.crime_rate));
    const maxCr = Math.max(1, ...cRows.map((r) => r.v.crime_rate || 0));
    crimeTable = createTable(cSec, {
      caption: "Reported crime per 1,000 residents by municipality", rank: true, maxHeight: 260, search: "Search municipalities",
      rows: cRows,
      columns: [
        { key: "name", label: "Municipality", align: "l", width: "minmax(0,1.55fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "crime_rate", label: "Penal / 1K", value: (r) => r.v.crime_rate, text: (r) => r.v.crime_rate.toFixed(1), bar: { max: maxCr, color: "rgba(214,90,90,.36)" } },
        { key: "bike_theft", label: "Bikes", value: (r) => r.v.bike_theft, text: (r) => (fin(r.v.bike_theft) ? r.v.bike_theft.toFixed(1) : "–") },
        { key: "violent_crime", label: "Violent", value: (r) => r.v.violent_crime, text: (r) => (fin(r.v.violent_crime) ? r.v.violent_crime.toFixed(1) : "–") },
        { key: "burglary_rate", label: "Burglary", value: (r) => r.v.burglary_rate, text: (r) => (fin(r.v.burglary_rate) ? r.v.burglary_rate.toFixed(1) : "–"), hideBelow: 410 },
      ],
      sort: { key: "crime_rate", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });

    // Scatter: Crime vs Density or Income
    cSec.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Crime rate vs urban density &amp; income</h4>`);
    let xAxis = "density";
    const sCtl = mk("div", "adv-row");
    cSec.appendChild(sCtl);
    segmented(sCtl, {
      label: "X axis", value: xAxis,
      options: [{ value: "density", label: "Density (log)" }, { value: "income", label: "Disposable income" }],
      onChange: (v) => { xAxis = v; drawScatter(); },
    });
    const bkDom = robustDomain(cRows.map((r) => r.v.bike_theft), 0.03) || [0.5, 16];
    const bkColor = colorScale({ type: "seq", domain: bkDom, ramp: RAMPS.heat });
    scatter = createScatter(cSec, {
      height: 270, points: [],
      y: { label: "Penal Code / 1,000", fmt: (v) => v.toFixed(0) },
      size: { label: "Population", fmt: count3, max: 13, min: 1.8 },
      color: (c) => bkColor(c), colorLabel: "Bike theft / 1K", colorFmt: (v) => `${v.toFixed(1)} / 1K`,
      onHover: (p) => link.hover(p ? rowsHighlight(counties, [p.row]) : null),
      onClick: (p) => counties.focus(p.row),
      onBrush: (set) => {
        const sel = set ? counties.rows.filter((r) => set.has(r.key)) : [];
        link.base(sel.length ? rowsHighlight(counties, sel, { dim: true }) : null, { frame: sel.length > 1 });
        selInfo.innerHTML = sel.length ? `<b>${int(sel.length)}</b> municipalities · ${count3(sel.reduce((a, r) => a + (r.v.population || 0), 0))} people ${frameBtn()}<button type="button" class="adv-mini" data-clear>Clear</button>` : "";
      },
    });
    cSec.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: bkDom, fmt: (v) => `${v.toFixed(1)}`, label: "Bicycle thefts per 1,000 residents" }));
    const selInfo = mk("div", "adv-brushinfo");
    cSec.appendChild(selInfo);
    clearSelRef.fn = () => { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
    selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSelRef.fn(); });
    function drawScatter() {
      clearSelRef.fn();
      const isDens = xAxis === "density";
      scatter.update({
        x: isDens
          ? { label: "Residents / km²", fmt: (v) => fmtShort("int", v), log: true }
          : { label: "Avg disposable income (DKK)", fmt: (v) => fmtShort("usd", v), log: false },
        points: cRows.map((r) => ({ key: r.key, x: isDens ? r.v.density : r.v.income, y: r.v.crime_rate, s: r.v.population, c: r.v.bike_theft, label: r.name, sub: r.sub, row: r })),
        labels: ["20101", "20751", "20461", "20851", "20147", "20157", "20561"],
      });
    }
    drawScatter();
  }

  // --- Section 3: Pigs & Livestock vs Humans (HDYR07) -----------------------------------------------------------
  const areas = soc.livestock?.areas || [];
  if (areas.length) {
    const lSec = section(el, {
      title: "Pigs, cattle & people",
      kicker: `StatBank HDYR07 (${soc.livestock.year})`,
      note: `Denmark keeps ${int(lv.pigs)} pigs (${lv.pigs_per_person} per human), ${int(lv.cattle)} cattle, ${int(lv.sheep)} sheep and ${int(lv.horses)} horses. Hover a region to highlight its provinces on the map.`,
    });
    const lHost = mk("div");
    lSec.appendChild(lHost);
    const areaRows = (a) => (a.states || []).map((ab) => stLevel.byKey.get(ab)).filter(Boolean);
    barList(lHost, {
      rank: true, ariaLabel: "Pigs per person by Danish region",
      rows: areas.map((a) => ({
        key: a.code, label: a.name,
        sub: `${count3(a.pigs)} pigs · ${count3(a.cattle)} cattle`,
        value: a.pigs_per_person,
        text: `${a.pigs_per_person.toFixed(2)} / person`,
        color: a.pigs_per_person >= 4 ? "#d98a2b" : a.pigs_per_person >= 1 ? "#c9a45c" : "#6b889c",
        area: a,
      })),
      onHover: (r) => {
        if (!r) return link.hover(null);
        const srs = areaRows(r.area);
        link.hover(srs.length ? rowsHighlight(stLevel, srs, { dim: true, label: `${r.area.name}: ${r.area.pigs_per_person} pigs/person` }) : null);
      },
      onClick: (r) => {
        const srs = areaRows(r.area);
        if (!srs.length) return;
        const b = app.highlightBounds(stLevel.highlight(srs));
        if (b) frameBox(app, b, { pad: 50 });
      },
    });
  }

  // --- Section 4: Curious Municipal Leaderboards ----------------------------------------------------------------
  let boardTable = null;
  if (counties) {
    const kSec = section(el, {
      title: "Curious Danish leaderboards",
      kicker: "All 98 municipalities",
      note: "Switch indicators to compare municipal tax rates, summer-house belts, library devotion, 2025 election turnout, age of first-time mothers, longevity and renewable power per capita.",
    });
    let activeBoard = CURIOUS_BOARDS[0].id;
    const bCtrl = mk("div", "adv-row");
    kSec.appendChild(bCtrl);
    const bNote = mk("p", "adv-note");
    kSec.appendChild(bNote);
    const bHost = mk("div");
    kSec.appendChild(bHost);

    segmented(bCtrl, {
      label: "Metric", value: activeBoard,
      options: CURIOUS_BOARDS.map((b) => ({ value: b.id, label: b.label })),
      onChange: (v) => { activeBoard = v; drawBoard(); },
    });
    const mapBtn = mk("button", "adv-mini");
    mapBtn.type = "button";
    mapBtn.textContent = "Show on map";
    mapBtn.addEventListener("click", () => {
      const b = CURIOUS_BOARDS.find((x) => x.id === activeBoard);
      if (b && hasL(b.lens)) ctx.setLens(b.lens);
    });
    bCtrl.appendChild(mapBtn);

    function drawBoard() {
      const b = CURIOUS_BOARDS.find((x) => x.id === activeBoard) || CURIOUS_BOARDS[0];
      bNote.textContent = b.note;
      const rows = counties.rows.filter((r) => fin(r.v[b.id]));
      const vmax = Math.max(1e-6, ...rows.map((r) => r.v[b.id] || 0));
      if (boardTable) { boardTable.destroy(); boardTable = null; }
      bHost.innerHTML = "";
      boardTable = createTable(bHost, {
        caption: `${b.label} by municipality`, rank: true, maxHeight: 250, search: "Search municipalities",
        rows,
        columns: [
          { key: "name", label: "Municipality", align: "l", width: "minmax(0,1.6fr)", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
          { key: "pop", label: "People", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
          { key: b.id, label: b.label, value: (r) => r.v[b.id], text: (r) => b.fmt(r.v[b.id]), bar: { max: vmax, color: "rgba(201,164,92,.36)" } },
        ],
        sort: { key: b.id, dir: "desc" },
        onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
        onClick: (r) => {
          if (hasL(b.lens)) ctx.setLens(b.lens);
          counties.focus(r);
        },
      });
    }
    drawBoard();
  }

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dst_society", "dst_demographics", "energidata", "openalex_dk"], [
    "Crime statistics count police-reported offences (StatBank STRAF11, 2025 full year & 2015–2025 trend). Urban centres report higher per-resident rates partly because offences involving commuters, tourists and nightlife visitors are registered where the incident occurs.",
    "Municipal income tax rates (PSKAT 2026) reflect local kommuneskat only, excluding national income taxes and optional church tax.",
    "Livestock counts (HDYR07 2025) are published by Statistics Denmark at Region / Province group level.",
    "Green power per resident divides total municipal installed onshore wind, offshore wind and solar PV capacity (Energinet Energi Data Service 2026) by registered residents.",
  ]));

  return {
    onMapHover(h) {
      const c = h.cell >= 0 && counties ? counties.rowAtCell(h.cell) : null;
      crimeTable?.setHot(c ? c.key : null, false);
      boardTable?.setHot(c ? c.key : null, false);
      scatter?.setHot(c ? c.key : null);
    },
    onEscape() {
      if (scatter?.selected) { clearSelRef.fn?.(); return true; }
      return false;
    },
  };
}

function trendColumns(items, val, label, color) {
  const W = 400, H = 108, m = { l: 4, r: 4, t: 10, b: 18 };
  const max = Math.max(1, ...items.map(val));
  const bw = (W - m.l - m.r) / items.length;
  const div = mk("div", "adv-hist adv-cols-chart");
  const first = items[0]?.year, last = items.at(-1)?.year;
  div.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="none" role="img" aria-label="10-year crime trend">
    ${items.map((it, i) => {
      const v = val(it);
      const h = (v / max) * (H - m.t - m.b);
      return `<g class="bin"><rect class="hit" x="${(m.l + i * bw).toFixed(2)}" y="${m.t}" width="${bw.toFixed(2)}" height="${H - m.t - m.b}"/><rect class="bar" x="${(m.l + i * bw + 1.5).toFixed(2)}" y="${(H - m.b - h).toFixed(2)}" width="${Math.max(2, bw - 3).toFixed(2)}" height="${h.toFixed(2)}" fill="${esc(color)}"/><title>${esc(label(it))}</title></g>`;
    }).join("")}
    <line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b + 0.5}" y2="${H - m.b + 0.5}" class="axis"/>
    <text x="${m.l}" y="${H - 5}" class="tick">${first ?? ""}</text>
    <text x="${W - m.r}" y="${H - 5}" text-anchor="end" class="tick">${last ?? ""}</text>
    <text x="${m.l + 2}" y="${m.t + 8}" class="tick">${esc(count3(max))} max</text>
  </svg>`;
  return div;
}
