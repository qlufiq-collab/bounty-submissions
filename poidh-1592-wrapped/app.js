"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const anchor = (href, text, cls) => {
    const a = el("a", cls, text);
    a.href = href;
    a.target = "_blank";
    a.rel = "noopener";
    return a;
  };
  const { fmtEth } = Card;
  const SITE = location.origin + location.pathname;
  const GATEWAY = "https://beige-impossible-dragon-883.mypinata.cloud/ipfs/";
  const cache = new Map();
  let current = null, size = "wide", run = 0;

  async function getJson(url) {
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 45000);
    try {
      const r = await fetch(url, { signal: ctl.signal, referrerPolicy: "no-referrer" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      return await r.json();
    } finally {
      clearTimeout(timer);
    }
  }

  // poidh rate limits bursts, so every read is retried a couple of times before giving up.
  async function patient(url) {
    let last;
    for (const wait of [0, 1500, 5000]) {
      if (wait) await new Promise((ok) => setTimeout(ok, wait));
      try { return await getJson(url); } catch (e) { last = e; }
    }
    throw last;
  }

  // Pots of already-decided 2026 bounties ship with the snapshot, so most winners need no extra request.
  let snapshot = null;
  const potsOnFile = () => (snapshot = snapshot || getJson("all2026.json").then((d) => d.pots || {}).catch(() => ({})));

  async function resolve(input) {
    const text = input.trim();
    if (/^0x[0-9a-fA-F]{40}$/.test(text)) return { address: text.toLowerCase(), ens: null };
    if (!/^[^\s/?#]+\.[^\s/?#]+$/.test(text)) throw new Error("That is not a wallet address or ENS name.");
    let data;
    try {
      data = await getJson("https://api.ensideas.com/ens/resolve/" + encodeURIComponent(text.toLowerCase()));
    } catch {
      throw new Error("The name service did not answer. Try the 0x address instead.");
    }
    if (!data || !data.address) throw new Error("No wallet found for " + text + ".");
    return { address: data.address.toLowerCase(), ens: text.toLowerCase() };
  }

  async function pool(items, limit, job) {
    let i = 0;
    await Promise.all(Array.from({ length: Math.min(limit, items.length) }, async () => {
      while (i < items.length) await job(items[i++]);
    }));
  }

  async function load(input, say) {
    const who = await resolve(input);
    if (cache.has(who.address)) return cache.get(who.address);
    say("Reading 2026 from poidh… busy wallets take a few seconds.");
    let account;
    try {
      account = await patient("https://poidh.xyz/account/" + who.address + "/data");
    } catch {
      throw new Error("poidh did not answer (it may be limiting requests). Wait a minute and try again.");
    }
    const { claims } = Stats.select(account);
    const winners = claims.filter((c) => c.claimStatus === "won");
    const pots = new Map(), known = await potsOnFile(), missing = [];
    for (const c of winners) {
      const k = Stats.key(c.bounty);
      if (k in known) pots.set(k, known[k]);
      else missing.push(c);
    }
    let done = 0;
    await pool(missing, 2, async (c) => {
      try {
        const b = await patient("https://poidh.xyz/" + c.bounty.chain + "/bounty/" + Number(c.bounty.bountyId) + "/data");
        pots.set(Stats.key(c.bounty), b.amount);
      } catch { /* shown as "at least" */ }
      say("Adding up winnings " + ++done + "/" + missing.length + "…");
    });
    const s = Stats.compute(account, pots);
    const p = account.profile || {};
    const name = who.ens || p.name || (p.farcasterHandle && "@" + p.farcasterHandle) || (p.twitterHandle && "@" + p.twitterHandle) || who.address.slice(0, 6) + "…" + who.address.slice(-4);
    const result = { address: who.address, name, stats: s, pots };
    cache.set(who.address, result);
    return result;
  }

  // ---------- proof image ----------
  const httpUrl = (u) => {
    if (typeof u !== "string") return null;
    if (u.startsWith("ipfs://")) return GATEWAY + u.slice(7).replace(/^ipfs\//, "");
    return u.startsWith("https://") ? u : null;
  };
  function loadImage(url) {
    return new Promise((ok) => {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.referrerPolicy = "no-referrer";
      img.onload = () => ok(img);
      img.onerror = () => ok(null);
      setTimeout(() => ok(null), 20000);
      img.src = url;
    });
  }
  async function proofImage(claim) {
    let url = httpUrl(claim.proofUri);
    if (!url) return null;
    if (!/\.(png|jpe?g|gif|webp)(\?|$)/i.test(url) && !/format=(jpg|png)/.test(url)) {
      try {
        const r = await fetch(url, { referrerPolicy: "no-referrer" });
        const type = r.headers.get("content-type") || "";
        if (type.includes("json")) url = httpUrl((await r.json()).image);
        else if (!type.startsWith("image/")) return null;
      } catch { return null; }
    }
    return url ? loadImage(url) : null;
  }

  // ---------- views ----------
  function view(name) {
    for (const s of ["home", "status", "wrap", "compare", "all"]) $(s).hidden = s !== name;
  }
  function status(text, failed) {
    view("status");
    $("statusText").textContent = text;
    document.querySelector(".spinner").hidden = !!failed;
    $("back").hidden = !failed;
  }

  const p = (cls, text) => el("p", cls, text);
  function tiles(list) {
    const box = el("div", "tiles");
    for (const [value, label] of list) {
      const t = el("div", "tile");
      t.append(el("b", "", String(value)), el("span", "", label));
      box.append(t);
    }
    return box;
  }
  function bars(months, busiest) {
    const box = el("div", "bars"), max = Math.max(...months, 1);
    months.forEach((v, i) => {
      const col = el("div", i === busiest ? "top" : "");
      col.title = Stats.MONTHS[i] + ": " + v;
      const bar = el("i");
      bar.style.height = Math.round((v / max) * 100) + "px";
      col.append(bar, el("span", "", Stats.MONTHS[i][0]));
      box.append(col);
    });
    return box;
  }
  const plural = (n, word) => n + " " + word + (n === 1 ? "" : "s");

  function slidesFor(r, image) {
    const s = r.stats, out = [];
    const add = (cls, kicker, ...nodes) => out.push([cls, [p("kicker", kicker), ...nodes]]);
    if (!s.total) {
      add("c4", "poidh Wrapped 2026", p("mid", r.name + " has no poidh activity in 2026."), p("", "The year is not over. Pick up an open bounty, or post one and watch people do the thing."), anchor("https://poidh.xyz", "Browse open bounties →"));
      return out;
    }
    add("c5", "poidh Wrapped 2026", p("mid", r.name), p("big", String(s.total)), p("", "poidh moments this year: bounties you were part of and claims you sent."));
    add("c4", "As a bounty maker", p("big", String(s.created.length)), p("mid", "bounties posted"), tiles([[s.funded.length, "bounties funded"], [fmtEth(s.contributed), "ETH put in"], [fmtEth(s.paidOut), "ETH paid out"], [fmtEth(s.inEscrow), "ETH still in open pots"]]));
    if (s.biggestPosted) {
      const b = s.biggestPosted;
      add("c2", "Your biggest ask", p("mid", "“" + b.title + "”"), p("big", fmtEth(Stats.eth(Stats.wei(b.amount)))), p("", "ETH in the pot, on " + b.chain + "."), anchor(Stats.link(b), "Open the bounty →"));
    }
    add("c1", "As a hunter", p("big", String(s.claims.length)), p("mid", s.claims.length === 1 ? "claim sent" : "claims sent"), tiles([[s.won.length, "won"], [s.winRate === null ? "–" : Math.round(s.winRate * 100) + "%", "of decided claims"], [fmtEth(s.earned) + (s.unknownPots ? "+" : ""), "ETH in pots won"], [s.streak, "longest winning streak"]]), ...(s.unknownPots ? [p("", "“+” means " + s.unknownPots + " winning pot could not be read just now.")] : []));
    if (s.biggestWin) {
      const c = s.biggestWin.claim;
      const nodes = [p("mid", "“" + c.bounty.title + "”")];
      if (image) { const img = image.cloneNode(); img.className = "proof"; img.alt = "Your winning proof: " + c.title; nodes.push(img); }
      nodes.push(p("", "Your biggest win: " + fmtEth(Stats.eth(Stats.wei(s.biggestWin.pot))) + " ETH."), anchor(Stats.link(c.bounty), "See it on poidh →"));
      add("c3", "The proof that paid most", ...nodes);
    } else if (image && s.claims.length) {
      const c = s.claims[s.claims.length - 1];
      const img = image.cloneNode();
      img.className = "proof";
      img.alt = "Your latest proof: " + c.title;
      add("c3", "Your latest proof", p("mid", "“" + c.bounty.title + "”"), img, anchor(Stats.link(c.bounty), "See it on poidh →"));
    }
    add("c2", "Your rhythm", p("mid", s.busiestName + " was your busiest month"), bars(s.months, s.busiest), p("", "Favourite kind of bounty: " + (s.favourite || "a bit of everything") + "."), p("", Object.entries(s.chains).map(([c, n]) => c + " " + n).join(" · ")));
    add("c1", "That makes you", p("big word", s.persona[0].replace("The ", "")), p("mid", s.persona[1]), p("", "Your card is ready below. Screenshot it, or download it and post it."));
    return out;
  }

  let slides = [], index = 0;
  function show(i) {
    index = Math.max(0, Math.min(slides.length - 1, i));
    const [cls, nodes] = slides[index];
    $("slide").className = "slide " + cls;
    $("slide").replaceChildren(...nodes);
    [...$("progress").children].forEach((bar, n) => bar.classList.toggle("on", n <= index));
    $("prev").disabled = index === 0;
    $("next").disabled = index === slides.length - 1;
  }

  function row(href, text, meta, won) {
    const li = el("li");
    li.append(anchor(href, text), el("small", won ? "won" : "", meta));
    return li;
  }
  function list(title, rows) {
    const d = el("details");
    d.append(el("summary", "", title + " (" + rows.length + ")"));
    const ul = el("ul", "rows");
    ul.append(...(rows.length ? rows : [el("li", "", "Nothing here in 2026.")]));
    d.append(ul);
    return d;
  }
  const day = (t) => new Date(Number(t) * 1000).toISOString().slice(0, 10);
  const ethOf = (v) => fmtEth(Stats.eth(Stats.wei(v))) + " ETH";
  const stateOf = (b) => (b.isCanceled ? "canceled" : b.status === "completed" ? "paid out" : "open");
  function lists(s, pots) {
    const bountyRow = (b) => row(Stats.link(b), b.title, b.chain + " · " + day(b.createdAt) + " · pot " + ethOf(b.amount) + " · " + stateOf(b));
    const fundedRow = (b) => row(Stats.link(b), b.title, "you put in " + ethOf(b.relationship.contributionAmount) + " · pot " + ethOf(b.amount) + " · " + b.chain + " · " + stateOf(b));
    const claimRow = (c) => {
      const won = c.claimStatus === "won";
      const pot = won && pots.get(Stats.key(c.bounty));
      const li = row(Stats.link(c.bounty), (c.title || "claim #" + c.claimId) + " — on “" + c.bounty.title + "”",
        c.bounty.chain + " · " + day(c.createdAt) + " · claim #" + Number(c.claimId) + " · " + (won ? (pot ? "won, pot " + ethOf(pot) : "won") : c.claimStatus.replace(/_/g, " ")), won);
      const url = httpUrl(c.proofUri);
      if (url) li.lastChild.append(" · ", anchor(url, "proof ↗"));
      return li;
    };
    const full = (title, rows) => { const d = list(title, rows); d.lastChild.classList.add("full"); return d; };
    $("lists").replaceChildren(
      full("Bounties posted", [...s.created].reverse().map(bountyRow)),
      full("Bounties funded", [...s.funded].reverse().map(fundedRow)),
      full("Claims sent", [...s.claims].reverse().map(claimRow)),
      full("Claims won", [...s.won].reverse().map(claimRow)),
    );
  }

  let proof = null;
  function paint() {
    if (!current) return;
    Card.draw($("card"), current.name, current.stats, proof, size);
  }

  function shareLinks(r) {
    const url = SITE + "?w=" + r.address;
    const s = r.stats;
    const text = r.name + "'s poidh Wrapped 2026: " + plural(s.created.length, "bounty").replace("bountys", "bounties") + " posted, " + plural(s.claims.length, "claim") + " sent, " + s.won.length + " won.";
    $("copyLink").onclick = async (e) => {
      try { await navigator.clipboard.writeText(url); e.target.textContent = "Link copied"; }
      catch { history.replaceState(null, "", "?w=" + r.address); e.target.textContent = "Copy it from the address bar"; }
    };
    $("copyLink").textContent = "Copy link";
    $("toX").href = "https://twitter.com/intent/tweet?" + new URLSearchParams({ text, url });
    $("toFc").href = "https://farcaster.xyz/~/compose?text=" + encodeURIComponent(text) + "&embeds[]=" + encodeURIComponent(url);
  }

  async function wrap(input, push) {
    const mine = ++run;
    status("Finding that wallet…");
    let r;
    try {
      r = await load(input, (t) => { if (mine === run) status(t); });
    } catch (e) {
      if (mine === run) status(e.message, true);
      return;
    }
    if (mine !== run) return;
    if (push) history.pushState(null, "", "?w=" + encodeURIComponent(input.trim()));
    current = r;
    proof = null;
    const s = r.stats;
    const render = () => {
      slides = slidesFor(r, proof);
      $("progress").replaceChildren(...slides.map(() => el("i")));
      show(index);
      paint();
    };
    view("wrap");
    index = 0;
    render();
    lists(s, r.pots);
    shareLinks(r);
    window.scrollTo(0, 0);
    const pick = s.biggestWin ? s.biggestWin.claim : s.claims[s.claims.length - 1];
    if (pick) {
      const img = await proofImage(pick);
      if (img && mine === run) { proof = img; render(); }
    }
  }

  const METRICS = [
    ["Bounties posted", (s) => s.created.length],
    ["Bounties funded", (s) => s.funded.length],
    ["ETH put in", (s) => s.contributed, fmtEth],
    ["Claims sent", (s) => s.claims.length],
    ["Claims won", (s) => s.won.length],
    ["Win rate", (s) => (s.winRate === null ? 0 : Math.round(s.winRate * 100)), (v) => v + "%"],
    ["ETH in pots won", (s) => s.earned, fmtEth],
    ["Winning streak", (s) => s.streak],
  ];
  async function versus(a, b, push) {
    const mine = ++run;
    view("compare");
    const out = $("versus");
    out.replaceChildren(p("hint", "Reading both wallets…"));
    let both;
    try {
      both = [await load(a, () => {}), await load(b, () => {})];
    } catch (e) {
      if (mine === run) out.replaceChildren(p("hint", e.message));
      return;
    }
    if (mine !== run) return;
    if (push) history.pushState(null, "", "?" + new URLSearchParams({ compare: 1, a: a.trim(), b: b.trim() }));
    const table = el("table", "versus");
    const head = el("tr");
    head.append(el("th", "", ""), ...both.map((r) => el("th", "", r.name)));
    table.append(head);
    for (const [label, get, show2 = String] of METRICS) {
      const values = both.map((r) => get(r.stats));
      const top = Math.max(...values);
      const tr = el("tr");
      tr.append(el("td", "lead-col", label), ...values.map((v) => el("td", v === top && values[0] !== values[1] ? "best" : "", show2(v))));
      table.append(tr);
    }
    const last = el("tr");
    last.append(el("td", "lead-col", "Type"), ...both.map((r) => el("td", "", r.stats.persona[0])));
    table.append(last);
    out.replaceChildren(table);
  }

  async function all() {
    const mine = ++run;
    view("all");
    const body = $("allBody");
    body.replaceChildren(p("hint", "Loading…"));
    let d;
    try { d = await getJson("all2026.json"); } catch { body.replaceChildren(p("hint", "Could not load the snapshot.")); return; }
    if (mine !== run) return;
    $("allWhen").textContent = "Snapshot taken " + d.taken + " from " + d.scanned + " bounty records. Rebuild it any time with snapshot.py.";
    const stats = el("div", "stats");
    for (const [v, l] of [[d.bounties, "bounties posted"], [d.completed, "paid out"], [d.open, "still open"], [d.claims, "claims on them"], [d.makers, "different makers"], [d.winners, "different winners"], [fmtEth(d.ethPaid), "ETH paid to winners"], [fmtEth(d.ethOpen), "ETH waiting in open pots"]]) {
      const t = el("div", "tile");
      t.append(el("b", "", String(v)), el("span", "", l));
      stats.append(t);
    }
    const month = el("div", "box");
    month.append(el("h3", "", "Bounties per month"), bars(d.months, d.months.indexOf(Math.max(...d.months))));
    const cols = el("div", "cols");
    const block = (title, rows) => {
      const box = el("div");
      const ul = el("ul", "rows");
      ul.append(...rows);
      box.append(el("h3", "", title), ul);
      return box;
    };
    const account = (a) => "https://poidh.xyz/account/" + a;
    cols.append(
      block("Biggest pots", d.biggest.map((b) => row("https://poidh.xyz/" + b.chain + "/bounty/" + b.id, b.title, fmtEth(b.eth) + " ETH"))),
      block("Most claimed", d.crowded.map((b) => row("https://poidh.xyz/" + b.chain + "/bounty/" + b.id, b.title, b.claims + " claims"))),
      block("Top winners", d.topWinners.map((w) => row(account(w.address), w.name, w.wins + " wins · " + fmtEth(w.eth) + " ETH"))),
      block("Most bounties posted", d.topMakers.map((w) => row(account(w.address), w.name, String(w.count)))),
      block("What people asked for", [...d.kinds].sort((a, b) => (a[0] === "Everything else") - (b[0] === "Everything else")).map(([k, n]) => { const li = el("li"); li.append(el("span", "", k), el("small", "", String(n))); return li; })),
      block("By chain", Object.entries(d.chains).map(([k, n]) => { const li = el("li"); li.append(el("span", "", k), el("small", "", n + " bounties")); return li; })),
    );
    body.replaceChildren(stats, month, cols);
  }

  // ---------- events ----------
  function route() {
    const q = new URLSearchParams(location.search);
    run++;
    if (q.get("all")) return all();
    if (q.get("compare")) {
      const a = q.get("a"), b = q.get("b");
      view("compare");
      $("versus").replaceChildren();
      if (a && b) { $("ca").value = a; $("cb").value = b; return versus(a, b); }
      return;
    }
    if (q.get("w")) { $("who").value = q.get("w"); return wrap(q.get("w")); }
    view("home");
  }
  const go = (url) => { history.pushState(null, "", url); route(); window.scrollTo(0, 0); };

  $("form").addEventListener("submit", (e) => { e.preventDefault(); if ($("who").value.trim()) wrap($("who").value, true); });
  $("cform").addEventListener("submit", (e) => { e.preventDefault(); if ($("ca").value.trim() && $("cb").value.trim()) versus($("ca").value, $("cb").value, true); });
  document.querySelectorAll("[data-try]").forEach((b) => b.addEventListener("click", () => { $("who").value = b.dataset.try; wrap(b.dataset.try, true); }));
  document.querySelectorAll("[data-nav]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); go(a.getAttribute("href")); }));
  $("back").addEventListener("click", () => go("./"));
  $("another").addEventListener("click", () => { $("who").value = ""; go("./"); $("who").focus(); });
  $("next").addEventListener("click", () => show(index + 1));
  $("prev").addEventListener("click", () => show(index - 1));
  $("skip").addEventListener("click", () => $("cardBox").scrollIntoView());
  $("story").addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") show(index + 1);
    if (e.key === "ArrowLeft") show(index - 1);
  });
  let downX = null;
  $("slide").addEventListener("pointerdown", (e) => { downX = e.clientX; });
  $("slide").addEventListener("pointerup", (e) => {
    if (downX === null || e.target.closest("a")) return;
    const dx = e.clientX - downX;
    downX = null;
    if (Math.abs(dx) > 40) return show(index + (dx < 0 ? 1 : -1));
    const box = $("slide").getBoundingClientRect();
    show(index + (e.clientX - box.left < box.width / 3 ? -1 : 1));
  });
  document.querySelectorAll("[data-size]").forEach((b) => b.addEventListener("click", () => {
    size = b.dataset.size;
    document.querySelectorAll("[data-size]").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
    paint();
  }));
  const blob = () => new Promise((ok) => $("card").toBlob(ok, "image/png"));
  const fileName = () => "poidh-wrapped-2026-" + current.address.slice(2, 8) + "-" + size + ".png";
  $("download").addEventListener("click", async () => {
    const a = el("a");
    a.href = URL.createObjectURL(await blob());
    a.download = fileName();
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  });
  $("share").hidden = !(navigator.canShare && navigator.canShare({ files: [new File([""], "a.png", { type: "image/png" })] }));
  $("share").addEventListener("click", async () => {
    try { await navigator.share({ files: [new File([await blob()], fileName(), { type: "image/png" })], text: "My poidh Wrapped 2026 " + SITE }); } catch { /* cancelled */ }
  });
  addEventListener("popstate", route);
  route();
})();
