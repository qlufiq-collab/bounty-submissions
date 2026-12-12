"use strict";
// Pure counting rules. Same file runs in the browser and in Node (node test.js).
(function (root) {
  const Y0 = Date.UTC(2026, 0, 1) / 1000;
  const Y1 = Date.UTC(2027, 0, 1) / 1000;
  const CHAINS = ["base", "arbitrum", "mainnet"];
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const KINDS = [
    ["Test runs", /\btest(s|ing)?\b/i],
    ["Building things", /\b(app|game|build|code|site|website|tool|bot|dashboard|agent|skill|extension|api|contract|deploy|wallet|data)s?\b/i],
    ["Art and memes", /\b(art|draw|drawing|paint|design|meme|logo|sticker|poster|illustration|sketch|portrait)s?\b/i],
    ["Video and music", /\b(video|film|clip|reel|record|sing|song|rap|karaoke|music)s?\b/i],
    ["Skate and sport", /\b(kickflip|flip|skate|skateboard|snowboard|noseslide|trick|ollie|golf|footy|ball|surf|sport|goal|gym)s?\b/i],
    ["Food and drink", /\b(food|cook|pizza|donut|coffee|beer|pancake|dog|drink|eat|meal|cake)s?\b/i],
    ["Words and ideas", /\b(write|story|sentence|poem|poetry|idea|thread|essay|name|explain|quote|joke|word|feedback)s?\b/i],
    ["Helping out", /\b(help|crowdfund|crowdfunding|support|cleanup|clean|donate|restoration|repair|rescue)s?\b/i],
    ["Meet-ups and events", /\b(meet|attend|party|event|hunt|egg|conference|concert|ethdenver|zaostock)s?\b/i],
    ["Out in the world", /\b(outside|outdoor|walk|run|hike|travel|nature|plant|tree|beach|street|sunset|sunrise|drain)s?\b/i],
    ["Photos", /\b(pic|pics|photo|photography|photograph|picture|selfie|snap|shot|screenshot)s?\b/i],
    ["Spreading the word", /\b(share|post|tweet|cast|follow|farcaster|referral|repost|promote)s?\b/i],
  ];

  const in2026 = (t) => Number(t) >= Y0 && Number(t) < Y1;
  const wei = (v) => {
    try { return BigInt(String(v || "0").split(".")[0]); } catch { return 0n; }
  };
  const eth = (w) => Number(w) / 1e18;
  const key = (b) => b.chain + "/" + b.bountyId;
  const link = (b) => "https://poidh.xyz/" + b.chain + "/bounty/" + Number(b.bountyId);
  const usable = (b) => b && CHAINS.includes(b.chain) && b.currency === "eth";
  const kindOf = (title) => (KINDS.find(([, re]) => re.test(title || "")) || ["Everything else"])[0];

  function select(account) {
    const bounties = (account.bounties || []).filter((b) => usable(b) && in2026(b.createdAt));
    const claims = (account.claims || []).filter((c) => CHAINS.includes(c.chain) && usable(c.bounty) && in2026(c.createdAt));
    return { bounties, claims };
  }

  // pots: Map "chain/bountyId" -> wei string, needed only for claims that won.
  function compute(account, pots) {
    const { bounties, claims } = select(account);
    const byDate = (a, b) => Number(a.createdAt) - Number(b.createdAt);
    const created = bounties.filter((b) => b.relationship && b.relationship.createdByProfile).sort(byDate);
    const funded = bounties.filter((b) => b.relationship && b.relationship.fundedByProfile).sort(byDate);
    let paid = 0n, escrow = 0n;
    for (const b of funded) {
      if (b.isCanceled) continue;
      const v = wei(b.relationship.contributionAmount);
      if (b.status === "completed") paid += v; else escrow += v;
    }
    const sortedClaims = [...claims].sort(byDate);
    const won = sortedClaims.filter((c) => c.claimStatus === "won");
    const lost = sortedClaims.filter((c) => c.claimStatus === "not_selected");
    let earned = 0n, unknownPots = 0, biggestWin = null;
    for (const c of won) {
      const pot = pots && pots.get(key(c.bounty));
      if (pot === undefined) { unknownPots++; continue; }
      earned += wei(pot);
      if (!biggestWin || wei(pot) > wei(biggestWin.pot)) biggestWin = { claim: c, pot: String(pot) };
    }
    let streak = 0, run = 0;
    for (const c of sortedClaims) {
      if (c.claimStatus === "won") streak = Math.max(streak, ++run);
      else if (c.claimStatus === "not_selected") run = 0;
    }
    const months = new Array(12).fill(0);
    const seen = new Set();
    for (const b of bounties) {
      if (seen.has(key(b))) continue;
      seen.add(key(b));
      months[new Date(Number(b.createdAt) * 1000).getUTCMonth()]++;
    }
    for (const c of claims) months[new Date(Number(c.createdAt) * 1000).getUTCMonth()]++;
    const total = months.reduce((a, b) => a + b, 0);
    const busiest = total ? months.indexOf(Math.max(...months)) : -1;

    const kinds = {};
    for (const b of bounties) kinds[kindOf(b.title)] = (kinds[kindOf(b.title)] || 0) + 1;
    for (const c of claims) if (!seen.has(key(c.bounty))) kinds[kindOf(c.bounty.title)] = (kinds[kindOf(c.bounty.title)] || 0) + 1;
    const ranked = Object.entries(kinds).sort((a, b) => b[1] - a[1]);
    const favourite = (ranked.find(([k]) => k !== "Everything else" && k !== "Test runs") || ranked[0] || [null])[0];

    const biggestPosted = created.filter((b) => !b.isCanceled).reduce((m, b) => (!m || wei(b.amount) > wei(m.amount) ? b : m), null);
    const decided = won.length + lost.length;
    const chains = {};
    for (const x of [...bounties, ...claims]) chains[x.chain] = (chains[x.chain] || 0) + 1;

    const s = {
      created, funded, claims: sortedClaims, won,
      contributed: eth(paid + escrow), paidOut: eth(paid), inEscrow: eth(escrow),
      earned: eth(earned), unknownPots, biggestWin, biggestPosted,
      decided, winRate: decided ? won.length / decided : null, streak,
      months, busiest, busiestName: busiest < 0 ? null : MONTHS[busiest], total,
      favourite, kinds: ranked, chains,
    };
    s.persona = persona(s);
    return s;
  }

  function persona(s) {
    if (!s.total) return ["The Lurker", "No poidh footprint in 2026. Yet."];
    if (s.won.length >= 5) return ["The Closer", "When you claim, you tend to get paid."];
    if (s.created.length >= 20) return ["The Ringmaster", "You keep handing people things to do."];
    if (s.claims.length >= 20) return ["The Hunter", "No bounty is safe from you."];
    if (s.created.length >= 3 && s.claims.length >= 3) return ["The All-Rounder", "You post them and you chase them."];
    if (s.funded.length > s.claims.length) return ["The Patron", "Your ETH makes other people get up and do things."];
    if (s.won.length) return ["The Sharpshooter", "A few shots, and at least one landed."];
    return ["The Explorer", "You have started. The next win is out there."];
  }

  const api = { compute, select, link, key, kindOf, eth, wei, MONTHS, CHAINS, in2026 };
  if (typeof module !== "undefined") module.exports = api;
  else root.Stats = api;
})(typeof self !== "undefined" ? self : globalThis);
