#!/usr/bin/env python3
"""Build all2026.json ("all of poidh in 2026") from poidh's public bounty JSON.

usage: python3 snapshot.py [out.json] [cache-dir]

One request every 1.5 s (poidh rate limits bursts), with long pauses on HTTP 429. Finished records can be cached on disk.

Walks each chain from the newest bounty id downwards until it has seen 40 bounties in a row created before 2026.
Only https://poidh.xyz/<chain>/bounty/<id>/data is read. A record that cannot be fetched stops the build instead of
being counted as empty.
"""
import collections
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

Y0 = 1767225600  # 2026-01-01 UTC
Y1 = 1798761600  # 2027-01-01 UTC
CHAINS = {"base": 1592, "arbitrum": 345, "mainnet": 53}  # a recent id per chain; newer ones are probed
UA = {"User-Agent": "poidh-wrapped-snapshot/1.0"}
KINDS = [  # keep in step with stats.js
    ("Test runs", r"\btest(s|ing)?\b"),
    ("Building things", r"\b(app|game|build|code|site|website|tool|bot|dashboard|agent|skill|extension|api|contract|deploy|wallet|data)s?\b"),
    ("Art and memes", r"\b(art|draw|drawing|paint|design|meme|logo|sticker|poster|illustration|sketch|portrait)s?\b"),
    ("Video and music", r"\b(video|film|clip|reel|record|sing|song|rap|karaoke|music)s?\b"),
    ("Skate and sport", r"\b(kickflip|flip|skate|skateboard|snowboard|noseslide|trick|ollie|golf|footy|ball|surf|sport|goal|gym)s?\b"),
    ("Food and drink", r"\b(food|cook|pizza|donut|coffee|beer|pancake|dog|drink|eat|meal|cake)s?\b"),
    ("Words and ideas", r"\b(write|story|sentence|poem|poetry|idea|thread|essay|name|explain|quote|joke|word|feedback)s?\b"),
    ("Helping out", r"\b(help|crowdfund|crowdfunding|support|cleanup|clean|donate|restoration|repair|rescue)s?\b"),
    ("Meet-ups and events", r"\b(meet|attend|party|event|hunt|egg|conference|concert|ethdenver|zaostock)s?\b"),
    ("Out in the world", r"\b(outside|outdoor|walk|run|hike|travel|nature|plant|tree|beach|street|sunset|sunrise|drain)s?\b"),
    ("Photos", r"\b(pic|pics|photo|photography|photograph|picture|selfie|snap|shot|screenshot)s?\b"),
    ("Spreading the word", r"\b(share|post|tweet|cast|follow|farcaster|referral|repost|promote)s?\b"),
]


DELAY = float(os.environ.get("SNAPSHOT_DELAY", "1.5"))
_last = [0.0]


def get(url, tries=8):
    """Return the JSON at url, None for a 404, raise if it keeps failing."""
    for attempt in range(tries):
        time.sleep(max(0.0, _last[0] + DELAY - time.monotonic()))
        _last[0] = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err, pause = e, (60 if e.code == 429 else 3) * (attempt + 1)
        except Exception as e:  # network hiccup
            err, pause = e, 3 * (attempt + 1)
        print(f"  retry in {pause}s: {url}: {err}", file=sys.stderr)
        time.sleep(pause)
    raise RuntimeError(f"giving up on {url}: {err}")


CACHE = None


def bounty(chain, i):
    path = CACHE and os.path.join(CACHE, f"{chain}_{i}.json")
    if path and os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    rec = get(f"https://poidh.xyz/{chain}/bounty/{i}/data")
    if path and rec is not None:
        with open(path, "w") as f:
            json.dump(rec, f)
    return rec


def newest(chain, start):
    i, missing, last = start, 0, start
    while missing < 4:
        i += 1
        if bounty(chain, i) is None:
            missing += 1
        else:
            missing, last = 0, i
    return last


def walk(chain, start):
    top = newest(chain, start)
    found, old, scanned = [], 0, 0
    for bid in range(top, -1, -1):
        rec = bounty(chain, bid)
        if rec is None:
            continue
        scanned += 1
        t = int(rec.get("createdAt") or 0)
        if t < Y0:
            old += 1
            if old >= 40:
                break
            continue
        old = 0
        if t < Y1:
            rec["_chain"], rec["_id"] = chain, bid
            found.append(rec)
        if scanned % 50 == 0:
            print(f"  {chain}: at id {bid}, {len(found)} found", file=sys.stderr, flush=True)
    print(f"{chain}: newest {top}, scanned {scanned}, in 2026: {len(found)}", file=sys.stderr)
    return found, scanned


