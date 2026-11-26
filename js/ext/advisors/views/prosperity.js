// Prosperity & Housing advisor: income vs home values, poverty, rents and unemployment.
import { esc, fin, colorScale, RAMPS } from "../core/util.js";
import { money, dollars, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, lensButton, sourcesHtml, topBy, frameBtn } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";

const METRO_MIN = 40000;
const BIG_METRO = 50000;

export function mount(ctx) {
  const { app, data, el, link } = ctx;
  const n = data.nat;
  const { states, metros, counties } = data.levels;

  el.insertAdjacentHTML("beforeend", tiles([
    { label: "Disposable income", value: dollars(n.median_income), sub: "avg per person (15+)" },
    { label: "Avg home value", value: money(n.home_value), sub: `${(n.home_value / n.median_income).toFixed(1)}× income` },
    { label: "Unemployment", value: pct(n.unemployment), sub: data.vintage },
  ]));

  // --- income vs home value -------------------------------------------------------------------------------------
  const aBody = section(el, { title: "What a home costs", note: "Average residential market value (EJDFOE1) against average disposable income (INDKP101). The dashed lines mark 4, 8 and 14 years of individual disposable income. Drag a rectangle to select places; hover the map to find one here." });
  const aCtl = document.createElement("div");
  aCtl.className = "adv-row";
  aBody.appendChild(aCtl);
  let level = counties ? "counties" : "metros";
  segmented(aCtl, { label: "Places", value: level, options: [...(counties ? [{ value: "counties", label: "Municipalities" }] : []), { value: "metros", label: "Cities" }], onChange: (v) => { level = v; drawAfford(); } });
  for (const [id, label] of [["income", "Income lens"], ["home", "Home value lens"]]) {
    const b = lensButton(app, id, label);
    if (b) aCtl.appendChild(b);
  }
  const ratioDomain = [3, 18];
  const ratioColor = colorScale({ type: "seq", domain: ratioDomain, ramp: RAMPS.heat });
  const lv = () => data.levels[level];
  const inc = (r) => (level === "counties" ? r.v.income : r.v.median_income);
  const ratioOf = (r) => (fin(r.v.home_value) && fin(inc(r)) && inc(r) > 0 ? r.v.home_value / inc(r) : null);
  const scatter = createScatter(aBody, {
    height: 310, points: [],
    x: { label: "Avg disposable income", fmt: money, log: true },
    y: { label: "Avg home value", fmt: money, log: true },
    size: { label: "Population", fmt: count3, max: 14, min: 1.8 },
    refLines: [{ k: 4, label: "4×" }, { k: 8, label: "8×" }, { k: 14, label: "14×" }],
    color: (c) => ratioColor(c), colorLabel: "Home ÷ income", colorFmt: (v) => `×${(+v).toFixed(1)}`,
    onHover: (p) => { link.hover(p ? rowsHighlight(lv(), [p.row]) : null); affTable.setHot(p ? p.key : null, false); },
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      affTable.setSelected(set);
      selInfo.innerHTML = sel.length ? `<b>${int(sel.length)}</b> ${lv().label.toLowerCase()} selected · ${count3(sel.reduce((a, r) => a + (r.v.population || 0), 0))} people ${frameBtn()}<button type="button" class="adv-mini" data-clear>Clear</button>` : "";
    },
  });
  aBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.heat, domain: ratioDomain, fmt: (v) => `×${v}`, label: "Home value ÷ income" }));
  const selInfo = document.createElement("div");
  selInfo.className = "adv-brushinfo";
  aBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); affTable.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  aBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Affordability table</h4>`);
  const affTable = createTable(aBody, {
    caption: "Home value to income", rank: true, maxHeight: 260, rows: [], search: "Search places",
    columns: [
      { key: "name", label: "Place", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "inc", label: "Income", value: inc, text: (r) => money(inc(r)) },
      { key: "home", label: "Home", value: (r) => r.v.home_value, text: (r) => money(r.v.home_value) },
      { key: "ratio", label: "Ratio", value: (r) => ratioOf(r), html: (r) => fin(ratioOf(r)) ? `<span class="dot" style="background:${ratioColor(ratioOf(r))}"></span>×${ratioOf(r).toFixed(1)}` : "–" },
    ],
    sort: { key: "ratio", dir: "desc" },
    onHover: (r) => { link.hover(r ? rowsHighlight(lv(), [r]) : null); scatter.setHot(r ? r.key : null); },
    onClick: (r) => lv().focus(r),
  });
  function drawAfford() {
    clearSel();
    const rows = lv().rows.filter((r) => fin(ratioOf(r)));
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: inc(r), y: r.v.home_value, s: r.v.population, c: ratioOf(r), label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
    affTable.setRows(rows);
  }
  drawAfford();

  // --- inequality (Gini) ----------------------------------------------------------------------------------------
  let povHist = null;
  if (counties) {
    const pBody = section(el, { title: "Income inequality (Gini)", note: "Municipalities by equivalised disposable income Gini coefficient (StatBank IFOR41). Higher values indicate greater local income dispersion (e.g. affluent North Zealand & central Copenhagen vs rural Jutland)." });
    const pCtl = document.createElement("div");
    pCtl.className = "adv-row";
    pBody.appendChild(pCtl);
    const lb = lensButton(app, "poverty", "Inequality (Gini) lens");
    if (lb) pCtl.appendChild(lb);
    const pHost = document.createElement("div");
    pBody.appendChild(pHost);
    const dkGini = (() => {
      let a = 0, w = 0;
      for (const r of counties.rows) if (fin(r.v.poverty) && fin(r.v.population)) { a += r.v.poverty * r.v.population; w += r.v.population; }
      return w ? a / w : null;
    })();
    povHist = histogram(pHost, {
      values: counties.rows.map((r) => ({ key: r.key, v: r.v.poverty, w: r.v.population })), bins: 24, domain: [0.18, 0.48], height: 120,
      fmt: (v) => fmtShort("pct", v), unitLabel: "municipalities", label: "Histogram of municipal Gini coefficients",
      colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.heat })(t),
      markers: fin(dkGini) ? [{ v: dkGini, label: `DK avg ${pct(dkGini)}` }] : [],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    const povTable = createTable(pBody, {
      caption: "Municipal income inequality (Gini)", rank: true, maxHeight: 240, rows: counties.rows.filter((r) => fin(r.v.poverty)), search: "Search municipalities",
      columns: [
        { key: "name", label: "Municipality", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
        { key: "population", label: "People", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
        { key: "poverty", label: "Gini", value: (r) => r.v.poverty, text: (r) => pct(r.v.poverty), bar: { max: 0.5, color: "rgba(232,119,74,.4)" } },
        { key: "income", label: "Income", value: (r) => r.v.income, text: (r) => money(r.v.income) },
      ],
      sort: { key: "poverty", dir: "desc" },
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
      onClick: (r) => counties.focus(r),
    });
    ctx.cleanup(() => povTable.destroy());
  }

  // --- homeownership --------------------------------------------------------------------------------------------
  const hoHi = topBy(metros.rows, (r) => r.v.homeownership, { n: 8, min: METRO_MIN });
  const hoLo = topBy(metros.rows, (r) => r.v.homeownership, { n: 5, min: METRO_MIN, asc: true });
  if (hoHi.length) {
    const rBody = section(el, { title: "Homeownership by city", note: `Share of occupied dwellings lived in by owners (StatBank BOL101), for cities of ${count3(METRO_MIN)}+ people.` });
    const hoRows = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: x.r.sub, value: x.v, text: pct(x.v), row: x.r }));
    const rOpts = { onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null), onClick: (r) => metros.focus(r.row) };
    const rmax = Math.max(...hoHi.map((x) => x.v), 0.8);
    rBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Highest owner share</h4>`);
    barList(rBody, { ...rOpts, rows: hoRows(hoHi), max: rmax, ariaLabel: "Highest homeownership" });
    rBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Lowest owner share (more rentals &amp; andelsboliger)</h4>`);
    barList(rBody, { ...rOpts, rows: hoRows(hoLo), max: rmax, ariaLabel: "Lowest homeownership" });
  }

  // --- unemployment ---------------------------------------------------------------------------------------------
  const uBody = section(el, { title: "Unemployment", note: `Registered full-time unemployed share of the labour force (StatBank AULP01). Cities of ${count3(BIG_METRO)}+ people.` });
  const uHost = document.createElement("div");
  let uLevel = "states";
  segmented(uBody, { label: "Areas", value: uLevel, options: [{ value: "states", label: "Provinces" }, { value: "metros", label: "Cities" }], onChange: (v) => { uLevel = v; drawU(); } });
  uBody.appendChild(uHost);
  function drawU() {
    uHost.innerHTML = "";
    const lvU = uLevel === "states" ? states : metros;
    const min = uLevel === "states" ? 0 : BIG_METRO;
    const high = topBy(lvU.rows, (r) => r.v.unemployment, { n: 8, min });
    const low = topBy(lvU.rows, (r) => r.v.unemployment, { n: 8, min, asc: true });
    const max = Math.max(...high.map((x) => x.v));
    const mk = (list) => list.map((x) => ({ key: x.r.key, label: x.r.name, sub: uLevel === "metros" ? x.r.sub : "", value: x.v, text: pct(x.v), tone: x.v > n.unemployment * 1.03 ? "bad" : x.v < n.unemployment * 0.97 ? "good" : null, row: x.r }));
    const o = { max, onHover: (r) => link.hover(r ? rowsHighlight(lvU, [r.row]) : null), onClick: (r) => lvU.focus(r.row) };
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Highest</h4>`);
    barList(uHost, { ...o, rows: mk(high) });
    uHost.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Lowest</h4>`);
    barList(uHost, { ...o, rows: mk(low) });
  }
  drawU();

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["dst_economy", "dst_demographics"], [
    "Disposable income (INDKP101) is average post-tax income per person aged 15+, not household income; home-to-income ratios are therefore higher than household-based multiples.",
    "Home values come from StatBank EJDFOE1 (estimated residential market values across municipalities).",
    "Inequality uses the municipal Gini coefficient of equivalised disposable income (StatBank IFOR41); affluent suburbs with high top-end capital incomes often record the highest local Gini scores.",
    "Homeownership (BOL101) measures owner-occupied dwellings; cooperative housing (andelsboliger) and social housing (almene boliger) account for much of the rest in Copenhagen and Aarhus.",
  ]));

  return {
    onMapHover(h) {
      const l = lv();
      const r = h.cell >= 0 ? l.rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      affTable.setHot(r ? r.key : null);
      if (povHist && counties) {
        const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
        povHist.setHot(c ? povHist.binOf(c.v.poverty)?.i ?? null : null);
      }
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}
