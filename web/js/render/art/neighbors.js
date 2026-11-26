// Antique Carta Marina / Civ-style folklore illustrations over foreign neighbours (Sweden & Germany)
// and surrounding Nordic straits: creeping wild moss, winged Nordic dragons, antlered Swedish moose,
// a mossy troll with a lost Allen key, a German Lindwurm with Bierkrug & pretzel, Autobahn ∞ roadworks,
// Kattegat sea serpent, and light-hearted Danish-Nordic cartographic banter.
//
// Drawn strictly on foreign land (owner === -2) and open-sea spots — never covers a single Danish hex.
import { hash01 } from "../../hex.js";
import { smoothstep } from "../../color.js";
import { FOREIGN, LABEL_FONT } from "../../world.js";

const TAU = Math.PI * 2;
const INK = "rgba(14, 10, 6, 0.85)";
const GOLD = "#ecd08e";
const PARCHMENT = "#f3e2b8";

/**
 * Draw foreign-territory mosses, monsters, moose, dragons & playful banners in WORLD coordinates (km).
 * Called from render/map.js inside drawStatic() right after city tiles and before edge fog.
 */
export function drawNeighborFolklore(ctx, vp, w, { Rpx, s, lens, cells } = {}) {
  if (!w?.raw || Rpx < 2.2) return;
  const baseAlpha = lens ? 0.68 : 0.96;

  ctx.save();
  // 1. Creeping wild moss mounds, lichen & tiny mushrooms on foreign land hexes (Sweden & Germany)
  if (cells && Rpx >= 3.2) {
    drawForeignMoss(ctx, w, cells, Rpx, baseAlpha * (lens ? 0.55 : 0.9));
  }

  // 2. Classic Carta Marina sea monsters & antique compass rose in open straits
  const vis = (x, y, pad = 45) => x + pad >= vp.x0 && x - pad <= vp.x1 && y + pad >= vp.y0 && y - pad <= vp.y1;

  ctx.globalAlpha = baseAlpha * 0.82;
  if (vis(118, 46, 36)) drawCompassRose(ctx, 118, 46, 20);
  if (vis(252, 128, 36)) drawSeaSerpent(ctx, 252, 128, 1.05);
  if (vis(458, 342, 34)) drawBalticLeviathan(ctx, 458, 342, 0.95);

  ctx.globalAlpha = baseAlpha;

  // 3. SWEDEN — Winged Nordic Dragon, Antlered Moose, Mossy Troll & Allen Key, Skåne Baby Dragon
  if (vis(392, 102, 55)) {
    drawWingedDragon(ctx, 392, 102, 1.12);
    drawCartouche(ctx, 392, 134, "HIC SVNT SVETHI", "Dragons, Moose & Flat-Pack Furniture", Rpx, s, 1.05);
  }
  if (vis(356, 174, 42)) {
    drawMoose(ctx, 356, 174, 1.05, true);
    drawCartouche(ctx, 356, 198, "WILD ELG ZONE", "Beware Surströmming", Rpx, s, 0.84);
  }
  if (vis(444, 186, 42)) {
    drawTrollAndAllenKey(ctx, 444, 186, 1.05);
    drawCartouche(ctx, 444, 211, "SMÅLAND MOSS", "Allen Key Required", Rpx, s, 0.82);
  }
  if (vis(356, 254, 42)) {
    drawBabyDragon(ctx, 356, 250, 0.96);
    drawCartouche(ctx, 356, 272, "SKÅNE", "Østdanmark · Loaned since 1658", Rpx, s, 0.9);
  }
  if (vis(334, 48, 36)) {
    drawMoose(ctx, 334, 48, 0.84, false);
    drawCartouche(ctx, 334, 68, "SYSTEMBOLAGET", "Closed on Sundays", Rpx, s, 0.74);
  }

  // 4. GERMANY — Heath Lindwurm with Bierkrug & Pretzel, Autobahn ∞ Baustelle, Reserved Beach Towel
  if (vis(134, 382, 46)) {
    drawGermanDragon(ctx, 134, 380, 1.02);
    drawCartouche(ctx, 134, 404, "HIC SVNT GERMANI", "Grænsehandel · Cheap Soda & Socks in Sandals", Rpx, s, 0.92);
  }
  if (vis(202, 405, 36)) {
    drawAutobahnTower(ctx, 202, 404, 0.88);
    drawCartouche(ctx, 202, 415, "AUTOBAHN ∞ KM/H", "(Stuck in Baustelle)", Rpx, s, 0.72);
  }
  if (vis(356, 402, 36)) {
    drawReservedTowel(ctx, 356, 400, 0.92);
    drawCartouche(ctx, 356, 413, "HANDTUCH ZONE", "Reserved since 05:45", Rpx, s, 0.74);
  }

  ctx.restore();
}

