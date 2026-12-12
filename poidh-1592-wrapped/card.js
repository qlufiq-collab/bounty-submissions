"use strict";
// Draws the shareable summary card on a canvas (1200x675 for X, 1080x1080 for Farcaster).
(function (root) {
  const FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif';
  const fmtEth = (v) => (v === 0 ? "0" : v >= 1 ? v.toFixed(2) : v >= 0.001 ? String(+v.toFixed(4)) : v.toPrecision(2));

  function fit(ctx, text, max, size, weight) {
    let s = size;
    do { ctx.font = `${weight} ${s}px ${FONT}`; s -= 2; } while (ctx.measureText(text).width > max && s > 14);
    let t = text;
    while (ctx.measureText(t).width > max && t.length > 2) t = t.slice(0, -2) + "…";
    return t;
  }

  function tile(ctx, x, y, w, h, value, label, colour) {
    ctx.fillStyle = "rgba(255,255,255,0.08)";
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, 18);
    ctx.fill();
    ctx.fillStyle = colour;
    ctx.fillText(fit(ctx, value, w - 36, Math.round(h * 0.46), 900), x + 18, y + h * 0.56);
    ctx.fillStyle = "#c6caf0";
    ctx.fillText(fit(ctx, label, w - 36, Math.round(h * 0.17), 500), x + 18, y + h * 0.83);
  }

  function draw(canvas, name, s, image, size) {
    const square = size === "square";
    canvas.width = square ? 1080 : 1200;
    canvas.height = square ? 1080 : 675;
    canvas.classList.toggle("square", square);
    const W = canvas.width, H = canvas.height;
    const ctx = canvas.getContext("2d");
    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, "#2b2a7a");
    bg.addColorStop(0.55, "#141844");
    bg.addColorStop(1, "#4a1538");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);
    ctx.textBaseline = "alphabetic";

    ctx.fillStyle = "#ff5d62";
    ctx.font = `900 34px ${FONT}`;
    ctx.fillText("poidh Wrapped 2026", 56, 76);
    ctx.fillStyle = "#ffffff";
    const nameWidth = image && !square ? 700 : W - 112;
    ctx.fillText(fit(ctx, name, nameWidth, square ? 76 : 64, 900), 56, square ? 176 : 156);
    ctx.fillStyle = "#ffd166";
    ctx.fillText(fit(ctx, s.persona[0] + " · " + s.persona[1], nameWidth, 28, 700), 56, square ? 230 : 204);

    const stats = [
      [String(s.created.length), "bounties posted", "#62c8ff"],
      [String(s.funded.length), "bounties funded", "#62c8ff"],
      [String(s.claims.length), "claims sent", "#ffffff"],
      [String(s.won.length), "claims won", "#4ee6a8"],
      [fmtEth(s.contributed), "ETH put in", "#ff9da0"],
      [fmtEth(s.earned), "ETH in pots won", "#4ee6a8"],
    ];
    const cols = square ? 2 : 3;
    const area = square ? { x: 56, y: 262, w: W - 112, h: image ? 400 : 660 } : { x: 56, y: 236, w: image ? 720 : W - 112, h: 336 };
    const rows = Math.ceil(stats.length / cols), gap = 16;
    const tw = (area.w - gap * (cols - 1)) / cols, th = (area.h - gap * (rows - 1)) / rows;
    stats.forEach((t, i) => tile(ctx, area.x + (i % cols) * (tw + gap), area.y + Math.floor(i / cols) * (th + gap), tw, th, ...t));

    if (image) {
      const box = square ? { x: 56, y: 684, w: W - 112, h: 290 } : { x: 808, y: 56, w: 336, h: 516 };
      const put = (k) => ctx.drawImage(image, box.x + (box.w - image.naturalWidth * k) / 2, box.y + (box.h - image.naturalHeight * k) / 2, image.naturalWidth * k, image.naturalHeight * k);
      const rx = box.w / image.naturalWidth, ry = box.h / image.naturalHeight;
      ctx.save();
      ctx.beginPath();
      ctx.roundRect(box.x, box.y, box.w, box.h, 22);
      ctx.clip();
      ctx.globalAlpha = 0.3;
      put(Math.max(rx, ry)); // dim full-bleed backdrop
      ctx.globalAlpha = 1;
      put(Math.min(rx, ry)); // the whole proof, never cropped
      ctx.restore();
    }

    ctx.fillStyle = "#c6caf0";
    ctx.font = `600 22px ${FONT}`;
    const extra = [s.busiestName && "busiest month " + s.busiestName, s.favourite && "into " + s.favourite.toLowerCase()].filter(Boolean).join(" · ");
    ctx.fillText(fit(ctx, extra || "pics or it didn't happen", W - 112, 24, 600), 56, H - 62);
    ctx.fillStyle = "#8f95c8";
    ctx.font = `500 19px ${FONT}`;
    ctx.fillText("poidh.xyz · qlufiq-collab.github.io/bounty-submissions/poidh-1592-wrapped", 56, H - 28);
  }

  root.Card = { draw, fmtEth };
})(self);
