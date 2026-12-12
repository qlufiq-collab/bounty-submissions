// node test.js — checks the counting rules on a small hand-made account.
"use strict";
const assert = require("node:assert");
const S = require("./stats.js");

const t = (d) => Date.parse(d) / 1000;
const bounty = (bountyId, o = {}) => ({
  chain: "base", currency: "eth", bountyId, title: "take a photo", amount: "4000000000000000", status: "completed", isCanceled: false,
  createdAt: String(t("2026-03-01")), relationship: { createdByProfile: true, fundedByProfile: true, contributionAmount: "1000000000000000" }, ...o,
});
const claim = (id, claimStatus, date, o = {}) => ({
  claimId: id, chain: "base", title: "c" + id, claimStatus, createdAt: String(t(date)), bounty: { chain: "base", currency: "eth", bountyId: id, title: "build a game" }, ...o,
});
const account = {
  address: "0xabc",
  bounties: [
    bounty(1),
    bounty(2, { status: "in_progress" }),
    bounty(3, { isCanceled: true, status: "canceled" }),
    bounty(4, { createdAt: String(t("2025-12-31T23:59:59Z")) }), // last year: ignored
    bounty(5, { chain: "degen", currency: "degen" }), // other chain: ignored
  ],
  claims: [
    claim(10, "won", "2026-01-02"), claim(11, "won", "2026-02-02"), claim(12, "pending", "2026-02-03"),
    claim(13, "not_selected", "2026-04-01"), claim(14, "won", "2026-05-01"), claim(15, "won", "2025-05-01"),
  ],
};
const s = S.compute(account, new Map([["base/10", "1000000000000000"], ["base/11", "3000000000000000"], ["base/14", "2000000000000000"]]));
assert.equal(s.created.length, 3);
assert.equal(s.funded.length, 3);
assert.equal(s.claims.length, 5);
assert.equal(s.won.length, 3);
assert.equal(s.paidOut, 0.001);
assert.equal(s.inEscrow, 0.001);
assert.equal(s.contributed, 0.002);
assert.equal(s.earned, 0.006);
assert.equal(s.unknownPots, 0);
assert.equal(s.biggestWin.claim.claimId, 11);
assert.equal(s.streak, 2); // pending is skipped, not_selected breaks
assert.equal(s.winRate, 0.75);
assert.equal(s.busiestName, "Mar");
const empty = S.compute({ address: "0x0", bounties: [], claims: [] }, new Map());
assert.equal(empty.total, 0);
assert.equal(empty.persona[0], "The Lurker");
assert.equal(empty.busiestName, null);
console.log("all counting tests passed");
