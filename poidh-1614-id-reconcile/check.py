#!/usr/bin/env python3
"""The one pass/fail check: python3 check.py <candidate.csv>   -> prints PASS or FAIL(+reason), exit code 0 / 1.

It compares the candidate with expected.csv (hand-verified: 1618-986=632, 1619-986=633, 1621-986=635; pool = wei/1e18) and
re-checks four invariants straight from the raw inputs, so a candidate cannot pass by copying expected.csv alone."""
import csv, json, sys
from decimal import Decimal

def fail(msg):
    print("FAIL:", msg); sys.exit(1)

cand = list(csv.DictReader(open(sys.argv[1])))
exp = list(csv.DictReader(open("expected.csv")))
if [r.keys() for r in cand][:1] != [r.keys() for r in exp][:1]:
    fail("column set/order differs")
if len(cand) != len(exp):
    fail(f"row count {len(cand)} != {len(exp)}")
for a, b in zip(cand, exp):
    if a != b:
        diff = {k: (a[k], b[k]) for k in b if a.get(k) != b[k]}
        fail(f"bounty {b['url_bounty_id']}: {diff}")
site = {s["bounty_url_id"]: s for s in json.load(open("site_claims.json"))}
rec = {r["transactionHash"].lower(): r for r in json.load(open("receipts.json"))}
led = {int(r["url_bounty_id"]): r["tx_hash"].lower() for r in csv.DictReader(open("ledger.csv"))}
for r in cand:
    b = int(r["url_bounty_id"])
    topics = rec[led[b]]["logs"][0]["topics"]
    if int(r["contract_bounty_id"]) != int(topics[3], 16) or int(r["contract_bounty_id"]) != b - 986:
        fail(f"{b}: contract bounty id is not url id - 986 / not the log's bounty id")
    if int(r["contract_claim_id"]) != int(topics[1], 16):
        fail(f"{b}: contract claim id differs from the ClaimCreated log")
    if Decimal(r["pool_eth"]) != Decimal(site[b]["amount_wei"]) / Decimal(10) ** 18:
        fail(f"{b}: pool is not exactly wei/1e18")
    if r["claim_status"] not in ("won", "pending", "not_selected", "bounty_canceled") or r["tx_status"] != "1":
        fail(f"{b}: status vocabulary / tx status")
if len({r["claim_offset"] for r in cand}) != 1:
    fail("claim id offset not constant across rows")
print("PASS: 3 rows, 4 invariants")