// --- 1. Procedural creeping mosses, mossy boulders, ferns & mushrooms on foreign hexes ----------------------------

function drawForeignMoss(ctx, w, cells, Rpx, alpha) {
  const { grid } = w;
  const owner = w.raw.owner;
  const R = grid.R;
  const detail = smoothstep(4, 12, Rpx);

  ctx.save();
  ctx.globalAlpha = alpha;
  for (const i of cells) {
    if (owner[i] !== FOREIGN) continue;
    const h0 = hash01(i, 31);
    if (h0 > 0.62) continue; // ~62% of foreign hexes carry mossy tufts
    const cx = grid.cx(i), cy = grid.cy(i);
    const ox = (hash01(i, 32) - 0.5) * R * 0.95;
    const oy = (hash01(i, 33) - 0.5) * R * 0.85;
    const mx = cx + ox, my = cy + oy;
    const sc = (0.55 + hash01(i, 34) * 0.65) * R * 0.36;

    // Soft velvety moss cushion (3 overlapping scalloped pillows)
    const hue = hash01(i, 35);
    const darkMoss = hue > 0.5 ? "#2e4d29" : "#3a5226";
    const midMoss = hue > 0.5 ? "#578241" : "#6b8c3e";
    const hiMoss = hue > 0.5 ? "#8fb85e" : "#a8c263";

    ctx.fillStyle = darkMoss;
    ctx.beginPath();
    ctx.ellipse(mx, my + sc * 0.25, sc * 1.45, sc * 0.62, 0, 0, TAU);
    ctx.fill();

    ctx.fillStyle = midMoss;
    ctx.beginPath();
    ctx.arc(mx - sc * 0.55, my + sc * 0.08, sc * 0.65, Math.PI, 0);
    ctx.arc(mx + sc * 0.05, my - sc * 0.12, sc * 0.82, Math.PI, 0);
    ctx.arc(mx + sc * 0.68, my + sc * 0.1, sc * 0.56, Math.PI, 0);
    ctx.closePath();
    ctx.fill();

    // Sunlit moss crest + pale hanging lichen dots
    ctx.fillStyle = hiMoss;
    ctx.beginPath();
    ctx.arc(mx - sc * 0.05, my - sc * 0.28, sc * 0.44, Math.PI, 0);
    ctx.fill();

    if (detail > 0.25) {
      // Tiny dark antique ink outline around moss mound
      ctx.strokeStyle = "rgba(18, 28, 14, 0.55)";
      ctx.lineWidth = Math.max(0.18, sc * 0.12);
      ctx.beginPath();
      ctx.arc(mx + sc * 0.05, my - sc * 0.12, sc * 0.82, Math.PI * 1.08, -0.08);
      ctx.stroke();

      // Occasional mossy stone or red-capped Nordic toadstool mushroom!
      if (h0 < 0.14) {
        const tx = mx + sc * 0.9, ty = my + sc * 0.25;
        ctx.fillStyle = "#e6d8b5";
        ctx.fillRect(tx - sc * 0.12, ty - sc * 0.35, sc * 0.24, sc * 0.42);
        ctx.fillStyle = "#c94a38";
        ctx.beginPath();
        ctx.arc(tx, ty - sc * 0.34, sc * 0.38, Math.PI, 0);
        ctx.closePath();
        ctx.fill();
        ctx.fillStyle = "#fff6de";
        ctx.beginPath();
        ctx.arc(tx - sc * 0.12, ty - sc * 0.46, sc * 0.08, 0, TAU);
        ctx.arc(tx + sc * 0.14, ty - sc * 0.43, sc * 0.07, 0, TAU);
        ctx.fill();
      } else if (h0 < 0.28) {
        // Tiny mossy fern frond
        ctx.strokeStyle = hiMoss;
        ctx.lineWidth = Math.max(0.16, sc * 0.11);
        ctx.beginPath();
        ctx.moveTo(mx - sc * 0.95, my + sc * 0.22);
        ctx.quadraticCurveTo(mx - sc * 1.25, my - sc * 0.55, mx - sc * 0.65, my - sc * 0.72);
        ctx.stroke();
      }
    }
  }
  ctx.restore();
}

