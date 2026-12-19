/* Charts for the poidh wallet-stack December update. No dependencies. Reads data/summary.json (written by tools/analyze.py). */
(function () {
  "use strict";
  var root = document.documentElement;
  root.classList.add("js");
  var NS = "http://www.w3.org/2000/svg";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var C = { teal: "#2dd4bf", amber: "#f5b04c", violet: "#b69cff", blue: "#7fa2ff", grid: "#1d2b4d", axis: "#263659", text: "#a3b3d1", red: "#ff8a80" };
  var MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var pct = function (x, d) { return (x * 100).toFixed(d == null ? 0 : d) + "%"; };
  var mlabel = function (m) { return MN[parseInt(m.slice(5), 10) - 1]; };

  function el(name, attrs, parent, text) {
    var e = document.createElementNS(NS, name);
    for (var k in attrs) if (attrs.hasOwnProperty(k)) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  /* generic chart host: redraws on resize, owns one tooltip */
  function host(id, draw) {
    var box = document.getElementById(id);
    if (!box) return null;
    var tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("role", "status");
    var api = {
      box: box,
      show: function (html, x, y) {
        tip.innerHTML = html; tip.classList.add("on");
        var w = tip.offsetWidth, W = box.clientWidth;
        tip.style.left = Math.max(0, Math.min(W - w, x - w / 2)) + "px";
        tip.style.top = Math.max(0, y - tip.offsetHeight - 10) + "px";
      },
      hide: function () { tip.classList.remove("on"); },
      redraw: function () {
        box.querySelectorAll("svg").forEach(function (n) { n.remove(); });
        box.appendChild(tip);
        draw(api, Math.max(280, box.clientWidth));
      }
    };
    var t;
    if (window.ResizeObserver) new ResizeObserver(function () { clearTimeout(t); t = setTimeout(api.redraw, 60); }).observe(box);
    window.addEventListener("resize", function () { clearTimeout(t); t = setTimeout(api.redraw, 60); });
    api.redraw();
    return api;
  }

  function frame(api, W, H, m, yTicks, yFmt, ymax) {
    ymax = ymax || 1;
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "img", "aria-label": api.box.getAttribute("data-label") || "chart" });
    api.box.insertBefore(svg, api.box.firstChild);
    var iw = W - m.l - m.r, ih = H - m.t - m.b;
    yTicks.forEach(function (v) {
      var y = m.t + ih * (1 - v / ymax);
      el("line", { x1: m.l, x2: W - m.r, y1: y, y2: y, class: "grid" }, svg);
      el("text", { x: m.l - 8, y: y + 4, "text-anchor": "end" }, svg, yFmt(v));
    });
    el("line", { x1: m.l, x2: W - m.r, y1: m.t + ih, y2: m.t + ih, class: "axis" }, svg);
    return { svg: svg, iw: iw, ih: ih, X: function (i, n) { return m.l + iw * (i + 0.5) / n; }, Y: function (v) { return m.t + ih * (1 - Math.min(v, ymax) / ymax); }, m: m };
  }

  function bandHits(g, n, H, label, tipFn, api) {
    for (var i = 0; i < n; i++) (function (i) {
      var x0 = g.m.l + g.iw * i / n;
      var r = el("rect", { x: x0, y: g.m.t, width: g.iw / n, height: g.ih, class: "hit", tabindex: 0, role: "img", "aria-label": label(i) }, g.svg);
      var go = function () { api.show(tipFn(i), g.X(i, n), g.m.t + 24); };
      r.addEventListener("pointerenter", go); r.addEventListener("pointermove", go); r.addEventListener("focus", go);
      r.addEventListener("pointerleave", api.hide); r.addEventListener("blur", api.hide);
    })(i);
  }

  function line(g, pts, color, opts) {
    opts = opts || {};
    var d = pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join("");
    el("path", { d: d, fill: "none", stroke: color, "stroke-width": opts.w || 2.5, "stroke-linejoin": "round", "stroke-linecap": "round", "stroke-dasharray": opts.dash || "" }, g.svg);
    if (opts.dots !== false) pts.forEach(function (p) { el("circle", { cx: p[0], cy: p[1], r: opts.r || 3.6, fill: opts.hollow ? "#081020" : color, stroke: color, "stroke-width": 2 }, g.svg); });
  }

  function xlabels(g, labels, H) {
    var skip = labels.length > 9 && g.iw / labels.length < 34 ? 2 : 1;
    labels.forEach(function (t, i) { if (i % skip === 0) el("text", { x: g.X(i, labels.length), y: H - 8, "text-anchor": "middle" }, g.svg, t); });
  }

  fetch("data/summary.json").then(function (r) { return r.json(); }).then(function (S) {
    var M = S.monthly, V = M.filter(function (m) { return m.in_window; });

    /* 1. estimate with interval */
    var mode = "claims";
    var c1 = host("chart-est", function (api, W) {
      var H = Math.round(Math.min(380, Math.max(260, W * 0.55))), g = frame(api, W, H, { l: 44, r: 12, t: 12, b: 30 }, [0, .2, .4, .6, .8, 1], function (v) { return pct(v); });
      var n = V.length, w = mode === "wallets";
      var est = function (m) { return w ? m.wallet_est : m.est; }, lo = function (m) { return w ? m.wallet_lo : m.lo; }, hi = function (m) { return w ? m.wallet_hi : m.hi; }, cs = function (m) { return w ? m.wallet_consumer_share : m.consumer_share; };
      var top = V.map(function (m, i) { return [g.X(i, n), g.Y(hi(m))]; }), bot = V.map(function (m, i) { return [g.X(i, n), g.Y(lo(m))]; }).reverse();
      el("path", { d: "M" + top.concat(bot).map(function (p) { return p[0].toFixed(1) + " " + p[1].toFixed(1); }).join("L") + "Z", fill: "rgba(45,212,191,.16)", stroke: "none" }, g.svg);
      line(g, V.map(function (m, i) { return [g.X(i, n), g.Y(cs(m))]; }), C.amber, { w: 2, dash: "6 5", r: 3 });
      if (!w) line(g, V.map(function (m, i) { return [g.X(i, n), g.Y(m.floor_selfdeclared)]; }), C.violet, { w: 2, r: 3, hollow: true });
      line(g, V.map(function (m, i) { return [g.X(i, n), g.Y(est(m))]; }), C.teal, { w: 3 });
      xlabels(g, V.map(function (m) { return mlabel(m.month) + (m.month === "2026-12" ? "*" : ""); }), H);
      bandHits(g, n, H, function (i) { return mlabel(V[i].month) + ": estimate " + pct(est(V[i])); }, function (i) {
        var m = V[i];
        return "<b>" + mlabel(m.month) + " 2026</b>" + (m.month === "2026-12" ? " (1-19 Dec)" : "") + "<br>agent estimate <b>" + pct(est(m)) + "</b> (" + pct(lo(m)) + "-" + pct(hi(m)) + ")<br>consumer-wallet share " + pct(cs(m), 1) +
          (w ? "<br>unit: active wallets (" + m.wallets + ")" : "<br>self-declared floor " + pct(m.floor_selfdeclared, 1) + "<br>claims " + m.claims);
      }, api);
    });
    document.querySelectorAll("[data-mode]").forEach(function (b) {
      b.addEventListener("click", function () {
        mode = b.getAttribute("data-mode");
        document.querySelectorAll("[data-mode]").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        var k = document.getElementById("floor-key"); if (k) k.hidden = mode === "wallets";
        c1.redraw();
      });
    });

    /* 2. stack mix by month */
    var CL = [["eoa", "Plain key (EOA)", C.blue], ["consumer", "Consumer smart wallet", C.amber], ["relayed", "Relayed / sponsored", C.teal], ["other", "Other 7702 / contract", C.violet]];
    host("chart-mix", function (api, W) {
      var H = Math.round(Math.min(380, Math.max(260, W * 0.55))), g = frame(api, W, H, { l: 44, r: 12, t: 12, b: 30 }, [0, .25, .5, .75, 1], function (v) { return pct(v); });
      var n = M.length, bw = Math.min(46, g.iw / n * 0.7);
      M.forEach(function (m, i) {
        var tot = m.claims, vals = { eoa: m.classes.eoa, consumer: m.classes.consumer, relayed: m.classes.relayed, other: m.classes["7702-other"] + m.classes.contract + m.classes.unknown }, acc = 0;
        CL.forEach(function (c) {
          var v = vals[c[0]] / tot, y0 = g.Y(acc + v), h = g.Y(acc) - y0; acc += v;
          el("rect", { x: g.X(i, n) - bw / 2, y: y0, width: bw, height: Math.max(0, h), fill: c[2], opacity: m.month >= "2026-07" ? 1 : 0.55 }, g.svg);
        });
      });
      xlabels(g, M.map(function (m) { return mlabel(m.month) + (m.month === "2026-12" ? "*" : ""); }), H);
      bandHits(g, n, H, function (i) { return mlabel(M[i].month) + " stack mix"; }, function (i) {
        var m = M[i], k = m.classes;
        return "<b>" + mlabel(m.month) + " 2026</b> (" + m.claims + " claims)<br>plain key " + pct(k.eoa / m.claims, 1) + "<br>consumer " + pct(k.consumer / m.claims, 1) + "<br>relayed " + pct(k.relayed / m.claims, 1) + "<br>other " + pct((k["7702-other"] + k.contract + k.unknown) / m.claims, 1);
      }, api);
    });

    /* 3. weekly consumer share */
    host("chart-weekly", function (api, W) {
      var Wk = S.weekly, H = Math.round(Math.min(300, Math.max(220, W * 0.45))), g = frame(api, W, H, { l: 44, r: 12, t: 12, b: 30 }, [0, .1, .2, .3], function (v) { return pct(v); }, 0.3);
      var n = Wk.length, bw = Math.min(54, g.iw / n * 0.7);
      var defs = el("defs", {}, g.svg), pat = el("pattern", { id: "hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
      el("rect", { width: 6, height: 6, fill: "#3a2c0f" }, pat); el("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: C.amber, "stroke-width": 3 }, pat);
      Wk.forEach(function (w, i) {
        var y = g.Y(w.consumer_share), h = g.Y(0) - y;
        el("rect", { x: g.X(i, n) - bw / 2, y: y, width: bw, height: h, fill: w.partial ? "url(#hatch)" : C.amber, stroke: C.amber, "stroke-width": w.partial ? 1.5 : 0, rx: 3 }, g.svg);
        el("text", { x: g.X(i, n), y: y - 6, "text-anchor": "middle" }, g.svg, pct(w.consumer_share, 1));
      });
      xlabels(g, Wk.map(function (w) { var d = new Date(w.week + "T00:00:00Z"); return d.getUTCDate() + " " + MN[d.getUTCMonth()]; }), H);
      bandHits(g, n, H, function (i) { return "week of " + Wk[i].week; }, function (i) { var w = Wk[i]; return "<b>Week of " + w.week + "</b>" + (w.partial ? " (to 19 Dec)" : "") + "<br>" + w.claims + " claims<br>consumer-wallet share " + pct(w.consumer_share, 1); }, api);
    });

    /* 4. cohort stability */
    host("chart-cohort", function (api, W) {
      var A = S.human_cohort_stability, B = S.newer_wallets, H = Math.round(Math.min(340, Math.max(240, W * 0.5))), g = frame(api, W, H, { l: 44, r: 12, t: 12, b: 30 }, [0, .1, .2, .3, .4, .5], function (v) { return pct(v); }, 0.5);
      var n = A.length, h = S.calibration.h_human;
      el("line", { x1: g.m.l, x2: g.m.l + g.iw, y1: g.Y(h), y2: g.Y(h), stroke: C.teal, "stroke-dasharray": "3 5", "stroke-width": 1.5 }, g.svg);
      el("text", { x: g.m.l + g.iw, y: g.Y(h) - 6, "text-anchor": "end", fill: C.teal }, g.svg, "calibration level " + pct(h, 1));
      line(g, B.map(function (m, i) { return [g.X(i, n), g.Y(m.consumer_share)]; }), C.red, { w: 2.5 });
      line(g, A.map(function (m, i) { return [g.X(i, n), g.Y(m.consumer_share)]; }), C.blue, { w: 3 });
      xlabels(g, A.map(function (m) { return mlabel(m.month) + (m.month === "2026-12" ? "*" : ""); }), H);
      bandHits(g, n, H, function (i) { return mlabel(A[i].month) + " cohorts"; }, function (i) {
        return "<b>" + mlabel(A[i].month) + " 2026</b><br>wallets active before July: <b>" + pct(A[i].consumer_share, 1) + "</b> consumer (" + A[i].claims + " claims, " + A[i].wallets + " wallets)<br>wallets that appeared after: <b>" + pct(B[i].consumer_share, 1) + "</b> (" + B[i].claims + " claims, " + B[i].wallets + " wallets)";
      }, api);
    });

    /* 5. keywords vs wallets */
    host("chart-kw", function (api, W) {
      var H = Math.round(Math.min(360, Math.max(250, W * 0.52))), g = frame(api, W, H, { l: 44, r: 12, t: 12, b: 30 }, [0, .2, .4, .6, .8], function (v) { return pct(v); }, 0.8);
      var n = M.length, idx = function (m) { return M.indexOf(m); };
      line(g, M.map(function (m, i) { return [g.X(i, n), g.Y(m.kw_broad)]; }), C.amber, { w: 2.5 });
      line(g, M.map(function (m, i) { return [g.X(i, n), g.Y(m.kw_strict)]; }), C.violet, { w: 2.5, dash: "6 5", r: 3 });
      line(g, V.map(function (m) { return [g.X(idx(m), n), g.Y(m.est)]; }), C.teal, { w: 3 });
      xlabels(g, M.map(function (m) { return mlabel(m.month) + (m.month === "2026-12" ? "*" : ""); }), H);
      bandHits(g, n, H, function (i) { return mlabel(M[i].month) + " keywords vs wallets"; }, function (i) {
        var m = M[i];
        return "<b>" + mlabel(m.month) + " 2026</b><br>claims mentioning agent words: <b>" + pct(m.kw_broad, 1) + "</b><br>first-person disclosure wording: " + pct(m.kw_strict, 1) + "<br>wallet-based estimate: " + (m.in_window ? "<b>" + pct(m.est) + "</b>" : "not estimated before July");
      }, api);
    });

    /* count-up on the hero numbers, skipped under reduced motion */
    if (!reduce && "IntersectionObserver" in window) {
      document.querySelectorAll("[data-count]").forEach(function (n) {
        var end = parseFloat(n.getAttribute("data-count")), suf = n.getAttribute("data-suffix") || "", t0 = null;
        var step = function (t) { if (t0 == null) t0 = t; var k = Math.min(1, (t - t0) / 900); n.textContent = Math.round(end * (1 - Math.pow(1 - k, 3))) + suf; if (k < 1) requestAnimationFrame(step); };
        n.textContent = "0" + suf; requestAnimationFrame(step);
      });
    }
  }).catch(function (e) {
    document.querySelectorAll(".chart").forEach(function (b) { b.textContent = "Charts need data/summary.json (" + e + "). The tables below hold the same numbers."; });
  });

  /* reveal on scroll (everything is revealed when the page bottom is reached, so no section can stay hidden) */
  var revealAll = function () { document.querySelectorAll(".reveal:not(.in)").forEach(function (n) { n.classList.add("in"); }); };
  if ("IntersectionObserver" in window && !reduce) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }); }, { threshold: 0.02 });
    document.querySelectorAll(".reveal").forEach(function (n) { io.observe(n); });
    window.addEventListener("scroll", function () { if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 60) revealAll(); }, { passive: true });
  } else revealAll();
})();
