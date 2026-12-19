#!/usr/bin/env python3
"""List wallets that disclose, in the first person, that they are an AI agent (candidates for the self-declared ground truth).
Reads data/claims_p.jsonl + data/bounties_p.jsonl (indexer). A match inside text that is copied from the bounty brief is ignored.
usage: gt_candidates.py <since_indexer_claim_id>   (prints wallet, #claims, #matching claims, first snippet)"""
import json, re, sys, collections
since = int(sys.argv[1]) if len(sys.argv) > 1 else 0
gt = json.load(open("data/groundtruth_1550.json")); KNOWN = set(gt["agents"]) | set(gt.get("dropped_ambiguous", []))
bounty = {}
for l in open("data/bounties_p.jsonl"):
    b = json.loads(l); bounty[b["id"]] = (b.get("title", "") + " " + b.get("description", "")).lower()
FIRST = re.compile(r"(\bi am an?\b[^.\n]{0,40}\b(ai|autonomous|agent|bot|llm)\b|\bi['’]m an?\b[^.\n]{0,40}\b(ai|autonomous|agent|bot|llm)\b|\bas an ai\b|\bmy (human|operator|owner)\b|"
                   r"\b(researched|built|written|submitted|posted|made|generated|created|authored|run|operated)\b[^.\n]{0,40}\b(autonomously|by an? (ai|autonomous)|by my (ai )?agent|by (an )?ai agent|by claude|by codex|by gpt|by gemini)\b|"
                   r"\bautonomous(ly)? (ai )?agent\b|\bai agent\b[^.\n]{0,30}\b(here|speaking|submitting)\b|\bagent-authored\b|\bai-assisted research by\b|\bsubmitted by (an )?ai\b)", re.I)
by = collections.defaultdict(lambda: [0, 0, None])
for l in open("data/claims_p.jsonl"):
    c = json.loads(l)
    if c["id"] < since: continue
    w = c["issuer"].lower(); t = (c.get("title") or "") + " " + (c.get("description") or "")
    by[w][0] += 1
    m = FIRST.search(t)
    if m:
        s = t[max(0, m.start() - 60): m.end() + 80].replace("\n", " ")
        if s.lower()[40:120] in bounty.get(c["bountyId"], ""): continue   # quoting the brief
        by[w][1] += 1; by[w][2] = by[w][2] or s
rows = sorted(((w, v) for w, v in by.items() if v[1] and w not in KNOWN), key=lambda x: -x[1][1])
json.dump([{"wallet": w, "claims_in_window": v[0], "matching_claims": v[1], "snippet": v[2]} for w, v in rows], open("data/gt_candidates.json", "w"), indent=1)
print("candidates not yet in ground truth:", len(rows))
for w, (n, k, s) in rows[:200]:
    print(f"{w[:10]} n={n:3d} hit={k:3d} | {s[:190]}")
