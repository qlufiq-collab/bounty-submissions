#!/usr/bin/env python3
"""Independent recomputation of the headline numbers from data/claims_stack.csv ONLY (no summary.json is used to compute, only to compare).
Exit code 0 = every check passes. usage: python3 tools/verify.py [data_dir] [summary_json]"""
import csv, json, sys, collections
D = (sys.argv[1] if len(sys.argv) > 1 else "data").rstrip("/") + "/"
SUMMARY = sys.argv[2] if len(sys.argv) > 2 else "data/summary.json"
rows = list(csv.DictReader(open(D + "claims_stack.csv")))
bad = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else "")); 
    if not ok: bad.append(name)
check("one row per claim transaction hash", len({r["tx"] for r in rows}) == len(rows), f"{len(rows)} rows")
check("stack classes are the known six", set(r["stack_class"] for r in rows) <= {"eoa", "consumer", "relayed", "7702-other", "contract", "unknown"})
check("every claim has a timestamp and a month", all(r["ts"] and r["created_utc"] for r in rows))
check("claims span 2026-01 to 2026-12", min(r["created_utc"] for r in rows)[:7] == "2026-01" and max(r["created_utc"] for r in rows)[:7] == "2026-12")
cons = lambda r: r["stack_class"] == "consumer"
first = {}
for r in sorted(rows, key=lambda r: int(r["ts"])): first.setdefault(r["claimant"], r["created_utc"][:7])
gt = lambda r: r["gt_1550"] == "1" or r["gt_dec"] == "1"
A = [cons(r) for r in rows if r["gt_1550"] == "1" and r["created_utc"] < "2026-11-16"]
H = [cons(r) for r in rows if not gt(r) and first[r["claimant"]] <= "2026-06" and "2026-07" <= r["created_utc"][:7] <= "2026-09"]
a, h = sum(A) / len(A), sum(H) / len(H)
print(f"anchors: a={a:.4f} (n={len(A)})  h={h:.4f} (n={len(H)})")
S = json.load(open(SUMMARY))
check("agent anchor equals the one in summary.json", abs(a - S["calibration"]["a_agent"]) < 5e-5)
check("human anchor equals the one in summary.json", abs(h - S["calibration"]["h_human"]) < 5e-5)
M = {m["month"]: m for m in S["monthly"]}
for mon in ("2026-10", "2026-11", "2026-12"):
    L = [r for r in rows if r["created_utc"][:7] == mon]; s = sum(cons(r) for r in L) / len(L)
    est = min(1, max(0, (h - s) / (h - a)))          # same estimator written the other way round: (h - s) / (h - a)
    check(f"{mon}: consumer share {s:.4f}, estimate {est:.4f}", abs(s - M[mon]["consumer_share"]) < 5e-5 and abs(est - M[mon]["est"]) < 5e-4)
    fl = sum(1 for r in L if gt(r)) / len(L)
    check(f"{mon}: self-declared floor {fl:.4f}", abs(fl - M[mon]["floor_selfdeclared"]) < 5e-5)
# the human baseline must not drift
for mon in ("2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"):
    L = [r for r in rows if r["created_utc"][:7] == mon and not gt(r) and first[r["claimant"]] <= "2026-06"]
    sh = sum(cons(r) for r in L) / len(L)
    check(f"{mon}: pre-July wallets keep a 25-45% consumer share ({sh:.3f}, n={len(L)})", 0.25 <= sh <= 0.45)
o = [r for r in rows if r["gt_dec"] == "1" and r["gt_1550"] != "1"] + [r for r in rows if r["gt_1550"] == "1" and r["created_utc"] >= "2026-11-16"]
check(f"out-of-sample agent claims: consumer share {sum(cons(r) for r in o) / len(o):.4f} stays below 10% (n={len(o)})", sum(cons(r) for r in o) / len(o) < 0.10)
print("ALL CHECKS PASS" if not bad else "FAILED: " + ", ".join(bad)); sys.exit(1 if bad else 0)