// --- 2. Winged Nordic Dragon (Central Sweden) --------------------------------------------------------------------

function drawWingedDragon(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  // Mossy crag underneath the dragon
  drawMossRock(ctx, 2, 12, 24, 9);

  // Far wing (darker parchment-emerald)
  ctx.fillStyle = "#4d6b47";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.moveTo(-2, -3);
  ctx.quadraticCurveTo(5, -24, 21, -22);
  ctx.quadraticCurveTo(16, -13, 18, -7);
  ctx.quadraticCurveTo(12, -10, 10, -4);
  ctx.quadraticCurveTo(5, -7, 2, -2);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Sinuous scaly tail curling right with spade tip
  ctx.strokeStyle = INK;
  ctx.lineWidth = 5.4;
  ctx.beginPath();
  ctx.moveTo(4, 6);
  ctx.bezierCurveTo(18, 9, 28, 3, 25, -4);
  ctx.bezierCurveTo(23, -8, 17, -4, 21, 1);
  ctx.stroke();
  ctx.strokeStyle = "#5f8c50";
  ctx.lineWidth = 3.4;
  ctx.stroke();
  // Tail spade
  ctx.fillStyle = "#d99b38";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 0.85;
  ctx.beginPath();
  ctx.moveTo(21, 1);
  ctx.lineTo(25.5, 0.5);
  ctx.lineTo(24.5, 4.5);
  ctx.lineTo(20.5, 3.2);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Body & arched neck (facing left toward Denmark!)
  ctx.fillStyle = "#6c9e56";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(-14, -7);
  ctx.bezierCurveTo(-12, -16, -4, -14, -1, -4);
  ctx.bezierCurveTo(5, -3, 12, 2, 10, 8);
  ctx.bezierCurveTo(5, 12, -5, 11, -8, 5);
  ctx.bezierCurveTo(-10, 0, -11, -2, -14, -4);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Golden belly scales
  ctx.fillStyle = "#dfc074";
  ctx.beginPath();
  ctx.ellipse(-1, 5.5, 7.2, 3.2, -0.1, 0, Math.PI);
  ctx.fill();

  // Near bat-wing (rich antique olive-gold membrane with bone ribs)
  ctx.fillStyle = "#87a859";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.15;
  ctx.beginPath();
  ctx.moveTo(0, -1);
  ctx.quadraticCurveTo(12, -25, 29, -18);
  ctx.quadraticCurveTo(23, -10, 24, -2);
  ctx.quadraticCurveTo(17, -6, 14, 1);
  ctx.quadraticCurveTo(8, -3, 4, 2);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  // Wing ribs
  ctx.strokeStyle = "rgba(30, 22, 10, 0.6)";
  ctx.lineWidth = 0.75;
  ctx.beginPath();
  ctx.moveTo(3, -3); ctx.lineTo(22, -14);
  ctx.moveTo(3, -2); ctx.lineTo(19, -5);
  ctx.moveTo(3, -1); ctx.lineTo(12, -2);
  ctx.stroke();

  // Dorsal gold spines along neck & back
  ctx.fillStyle = GOLD;
  for (const [sx, sy] of [[-11, -13], [-7, -14], [-3, -11], [2, -5], [7, -1]]) {
    ctx.beginPath();
    ctx.moveTo(sx - 1.3, sy + 1.5);
    ctx.lineTo(sx, sy - 2.3);
    ctx.lineTo(sx + 1.5, sy + 1.5);
    ctx.closePath();
    ctx.fill();
  }

  // Horned Dragon Head
  ctx.fillStyle = "#76ab5e";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.15;
  ctx.beginPath();
  ctx.moveTo(-12, -10);
  ctx.lineTo(-22, -7.5);
  ctx.lineTo(-20.5, -4);
  ctx.lineTo(-13, -4.5);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  // Horns
  ctx.strokeStyle = GOLD;
  ctx.lineWidth = 1.3;
  ctx.beginPath();
  ctx.moveTo(-13, -10); ctx.lineTo(-9, -17);
  ctx.moveTo(-15, -9.5); ctx.lineTo(-12, -15.5);
  ctx.stroke();
  // Fierce golden eye
  ctx.fillStyle = "#ffe680";
  ctx.beginPath();
  ctx.arc(-16, -7.8, 1.3, 0, TAU);
  ctx.fill();

  // Fire breath plume blowing west!
  const fg = ctx.createLinearGradient(-22, -5.5, -41, -4);
  fg.addColorStop(0, "rgba(255, 240, 150, 0.95)");
  fg.addColorStop(0.5, "rgba(242, 134, 48, 0.85)");
  fg.addColorStop(1, "rgba(214, 62, 34, 0)");
  ctx.fillStyle = fg;
  ctx.beginPath();
  ctx.moveTo(-21.5, -5.8);
  ctx.quadraticCurveTo(-30, -10.5, -39, -6.5);
  ctx.quadraticCurveTo(-32, -5, -40, -1.5);
  ctx.quadraticCurveTo(-29, -1.5, -21.5, -4.5);
  ctx.closePath();
  ctx.fill();

  // Claws gripping the moss rock
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(-5, 8); ctx.lineTo(-7, 12.5);
  ctx.moveTo(4, 8); ctx.lineTo(5, 12.5);
  ctx.stroke();

  ctx.restore();
}

