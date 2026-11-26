import { esc, int, popShort, compact } from "../format.js";
import { formatLensValue } from "./lenses.js";
import { glyph } from "./icon.js";
import { FOREIGN } from "../world.js";

const el = () => document.getElementById("tooltip");

const nameOf = (table, id) => table.find((t) => t.id === id)?.name;

const SWEDEN_QUIPS = [
  "Sverige (Hic Svnt Svethi) — Unmapped wilderness of wild moose, creeping moss & flat-pack furniture.",
  "Sverige — Skåne: still on temporary loan from Danmark since 1658.",
  "Sverige — Warning: deep mossy woods; IKEA Allen key required beyond this hex.",
  "Sverige — Here be Nordic dragons, antlered elks & suspiciously fermented herring (surströmming).",
  "Sverige — Systembolaget is closed on Sundays. Return to Danmark immediately.",
];
const GERMANY_QUIPS = [
  "Tyskland (Hic Svnt Bratwurst) — Land of Grænsehandel, cheap border soda & mossy moors.",
  "Tyskland — Autobahn limit: ∞ km/h (actual speed: 60 km/h due to Baustelle).",
  "Tyskland — Caution: mossy heath Lindwurms & tactical socks-in-sandals territory.",
  "Tyskland — A beach towel was placed on this hex at 05:45; permanently reserved.",
  "Tyskland — Excellent pretzels, foaming Bierkrüge & suspiciously un-flat southern rumours.",
];
const NORWAY_QUIPS = [
  "Norge — Too many actual mountains (suspiciously un-flat). Also oil money.",
];

function foreignQuip(w, i) {
  const x = w.grid.cx(i), y = w.grid.cy(i);
  let pool;
  if (y >= 325) pool = GERMANY_QUIPS;
  else if (y < 90 && x < 240) pool = NORWAY_QUIPS;
  else pool = SWEDEN_QUIPS;
  // Cluster quips into ~35 km regions so hovering nearby hexes feels cohesive, while exploring reveals new jokes!
  const k = Math.abs(Math.floor(x / 35) * 7 + Math.floor(y / 35) * 13) % pool.length;
  return pool[k];
}

export function showCellTooltip(mx, my, w, i, lens, showResources = true) {
  const raw = w.raw;
  const lines = [];
  const city = w.cityByCell.get(i);
  if (city) lines.push(`<b>${esc(city.name)}</b> <span class="muted">· ${popShort(city.population)} people</span>`);

  const wt = w.water[i];
  if (wt) {
    const depth = raw.elev[i] < 0 ? ` <span class="muted">· ${int(-raw.elev[i])} m deep</span>` : "";
    lines.push(`<b>${esc(nameOf(w.tables.water, wt) || "Water")}</b>${depth}`);
  } else {
    const cover = w.cover[i] > 0 ? nameOf(w.tables.cover, w.cover[i]) : null;
    const relief = w.relief[i] > 0 ? nameOf(w.tables.relief, w.relief[i]) : null;
    const terrain = [cover, relief].filter(Boolean).join(" · ") || (relief ?? "Land");
    lines.push(`<b>${esc(terrain)}</b> <span class="muted">· ${int(raw.elev[i])} m</span>`);
  }
  const o = raw.owner[i];
  if (o >= 0) {
    const county = raw.county[i] >= 0 ? raw.counties[raw.county[i]].name + ", " : "";
    lines.push(`${esc(county)}${esc(raw.states[o].name)}`);
    if (lens) lines.push(`${glyph(lens, 13)} ${esc(lens.name)}: <b>${formatLensValue(lens, lens.values[i])}</b>`);
  } else if (o === FOREIGN) {
    lines.push(`<span class="muted">${esc(foreignQuip(w, i))}</span>`);
  }
  const res = showResources && w.resources?.byCell.get(i);
  if (res) {
    for (const it of res.slice(0, 4)) {
      const t = w.resources.typeById.get(it.type);
      const num = it.value == null ? "" : Math.abs(it.value) < 1e6 ? int(it.value) : compact(it.value);
      const val = num ? ` · ${num}${t.unit ? " " + esc(t.unit) : ""}` : "";
      const kind = it.name && it.name !== t.name ? ` <span class="muted">· ${esc(t.name)}${val}</span>` : `<span class="muted">${val}</span>`;
      lines.push(`<span style="color:${esc(t.color || "#efe4c6")}">${glyph(t, 13)}</span> ${esc(it.name || t.name)}${kind}`);
    }
    if (res.length > 4) lines.push(`<span class="muted">+${res.length - 4} more</span>`);
  }
  if (city) lines.push(`<span class="muted">Click to open the city</span>`);
  else if (o >= 0) lines.push(`<span class="muted">Click to open ${esc(raw.states[o].name)}</span>`);
  show(mx, my, lines.join("<br>"));
}

/**
 * A tooltip with ready-made content: a string is HTML (escape any data yourself with format.js esc), {text} is
 * plain text. Used for registered static layers' tooltip(item).
 */
export function showHtmlTooltip(mx, my, content) {
  if (content == null || content === "") return hideTooltip();
  const html = typeof content === "string" ? content : esc(content.text ?? "");
  show(mx, my, html);
}

export function showCityTooltip(mx, my, city) {
  show(mx, my, `<b>${esc(city.full)}</b><br><span class="muted">Click to open the city</span>`);
}

function show(mx, my, html) {
  const t = el();
  t.innerHTML = html;
  t.hidden = false;
  const r = t.getBoundingClientRect();
  t.style.left = Math.max(4, Math.min(window.innerWidth - r.width - 8, mx + 16)) + "px";
  t.style.top = Math.max(4, Math.min(window.innerHeight - r.height - 8, my + 16)) + "px";
}

export function hideTooltip() {
  el().hidden = true;
}
