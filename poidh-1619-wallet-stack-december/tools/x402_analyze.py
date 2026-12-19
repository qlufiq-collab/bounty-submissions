#!/usr/bin/env python3
"""x402-style payments tied to poidh wallets. Input: data/x402_logs.json (tools/x402scan2.py), data/claims_stack.csv.
Output: <dir>/data/x402.json and <dir>/x402_section.html (dir = argv[1], default .) (picked up by tools/build_site.py). stdlib only.
An 'AuthorizationUsed' event of USDC (EIP-3009) whose authorizer is a poidh claimant = that wallet signed a gasless USDC payment, the scheme x402 uses.
Settlers/payees are not identified, so this is 'x402-style'. Unit of the share tables: wallets with at least one claim in the window."""
import csv, json, collections, datetime, urllib.request, sys
X = json.load(open("data/x402_logs.json")); rows = list(csv.DictReader(open("data/claims_stack.csv")))
def blk_ts(b):
    rq = urllib.request.Request("https://base-rpc.publicnode.com", data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_getBlockByNumber", "params": [hex(b), False]}).encode(), headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    return int(json.load(urllib.request.urlopen(rq, timeout=60))["result"]["timestamp"], 16)
t0, t1 = blk_ts(X["from_block"]), blk_ts(X["to_block"]); utc = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%Y-%m-%d")
ev = collections.defaultdict(list)
for e in X["events"]: ev[e["wallet"]].append(e)
W = [r for r in rows if r["ts"] and t0 <= int(r["ts"]) <= t1]
byw = collections.defaultdict(list)
for r in W: byw[r["claimant"]].append(r)
def kind(rs):
    if any(r["gt_1550"] == "1" or r["gt_dec"] == "1" for r in rs): return "selfdeclared"
    c = collections.Counter(r["stack_class"] for r in rs).most_common(1)[0][0]
    return {"consumer": "consumer", "eoa": "eoa", "relayed": "relayed"}.get(c, "other7702")
groups = collections.defaultdict(lambda: [0, 0])
for w, rs in byw.items():
    k = kind(rs); groups[k][0] += 1; groups[k][1] += 1 if w in ev else 0
# claims preceded by a payment of the same wallet in the 3 hours before the claim
links = []
for r in W:
    es = [e for e in ev.get(r["claimant"], []) if 0 <= int(r["ts"]) - e["ts"] <= 10800]
    if es: links.append(dict(claim_id=int(r["claim_id"]), indexer_claim_id=int(r["claim_id"]) + 5316, bounty=int(r["bounty_id"]) + 986, wallet=r["claimant"], minutes_before=round((int(r["ts"]) - max(e["ts"] for e in es)) / 60), payments=len(es), pay_tx=es[-1]["tx"], cls=r["stack_class"], selfdeclared=r["gt_1550"] == "1" or r["gt_dec"] == "1"))
by_cls = collections.Counter(l["cls"] for l in links); n_by_cls = collections.Counter(r["stack_class"] for r in W)
out = dict(window=dict(from_block=X["from_block"], to_block=X["to_block"], from_utc=utc(t0), to_utc=utc(t1)), events=len(X["events"]), wallets_with_events=len(ev), wallets_in_window=len(byw), claims_in_window=len(W),
           wallet_groups={k: dict(wallets=v[0], with_payment=v[1], share=round(v[1] / v[0], 4)) for k, v in groups.items()},
           claims_with_payment_3h={c: dict(claims=n_by_cls[c], linked=by_cls.get(c, 0), share=round(by_cls.get(c, 0) / n_by_cls[c], 4)) for c in n_by_cls}, links_total=len(links), links_selfdeclared=sum(1 for l in links if l["selfdeclared"]), links=sorted(links, key=lambda l: l["minutes_before"])[:40])
OUT = (sys.argv[1] if len(sys.argv) > 1 else ".").rstrip("/") + "/"
json.dump(out, open(OUT + "data/x402.json", "w"), indent=1)
pc = lambda x, d=1: f"{x * 100:.{d}f}%"
G = out["wallet_groups"]; name = dict(selfdeclared="Self-declared agents", consumer="Consumer smart wallets", eoa="Plain keys (EOA)", relayed="Relayed / sponsored", other7702="Other EIP-7702")
trs = "".join(f'<tr><td>{name[k]}</td><td>{G[k]["wallets"]}</td><td>{G[k]["with_payment"]}</td><td>{pc(G[k]["share"])}</td></tr>' for k in ("selfdeclared", "eoa", "relayed", "consumer", "other7702") if k in G)
lk = out["claims_with_payment_3h"]; pays = ["<tr><td>%s</td><td>%d</td><td>%d</td><td>%s</td></tr>" % (c, v["claims"], v["linked"], pc(v["share"])) for c, v in sorted(lk.items(), key=lambda kv: -kv[1]["claims"])]
html = f'''<section id="x402" class="wrap reveal">
  <h2>Payments: wallets that pay before they claim <span class="tag v">Verified</span></h2>
  <p class="sub">A strong agent trait is paying for a service by signing a gasless USDC authorization (EIP-3009, the scheme x402 uses) and then filing a claim about it. We read every USDC <code>AuthorizationUsed</code> event whose authorizer is a poidh claimant, {out["window"]["from_utc"]} to {out["window"]["to_utc"]} (the range public nodes still serve): {out["events"]} events from {out["wallets_with_events"]} wallets. Settlers and payees are not labelled, so this is "x402-style".</p>
  <div class="tablewrap"><table><thead><tr><th>Wallets with a claim in the window, by kind</th><th>Wallets</th><th>With at least one such payment</th><th>Share</th></tr></thead><tbody>{trs}</tbody></table></div>
  <p class="sub">A wallet counts once, as self-declared if it ever disclosed, otherwise by the signer type of most of its claims. {out["links_total"]} claims ({out["links_selfdeclared"]} by self-declared agents) were filed by a wallet that had made such a payment in the three hours before. Examples with transaction hashes are in <code>data/x402.json</code>.</p>
  <p class="sub">Read it as direction, not as a count: paying with a signed authorization is typical of agents, but people do it too, and only {out["wallets_with_events"]} of {out["wallets_in_window"]} wallets in the window have any such payment. It points the same way as the wallet signal (self-declared agents highest, consumer wallets low). Relayed wallets show none, so this signal says nothing for or against reading relayed claims as agents.</p>
  <details><summary>Table: claims preceded by a payment from the same wallet within 3 hours</summary><div class="tablewrap"><table><thead><tr><th>Signer type of the claim</th><th>Claims in window</th><th>With a payment in the previous 3 h</th><th>Share</th></tr></thead><tbody>{"".join(pays)}</tbody></table></div></details>
</section>
'''
open(OUT + "x402_section.html", "w").write(html)
print(json.dumps(out["wallet_groups"]), out["links_total"], out["links_selfdeclared"], out["events"], out["wallets_with_events"])
