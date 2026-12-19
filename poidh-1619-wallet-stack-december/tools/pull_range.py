#!/usr/bin/env python3
"""Pull one slice of a poidh indexer list endpoint. usage: pull_range.py <path> <chainId> <start_offset> <outfile> [stop_offset]"""
import json, sys, time, urllib.request, urllib.parse
H = "https://indexer.poidh.xyz"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
path, chain, off, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
stop = int(sys.argv[5]) if len(sys.argv) > 5 else None
n = 0
with open(out, "w") as f:
    while stop is None or off < stop:
        u = H + path + "?" + urllib.parse.urlencode({"chainId": chain, "limit": 100, "offset": off})
        for t in range(8):
            try: page = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)); break
            except Exception as e: print("retry", t, str(e)[:80], flush=True); time.sleep(2 * (t + 1))
        else: raise SystemExit("failed " + u)
        for r in page: f.write(json.dumps(r) + "\n")
        n += len(page); off += len(page)
        if n % 1000 < 100: print(out, off, flush=True)
        if len(page) < 100: break
        time.sleep(0.1)
print("DONE", out, n, "last offset", off, flush=True)
