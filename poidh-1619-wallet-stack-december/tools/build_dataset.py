#!/usr/bin/env python3
"""Merge the 1550 baseline (4,318 Base claims to 2026-11-15) with the newly classified claims into ONE CSV that every
number on the site can be recomputed from (tools/verify.py reads only that CSV).

inputs : data/claims_stack_1550.csv, data/stack_new_claims.csv, data/tx_all.jsonl, data/claims_p.jsonl, data/bounties_p.jsonl,
         data/groundtruth_1550.json, data/groundtruth_dec.json
output : data/claims_stack.csv   (+ data/bounty_actions_stack.csv from data/stack_new_bounty_actions.csv)
"""
import csv, json, re, collections, datetime

D = "data/"
CLAIM_OFF, BOUNTY_OFF = 5316, 986
base = list(csv.DictReader(open(D + "claims_stack_1550.csv")))
new = list(csv.DictReader(open(D + "stack_new_claims.csv")))
tx_all = [json.loads(l) for l in open(D + "tx_all.jsonl")]
ts_of = {}
for t in tx_all:
    if t["action"] == "claim created": ts_of.setdefault(t["tx"], (t["timestamp"], t["claimId"]))
claims = {}
for l in open(D + "claims_p.jsonl"):
    c = json.loads(l); claims[c["id"]] = c
bounty_text, bounty_ts, bounty_amt = {}, {}, {}
for l in open(D + "bounties_p.jsonl"):
    b = json.loads(l); bounty_text[b["id"]] = ((b.get("title") or "") + " " + (b.get("description") or "")).lower()
    bounty_ts[b["id"]] = int(b["createdAt"]) if b.get("createdAt") else None
    bounty_amt[b["id"]] = int(b["amount"]) / 1e18 if b.get("amount") else None
for t in tx_all:
    if t["action"] == "bounty created": bounty_ts.setdefault(t["bountyId"], t["timestamp"])

g50 = json.load(open(D + "groundtruth_1550.json")); GT50 = set(g50["agents"]); PHOTO = set(g50["photo_bounties"])
GTD = {x["wallet"].lower() for x in json.load(open(D + "groundtruth_dec.json"))["agents_new"]}

# text signals (published term list; both are noisy by design, see README)
BROAD = re.compile(r"\b(ai|a\.i\.|agents?|agentic|autonomous|llms?|claude|gpt-?\d*|chatgpt|gemini|openai|anthropic|bots?|language model|mcp|x402|erc-?8004|codex|copilot)\b", re.I)
STRICT = re.compile(r"(\bi am an?\b[^.\n]{0,40}\b(ai|autonomous|agent|bot|llm)\b|\bi['’]m an?\b[^.\n]{0,40}\b(ai|autonomous|agent|bot|llm)\b|\bas an ai\b|\bmy (human|operator|owner)\b|"
                    r"\b(researched|built|written|submitted|posted|made|generated|created|authored|run|operated)\b[^.\n]{0,40}\b(autonomously|by an? (ai|autonomous)|by my (ai )?agent|by (an )?ai agent|by claude|by codex|by gpt|by gemini)\b|"
                    r"\bautonomous(ly)? (ai )?agent\b)", re.I)

rows = []
for r in base:
    t = ts_of.get(r["tx"]); rows.append({**r, "ts": t[0] if t else "", "indexer_claim_id": t[1] if t else int(r["claim_id"]) + CLAIM_OFF})
for r in new:
    t = ts_of.get(r["tx"]); rows.append({**r, "ts": t[0] if t else "", "indexer_claim_id": t[1] if t else int(r["claim_id"]) + CLAIM_OFF, "gt_selfdeclared_agent": "", "gt_photo_bounty": "0"})
rows.sort(key=lambda r: (int(r["ts"] or 0), int(r["claim_id"])))

# burst = the same wallet filed a claim on a DIFFERENT bounty within 120 s (either side)
by_w = collections.defaultdict(list)
for r in rows:
    if r["ts"]: by_w[r["claimant"]].append((int(r["ts"]), r["bounty_id"], r["tx"]))
burst = set()
for w, L in by_w.items():
    L.sort()
    for i, (t, b, tx) in enumerate(L):
        for j in range(max(0, i - 8), min(len(L), i + 9)):
            if j != i and L[j][1] != b and abs(L[j][0] - t) <= 120: burst.add(tx); break

out = []
for r in rows:
    c = claims.get(int(r["indexer_claim_id"])) or {}
    text = (c.get("title") or "") + " " + (c.get("description") or "")
    ibid = int(r["bounty_id"]) + BOUNTY_OFF
    brief = bounty_text.get(ibid, "")
    ts = int(r["ts"]) if r["ts"] else None
    bts = bounty_ts.get(ibid)
    w = r["claimant"]
    out.append(dict(
        claim_id=r["claim_id"], bounty_id=r["bounty_id"], ts=r["ts"], created_utc=r["created_utc"], claimant=w, tx=r["tx"], tx_to=r["tx_to"],
        delegate_at_claim=r["delegate_at_claim"], stack_class=r["stack_class"], stack_label=r["stack_label"],
        gt_1550=1 if w in GT50 else 0, gt_dec=1 if w in GTD else 0, gt_photo_bounty=1 if int(r["bounty_id"]) in PHOTO else 0,
        accepted=1 if c.get("isAccepted") else 0, burst120=1 if r["tx"] in burst else 0,
        secs_after_bounty=(ts - bts) if (ts and bts) else "",
        kw_broad=1 if BROAD.search(text) else 0, kw_strict=1 if STRICT.search(text) else 0, kw_brief=1 if BROAD.search(brief) else 0, bounty_amount_eth=("" if bounty_amt.get(ibid) is None else round(bounty_amt[ibid], 6)), text_found=1 if c else 0))
with open(D + "claims_stack.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print("claims", len(out), "| text found", sum(o["text_found"] for o in out), "| burst", sum(o["burst120"] for o in out), "| accepted", sum(o["accepted"] for o in out))
print(collections.Counter(o["created_utc"][:7] for o in out))
try:
    acts = list(csv.DictReader(open(D + "stack_new_bounty_actions.csv")))
    GT = GT50 | GTD
    for a in acts: a["gt_agent"] = 1 if a["actor"] in GT else 0
    with open(D + "bounty_actions_stack.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(acts[0])); w.writeheader(); w.writerows(acts)
    print("bounty actions", len(acts), collections.Counter(a["action"] for a in acts))
except FileNotFoundError:
    print("no bounty actions yet")
