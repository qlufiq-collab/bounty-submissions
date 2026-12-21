#!/usr/bin/env python3
"""Baseline prototype: ledger.csv + receipts.json + site_claims.json + account_status.json -> reconciled.csv

Usage: python3 reconcile_baseline.py > reconciled.csv      (python3 check.py reconciled.csv)
Stdlib only. Fails loudly (non-zero exit) instead of guessing when two sources disagree.
"""
import csv, json, sys
from decimal import Decimal

BOUNTY_OFFSET = {"mainnet": 0, "arbitrum": 180, "base": 986}      # documented in poidh's skill.md (frontend id = contract id + offset)
CLAIM_CREATED = "0x8e899c06f3271c67"                             # ClaimCreated(uint256 indexed id, address indexed issuer, uint256 indexed bountyId, ...) topic0 prefix
COLS = ["chain", "url_bounty_id", "contract_bounty_id", "contract_claim_id", "site_claim_id", "claim_offset", "claim_status", "bounty_status", "pool_eth", "tx_status"]


def main():
    ledger = list(csv.DictReader(open("ledger.csv")))
    receipts = {r["transactionHash"].lower(): r for r in json.load(open("receipts.json"))}
    site = {(s["chain"], s["bounty_url_id"]): s for s in json.load(open("site_claims.json"))}
    status = {(s["chain"], s["bountyId"], s["claimId"]): s for s in json.load(open("account_status.json"))}
    out = []
    for row in ledger:
        chain, url_id, tx = row["chain"], int(row["url_bounty_id"]), row["tx_hash"].lower()
        rc = receipts[tx]
        logs = [l for l in rc["logs"] if l["topics"][0].startswith(CLAIM_CREATED)]
        if len(logs) != 1:
            sys.exit(f"{tx}: expected exactly one ClaimCreated log, found {len(logs)}")
        t = logs[0]["topics"]
        contract_claim, issuer, contract_bounty = int(t[1], 16), "0x" + t[2][-40:], int(t[3], 16)
        if contract_bounty != url_id - BOUNTY_OFFSET[chain]:
            sys.exit(f"{tx}: contract bounty {contract_bounty} != url id {url_id} - offset {BOUNTY_OFFSET[chain]}")
        s = site[(chain, url_id)]
        mine = [c for c in s["claims"] if c["issuerAddress"].lower() == issuer]
        if len(mine) != 1:
            sys.exit(f"{tx}: {len(mine)} site claims by issuer {issuer} on bounty {url_id} (ambiguous)")
        site_claim = mine[0]["claimId"]
        st = status[(chain, url_id, site_claim)]
        out.append(dict(chain=chain, url_bounty_id=url_id, contract_bounty_id=contract_bounty, contract_claim_id=contract_claim, site_claim_id=site_claim,
                        claim_offset=site_claim - contract_claim, claim_status=st["claimStatus"], bounty_status=st["bountyStatus"],
                        pool_eth=format((Decimal(s["amount_wei"]) / Decimal(10) ** 18).normalize(), "f"), tx_status=int(rc["status"], 16)))
    offsets = {r["claim_offset"] for r in out}
    if len(offsets) != 1:
        sys.exit(f"claim id offset is not constant across rows: {sorted(offsets)}")
    w = csv.DictWriter(sys.stdout, COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(out)


if __name__ == "__main__":
    main()
