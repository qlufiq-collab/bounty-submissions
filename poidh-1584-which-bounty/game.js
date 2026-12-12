"use strict";
(() => {
  const ALL = window.PROOFS;
  const ROUNDS = 10, SECONDS = 20, DUEL_AT = [3, 6, 9];
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } },
  };

  // Same seed gives the same ten rounds, so friends can compare the daily game.
  function rng(seed) {
    return () => {
      seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const shuffle = (a, r) => {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(r() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };

  // ---- sound (generated, no files) ----
  let audio = null, muted = store.get("wb-muted") === "1";
  function beep(freqs, step = 0.09, type = "triangle") {
    if (muted) return;
    try {
      audio = audio || new AudioContext();
      audio.resume();
      freqs.forEach((f, i) => {
        const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + i * step;
        o.type = type;
        o.frequency.value = f;
        g.gain.setValueAtTime(0.12, t);
        g.gain.exponentialRampToValueAtTime(0.001, t + step * 1.6);
        o.connect(g).connect(audio.destination);
        o.start(t);
        o.stop(t + step * 1.7);
      });
    } catch { /* no audio */ }
  }
  function paintMute() {
    $("mute").textContent = muted ? "Sound off" : "Sound on";
    $("mute").setAttribute("aria-pressed", String(muted));
  }
  $("mute").addEventListener("click", () => {
    muted = !muted;
    store.set("wb-muted", muted ? "1" : "0");
    paintMute();
  });

  // ---- deck ----
  let game = null, raf = 0, deadline = 0;
  const today = () => new Date().toISOString().slice(0, 10);

  function buildGame(daily) {
    const r = rng(daily ? Number(today().replaceAll("-", "")) : (Math.random() * 2 ** 31) | 0);
    const deck = shuffle([...ALL], r);
    const rounds = [];
    for (let i = 0; i < ROUNDS; i++) {
      if (DUEL_AT.includes(i)) {
        const a = deck.shift();
        // second photo must have earned clearly more or less, so the answer is fair
        const k = deck.findIndex((p) => Math.max(p.usd, a.usd) >= 1.5 * Math.min(p.usd, a.usd));
        const b = deck.splice(Math.max(k, 0), 1)[0];
        rounds.push({ type: "duel", pair: shuffle([a, b], r) });
      } else {
        const item = deck.shift();
        const others = shuffle(ALL.filter((p) => p.title !== item.title), r).slice(0, 3);
        rounds.push({ type: "which", item, options: shuffle([item, ...others], r) });
      }
    }
    return { daily, rounds, spares: deck, i: 0, score: 0, streak: 0, best: 0, marks: [], answered: false };
  }

  // ---- screens ----
  function show(name) {
    for (const s of ["home", "play", "end"]) $(s).hidden = s !== name;
    window.scrollTo(0, 0);
  }

  function photo(item, caption) {
    const fig = el("figure", "photo");
    const frame = el("div", "frame");
    const img = el("img");
    img.alt = "Photo submitted as proof for a poidh bounty";
    img.referrerPolicy = "no-referrer";
    img.addEventListener("load", () => frame.classList.add("ready"));
    img.src = item.img;
    frame.append(img);
    fig.append(frame, el("figcaption", "", caption));
    return { fig, img };
  }

  function startRound() {
    cancelAnimationFrame(raf);
    const round = game.rounds[game.i];
    game.answered = false;
    $("reveal").hidden = true;
    $("stage").replaceChildren();
    $("choices").replaceChildren();
    $("dots").replaceChildren(...game.rounds.map((_, k) =>
      el("li", k < game.marks.length ? (game.marks[k] ? "ok" : "no") : k === game.i ? "now" : "")));
    paintScore();

    if (round.type === "which") {
      $("question").textContent = "What was this photo paid for?";
      const { fig, img } = photo(round.item, "proof №" + (game.i + 1));
      // a dead image link must not cost the player a round
      img.addEventListener("error", () => swapDead(round), { once: true });
      $("stage").append(fig);
      round.options.forEach((opt, k) => {
        const b = el("button", "btn choice");
        b.type = "button";
        b.append(el("span", "key", String(k + 1)), document.createTextNode(opt.title));
        b.addEventListener("click", () => answer(k));
        $("choices").append(b);
      });
    } else {
      $("question").textContent = "Which proof earned the bigger bounty?";
      const pair = el("div", "pair");
      round.pair.forEach((item, k) => {
        const b = el("button");
        b.type = "button";
        b.setAttribute("aria-label", "Photo " + (k + 1) + ": " + item.title);
        const { fig, img } = photo(item, item.title);
        img.addEventListener("error", () => swapDead(round, k), { once: true });
        b.append(fig);
        b.addEventListener("click", () => answer(k));
        pair.append(b);
      });
      $("stage").append(pair);
    }
    $("question").focus({ preventScroll: true });
    window.scrollTo(0, 0);
    deadline = performance.now() + SECONDS * 1000;
    tick();
    preload(game.rounds[game.i + 1]);
  }

  function swapDead(round, side) {
    if (!game || game.answered || game.rounds[game.i] !== round || !game.spares.length) return;
    const spare = game.spares.shift();
    if (round.type === "which") {
      const at = round.options.indexOf(round.item);
      round.options[at] = spare;
      round.item = spare;
    } else {
      round.pair[side] = spare;
    }
    startRound();
  }

  function preload(round) {
    if (!round) return;
    for (const item of round.type === "which" ? [round.item] : round.pair) {
      const i = new Image();
      i.referrerPolicy = "no-referrer";
      i.src = item.img;
    }
  }

  function tick() {
    const left = Math.max(0, deadline - performance.now());
    $("bar").style.transform = "scaleX(" + left / (SECONDS * 1000) + ")";
    if (left <= 0) return answer(-1);
    raf = requestAnimationFrame(tick);
  }

  function paintScore() {
    $("score").textContent = game.score;
    $("streak").hidden = game.streak < 2;
    $("streak").textContent = "🔥 " + game.streak;
  }

  function tale(item) {
    const box = el("div", "tale");
    const link = el("a", "", "See the real bounty on poidh →");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener";
    const money = el("p");
    money.append(el("span", "money", "Bounty ≈ $" + item.usd.toFixed(2)),
      document.createTextNode(" · " + item.claims + (item.claims === 1 ? " claim" : " claims") + " · won by " + item.by));
    const more = el("p");
    more.append(link);
    box.append(el("h3", "", item.title), money, el("p", "", item.desc), more);
    return box;
  }

  function answer(k) {
    if (!game || game.answered) return;
    game.answered = true;
    cancelAnimationFrame(raf);
    const round = game.rounds[game.i];
    const left = Math.max(0, deadline - performance.now()) / (SECONDS * 1000);
    const buttons = round.type === "which" ? [...$("choices").children] : [...$("stage").querySelectorAll("button")];
    const correct = round.type === "which"
      ? round.options.indexOf(round.item)
      : round.pair[0].usd > round.pair[1].usd ? 0 : 1;
    const ok = k === correct;
    buttons.forEach((b, n) => {
      b.disabled = true;
      if (n === correct) b.classList.add("right");
      else if (n === k) b.classList.add("wrong");
    });
    game.streak = ok ? game.streak + 1 : 0;
    game.best = Math.max(game.best, game.streak);
    const gained = ok ? 500 + Math.round(500 * left) + 100 * Math.min(game.streak - 1, 5) : 0;
    game.score += gained;
    game.marks.push(ok);
    paintScore();
    $("dots").children[game.i].className = ok ? "ok" : "no";
    if (ok) beep([523, 659, 784]); else beep([220, 165], 0.14, "sawtooth");
    if (navigator.vibrate && !muted) navigator.vibrate(ok ? 30 : [60, 40, 60]);

    $("verdict").className = "verdict " + (ok ? "ok" : "no");
    $("verdict").textContent = ok ? "Claim accepted! +" + gained : k < 0 ? "Time's up" : "Claim rejected";
    const items = round.type === "which" ? [round.item] : [...round.pair].sort((a, b) => b.usd - a.usd);
    $("story").replaceChildren(...items.map(tale));
    $("next").textContent = game.i === ROUNDS - 1 ? "See my rating" : "Next proof";
    $("reveal").hidden = false;
    $("next").focus({ preventScroll: true });
    $("reveal").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  $("next").addEventListener("click", () => {
    game.i++;
    if (game.i < ROUNDS) startRound(); else finish();
  });

  function finish() {
    const right = game.marks.filter(Boolean).length;
    const rank = right >= 9 ? "Poidh Oracle" : right >= 7 ? "Trusted Contributor" : right >= 5 ? "Bounty Hunter" : right >= 3 ? "First-time Claimer" : "It didn't happen";
    $("rank").textContent = rank;
    $("final").textContent = game.score;
    $("grid").textContent = game.marks.map((m) => (m ? "🟩" : "🟥")).join("");
    $("summary").textContent = right + " of " + ROUNDS + " proofs matched · best streak " + game.best;
    $("shared").hidden = true;
    const prev = Number(store.get("wb-best") || 0);
    if (game.score > prev) store.set("wb-best", String(game.score));
    show("end");
    $("rank").focus({ preventScroll: true });
    beep([392, 523, 659, 784], 0.12);
  }

  $("share").addEventListener("click", async () => {
    const text = "Which Bounty? " + (game.daily ? today() + " " : "") + "— " + game.score + " pts\n" + $("grid").textContent +
      "\nReal photos, real poidh bounties. Beat me:\n" + location.origin + location.pathname;
    try {
      if (navigator.share) return await navigator.share({ text });
      await navigator.clipboard.writeText(text);
      $("shared").textContent = "Copied to clipboard";
    } catch (e) {
      if (e && e.name === "AbortError") return;
      $("shared").textContent = text;
    }
    $("shared").hidden = false;
  });

  function start(daily) {
    game = buildGame(daily);
    show("play");
    beep([440, 660]);
    startRound();
  }
  $("daily").addEventListener("click", () => start(true));
  $("free").addEventListener("click", () => start(false));
  $("again").addEventListener("click", () => start(false));

  addEventListener("keydown", (e) => {
    if (!game || $("play").hidden || game.answered || e.repeat) return;
    const k = Number(e.key) - 1;
    const n = game.rounds[game.i].type === "which" ? 4 : 2;
    if (k >= 0 && k < n) answer(k);
  });

  function home() {
    paintMute();
    const three = shuffle([...ALL], Math.random).slice(0, 3);
    three.forEach((item, k) => {
      const img = $("hero" + (k + 1));
      img.referrerPolicy = "no-referrer";
      img.src = item.img;
    });
    const best = Number(store.get("wb-best") || 0);
    if (best) {
      $("best").textContent = "Your best: " + best + " pts";
      $("best").hidden = false;
    }
  }
  home();
})();
