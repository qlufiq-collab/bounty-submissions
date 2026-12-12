"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const btn = (text, fn) => {
    const b = el("button", "", text);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  };
  const wiki = (title) => "https://en.wikipedia.org/wiki/" + title;
  const human = (s) => (s < 60 ? Math.round(s) + "s" : Math.floor(s / 60) + "m " + String(Math.round(s % 60)).padStart(2, "0") + "s");
  const SONG_BITS = 3.5e6 * 8;

  // ---------- sound: everything is generated here, nothing is a recording ----------
  let ctx = null, muted = false;
  function tone(freq, start, len, type = "sine", vol = 0.08) {
    if (muted) return;
    try {
      ctx = ctx || new AudioContext();
      ctx.resume();
      const o = ctx.createOscillator(), g = ctx.createGain(), t = ctx.currentTime + start;
      o.type = type;
      o.frequency.value = freq;
      g.gain.setValueAtTime(vol, t);
      g.gain.setValueAtTime(vol, t + len * 0.85);
      g.gain.linearRampToValueAtTime(0.0001, t + len);
      o.connect(g).connect(ctx.destination);
      o.start(t);
      o.stop(t + len);
    } catch { /* no audio */ }
  }
  function modemSound() {
    [[697, 1209], [770, 1336], [852, 1477], [697, 1336], [941, 1336], [770, 1209], [852, 1209]].forEach(([a, b], i) => {
      tone(a, i * 0.16, 0.11);
      tone(b, i * 0.16, 0.11);
    });
    tone(2100, 1.4, 0.9);
    for (let i = 0; i < 26; i++) tone(600 + Math.random() * 2200, 2.4 + i * 0.09, 0.09, "sawtooth", 0.035);
    for (let i = 0; i < 18; i++) tone(1200 + Math.random() * 1600, 4.7 + i * 0.05, 0.05, "square", 0.025);
  }
  const uhoh = () => { tone(660, 0, 0.14, "triangle", 0.15); tone(440, 0.18, 0.22, "triangle", 0.15); };
  const ding = () => { tone(880, 0, 0.1, "triangle", 0.12); tone(1320, 0.11, 0.25, "triangle", 0.12); };
  function melody() {
    [523, 659, 784, 659, 880, 784, 659, 523].forEach((f, i) => tone(f, i * 0.22, 0.2, "square", 0.05));
  }
  $("mute").addEventListener("click", () => {
    muted = !muted;
    if (muted && ctx) { ctx.close(); ctx = null; }
    $("mute").textContent = muted ? "Sound off" : "Sound on";
    $("mute").setAttribute("aria-pressed", String(muted));
  });

  // ---------- eras ----------
  const WB = "https://web.archive.org/web/";
  const ERAS = {
    1996: {
      title: "1996: the phone line sings",
      blurb: "One phone line for the whole house. While you're online, nobody can call you.",
      connect: { speed: "28.8 kbit/s", wait: 38, lines: ["ATDT 555-0142", "RINGING…", "Verifying user name and password…", "CONNECT 28800"], dial: true,
        fact: ["Home modems squeezed data through an ordinary phone line, making those screeches as the two ends agreed on a speed.", wiki("Modem")] },
      chat: { app: "ICQ", hint: "ICQ knew you by a number, not a name. New messages said “uh-oh!”.", reply: "uh oh, mum needs the phone. brb",
        fact: ["ICQ was first released in November 1996.", wiki("ICQ")], sound: uhoh, secs: 45 },
      song: { how: "Download an MP3 from someone's home page", bps: 28800, fact: ["MP3 was still a niche format: the first version of Winamp, the player that grew popular with it, only arrived in 1997.", wiki("Winamp")] },
      route: { kind: "print", secs: 190, head: "MapQuest — print your directions", steps: ["Head NORTH on Elm St 0.4 mi", "Turn RIGHT on 3rd Ave 1.1 mi", "Bear LEFT at the gas station 0.2 mi", "Turn LEFT on Maple Ct", "Destination: the blue house"],
        fact: ["MapQuest opened in 1996, the first commercial web mapping service. You printed the list and drove with it on your lap.", wiki("MapQuest")] },
      captures: [["Yahoo!, 1996", "19961025030253", "http://www10.yahoo.com:80/"], ["Space Jam, 1996", "19961227161755", "http://spacejam.com:80/"]],
    },
    2001: {
      title: "2001: away messages and file sharing",
      blurb: "56k modem, a song-lyric status, and a download you pray won't drop.",
      connect: { speed: "about 44 kbit/s on a “56k” modem", wait: 30, lines: ["Dialing…", "Verifying user name and password…", "Registering your computer on the network…", "Connected at 44.0 Kbps"], dial: true,
        fact: ["Dial-up topped out at 56 kbit/s on paper, and real connections came in under that.", wiki("Modem")] },
      chat: { app: "MSN Messenger", hint: "Your name was also your billboard: lyrics, moods, ~*sparkles*~.", reply: "~*brb dinner*~ (L) (L)",
        fact: ["MSN Messenger was first released in July 1999.", wiki("Windows_Live_Messenger")], sound: ding, secs: 40 },
      song: { how: "Find it on Kazaa and hope it is the right file", bps: 44000, fact: ["Napster was shut down in July 2001; Kazaa, launched that March, was one of the places people moved to.", wiki("Kazaa")] },
      route: { kind: "print", secs: 150, head: "MapQuest — printer-friendly page", steps: ["Start on Elm St going north", "Right on 3rd Ave", "Left after the video rental shop", "Left on Maple Ct", "If lost: pull over and phone from a payphone"],
        fact: ["Printed MapQuest directions were the sat-nav of the day.", wiki("MapQuest")] },
      captures: [["Google, March 2001", "20010301224203", "http://www.google.com:80/"], ["Napster, March 2001", "20010301220009", "http://www.napster.com:80/"]],
    },
    2007: {
      title: "2007: broadband and walls",
      blurb: "The connection is always on, everything is glossy, and the whole school is on one website.",
      connect: { speed: "2 Mbit/s home broadband", wait: 2, lines: ["Broadband: connected", "You were already online."],
        fact: ["With broadband the line stayed connected and the phone stayed free.", wiki("Broadband")] },
      chat: { app: "Facebook Wall", hint: "You wrote on their wall, where all their friends could read it. There was no Like button yet.", reply: "omg yes!! *pokes you*",
        fact: ["The Like button was only switched on in February 2009.", wiki("Facebook_like_button")], sound: ding, secs: 35 },
      song: { how: "Buy it for 99¢ in the iTunes Store", bps: 2e6, fact: ["Apple opened the iTunes Store in April 2003.", wiki("ITunes_Store")] },
      route: { kind: "print", secs: 100, head: "Google Maps on the computer — then print", steps: ["Drag the blue route to avoid the bridge", "Head north on Elm St", "Right on 3rd Ave", "Left on Maple Ct"],
        fact: ["The first iPhone went on sale in June 2007, but it had no GPS. Printing still made sense.", wiki("IPhone_(1st_generation)")] },
      captures: [["YouTube, 2007", "20070302004404", "http://www.youtube.com:80/?"], ["MySpace, 2007", "20070302230049", "http://www.myspace.com/"], ["The first iPhone page", "20070701182342", "http://www.apple.com:80/iphone/"]],
    },
    2013: {
      title: "2013: the internet moves into your pocket",
      blurb: "No dialling, no desk. The phone buzzes and you answer.",
      connect: { speed: "mobile data or Wi-Fi", wait: 1, lines: ["Wi-Fi ▂▄▆█", "Nothing to do. You never went offline."],
        fact: ["By now smartphones carried the web everywhere.", wiki("Smartphone")] },
      chat: { app: "WhatsApp", hint: "Messages went over data instead of costing money per text.", reply: "omw 🏃 send location",
        fact: ["WhatsApp launched in 2009.", wiki("WhatsApp")], sound: ding, secs: 8 },
      song: { how: "Search Spotify and tap play", bps: 8e6, fact: ["Spotify reached the United States in July 2011. You no longer had to own the file.", wiki("Spotify")] },
      route: { kind: "gps", secs: 6, head: "Navigation", steps: ["In 200 m, turn right", "Turn left onto Maple Court", "You have arrived"],
        fact: ["Google released its Maps app for iPhone in December 2012; the phone now called out the turns.", wiki("Google_Maps")] },
      captures: [["Vine, 2013", "20130601232644", "http://vine.co/"]],
    },
  };
  const NAMES = [["connect", "1 · Get online"], ["chat", "2 · Message"], ["song", "3 · Get a song"], ["route", "4 · Find the way"]];
  const spent = {};
  let year = null, at = 0, job = 0;

  // A wait that is shown honestly: the clock counts real era seconds, played back faster.
  function wait(secs, bar, label, done) {
    const mine = ++job, real = Math.min(9, Math.max(1.2, secs / 60 + 1.5));
    const begin = performance.now();
    let fast = 1;
    const before = spent[year].total;
    const skip = btn("Hurry up (×5)", () => { fast = 5; skip.disabled = true; });
    let last = begin, seen = 0;
    if (secs > 20) $("screen").append(skip);
    (function frame(now) {
      if (mine !== job) return;
      seen += ((now - last) / 1000 / real) * fast;
      last = now;
      const p = Math.min(1, seen);
      bar.style.width = p * 100 + "%";
      label.textContent = human(secs * p) + " of " + human(secs);
      paintClock(before + secs * p);
      if (p < 1) return requestAnimationFrame(frame);
      skip.remove();
      done();
    })(begin);
  }

  function progress() {
    const box = el("div", "prog"), bar = el("i"), label = el("p", "log");
    box.append(bar);
    return { box, bar, label };
  }

  function paintClock(v) { $("spent").textContent = human(v); }

  function finish(key, secs) {
    if (!(key in spent[year].done)) {
      spent[year].done[key] = secs;
      spent[year].total += secs;
    }
    paintClock(spent[year].total);
    paintErrands();
    const fact = ERAS[year][key].fact;
    const link = el("a", "", "Source");
    link.href = fact[1];
    link.target = "_blank";
    link.rel = "noopener";
    $("fact").replaceChildren(el("span", "", "Really: " + fact[0] + " "), link);
    $("fact").hidden = false;
    const left = NAMES.findIndex(([k]) => !(k in spent[year].done));
    const all = Object.keys(ERAS), rest = all.filter((y) => Object.keys(spent[y].done).length < 4);
    $("nextEra").hidden = false;
    if (left >= 0) {
      $("nextEra").textContent = "Next errand →";
      $("nextEra").onclick = () => errand(left);
    } else if (rest.length) {
      $("nextEra").textContent = "All done. Now try " + rest[0] + " →";
      $("nextEra").onclick = () => enter(rest[0]);
    } else {
      $("nextEra").textContent = "Compare my four afternoons →";
      $("nextEra").onclick = summary;
    }
    if (left < 0 && rest.length && all.length - rest.length >= 2 && !$("compare")) {
      const c = btn("Compare what I've done", summary);
      c.id = "compare";
      $("nextEra").after(c);
    }
  }

  const SCREENS = {
    connect(e, screen) {
      const c = e.connect, p = progress(), log = el("div", "log");
      const go = btn(c.dial ? "📞 Dial" : "Check connection", () => {
        go.disabled = true;
        if (c.dial) modemSound();
        screen.append(p.box, p.label);
        c.lines.forEach((l, i) => setTimeout(() => { if (log.isConnected) log.textContent += l + "\n"; }, (i * 5200) / c.lines.length));
        wait(c.wait, p.bar, p.label, () => finish("connect", c.wait));
      });
      screen.append(el("p", "", "Line: " + c.speed), go, log);
    },
    chat(e, screen) {
      const c = e.chat, thread = el("div"), input = el("input");
      input.value = "you coming over after school?";
      input.maxLength = 80;
      input.setAttribute("aria-label", "Your message");
      const send = btn("Send", () => {
        send.disabled = true;
        thread.append(el("div", "msg me", input.value || "hey"));
        const typing = el("div", "msg", "Sam is typing…");
        thread.append(typing);
        const mine = ++job;
        setTimeout(() => {
          if (mine !== job) return;
          typing.textContent = "Sam: " + c.reply;
          c.sound();
          finish("chat", c.secs);
        }, 1800);
      });
      screen.append(el("p", "", c.hint), thread, input, send);
    },
    song(e, screen) {
      const s = e.song, p = progress(), secs = SONG_BITS / s.bps;
      const go = btn("♫ Get “Summer Song.mp3” (3.5 MB)", () => {
        go.disabled = true;
        screen.append(p.box, p.label);
        wait(secs, p.bar, p.label, () => {
          melody();
          screen.append(el("p", "", "♪ Playing. It took " + human(secs) + "."));
          finish("song", secs);
        });
      });
      screen.append(el("p", "", s.how), go);
    },
    route(e, screen) {
      const r = e.route, p = progress(), list = el("ol", "route");
      const go = btn(r.kind === "gps" ? "📍 Start navigation" : "🖨 Get directions and print", () => {
        go.disabled = true;
        screen.append(p.box, p.label, list);
        r.steps.forEach((step, i) => setTimeout(() => {
          if (!list.isConnected) return;
          list.append(el("li", "", step));
          if (r.kind === "gps") ding();
        }, i * 700));
        wait(r.secs, p.bar, p.label, () => finish("route", r.secs));
      });
      screen.append(el("p", "", r.head), go);
    },
  };

  function paintErrands() {
    $("errands").replaceChildren(...NAMES.map(([key, name], i) => {
      const li = el("li"), b = btn(name, () => errand(i));
      if (key in spent[year].done) b.className = "done";
      if (i === at) b.setAttribute("aria-current", "true");
      li.append(b);
      return li;
    }));
  }

  function errand(i) {
    job++;
    at = i;
    const [key] = NAMES[i], e = ERAS[year];
    paintErrands();
    paintClock(spent[year].total);
    $("fact").hidden = true;
    $("nextEra").hidden = true;
    $("compare")?.remove();
    $("winTitle").textContent = key === "chat" ? e.chat.app : NAMES[i][1].slice(4) + " — " + year;
    $("screen").replaceChildren();
    SCREENS[key](e, $("screen"));
  }

  function view(name) {
    for (const s of ["home", "era", "sum"]) $(s).hidden = s !== name;
    window.scrollTo(0, 0);
  }

  function closePeek() {
    $("peek").hidden = true;
    $("frame").removeAttribute("src");
  }

  function enter(y) {
    year = y;
    const e = ERAS[y];
    document.body.dataset.era = y;
    $("year").textContent = y;
    $("realYear").textContent = y;
    $("eraTitle").textContent = e.title;
    $("eraBlurb").textContent = e.blurb;
    closePeek();
    $("captures").replaceChildren(...e.captures.map(([label, ts, url]) => btn("🗔 " + label, () => {
      $("peek").hidden = false;
      $("frame").src = WB + ts + "if_/" + url;
      const a = el("a", "", "open it on the Wayback Machine");
      a.href = WB + ts + "/" + url;
      a.target = "_blank";
      a.rel = "noopener";
      $("peekNote").replaceChildren(document.createTextNode("The archive can be slow, much like the original. If nothing shows, "), a, document.createTextNode("."));
      $("peek").scrollIntoView({ behavior: "smooth", block: "nearest" });
    })));
    for (const b of $("eras").children) b.setAttribute("aria-current", String(b.textContent === y));
    view("era");
    const next = NAMES.findIndex(([k]) => !(k in spent[y].done));
    errand(Math.max(next, 0));
    $("eraTitle").focus({ preventScroll: true });
  }

  function summary() {
    job++;
    closePeek();
    document.body.dataset.era = "home";
    const done = Object.keys(ERAS).filter((y) => Object.keys(spent[y].done).length);
    const max = Math.max(...done.map((y) => spent[y].total), 1);
    $("bars").replaceChildren(...done.map((y) => {
      const row = el("div", "row"), track = el("div", "track"), fill = el("span", "fill", human(spent[y].total) + (Object.keys(spent[y].done).length < 4 ? " (part)" : ""));
      track.append(fill);
      row.append(el("b", "", y), track);
      requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = (spent[y].total / max) * 100 + "%"; }));
      return row;
    }));
    const full = done.filter((y) => Object.keys(spent[y].done).length === 4);
    $("sumText").textContent = full.length > 1
      ? "The same four errands: " + human(spent[full[0]].total) + " in " + full[0] + ", " + human(spent[full.at(-1)].total) + " in " + full.at(-1) + "."
      : "Finish all four errands in two years to compare them.";
    $("shared").hidden = true;
    view("sum");
    $("sumTitle").focus({ preventScroll: true });
  }

  $("share").addEventListener("click", async () => {
    const text = "Back Then: " + $("sumText").textContent + " Try it: " + location.origin + location.pathname;
    try {
      if (navigator.share) return await navigator.share({ text });
      await navigator.clipboard.writeText(text);
      $("shared").textContent = "Copied to clipboard";
    } catch (err) {
      if (err && err.name === "AbortError") return;
      $("shared").textContent = text;
    }
    $("shared").hidden = false;
  });

  for (const y of Object.keys(ERAS)) {
    spent[y] = { total: 0, done: {} };
    $("eras").append(btn(y, () => enter(y)));
    const card = btn("", () => enter(y));
    card.className = "y" + y;
    card.append(el("b", "", y), el("span", "", ERAS[y].title.slice(6)));
    $("pick").append(card);
  }
})();
