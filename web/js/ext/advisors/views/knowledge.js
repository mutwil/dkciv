// Knowledge advisor: OpenAlex scientific output, PhD concentration, degrees, EVs and the Science yield.
import { esc, fin, el as mk, ratio, colorScale, robustDomain, RAMPS } from "../core/util.js";
import { money, pct, int, count3, fmtShort } from "../core/fmt.js";
import { barList, histogram, rampLegend } from "../core/charts.js";
import { createTable } from "../core/table.js";
import { createScatter } from "../core/scatter.js";
import { section, tiles, segmented, mapPicker, frameBtn, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { scienceLens } from "../core/lenses.js";
import { focusPoint } from "../core/frame.js";

const METRO_MIN = 40000;

export async function mount(ctx) {
  const { app, data, el, link } = ctx;
  const sciData = await app.loadData("science").catch(() => null);
  const n = data.nat;
  const nation = app.data.nation;
  const { metros, counties } = data.levels;
  const sci = nation.yields?.find((y) => y.key === "science");
  const dkSci = n.yields?.science;
  const dkShare = ratio(dkSci, n.employed);
  const wavg = (k) => {
    if (!counties) return null;
    let a = 0, w = 0;
    for (const r of counties.rows) if (fin(r.v[k]) && fin(r.v.population)) { a += r.v[k] * r.v.population; w += r.v.population; }
    return w ? a / w : null;
  };

  const sn = sciData?.national;
  el.insertAdjacentHTML("beforeend", tiles([
    sn
      ? { label: "Scientific output", value: `${count3(sn.works_annual_avg)}/yr`, sub: `${sn.works_per_1k_yr} papers / 1K Danes · ${int(sn.total_institutions)} institutions`, color: "#7aaef5" }
      : { label: "Science workers", value: count3(dkSci), sub: `${pct(dkShare)} of the employed`, color: sci?.color },
    sn
      ? { label: "PhD holders", value: int(sn.phds), sub: `${sn.phds_per_1k_adults} / 1K adults · ${pct(wavg("bachelors"))} BA/MA+` }
      : { label: "Higher education", value: pct(wavg("bachelors")), sub: "adults 25–69, BA/MA+" },
    { label: "Science workers", value: count3(dkSci), sub: `${pct(dkShare)} employed · ${pct(wavg("broadband"))} EVs`, color: sci?.color },
  ]));

  // --- the map colour picker ------------------------------------------------------------------------------------
  const mapRow = mk("div", "adv-sec adv-mapsec");
  el.appendChild(mapRow);
  const picker = mapPicker(ctx, mapRow, {
    value: counties && app.lensById?.has("phd_density") ? "phd_density" : counties ? "bachelors" : "science",
    options: [
      ...(counties && app.lensById?.has("phd_density") ? [{ value: "phd_density", label: "PhDs / 1K", lens: () => "phd_density" }] : []),
      ...(counties && app.lensById?.has("sci_output") ? [{ value: "sci_output", label: "Research", lens: () => "sci_output" }] : []),
      ...(counties ? [{ value: "bachelors", label: "Degrees", lens: () => "bachelors" }] : []),
      { value: "science", label: "Science jobs", lens: () => scienceLens(data) },
      ...(counties ? [{ value: "broadband", label: "EVs", lens: () => "broadband" }] : []),
      { value: "terrain", label: "Terrain", lens: () => null },
    ],
  });

  // --- Scientific output (OpenAlex) -----------------------------------------------------------------------------
  let instTable = null;
  const typeMeta = new Map((sciData?.types || []).map((t) => [t.type, t]));
  const typeColor = (t) => typeMeta.get(t)?.color || "#7aaef5";
  const typeLabel = (t) => typeMeta.get(t)?.label || t;
  const insts = sciData?.institutions || [];
  let sciBubbles = null;

  if (sciData && insts.length) {
    const oBody = section(el, {
      title: "Scientific output & research hubs",
      kicker: `OpenAlex · ${int(sn.total_institutions)} Danish institutions`,
      note: `Denmark produces ~${int(sn.works_annual_avg)} scholarly works per year (${sn.works_per_1k_yr} per 1,000 Danes). Bubbles on the map show the top ${insts.length} universities, hospitals, R&D firms and institutes sized by total publications; hover to inspect or click to fly there.`,
    });

    const flyInst = (it) => {
      if (!it || !fin(it.x) || !fin(it.y)) return;
      focusPoint(app, it.x, it.y, Math.min(app.cam.maxScale, Math.max(app.cam.scale, (app.cam.fitScale || 1) * 3.5)));
    };

    sciBubbles = ctx.bubbles("science", {
      rMax: 16, minR: 3.5, alpha: 0.34,
      tip: (b) => `<b>${esc(b.it.name)}</b><br>${esc(typeLabel(b.it.type))} · ${esc(b.it.city)} (${esc(b.it.state)})<br><b>${int(b.it.works)}</b> works · <b>${count3(b.it.citations)}</b> citations · h-index <b>${int(b.it.h_index)}</b>`,
      onHover: (b) => { instTable?.setHot(b ? b.key : null, false); },
      onClick: (b) => flyInst(b.it),
    });

    // Type filter chips
    const activeTypes = new Set((sciData.types || []).slice(0, 6).map((t) => t.type));
    const chipRow = mk("div", "adv-chips");
    oBody.appendChild(chipRow);
    const vMax = Math.max(1, ...insts.map((x) => x.works));

    const drawChips = () => {
      chipRow.innerHTML = (sciData.types || []).filter((t) => insts.some((x) => x.type === t.type)).map((t) => {
        const on = activeTypes.has(t.type);
        const nIn = insts.filter((x) => x.type === t.type).length;
        return `<button type="button" class="adv-chip" role="checkbox" aria-checked="${on}" data-type="${esc(t.type)}" style="--cc:${esc(t.color)}"><i></i><span>${esc(t.label)}</span><span class="n">${nIn}</span></button>`;
      }).join("");
    };
    const syncInsts = () => {
      const vis = insts.filter((x) => activeTypes.has(x.type));
      sciBubbles.set(vis.map((x) => ({ key: x.id, x: x.x, y: x.y, value: x.works, color: typeColor(x.type), it: x })), { vMax });
      instTable?.setRows(vis);
    };
    chipRow.addEventListener("click", (e) => {
      const b = e.target.closest("[data-type]");
      if (!b) return;
      const t = b.dataset.type;
      if (activeTypes.has(t)) {
        if (activeTypes.size > 1) activeTypes.delete(t);
      } else {
        activeTypes.add(t);
      }
      drawChips();
      syncInsts();
    });
    drawChips();

    instTable = createTable(oBody, {
      caption: "Top Danish research institutions (OpenAlex)", rank: true, maxHeight: 260, search: "Search universities, hospitals, Novo Nordisk…",
      rowKey: (r) => r.id,
      rows: [],
      columns: [
        { key: "name", label: "Institution", align: "l", width: "minmax(0,1.9fr)", value: (r) => r.name, html: (r) => `<i class="dot" style="background:${esc(typeColor(r.type))}"></i>${esc(r.name)} <span class="sub">${esc(r.state)}</span>` },
        { key: "works", label: "Papers", value: (r) => r.works, text: (r) => count3(r.works), bar: { max: vMax, color: "rgba(74,134,214,.38)" } },
        { key: "citations", label: "Citations", value: (r) => r.citations, text: (r) => count3(r.citations) },
        { key: "h_index", label: "h-idx", value: (r) => r.h_index, text: (r) => int(r.h_index), hideBelow: 390 },
      ],
      sort: { key: "works", dir: "desc" },
      onHover: (r) => {
        sciBubbles.setHot(r ? r.id : null);
        const cr = r && counties ? counties.byKey.get(r.geoid) : null;
        link.hover(cr ? rowsHighlight(counties, [cr], { label: r.name }) : null);
      },
      onClick: (r) => flyInst(r),
    });
    syncInsts();

    // Annual publication output (2015–2025)
    const byYr = sciData.by_year || [];
    if (byYr.length) {
      oBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Annual Danish scientific publications (${byYr[0].year}–${byYr.at(-1).year})</h4>`);
      oBody.appendChild(yearColumns(byYr, (y) => y.works, (y) => `${y.year}: ${int(y.works)} published works`, "#4a86d6"));
    }

    // Top research fields (2020–2025)
    const flds = sciData.top_fields || [];
    if (flds.length) {
      oBody.insertAdjacentHTML("beforeend", `<h4 class="adv-h4">Top research fields (2020–2025 works)</h4>`);
      const fHost = mk("div");
      oBody.appendChild(fHost);
      barList(fHost, {
        rank: true, compact: true, ariaLabel: "Top Danish research fields",
        rows: flds.slice(0, 10).map((f) => ({
          key: f.id, label: f.name, sub: pct(f.share, 1), value: f.works, text: count3(f.works), color: "#5fa8e0",
        })),
      });
    }
  }

  // --- PhD concentration by municipality ------------------------------------------------------------------------
  let phdHist = null;
  if (counties && counties.field("phd_per_1k")) {
    const pBody = section(el, {
      title: "PhD holders across Denmark",
      kicker: "StatBank HFUDD11 (H80)",
      note: "Residents aged 25–69 holding a doctoral degree per 1,000 adults. Hover bars or municipalities to highlight Denmark's research corridors.",
    });
    const phdRows = counties.rows.filter((r) => fin(r.v.phd_per_1k));
    const phdMax = Math.max(55, ...phdRows.map((r) => r.v.phd_per_1k));
    const pColor = colorScale({ type: "seq", domain: [2, phdMax], ramp: app.lensById?.get("phd_density")?.ramp || RAMPS.seq });
    phdHist = histogram(pBody, {
      values: phdRows.map((r) => ({ key: r.key, v: r.v.phd_per_1k })), bins: 22, domain: [0, phdMax + 2], height: 112,
      fmt: (v) => v.toFixed(0), unitLabel: "municipalities", label: "Histogram of municipal PhD density",
      colorOf: (v) => pColor(v),
      markers: sn?.phds_per_1k_adults ? [{ v: sn.phds_per_1k_adults, label: `DK ${sn.phds_per_1k_adults}` }] : [],
      onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
    });
    const pTop = topBy(phdRows, (r) => r.v.phd_per_1k, { n: 10 });
    const pHost = mk("div");
    pBody.appendChild(pHost);
    barList(pHost, {
      rank: true, compact: true, ariaLabel: "Top municipalities by PhDs per 1,000 adults",
      rows: pTop.map((x) => ({
        key: x.r.key, label: x.r.name, sub: x.r.sub, value: x.v, text: `${x.v.toFixed(1)} / 1K`, color: pColor(x.v), row: x.r,
      })),
      onHover: (r) => link.hover(r ? rowsHighlight(counties, [r.row]) : null),
      onClick: (r) => { picker.set("phd_density"); counties.focus(r.row); },
    });
  }

  // --- science yield --------------------------------------------------------------------------------------------
  const sBody = section(el, { title: "The Science yield", note: `${esc(sci?.description || "Workers in information, communication and knowledge services.")} Cities of ${count3(METRO_MIN)}+ people for the share ranking.` });
  const sHost = mk("div");
  let mode = "share";
  segmented(sBody, { label: "Rank by", value: mode, options: [{ value: "share", label: "Share of jobs" }, { value: "abs", label: "Most workers" }], onChange: (v) => { mode = v; drawSci(); } });
  const sMap = mk("button", "adv-mini");
  sMap.type = "button";
  sMap.textContent = "Colour the map by science jobs";
  sMap.addEventListener("click", () => picker.set("science"));
  sBody.querySelector(".adv-seg")?.after(sMap);
  sBody.appendChild(sHost);
  const share = (r) => ratio(r.v.y_science, r.v.employed);
  function drawSci() {
    sHost.innerHTML = "";
    const list = mode === "abs" ? topBy(metros.rows, (r) => r.v.y_science, { n: 12 }) : topBy(metros.rows, share, { n: 12, min: METRO_MIN });
    barList(sHost, {
      rank: true, ariaLabel: "Science leaders",
      rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: mode === "abs" ? pct(share(x.r)) : `×${(share(x.r) / dkShare).toFixed(2)} DK`, value: x.v, text: mode === "abs" ? count3(x.v) : pct(x.v), color: sci?.color, row: x.r })),
      onHover: (r) => link.hover(r ? rowsHighlight(metros, [r.row]) : null),
      onClick: (r) => metros.focus(r.row),
    });
  }
  drawSci();

  if (!counties) {
    el.insertAdjacentHTML("beforeend", `<p class="adv-empty pad">counties.json is not built, so the municipal charts are missing.</p>`);
    el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["openalex_dk", "dst_economy"], []));
    return {};
  }

  // --- degrees vs income ----------------------------------------------------------------------------------------
  const dBody = section(el, { title: "Degrees and income", note: "Share of adults (25–69) with higher education against average disposable income; colour = pure EV share of passenger cars. Drag to select; hover the map to find a place." });
  const dCtl = mk("div", "adv-row");
  dBody.appendChild(dCtl);
  let level = "counties";
  segmented(dCtl, { label: "Places", value: level, options: [{ value: "counties", label: "Municipalities" }, { value: "metros", label: "Cities" }], onChange: (v) => { level = v; drawDeg(); } });
  const lv = () => data.levels[level];
  const inc = (r) => (level === "counties" ? r.v.income : r.v.median_income);
  const evDom = robustDomain(counties.rows.map((r) => r.v.broadband), 0.02) || [0.1, 0.4];
  const evColor = colorScale({ type: "seq", domain: evDom, ramp: RAMPS.seq });
  const scatter = createScatter(dBody, {
    height: 300, points: [],
    x: { label: "Higher education (25–69)", fmt: (v) => fmtShort("pct", v) },
    y: { label: "Avg disposable income", fmt: money, log: true },
    size: { label: "Population", fmt: count3, max: 14, min: 1.8 },
    color: (c) => evColor(c), colorLabel: "EV share", colorFmt: (v) => pct(v),
    onHover: (p) => link.hover(p ? rowsHighlight(lv(), [p.row]) : null),
    onClick: (p) => lv().focus(p.row),
    onBrush: (set) => {
      const sel = set ? lv().rows.filter((r) => set.has(r.key)) : [];
      link.base(sel.length ? rowsHighlight(lv(), sel, { dim: true }) : null, { frame: sel.length > 1 });
      selInfo.innerHTML = sel.length ? `<b>${int(sel.length)}</b> ${lv().label.toLowerCase()} · ${count3(sel.reduce((a, r) => a + (r.v.population || 0), 0))} people ${frameBtn()}<button type="button" class="adv-mini" data-clear>Clear</button>` : "";
    },
  });
  dBody.insertAdjacentHTML("beforeend", rampLegend({ ramp: RAMPS.seq, domain: evDom, fmt: (v) => fmtShort("pct", v), label: "Pure electric cars (EVs) % of fleet" }));
  const selInfo = mk("div", "adv-brushinfo");
  dBody.appendChild(selInfo);
  const clearSel = () => { scatter.setSelected(null); link.base(null); selInfo.innerHTML = ""; };
  selInfo.addEventListener("click", (e) => { if (e.target.closest("[data-clear]")) clearSel(); });
  function drawDeg() {
    clearSel();
    const rows = lv().rows;
    scatter.update({
      points: rows.map((r) => ({ key: r.key, x: r.v.bachelors, y: inc(r), s: r.v.population, c: r.v.broadband, label: r.name, sub: r.sub, row: r })),
      labels: topBy(rows, (r) => r.v.population, { n: 6 }).map((x) => x.r.key),
    });
  }
  drawDeg();

  // --- EVs ------------------------------------------------------------------------------------------------------
  const bBody = section(el, { title: "Electric car adoption (EVs)", note: "Municipalities by pure battery-electric (BEV) share of registered passenger cars (StatBank BIL54). Hover a bar to outline those municipalities." });
  const bHost = mk("div");
  bBody.appendChild(bHost);
  const evMax = Math.max(0.45, ...counties.rows.map((r) => r.v.broadband || 0));
  const bbHist = histogram(bHost, {
    values: counties.rows.map((r) => ({ key: r.key, v: r.v.broadband })), bins: 24, domain: [0.05, Math.min(0.6, evMax + 0.03)], height: 120,
    fmt: (v) => fmtShort("pct", v), unitLabel: "municipalities", label: "Histogram of municipal EV shares",
    colorOf: (_, t) => colorScale({ type: "seq", domain: [0, 1], ramp: RAMPS.seq })(t),
    onHover: (bin) => link.hover(bin ? rowsHighlight(counties, bin.keys.map((k) => counties.byKey.get(k)), { dim: true }) : null),
  });
  createTable(bBody, {
    caption: "Municipal electric car share", rank: true, maxHeight: 240, search: "Search municipalities",
    rows: counties.rows.filter((r) => fin(r.v.broadband)),
    columns: [
      { key: "name", label: "Municipality", align: "l", value: (r) => r.name, html: (r) => `${esc(r.name)} <span class="sub">${esc(r.sub)}</span>` },
      { key: "population", label: "People", value: (r) => r.v.population, text: (r) => count3(r.v.population) },
      { key: "broadband", label: "EV share", value: (r) => r.v.broadband, text: (r) => pct(r.v.broadband), bar: { max: evMax, color: "rgba(74,134,214,.4)" } },
      { key: "bachelors", label: "Degrees", value: (r) => r.v.bachelors, text: (r) => pct(r.v.bachelors) },
    ],
    sort: { key: "broadband", dir: "desc" },
    onHover: (r) => link.hover(r ? rowsHighlight(counties, [r]) : null),
    onClick: (r) => counties.focus(r),
  });

  el.insertAdjacentHTML("beforeend", sourcesHtml(data, ["openalex_dk", "dst_demographics", "dst_transport", "dst_economy"], [
    "Scientific output comes from OpenAlex (CC0), indexing 772 Danish institutions; institutional works count scholarly papers affiliated with each campus (co-authored works count at each affiliated institution).",
    "PhD holders count residents aged 25–69 whose highest completed education is a doctoral / PhD degree (StatBank HFUDD11 code H80, 2025).",
    "Science workers come from StatBank PEND102 (information, communication and knowledge services), counted where residents live.",
    "EV share measures pure battery-electric cars (El) as a share of all registered passenger cars per municipality (StatBank BIL54, excluding plug-in hybrids).",
  ]));

  return {
    onMapHover(h) {
      const r = h.cell >= 0 ? lv().rowAtCell(h.cell) : null;
      scatter.setHot(r ? r.key : null);
      const c = h.cell >= 0 ? counties.rowAtCell(h.cell) : null;
      bbHist.setHot(c ? bbHist.binOf(c.v.broadband)?.i ?? null : null);
      phdHist?.setHot(c && phdHist.binOf ? phdHist.binOf(c.v.phd_per_1k)?.i ?? null : null);
    },
    onEscape() {
      if (scatter.selected) { clearSel(); return true; }
      return false;
    },
  };
}

function yearColumns(items, val, label, color) {
  const W = 400, H = 108, m = { l: 4, r: 4, t: 10, b: 18 };
  const max = Math.max(1, ...items.map(val));
  const bw = (W - m.l - m.r) / items.length;
  const div = mk("div", "adv-hist adv-cols-chart");
  const first = items[0]?.year, last = items.at(-1)?.year;
  div.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="none" role="img" aria-label="Annual publications">
    ${items.map((it, i) => {
      const v = val(it);
      const h = (v / max) * (H - m.t - m.b);
      return `<g class="bin"><rect class="hit" x="${(m.l + i * bw).toFixed(2)}" y="${m.t}" width="${bw.toFixed(2)}" height="${H - m.t - m.b}"/><rect class="bar" x="${(m.l + i * bw + 1.5).toFixed(2)}" y="${(H - m.b - h).toFixed(2)}" width="${Math.max(2, bw - 3).toFixed(2)}" height="${h.toFixed(2)}" fill="${esc(color)}"/><title>${esc(label(it))}</title></g>`;
    }).join("")}
    <line x1="${m.l}" x2="${W - m.r}" y1="${H - m.b + 0.5}" y2="${H - m.b + 0.5}" class="axis"/>
    <text x="${m.l}" y="${H - 5}" class="tick">${first ?? ""}</text>
    <text x="${W - m.r}" y="${H - 5}" text-anchor="end" class="tick">${last ?? ""}</text>
    <text x="${m.l + 2}" y="${m.t + 8}" class="tick">${esc(count3(max))} peak</text>
  </svg>`;
  return div;
}
