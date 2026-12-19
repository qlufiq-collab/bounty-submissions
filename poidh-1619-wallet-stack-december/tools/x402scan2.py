#!/usr/bin/env python3
"""USDC EIP-3009 'AuthorizationUsed' events (the x402 'exact' payment scheme on Base) whose authorizer is a wallet that filed a poidh
claim since 2026-07-01, from the oldest block publicnode still serves (found by bisection) to head. Checkpointed and resumable.
Output: data/x402_logs.json (raw progress: data/x402_raw.jsonl, data/x402_done.txt)
usage: python3 tools/x402scan2.py   (reads data/tx_all.jsonl)"""
import json, os, sys, time, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
T0 = 1782864000   # 2026-07-01 00:00 UTC
ws = sorted({t["address"].lower() for t in map(json.loads, open("data/tx_all.jsonl")) if t["action"] == "claim created" and t["timestamp"] >= T0})
USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"; AU = "0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"
PN = "https://base-rpc.publicnode.com"
def post(body, retry=10):
    for t in range(retry):
        try:
            rq = urllib.request.Request(PN, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
            return json.load(urllib.request.urlopen(rq, timeout=60))
        except urllib.error.HTTPError as e:
            if e.code == 403: return {"forbidden": True}
            time.sleep(2 + 3 * t)            # 429 and 5xx: back off
        except Exception: time.sleep(2 + 2 * t)
    raise RuntimeError("rpc failed")
def logs(a, z, chunk):
    tp = ["0x" + w[2:].rjust(64, "0") for w in chunk]
    r = post({"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": [{"address": USDC, "topics": [AU, tp], "fromBlock": hex(a), "toBlock": hex(z)}]})
    if r.get("forbidden"): return None
    if "error" in r: raise RuntimeError(str(r["error"])[:200])
    return r["result"]
head = int(post({"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})["result"], 16) - 5
CH = [ws[i:i + 900] for i in range(0, len(ws), 900)]
lo, hi = 58000000, 60000000          # lo forbidden, hi served
while hi - lo > 20000:
    mid = (lo + hi) // 2
    if logs(mid, mid + 100, ws[:5]) is None: lo = mid
    else: hi = mid
start = hi; print("wallets", len(ws), "first served block ~", start, "head", head, flush=True)
wins = [(a, min(a + 49999, head)) for a in range(start, head + 1, 50000)]
done = set(open("data/x402_done.txt").read().split()) if os.path.exists("data/x402_done.txt") else set()
lock = threading.Lock(); cnt = [0]
def work(w):
    key = f"{w[0]}"
    if key in done: return
    got = []
    for chunk in CH:
        r = logs(w[0], w[1], chunk)
        if r is None: raise RuntimeError(f"forbidden at {w[0]}")
        got += r
    with lock:
        with open("data/x402_raw.jsonl", "a") as f:
            for x in got: f.write(json.dumps(x) + "\n")
        with open("data/x402_done.txt", "a") as f: f.write(key + "\n")
        cnt[0] += 1
        if cnt[0] % 10 == 0: print("windows done", cnt[0], "of", len(wins) - len(done), flush=True)
with ThreadPoolExecutor(3) as ex: list(ex.map(work, wins))
out = {}
for l in open("data/x402_raw.jsonl"):
    x = json.loads(l); out[(x["transactionHash"], x["logIndex"])] = x
out = list(out.values())
blocks = sorted({int(x["blockNumber"], 16) for x in out}); ts = {}
for i in range(0, len(blocks), 25):
    ch = blocks[i:i + 25]
    for t in range(10):
        try:
            rq = urllib.request.Request(PN, data=json.dumps([{"jsonrpc": "2.0", "id": j, "method": "eth_getBlockByNumber", "params": [hex(b), False]} for j, b in enumerate(ch)]).encode(), headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
            for r in json.load(urllib.request.urlopen(rq, timeout=60)): ts[ch[r["id"]]] = int(r["result"]["timestamp"], 16)
            break
        except Exception: time.sleep(2 + 3 * t)
    else: raise RuntimeError("timestamps failed")
    time.sleep(0.3)
slim = sorted((dict(wallet="0x" + x["topics"][1][-40:], block=int(x["blockNumber"], 16), ts=ts[int(x["blockNumber"], 16)], tx=x["transactionHash"]) for x in out), key=lambda e: e["block"])
json.dump(dict(from_block=start, to_block=head, wallets=len(ws), events=slim), open("data/x402_logs.json", "w"))
print("DONE", len(slim), "events; wallets with events", len({x["wallet"] for x in slim}), flush=True)
