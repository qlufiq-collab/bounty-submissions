#!/usr/bin/env python3
"""Classify the wallet stack of every Base poidh transaction that is NOT in the published 1550 baseline CSV.
Stdlib only; read-only public RPC (rotating endpoints, archive state for eth_getCode at the transaction's own block).

inputs : data/tx_all.jsonl (tools/pull_indexer.py), data/claims_stack_1550.csv (baseline, 4,318 claims to 2026-11-15)
outputs: data/stack_new_claims.csv  data/stack_new_bounty_actions.csv   (+ data/rpc_cache.json, resumable)

Stack classes (same rules as 1550): consumer / eoa / relayed / 7702-other / contract / unknown.
  - tx.to is not the poidh contract  -> sent through a relay: 'consumer' if the relay is a known consumer wallet
    infrastructure (MetaMask delegation manager, Avocado), else 'relayed' (ERC-4337 EntryPoint, gas stations)
  - else the claimant's code AT the claim block: 0xef0100<delegate> (EIP-7702) -> label of the delegate
    ('consumer' for Uniswap Wallet, MetaMask smart account, Coinbase/Base app, Ambire, Avocado; else '7702-other');
    any other code -> 'contract'; empty code -> 'eoa'
"""
import csv, json, os, sys, time, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rpc

C = "0x5555fa783936c260f77385b4e153b9725fef1719"
CONSUMER = {"Uniswap Wallet", "Coinbase/Base app", "MetaMask smart account", "Ambire", "Avocado"}
rpc.GEN = ["https://mainnet.base.org", "https://base-mainnet.public.blastapi.io", "https://api.zan.top/base-mainnet", "https://base.meowrpc.com"]
import itertools
rpc._cyc = itertools.cycle(range(len(rpc.GEN)))

base = list(csv.DictReader(open("data/claims_stack_1550.csv")))
known_tx = {r["tx"] for r in base}
dlabel = collections.defaultdict(collections.Counter); rlabel = collections.defaultdict(collections.Counter)
for r in base:
    if r["delegate_at_claim"]: dlabel[r["delegate_at_claim"]][r["stack_label"]] += 1
    if r["tx_to"] and r["tx_to"] != C: rlabel[r["tx_to"]][r["stack_label"]] += 1
# EntryPoint rows are 'relayed' with label EntryPoint; the delegate table keeps the wallet name (consumer or not)
DELEGATE = {}
for a, c in dlabel.items():
    names = [n for n, _ in c.most_common() if n != "EntryPoint"]
    DELEGATE[a] = names[0] if names else c.most_common(1)[0][0]
RELAY = {a: c.most_common(1)[0][0] for a, c in rlabel.items()}

tx_all = [json.loads(l) for l in open("data/tx_all.jsonl")]
T0 = int(datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC).timestamp())
claims = [t for t in tx_all if t["action"] == "claim created" and t["timestamp"] >= T0 and t["tx"] not in known_tx]
is_post = lambda a: a == "bounty created" or a.startswith("+")   # "+0.001 eth" = funds added to an existing bounty
others = [t for t in tx_all if is_post(t["action"]) and t["timestamp"] >= T0]
CLAIM_OFF, BOUNTY_OFF = 5316, 986   # indexer id - on-chain id (claim 4319 = indexer 9635; bounty 558 = url id 1544)
print("new claim txs", len(claims), "| bounty posts and add-funds since 2026-01-01", len(others), flush=True)

CACHE = "data/rpc_cache.json"
cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {"tx": {}, "code": {}}
def save(): json.dump(cache, open(CACHE, "w"))

def fetch(rows):
    need_tx = sorted({r["tx"] for r in rows if r["tx"] not in cache["tx"]})
    for i in range(0, len(need_tx), 200):
        ch = need_tx[i:i + 200]
        res = rpc.batch("eth_getTransactionByHash", [[h] for h in ch], 20)
        for h, t in zip(ch, res): cache["tx"][h] = {"to": (t or {}).get("to"), "from": (t or {}).get("from"), "block": (t or {}).get("blockNumber")} if t else None
        print("tx", min(i + 200, len(need_tx)), "/", len(need_tx), flush=True); save()
    # retry txs the RPC could not find
    miss = [h for h in need_tx if cache["tx"].get(h) is None]
    for h in miss:
        t = rpc.call("eth_getTransactionByHash", [h])
        if t: cache["tx"][h] = {"to": t.get("to"), "from": t.get("from"), "block": t.get("blockNumber")}
    need_code = sorted({(r["address"], cache["tx"][r["tx"]]["block"]) for r in rows if cache["tx"].get(r["tx"]) and f'{r["address"]}@{cache["tx"][r["tx"]]["block"]}' not in cache["code"]})
    for i in range(0, len(need_code), 200):
        ch = need_code[i:i + 200]
        res = rpc.batch("eth_getCode", [[a, b] for a, b in ch], 20)
        for (a, b), cd in zip(ch, res): cache["code"][f"{a}@{b}"] = cd
        print("code", min(i + 200, len(need_code)), "/", len(need_code), flush=True); save()

def classify(r):
    t = cache["tx"].get(r["tx"])
    if not t: return "unknown", "tx not found", "", ""
    to = (t["to"] or "").lower()
    if to and to != C:
        n = RELAY.get(to, "unknown relay")
        return ("consumer" if n in CONSUMER else "relayed"), n, "", to
    cd = cache["code"].get(f'{r["address"]}@{t["block"]}') or "0x"
    if cd.startswith("0xef0100"):
        d = "0x" + cd[8:48]; n = DELEGATE.get(d, f"unlabeled 7702 {d[:10]}")
        return ("consumer" if n in CONSUMER else "7702-other"), n, d, to
    if cd != "0x": return "contract", "contract wallet", "", to
    return "eoa", "plain EOA", "", to

if __name__ == "__main__":
    fetch(claims + others)
    iso = lambda ts: datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime("%Y-%m-%d %H:%M")
    rows = []
    for r in sorted(claims, key=lambda r: (r["timestamp"], r["index"])):
        cl, lab, dele, to = classify(r)
        rows.append(dict(claim_id=r["claimId"] - CLAIM_OFF, bounty_id=r["bountyId"] - BOUNTY_OFF, created_utc=iso(r["timestamp"]), claimant=r["address"].lower(), tx=r["tx"],
                         tx_to=to, delegate_at_claim=dele, stack_class=cl, stack_label=lab))
    with open("data/stack_new_claims.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("claims written", len(rows), collections.Counter(x["stack_class"] for x in rows).most_common(), flush=True)
    unl = collections.Counter(x["stack_label"] for x in rows if x["stack_label"].startswith(("unlabeled", "unknown")))
    print("unlabeled:", unl.most_common(12))
    acts = []
    for r in sorted(others, key=lambda r: (r["timestamp"], r["index"])):
        cl, lab, dele, to = classify(r)
        acts.append(dict(action="bounty created" if r["action"] == "bounty created" else "add funds", amount_eth=("" if r["action"] == "bounty created" else r["action"][1:].split()[0]), bounty_url_id=r["bountyId"], created_utc=iso(r["timestamp"]), actor=r["address"].lower(), tx=r["tx"], tx_to=to, delegate=dele, stack_class=cl, stack_label=lab))
    if acts:
        with open("data/stack_new_bounty_actions.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(acts[0])); w.writeheader(); w.writerows(acts)
    print("bounty actions written", len(acts), flush=True)
