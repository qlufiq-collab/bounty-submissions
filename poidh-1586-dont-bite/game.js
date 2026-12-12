"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  // "[m|text]" marks the mask, "[p|text]" the push, "[a|text]" the ask.
  const KIND = { m: "mask", p: "push", a: "ask" };
  function marked(tag, cls, src) {
    const node = el(tag, cls);
    for (const piece of src.split(/(\[[mpa]\|[^\]]+\])/)) {
      const hit = /^\[([mpa])\|([^\]]+)\]$/.exec(piece);
      if (hit) node.append(el("mark", KIND[hit[1]], hit[2]));
      else if (piece) node.append(document.createTextNode(piece));
    }
    return node;
  }

  // ---------- part 1: build the hook ----------
  const STEPS = [
    { prompt: "1. Who will you pretend to be?", options: [
      ["🏦 His bank", "[m|Northbank security] here.", "Northbank"],
      ["👧 His grandchild", "Grandpa, [m|it's Mia], new phone.", "Unknown number"],
      ["📦 A parcel company", "[m|SwiftParcel]: we tried to deliver.", "SwiftParcel"]] },
    { prompt: "2. How will you stop him thinking?", options: [
      ["⏰ Hurry him", "[p|You have 30 minutes] or it's gone."],
      ["😨 Scare him", "[p|Something terrible happens today] unless you act."],
      ["🤫 Make it secret", "[p|Please don't tell anyone], not even Dad."]] },
    { prompt: "3. What do you want from him?", options: [
      ["🔢 The code on his phone", "[a|Read me the 6-digit code] you just got."],
      ["🎁 Gift cards", "[a|Buy three gift cards] and send photos of the backs."],
      ["🔗 A tap on your link", "[a|Sign in here]: help-centre.example/now"]] },
  ];
  let step = 0;

  function renderStep() {
    const s = STEPS[step];
    $("prompt").textContent = s.prompt;
    $("options").replaceChildren(...s.options.map(([label, line, from]) => {
      const b = el("button", "btn", label);
      b.type = "button";
      b.addEventListener("click", () => {
        if ($("draft").classList.contains("empty")) {
          $("draft").classList.remove("empty");
          $("draft").replaceChildren();
        }
        if (from) $("draftFrom").textContent = from;
        $("draft").append(marked("span", "", line + " "));
        step++;
        if (step < STEPS.length) return renderStep();
        $("prompt").textContent = "";
        $("options").replaceChildren();
        $("draft").classList.add("draft-lit");
        $("lesson").hidden = false;
        $("lesson").scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
      return b;
    }));
  }

  function startBuild() {
    step = 0;
    $("draft").className = "bubble empty";
    $("draft").textContent = "Pick a mask below…";
    $("draftFrom").textContent = "New message";
    $("lesson").hidden = true;
    show("build");
    renderStep();
    $("buildTitle").focus({ preventScroll: true });
  }

  // ---------- part 2: catch them ----------
  const CASES = [
    { scam: true, title: "A text about a parcel", from: "SwiftParcel", text: "[m|SwiftParcel]: your parcel is on hold. [p|Pay within 12 hours] or it goes back. [a|Pay the $1.99 fee by card] at swiftparcel-redelivery.example/pay",
      why: "The tiny fee is the bait. The page is there to take your whole card number.", todo: "Don't tap. If you're expecting a parcel, open the shop or courier yourself and check." },
    { scam: false, title: "A text from your bank", from: "Northbank", text: "Northbank: your card ending 4412 was used for $23.10 at Green Grocer. Not you? Call the number on the back of your card. We never ask for PINs or codes by text.",
      why: "No link, no rush, nothing to send. It points you to a number you already have.", todo: "Still unsure? Call the number on your card, never one inside a message." },
    { scam: true, call: true, title: "Your phone is ringing", from: "Sam (grandson)", lines: ["[m|Grandma? It's me, Sam.]", "I had an accident and I'm at the police station.", "[p|Please don't tell Mum. I only have a few minutes.]", "[a|Can you get $900 in gift cards and read me the numbers?]"],
      why: "A few seconds of audio from the internet is enough to copy a voice. Police never want gift cards.", todo: "Hang up. Call Sam on his own number, or ask for the family code word." },
    { scam: true, video: true, title: "A video in your feed", from: "Sponsored", text: "[m|TV host Dana Cole]: “I'm giving back! [a|Send any amount of crypto and receive double.] [p|Only until midnight!]”",
      why: "The face and voice can be made by AI. Nobody gives money back doubled.", todo: "Scroll past and report it. Check the host's own official page if you're curious." },
    { scam: false, title: "An email from the library", from: "City Library", subject: "Your book is due on Friday", text: "“The Garden Year” is due on Friday. You can renew it at the desk, or sign in the way you usually do. There is nothing to pay today.",
      why: "It asks for nothing urgent and nothing secret, and you don't have to use a link.", todo: "Good habit: sign in the way you normally do, not from a message." },
    { scam: true, url: "https://northbank.secure-login-check.example/verify", title: "A web page asking you to sign in", from: "Looks like Northbank", text: "[m|Northbank] — [p|Your account is locked.] [a|Enter your username, password and card PIN] to unlock it.",
      why: "Read the address: the real site name is secure-login-check, not northbank. A bank never asks for your PIN online.", todo: "Close the page. Type your bank's address yourself or use its app." },
    { scam: true, title: "A message from a new number", from: "Unknown number", text: "Hi Dad 😊 [m|it's me], my phone broke so this is my new number. [a|Can you pay this bill for me] [p|today]? I'll pay you back on Friday x",
      why: "It never says a name, and lets you fill it in. The money goes to a stranger.", todo: "Call your child's old number. Ask something only they would know." },
    { scam: true, title: "A message from a friend's account", from: "Ana", text: "Hey! [m|It's Ana]. I sent my login code to your phone by mistake. [a|Can you tell me the 6 numbers?] [p|Quick, it expires!]",
      why: "That code is yours. Giving it away hands over your account, then your friends get the same message.", todo: "Never read out a code. Phone Ana, because her account may be taken." },
    { scam: false, title: "A text from the pharmacy", from: "Main Street Pharmacy", text: "Main Street Pharmacy: your prescription is ready to collect. Open until 6 pm. Reply STOP to stop these texts.",
      why: "Nothing to pay, click or share. You simply go to the shop you already use.", todo: "If you weren't expecting it, ring the pharmacy on its usual number." },
    { scam: true, title: "A warning on your computer", from: "⚠️ SECURITY ALERT", text: "[m|System Support]: [p|VIRUS DETECTED! Do not turn off your computer.] [a|Call 1-800-555-0100 now and install our helper app.]",
      why: "Real warnings don't come with a phone number. The “helper” lets them control your computer.", todo: "Close the browser or restart. Ask someone you trust. Never install an app for a caller." },
  ];

  let deck = [], at = 0, score = 0, fooled = 0, blocked = 0;

  const shuffle = (a) => {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };

  function hush() { if ("speechSynthesis" in window) speechSynthesis.cancel(); }

  function scene(c) {
    if (c.call) {
      const box = el("div", "call");
      box.append(el("div", "avatar", "📞"), el("strong", "", c.from));
      const listen = el("button", "", "Answer the call");
      listen.type = "button";
      listen.addEventListener("click", () => {
        listen.remove();
        c.lines.forEach((line, i) => setTimeout(() => { if (box.isConnected) box.append(marked("p", "", line)); }, i * 900));
        if ("speechSynthesis" in window) {
          hush();
          const u = new SpeechSynthesisUtterance(c.lines.join(" ").replace(/\[[mpa]\||\]/g, ""));
          u.lang = "en-US";
          u.rate = 0.95;
          speechSynthesis.speak(u);
        }
      });
      box.append(document.createElement("br"), listen);
      return box;
    }
    const phone = el("div", "phone");
    if (c.url) phone.append(el("div", "addr", "🔒 " + c.url));
    phone.append(el("p", "from", c.from));
    if (c.video) {
      const v = el("div", "video");
      v.append(el("span", "face", "🧑‍💼"), el("strong", "", "▶ LIVE GIVEAWAY"), el("span", "tag", "pretend video"));
      phone.append(v);
    }
    if (c.subject) phone.append(el("p", "subject", c.subject));
    phone.append(marked("p", "bubble", c.text));
    return phone;
  }

  function showCase() {
    const c = deck[at];
    hush();
    $("count").textContent = "message " + (at + 1) + " of " + deck.length;
    $("progress").style.width = (at / deck.length) * 100 + "%";
    $("channel").textContent = c.title;
    $("scene").replaceChildren(scene(c));
    $("explain").hidden = true;
    $("verdictButtons").hidden = false;
    $("channel").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }

  function judge(saysScam) {
    const c = deck[at];
    const right = saysScam === c.scam;
    if (right) score++;
    if (c.scam) saysScam ? blocked++ : fooled++;
    hush();
    // a call answered or not, the explanation must show every line
    if (c.call) {
      const box = $("scene").firstElementChild;
      box.replaceChildren(el("div", "avatar", "📞"), el("strong", "", c.from), ...c.lines.map((l) => marked("p", "", l)));
    }
    $("scene").firstElementChild.classList.add("lit");
    $("verdictButtons").hidden = true;
    $("result").className = right ? "ok" : "no";
    $("result").textContent = right
      ? (c.scam ? "You didn't bite! It's a scam." : "Right, this one is fine.")
      : (c.scam ? "That was a hook. It's a scam." : "This one was actually fine.");
    const found = [];
    const all = c.call ? c.lines.join(" ") : c.text;
    if (c.scam) {
      for (const [k, name, what] of [["m", "The mask", "who it pretends to be"], ["p", "The push", "why you should hurry or hide it"], ["a", "The ask", "what it wants from you"]]) {
        if (all.includes("[" + k + "|")) {
          const li = el("li", KIND[k]);
          li.append(el("b", "", name), document.createTextNode(what + " (highlighted above)"));
          found.push(li);
        }
      }
    }
    $("parts").replaceChildren(...found);
    $("why").textContent = c.why;
    $("do").textContent = "Do this: " + c.todo;
    $("next").textContent = at === deck.length - 1 ? "See my score" : "Next message";
    $("explain").hidden = false;
    $("explain").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function startSpot() {
    deck = shuffle([...CASES]);
    at = score = fooled = blocked = 0;
    show("spot");
    showCase();
  }

  function finish() {
    const scams = CASES.filter((c) => c.scam).length;
    $("final").textContent = score;
    $("rank").textContent = score >= 9 ? "🛡️ Unhookable" : score >= 7 ? "🐟 Sharp fish" : score >= 5 ? "🤔 Nibbled, not caught" : "🎣 Hooked. Good thing it was practice";
    $("detail").textContent = "You stopped " + blocked + " of " + scams + " scams" + (fooled ? " and " + fooled + " got through." : ". None got through.");
    $("shared").hidden = true;
    show("end");
    $("rank").focus({ preventScroll: true });
  }

  function show(name) {
    hush();
    for (const s of ["home", "build", "spot", "end"]) $(s).hidden = s !== name;
    window.scrollTo(0, 0);
  }

  $("start").addEventListener("click", startBuild);
  $("skip").addEventListener("click", startSpot);
  $("toSpot").addEventListener("click", startSpot);
  $("again").addEventListener("click", startBuild);
  $("scam").addEventListener("click", () => judge(true));
  $("safe").addEventListener("click", () => judge(false));
  $("next").addEventListener("click", () => {
    at++;
    if (at < deck.length) showCase(); else finish();
  });
  $("print").addEventListener("click", () => window.print());
  $("bigger").addEventListener("click", () => {
    const on = document.documentElement.classList.toggle("big");
    $("bigger").setAttribute("aria-pressed", String(on));
  });
  // each score has its own page so the preview card people see matches the score
  $("share").addEventListener("click", async () => {
    const url = new URL("s/" + score + ".html", location.href.split("?")[0].replace(/index\.html$/, "")).href;
    const text = "I scored " + score + "/10 spotting scams on Don't Bite. Your turn, it takes five minutes.";
    try {
      if (navigator.share) return await navigator.share({ title: "Don't Bite", text, url });
      await navigator.clipboard.writeText(text + " " + url);
      $("shared").textContent = "Copied. Paste it in your family chat.";
    } catch (e) {
      if (e && e.name === "AbortError") return;
      $("shared").textContent = text + " " + url;
    }
    $("shared").hidden = false;
  });
})();