// --- 3. Sleeping Baby Dragon in Skåne ----------------------------------------------------------------------------

function drawBabyDragon(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  drawMossRock(ctx, 0, 7, 15, 6);

  // Curled mossy green dragon body
  ctx.fillStyle = "#6e9e5c";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.05;
  ctx.beginPath();
  ctx.ellipse(0, 2, 10, 6.2, 0, 0, TAU);
  ctx.fill();
  ctx.stroke();

  // Tiny folded wing
  ctx.fillStyle = "#92b86a";
  ctx.beginPath();
  ctx.moveTo(-1, -2);
  ctx.quadraticCurveTo(6, -10, 10, -2);
  ctx.quadraticCurveTo(4, 1, -1, -2);
  ctx.fill();
  ctx.stroke();

  // Snoozing head resting on paws
  ctx.fillStyle = "#7cb066";
  ctx.beginPath();
  ctx.ellipse(-8.5, 2.5, 4.5, 3.2, -0.2, 0, TAU);
  ctx.fill();
  ctx.stroke();
  // Closed sleepy eye
  ctx.strokeStyle = INK;
  ctx.lineWidth = 0.9;
  ctx.beginPath();
  ctx.arc(-9.5, 2.4, 1.3, 0.1, Math.PI - 0.1);
  ctx.stroke();

  // Little floating "z z"
  ctx.fillStyle = PARCHMENT;
  ctx.font = `italic 700 4.5px ${LABEL_FONT}`;
  ctx.fillText("z", -14, -4);
  ctx.font = `italic 700 3.5px ${LABEL_FONT}`;
  ctx.fillText("z", -11.5, -8.5);
  ctx.restore();
}

// --- 4. Majestic Swedish Moose (Elg) in Moss ---------------------------------------------------------------------