def short(a):
    return a[:6] + "…" + a[-4:]


def main():
    global CACHE
    out = sys.argv[1] if len(sys.argv) > 1 else "all2026.json"
    if len(sys.argv) > 2:
        CACHE = sys.argv[2]
        os.makedirs(CACHE, exist_ok=True)
    records, scanned = [], 0
    for chain, start in CHAINS.items():
        r, n = walk(chain, start)
        records += r
        scanned += n
    records = [r for r in records if (r.get("currency") or "eth") == "eth"]

    names, makers, wins, won_wei = {}, collections.Counter(), collections.Counter(), collections.Counter()
    months, kinds, chains = [0] * 12, collections.Counter(), collections.Counter()
    paid = still = completed = opened = canceled = claims = 0
    for r in records:
        amount = int(r.get("amount") or 0)
        issuer = (r.get("issuer") or "").lower()
        makers[issuer] += 1
        chains[r["_chain"]] += 1
        months[datetime.datetime.fromtimestamp(int(r["createdAt"]), datetime.timezone.utc).month - 1] += 1
        title = r.get("title") or ""
        kinds[next((k for k, rx in KINDS if re.search(rx, title, re.I)), "Everything else")] += 1
        for c in r.get("claims") or []:
            claims += 1
            who = (c.get("issuerAddress") or "").lower()
            label = c.get("issuerName") or (c.get("farcasterHandle") and "@" + c["farcasterHandle"]) or (c.get("twitterHandle") and "@" + c["twitterHandle"])
            if label:
                names[who] = label
            if c.get("isAccepted"):
                wins[who] += 1
                won_wei[who] += amount
        if r.get("isCanceled"):
            canceled += 1
        elif any(c.get("isAccepted") for c in r.get("claims") or []):
            completed += 1
            paid += amount
        else:
            opened += 1
            still += amount

    top_makers = makers.most_common(10)
    for a, _ in top_makers + wins.most_common(10):
        if a not in names:
            acc = get(f"https://poidh.xyz/account/{a}/data") or {}
            p = acc.get("profile") or {}
            label = p.get("name") or (p.get("farcasterHandle") and "@" + p["farcasterHandle"]) or (p.get("twitterHandle") and "@" + p["twitterHandle"])
            names[a] = label or short(a)

    def row(r):
        return {"chain": r["_chain"], "id": r["_id"], "title": (r.get("title") or "")[:90]}

    live = [r for r in records if not r.get("isCanceled")]
    data = {
        "taken": datetime.datetime.now(datetime.timezone.utc).strftime("%d %B %Y %H:%M UTC"),
        "scanned": scanned,
        "bounties": len(records),
        "completed": completed,
        "open": opened,
        "canceled": canceled,
        "claims": claims,
        "makers": len(makers),
        "winners": len(wins),
        "ethPaid": paid / 1e18,
        "ethOpen": still / 1e18,
        "months": months,
        "pots": {f'{r["_chain"]}/{r["_id"]}': str(r["amount"]) for r in records if any(c.get("isAccepted") for c in r.get("claims") or [])},
        "chains": dict(chains),
        "kinds": kinds.most_common(),
        "biggest": [{**row(r), "eth": int(r["amount"]) / 1e18} for r in sorted(live, key=lambda r: int(r.get("amount") or 0), reverse=True)[:10]],
        "crowded": [{**row(r), "claims": len(r.get("claims") or [])} for r in sorted(live, key=lambda r: len(r.get("claims") or []), reverse=True)[:10]],
        "topWinners": [{"address": a, "name": names.get(a, short(a)), "wins": n, "eth": won_wei[a] / 1e18}
                       for a, n in sorted(wins.items(), key=lambda kv: (kv[1], won_wei[kv[0]]), reverse=True)[:10]],
        "topMakers": [{"address": a, "name": names.get(a, short(a)), "count": n} for a, n in top_makers],
    }
    with open(out, "w") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({k: data[k] for k in ("scanned", "bounties", "completed", "open", "canceled", "claims", "makers", "winners", "ethPaid", "ethOpen")}))


if __name__ == "__main__":
    main()