function drawMoose(ctx, x, y, sc = 1, withScarf = true) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  // Moss bed under hooves
  drawMossRock(ctx, 0, 11, 18, 6);

  // Long moose legs
  ctx.strokeStyle = "#4d3826";
  ctx.lineWidth = 2.1;
  ctx.beginPath();
  ctx.moveTo(-6, 2); ctx.lineTo(-7.5, 11);
  ctx.moveTo(-3, 2); ctx.lineTo(-2.5, 11);
  ctx.moveTo(6, 2); ctx.lineTo(5.5, 11);
  ctx.moveTo(8.5, 2); ctx.lineTo(10, 11);
  ctx.stroke();

  // Humped body & neck
  ctx.fillStyle = "#6e4e35";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.1;
  ctx.beginPath();
  ctx.moveTo(-11, -3);
  ctx.quadraticCurveTo(-7, -10.5, 1, -8);
  ctx.quadraticCurveTo(9, -6, 11, 0);
  ctx.quadraticCurveTo(11, 5, 4, 5);
  ctx.lineTo(-7, 4.5);
  ctx.quadraticCurveTo(-11.5, 3, -11, -3);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Iconic bulbous moose head & throat bell
  ctx.fillStyle = "#7d5b3f";
  ctx.beginPath();
  ctx.moveTo(-9, -6);
  ctx.lineTo(-19, -3.5);
  ctx.quadraticCurveTo(-21, -0.5, -17.5, 1);
  ctx.lineTo(-12.5, 0.5);
  ctx.quadraticCurveTo(-12, 3.8, -10.2, 4.2); // throat bell
  ctx.lineTo(-8, 0);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Tiny blue-and-yellow Swedish scarf fluttering!
  if (withScarf) {
    ctx.fillStyle = "#2b6eb5";
    ctx.fillRect(-11.2, -3.5, 4.2, 5.2);
    ctx.fillStyle = "#f2cc38";
    ctx.fillRect(-11.2, -1.6, 4.2, 1.5);
    ctx.strokeStyle = "#2b6eb5";
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.moveTo(-7.5, 0.5);
    ctx.quadraticCurveTo(-3, 3.5, -1, 1.2);
    ctx.stroke();
  }

  // Broad palmate antlers (signature Swedish moose crown!)
  ctx.fillStyle = "#e6d2a2";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 0.85;
  for (const [dx, dy, flip] of [[-11, -7.5, -1], [-8.5, -8, 1]]) {
    ctx.beginPath();
    ctx.moveTo(dx, dy);
    ctx.quadraticCurveTo(dx + flip * 6, dy - 4, dx + flip * 8, dy - 10);
    ctx.lineTo(dx + flip * 4.5, dy - 8.5);
    ctx.lineTo(dx + flip * 5.2, dy - 12.2);
    ctx.lineTo(dx + flip * 2, dy - 9.2);
    ctx.lineTo(dx + flip * 1.2, dy - 12.5);
    ctx.quadraticCurveTo(dx - flip * 1, dy - 6, dx, dy);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }

  // Expressive eye
  ctx.fillStyle = "#fff5d6";
  ctx.beginPath();
  ctx.arc(-13.8, -3.8, 1.05, 0, TAU);
  ctx.fill();
  ctx.fillStyle = "#18100a";
  ctx.beginPath();
  ctx.arc(-14.1, -3.8, 0.55, 0, TAU);
  ctx.fill();

  ctx.restore();
}

// --- 5. Mossy Forest Troll & Excalibur Allen Key (Småland) -------------------------------------------------------

function drawTrollAndAllenKey(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  // Lush moss mound
  drawMossRock(ctx, 0, 8, 22, 9);

  // Grumpy mossy troll body peeking up
  ctx.fillStyle = "#5c7a48";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.05;
  ctx.beginPath();
  ctx.arc(-6, 1, 7.2, Math.PI, 0);
  ctx.lineTo(1.2, 6);
  ctx.lineTo(-13.2, 6);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Wild mossy hair tufts on troll's head
  ctx.fillStyle = "#87b552";
  for (const [hx, hy, r] of [[-10, -5, 3.2], [-6, -7.2, 3.8], [-2, -5.2, 3.1]]) {
    ctx.beginPath();
    ctx.arc(hx, hy, r, 0, TAU);
    ctx.fill();
  }
  // Big bulbous Nordic troll nose & eyes
  ctx.fillStyle = "#c9a87c";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 0.8;
  ctx.beginPath();
  ctx.ellipse(-6, 1, 2.8, 3.5, 0, 0, TAU);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = "#ffe88a";
  ctx.beginPath();
  ctx.arc(-8.8, -1.8, 1.1, 0, TAU);
  ctx.arc(-3.2, -1.8, 1.1, 0, TAU);
  ctx.fill();

  // Giant silver IKEA Allen Key (Insexnyckel) planted in the mossy stone like Excalibur!
  ctx.strokeStyle = INK;
  ctx.lineWidth = 4.2;
  ctx.beginPath();
  ctx.moveTo(10, 6);
  ctx.lineTo(10, -10);
  ctx.lineTo(18, -10);
  ctx.stroke();
  ctx.strokeStyle = "#d5dde8";
  ctx.lineWidth = 2.3;
  ctx.stroke();
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 0.7;
  ctx.beginPath();
  ctx.moveTo(9.4, 5);
  ctx.lineTo(9.4, -10.4);
  ctx.lineTo(17.5, -10.4);
  ctx.stroke();

  ctx.restore();
}

// --- 6. German Heath Lindwurm Dragon with Bierkrug & Giant Pretzel -----------------------------------------------

function drawGermanDragon(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  drawMossRock(ctx, 2, 10, 26, 8);

  // Coiled mossy Lindwurm tail
  ctx.strokeStyle = INK;
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(-4, 5);
  ctx.bezierCurveTo(-18, 9, -27, 2, -23, -5);
  ctx.bezierCurveTo(-20, -9, -15, -5, -18, 0);
  ctx.stroke();
  ctx.strokeStyle = "#6e8a4a";
  ctx.lineWidth = 3.2;
  ctx.stroke();

  // Stout Lindwurm body & wing
  ctx.fillStyle = "#7a9450";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.15;
  ctx.beginPath();
  ctx.ellipse(-2, 1, 10, 7.5, -0.15, 0, TAU);
  ctx.fill();
  ctx.stroke();

  // Small fierce wing
  ctx.fillStyle = "#9c7c48";
  ctx.beginPath();
  ctx.moveTo(-6, -4);
  ctx.quadraticCurveTo(-18, -19, -24, -10);
  ctx.quadraticCurveTo(-16, -6, -15, -1);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Neck & head facing right toward Bierkrug
  ctx.fillStyle = "#85a358";
  ctx.beginPath();
  ctx.moveTo(2, -5);
  ctx.quadraticCurveTo(6, -15, 13, -12);
  ctx.lineTo(14, -7);
  ctx.lineTo(5, -2);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  // Cheeky miniature brass Pickelhaube spike helmet on dragon's head!
  ctx.fillStyle = "#363b42";
  ctx.beginPath();
  ctx.arc(7.5, -12.5, 4.2, Math.PI, 0);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = GOLD;
  ctx.beginPath();
  ctx.moveTo(6.3, -16.5);
  ctx.lineTo(7.5, -22);
  ctx.lineTo(8.7, -16.5);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  // Eye
  ctx.fillStyle = "#ffe680";
  ctx.beginPath();
  ctx.arc(10.5, -10.5, 1.1, 0, TAU);
  ctx.fill();

  // Foaming Golden Bierkrug (beer stein) held to the right!
  const bx = 18, by = -4;
  ctx.fillStyle = "#e0a52c";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1;
  ctx.fillRect(bx - 3.6, by, 7.2, 10.5);
  ctx.strokeRect(bx - 3.6, by, 7.2, 10.5);
  // Handle
  ctx.beginPath();
  ctx.arc(bx + 3.8, by + 5.2, 2.8, -Math.PI / 2, Math.PI / 2);
  ctx.stroke();
  // Creamy foam crown
  ctx.fillStyle = "#fff8e8";
  ctx.beginPath();
  ctx.arc(bx - 2, by - 0.5, 2.5, 0, TAU);
  ctx.arc(bx + 0.5, by - 1.5, 2.9, 0, TAU);
  ctx.arc(bx + 2.8, by - 0.3, 2.2, 0, TAU);
  ctx.fill();
  ctx.stroke();

  // Giant golden Brezel (Pretzel) resting on the left moss!
  const px = -14, py = 7.5;
  ctx.strokeStyle = INK;
  ctx.lineWidth = 3.2;
  ctx.beginPath();
  ctx.arc(px, py - 1, 5.2, 0.25 * Math.PI, 0.75 * Math.PI, true);
  ctx.moveTo(px - 3.8, py + 2.8);
  ctx.lineTo(px + 3.8, py - 2.2);
  ctx.moveTo(px + 3.8, py + 2.8);
  ctx.lineTo(px - 3.8, py - 2.2);
  ctx.stroke();
  ctx.strokeStyle = "#cf8438";
  ctx.lineWidth = 1.9;
  ctx.stroke();

  ctx.restore();
}

// --- 7. Autobahn ∞ Sign & Mossy Turret (Ostholstein) -------------------------------------------------------------

function drawAutobahnTower(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  drawMossRock(ctx, 0, 5, 15, 5);

  // Classic German "No Speed Limit" sign (white disk with 5 black diagonal bars)
  ctx.strokeStyle = "#c8c2b2";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.moveTo(-6, 5); ctx.lineTo(-6, -4);
  ctx.stroke();

  ctx.fillStyle = "#f2eee2";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.arc(-6, -8.5, 6.2, 0, TAU);
  ctx.fill();
  ctx.stroke();
  ctx.strokeStyle = "#1c1c20";
  ctx.lineWidth = 0.8;
  for (let k = -2; k <= 2; k++) {
    ctx.beginPath();
    ctx.moveTo(-9 + k * 0.9, -5.5 + k * 0.9);
    ctx.lineTo(-3 + k * 0.9, -11.5 + k * 0.9);
    ctx.stroke();
  }

  // Two tiny orange-white Baustelle traffic cones!
  for (const cx of [5, 11.5]) {
    ctx.fillStyle = "#e85d2a";
    ctx.strokeStyle = INK;
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    ctx.moveTo(cx - 2.6, 5);
    ctx.lineTo(cx, -2.5);
    ctx.lineTo(cx + 2.6, 5);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(cx - 1.3, 0.8, 2.6, 1.4);
  }
  ctx.restore();
}

// --- 8. Reserved Beach Towel (Mecklenburg / Rügen) ---------------------------------------------------------------

function drawReservedTowel(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  drawMossRock(ctx, 0, 5, 16, 5);

  // Unrolled black-red-gold striped beach towel pinned by mossy rocks!
  ctx.save();
  ctx.rotate(-0.14);
  const tw = 16, th = 9;
  ctx.fillStyle = "#222024";
  ctx.fillRect(-tw / 2, -th / 2, tw, th / 3);
  ctx.fillStyle = "#c9382e";
  ctx.fillRect(-tw / 2, -th / 2 + th / 3, tw, th / 3);
  ctx.fillStyle = "#e8bc38";
  ctx.fillRect(-tw / 2, -th / 2 + (2 * th) / 3, tw, th / 3);
  ctx.strokeStyle = INK;
  ctx.lineWidth = 0.9;
  ctx.strokeRect(-tw / 2, -th / 2, tw, th);
  ctx.restore();
  ctx.restore();
}

// --- 9. Kattegat Sea Serpent (1539 Carta Marina homage!) ---------------------------------------------------------

function drawSeaSerpent(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  // Engraved water ripples
  ctx.strokeStyle = "rgba(185, 215, 232, 0.35)";
  ctx.lineWidth = 0.85;
  for (const [rx, ry, rw] of [[-12, 6, 10], [2, 7.5, 11], [15, 6, 9]]) {
    ctx.beginPath();
    ctx.ellipse(rx, ry, rw, 2.2, 0, 0, TAU);
    ctx.stroke();
  }

  // Three undulating serpent arches emerging from the sea
  const arch = (ax, ay, r, h) => {
    ctx.fillStyle = "#4d8a7e";
    ctx.strokeStyle = INK;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(ax, ay, r, Math.PI, 0);
    ctx.lineTo(ax + r - h, ay);
    ctx.arc(ax, ay, Math.max(1, r - h), 0, Math.PI, true);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  };
  arch(15, 5.5, 6, 2.8);
  arch(2, 6.5, 7.8, 3.4);

  // Rising horned serpent head & neck on the left
  ctx.fillStyle = "#5ba08f";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1.05;
  ctx.beginPath();
  ctx.moveTo(-8, 6);
  ctx.quadraticCurveTo(-13, -7, -19, -8);
  ctx.lineTo(-24, -5);
  ctx.lineTo(-18, -3);
  ctx.quadraticCurveTo(-14, -1, -13, 6);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Golden fin crest + eye + tiny water spray
  ctx.fillStyle = GOLD;
  ctx.beginPath();
  ctx.moveTo(-16, -8); ctx.lineTo(-14, -13); ctx.lineTo(-12.5, -6);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = "#ffe98a";
  ctx.beginPath();
  ctx.arc(-18.5, -6, 0.9, 0, TAU);
  ctx.fill();
  ctx.strokeStyle = "#d6483a";
  ctx.lineWidth = 0.8;
  ctx.beginPath();
  ctx.moveTo(-24, -4.8); ctx.lineTo(-27.5, -4);
  ctx.stroke();

  ctx.restore();
}

// --- 10. Spouting Baltic Whale / Leviathan & Skagerrak Compass Rose ----------------------------------------------

function drawBalticLeviathan(ctx, x, y, sc = 1) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  ctx.strokeStyle = "rgba(185, 215, 232, 0.35)";
  ctx.lineWidth = 0.85;
  ctx.beginPath();
  ctx.ellipse(0, 5.5, 16, 2.6, 0, 0, TAU);
  ctx.stroke();

  // Whale back & tail fluke
  ctx.fillStyle = "#4c6c85";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(-12, 4.5);
  ctx.quadraticCurveTo(-7, -7, 4, -2);
  ctx.quadraticCurveTo(10, 1, 13, -4);
  ctx.lineTo(17, -7);
  ctx.lineTo(14.5, -1);
  ctx.lineTo(18, 1);
  ctx.lineTo(12, 3);
  ctx.lineTo(-12, 4.5);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();

  // Twin water spouts!
  ctx.strokeStyle = "rgba(220, 240, 255, 0.72)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(-5, -4); ctx.quadraticCurveTo(-8, -13, -12, -11);
  ctx.moveTo(-4, -4); ctx.quadraticCurveTo(-2, -13, 2, -11);
  ctx.stroke();
  ctx.restore();
}

function drawCompassRose(ctx, x, y, r = 18) {
  ctx.save();
  ctx.translate(x, y);
  ctx.strokeStyle = "rgba(236, 208, 142, 0.34)";
  ctx.lineWidth = 0.7;
  ctx.beginPath();
  ctx.arc(0, 0, r * 0.65, 0, TAU);
  ctx.stroke();
  for (let k = 0; k < 8; k++) {
    const a = (k * Math.PI) / 4;
    const len = k % 2 === 0 ? r : r * 0.62;
    const w = k % 2 === 0 ? r * 0.17 : r * 0.11;
    ctx.save();
    ctx.rotate(a);
    ctx.fillStyle = "rgba(236, 208, 142, 0.45)";
    ctx.beginPath();
    ctx.moveTo(0, -len); ctx.lineTo(w, 0); ctx.lineTo(0, 0); ctx.closePath();
    ctx.fill();
    ctx.fillStyle = "rgba(130, 96, 36, 0.45)";
    ctx.beginPath();
    ctx.moveTo(0, -len); ctx.lineTo(-w, 0); ctx.lineTo(0, 0); ctx.closePath();
    ctx.fill();
    ctx.restore();
  }
  ctx.fillStyle = "rgba(236, 208, 142, 0.55)";
  ctx.font = `700 ${(r * 0.34).toFixed(1)}px ${LABEL_FONT}`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("N", 0, -r * 1.18);
  ctx.restore();
}

// --- Shared helpers: mossy boulder & antique engraved banner -----------------------------------------------------

function drawMossRock(ctx, x, y, rx, ry) {
  ctx.fillStyle = "#3a4538";
  ctx.strokeStyle = INK;
  ctx.lineWidth = 0.9;
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry, 0, Math.PI, 0);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  // Lush green moss draping over the top of the stone
  ctx.fillStyle = "#6b9445";
  ctx.beginPath();
  ctx.ellipse(x - rx * 0.15, y - ry * 0.45, rx * 0.78, ry * 0.48, -0.06, Math.PI, 0);
  ctx.fill();
  ctx.fillStyle = "#9ac462";
  ctx.beginPath();
  ctx.ellipse(x - rx * 0.25, y - ry * 0.65, rx * 0.42, ry * 0.26, -0.08, Math.PI, 0);
  ctx.fill();
}

function drawCartouche(ctx, x, y, title, sub, Rpx, s, scale = 1) {
  const a = smoothstep(2.4, 5.2, Rpx);
  if (a < 0.05) return;
  const subA = smoothstep(3.5, 7.5, Rpx);
  ctx.save();
  ctx.translate(x, y);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";

  const tSize = Math.min(10.5, 6.2 * scale);
  ctx.font = `700 ${tSize.toFixed(1)}px ${LABEL_FONT}`;
  ctx.lineWidth = Math.max(1.4 / s, tSize * 0.22);
  ctx.strokeStyle = `rgba(10, 14, 18, ${(0.82 * a).toFixed(2)})`;
  ctx.fillStyle = `rgba(236, 208, 142, ${(0.86 * a).toFixed(2)})`;
  ctx.strokeText(title, 0, 0);
  ctx.fillText(title, 0, 0);

  if (sub && subA > 0.05) {
    const sSize = Math.min(7.2, 4.3 * scale);
    ctx.font = `italic ${sSize.toFixed(1)}px ${LABEL_FONT}`;
    ctx.lineWidth = Math.max(1.1 / s, sSize * 0.24);
    ctx.strokeStyle = `rgba(10, 14, 18, ${(0.8 * subA).toFixed(2)})`;
    ctx.fillStyle = `rgba(218, 206, 178, ${(0.82 * subA).toFixed(2)})`;
    ctx.strokeText(sub, 0, tSize * 0.95);
    ctx.fillText(sub, 0, tSize * 0.95);
  }
  ctx.restore();
}
