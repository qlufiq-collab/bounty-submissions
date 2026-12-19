#!/usr/bin/env python3
"""Every number on the site comes from here. stdlib only. Reads data/claims_stack.csv (+ data/bounty_actions_stack.csv) and writes
site/data/summary.json.  usage: python3 tools/analyze.py [data_dir=data] [out_json=data/summary.json]

Calibration is FROZEN to the 1550 definition (published 2026-11-16):
  a = consumer-wallet share of claims by the 38 first-person self-declared agent wallets (to 2026-11-15)
  h = consumer-wallet share of claims by wallets whose first claim was <= 2026-06, in Jul-Sep 2026, minus declared agents
  estimate = clamp(1 - (s - a) / (h - a), 0, 1); 95% interval = 2,000-draw bootstrap over the three samples.
Everything after 2026-11-15 is therefore OUT-OF-SAMPLE for the calibration."""
import csv, json, sys, random, collections, statistics, datetime

D = (sys.argv[1] if len(sys.argv) > 1 else "data").rstrip("/") + "/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/summary.json"
rows = list(csv.DictReader(open(D + "claims_stack.csv")))
for r in rows:
    r["month"] = r["created_utc"][:7]; r["cons"] = r["stack_class"] == "consumer"
    r["gt"] = r["gt_1550"] == "1" or r["gt_dec"] == "1"
    r["ts_i"] = int(r["ts"]) if r["ts"] else None
months = sorted({r["month"] for r in rows})
first = {}
for r in sorted(rows, key=lambda r: (r["ts_i"] or 0)): first.setdefault(r["claimant"], r["month"])

A = [r["cons"] for r in rows if r["gt_1550"] == "1" and r["created_utc"] < "2026-11-16"]
H = [r["cons"] for r in rows if not r["gt"] and first[r["claimant"]] <= "2026-06" and "2026-07" <= r["month"] <= "2026-09"]
a, h = sum(A) / len(A), sum(H) / len(H)
est = lambda s, hh=h, aa=a: min(1.0, max(0.0, 1 - (s - aa) / (hh - aa)))
random.seed(7); R = 2000
def boot(xs):
    out = []
    for _ in range(R):
        sb = sum(random.choices(xs, k=len(xs))) / len(xs); hb = sum(random.choices(H, k=len(H))) / len(H); ab = sum(random.choices(A, k=len(A))) / len(A)
        out.append(est(sb, hb, ab))
    out.sort(); return out[int(.025 * R)], out[int(.975 * R)]
CLASSES = ["eoa", "consumer", "relayed", "7702-other", "contract", "unknown"]
by = collections.defaultdict(list)
for r in rows: by[r["month"]].append(r)
monthly = []
for m in months:
    L = by[m]; n = len(L); xs = [r["cons"] for r in L]; s = sum(xs) / n
    cnt = collections.Counter(r["stack_class"] for r in L)
    top = {w for w, _ in collections.Counter(r["claimant"] for r in L).most_common(10)}
    L2 = [r for r in L if r["claimant"] not in top]; s2 = sum(r["cons"] for r in L2) / max(1, len(L2))
    lo, hi = boot(xs)
    kb = sum(int(r["kw_broad"]) for r in L) / n; ks = sum(int(r["kw_strict"]) for r in L) / n
    nb = [r for r in L if r["kw_brief"] == "0"]; kb_out = sum(int(r["kw_broad"]) for r in nb) / max(1, len(nb))
    monthly.append(dict(month=m, claims=n, wallets=len({r["claimant"] for r in L}), classes={c: cnt.get(c, 0) for c in CLASSES}, consumer_share=round(s, 4),
        floor_selfdeclared=round(sum(r["gt"] for r in L) / n, 4), est=round(est(s), 4), lo=round(lo, 4), hi=round(hi, 4), in_window=m >= "2026-07",
        est_without_top10=round(est(s2), 4), top10_claim_share=round(1 - len(L2) / n, 4),
        kw_broad=round(kb, 4), kw_strict=round(ks, 4), kw_broad_outside_briefs=round(kb_out, 4), claims_outside_kw_briefs=len(nb), burst_share=round(sum(int(r["burst120"]) for r in L) / n, 4)))

# --- wallet-level estimator: every active wallet counts ONCE per month (majority of its claims signed from a consumer wallet), so a few prolific wallets cannot move it.
def wallet_flags(sel):
    bw = collections.defaultdict(list)
    for r in sel: bw[r["claimant"]].append(r["cons"])
    return [sum(v) / len(v) > 0.5 for v in bw.values()]
Aw = wallet_flags([r for r in rows if r["gt_1550"] == "1" and r["created_utc"] < "2026-11-16"])
Hw = []
for m in ("2026-07", "2026-08", "2026-09"):   # one flag per (wallet, month) for the pre-June human cohort
    Hw += wallet_flags([r for r in by[m] if not r["gt"] and first[r["claimant"]] <= "2026-06"])
aw, hw = sum(Aw) / len(Aw), sum(Hw) / len(Hw)
def boot_w(xs):
    out = []
    for _ in range(R):
        sb = sum(random.choices(xs, k=len(xs))) / len(xs); hb = sum(random.choices(Hw, k=len(Hw))) / len(Hw); ab = sum(random.choices(Aw, k=len(Aw))) / len(Aw)
        out.append(est(sb, hb, ab))
    out.sort(); return out[int(.025 * R)], out[int(.975 * R)]
for e in monthly:
    xs = wallet_flags(by[e["month"]]); sw = sum(xs) / len(xs); lo, hi = boot_w(xs)
    e.update(wallet_consumer_share=round(sw, 4), wallet_est=round(est(sw, hw, aw), 4), wallet_lo=round(lo, 4), wallet_hi=round(hi, 4))
wallet_cal = dict(a_agent_wallets=round(aw, 4), n_agent_wallets=len(Aw), h_human_wallet_months=round(hw, 4), n_human_wallet_months=len(Hw))

# --- validation 1: an independent signal (burst posting) must agree with the wallet signal
H2 = [r for r in rows if "2026-07" <= r["month"]]
val_burst = {}
for c in CLASSES:
    L = [r for r in H2 if r["stack_class"] == c]
    if L: val_burst[c] = dict(claims=len(L), burst_share=round(sum(int(r["burst120"]) for r in L) / len(L), 4))
bu = [r for r in H2 if r["burst120"] == "1"]; nb_ = [r for r in H2 if r["burst120"] == "0"]
val_burst["consumer_share_among_burst"] = round(sum(r["cons"] for r in bu) / max(1, len(bu)), 4); val_burst["burst_claims"] = len(bu)
val_burst["consumer_share_among_non_burst"] = round(sum(r["cons"] for r in nb_) / max(1, len(nb_)), 4)

# --- validation 2: time-of-day (UTC) profile of consumer-wallet claims vs everything else, Jul-Dec
def hours(sel):
    c = collections.Counter(datetime.datetime.fromtimestamp(r["ts_i"], datetime.UTC).hour for r in sel if r["ts_i"])
    n = sum(c.values()) or 1; return [round(c.get(i, 0) / n, 4) for i in range(24)]
hod = dict(consumer=hours([r for r in H2 if r["cons"]]), other=hours([r for r in H2 if not r["cons"]]), burst=hours(bu),
           n_consumer=sum(1 for r in H2 if r["cons"]), n_other=sum(1 for r in H2 if not r["cons"]))
def busiest8(hrs):
    c = collections.Counter(hrs); n = sum(c.values()) or 1
    return max(sum(c.get((st + k) % 24, 0) for k in range(8)) for st in range(24)) / n
def rhythm(sel):
    hrs = [datetime.datetime.fromtimestamp(r["ts_i"], datetime.UTC).hour for r in sel if r["ts_i"]]
    b = sorted(busiest8(random.choices(hrs, k=len(hrs))) for _ in range(1000))
    return dict(n=len(hrs), busiest8_share=round(busiest8(hrs), 4), lo=round(b[25], 4), hi=round(b[975], 4))
hod["rhythm_consumer"] = rhythm([r for r in H2 if r["cons"]]); hod["rhythm_eoa"] = rhythm([r for r in H2 if r["stack_class"] == "eoa"])
hod["rhythm_burst"] = rhythm(bu); hod["rhythm_selfdeclared"] = rhythm([r for r in H2 if r["gt"]])

# --- outcomes: accepted share by stack class (immature months flagged)
def acc(sel): return dict(claims=len(sel), accepted=sum(int(r["accepted"]) for r in sel), share=round(sum(int(r["accepted"]) for r in sel) / max(1, len(sel)), 4))
outcomes = {}
for label, lo_m, hi_m in (("aug_nov", "2026-08", "2026-11"), ("dec_to_date", "2026-12", "2026-12")):
    S = [r for r in rows if lo_m <= r["month"] <= hi_m]
    outcomes[label] = dict(consumer=acc([r for r in S if r["cons"]]), eoa=acc([r for r in S if r["stack_class"] == "eoa"]), relayed=acc([r for r in S if r["stack_class"] == "relayed"]),
                           other7702=acc([r for r in S if r["stack_class"] == "7702-other"]), selfdeclared=acc([r for r in S if r["gt"]]), everyone=acc(S))

# self-declared vs everyone else by period: the Aug-Nov pool hides a fall (young claims are still unresolved, so this is a floor that grows with age)
outcomes_split = {}
for label, lo_m, hi_m in (("aug_oct", "2026-08", "2026-10"), ("nov", "2026-11", "2026-11"), ("dec_to_date", "2026-12", "2026-12")):
    S2 = [r for r in rows if lo_m <= r["month"] <= hi_m]
    outcomes_split[label] = dict(selfdeclared=acc([r for r in S2 if r["gt"]]), others=acc([r for r in S2 if not r["gt"]]), consumer=acc([r for r in S2 if r["cons"]]), eoa=acc([r for r in S2 if r["stack_class"] == "eoa"]))

# --- speed: seconds from bounty creation to claim, median by class (Nov 16 - Dec 19)
def med(sel):
    v = [int(r["secs_after_bounty"]) for r in sel if r["secs_after_bounty"] != "" and int(r["secs_after_bounty"]) >= 0]
    return dict(n=len(v), median_minutes=round(statistics.median(v) / 60, 1) if v else None, under_30min=round(sum(1 for x in v if x < 1800) / len(v), 4) if v else None)
W = [r for r in rows if r["created_utc"] >= "2026-11-16"]
speed = dict(consumer=med([r for r in W if r["cons"]]), eoa=med([r for r in W if r["stack_class"] == "eoa"]), relayed=med([r for r in W if r["stack_class"] == "relayed"]),
             other7702=med([r for r in W if r["stack_class"] == "7702-other"]), selfdeclared=med([r for r in W if r["gt"]]))

# --- who posts and who funds (stack of the signer, Jan - Dec 19)
posts = []
try:
    acts = list(csv.DictReader(open(D + "bounty_actions_stack.csv")))
    ab = collections.defaultdict(list)
    for x in acts: ab[(x["created_utc"][:7], x["action"])].append(x)
    for m in sorted({k[0] for k in ab}):
        e = {"month": m}
        for act in ("bounty created", "add funds"):
            L = ab.get((m, act), []); n = len(L)
            e[act.replace(" ", "_")] = dict(n=n, selfdeclared=sum(int(x["gt_agent"]) for x in L), consumer_share=round(sum(x["stack_class"] == "consumer" for x in L) / n, 4) if n else None,
                                           eoa_share=round(sum(x["stack_class"] == "eoa" for x in L) / n, 4) if n else None)
        posts.append(e)
except FileNotFoundError: pass

# --- the estimator's key assumption: pre-agent (first claim <= Jun) wallets keep their consumer share. Check it month by month, out of sample
stab = []
for m in months:
    if m < "2026-07": continue
    L = [r for r in by[m] if not r["gt"] and first[r["claimant"]] <= "2026-06"]
    stab.append(dict(month=m, claims=len(L), wallets=len({r["claimant"] for r in L}), consumer_share=round(sum(r["cons"] for r in L) / len(L), 4) if L else None))
newer = []
for m in months:
    if m < "2026-07": continue
    L = [r for r in by[m] if not r["gt"] and first[r["claimant"]] > "2026-06"]
    newer.append(dict(month=m, claims=len(L), wallets=len({r["claimant"] for r in L}), consumer_share=round(sum(r["cons"] for r in L) / len(L), 4) if L else None))

# --- out-of-sample check of the agent anchor: wallets that disclosed AFTER the calibration was frozen, and the 1550 disclosers' later claims
oos_new = [r for r in rows if r["gt_dec"] == "1" and r["gt_1550"] != "1"]
oos_old = [r for r in rows if r["gt_1550"] == "1" and r["created_utc"] >= "2026-11-16"]
oos = dict(new_disclosers=dict(wallets=len({r["claimant"] for r in oos_new}), claims=len(oos_new), consumer=sum(r["cons"] for r in oos_new)),
           old_disclosers_later=dict(wallets=len({r["claimant"] for r in oos_old}), claims=len(oos_old), consumer=sum(r["cons"] for r in oos_old)))
oos["pooled_consumer_share"] = round((oos["new_disclosers"]["consumer"] + oos["old_disclosers_later"]["consumer"]) / (oos["new_disclosers"]["claims"] + oos["old_disclosers_later"]["claims"]), 4)
oos["consumer_wallets_in_new"] = sorted({r["claimant"][:10] for r in oos_new if r["cons"]}); oos["consumer_wallets_in_old"] = sorted({r["claimant"][:10] for r in oos_old if r["cons"]})
# --- sensitivity of the Nov-Dec estimates to the two calibration anchors
def sens(lo_d, hi_d):
    S = [r["cons"] for r in rows if lo_d <= r["created_utc"][:10] <= hi_d]; sh = sum(S) / len(S); out = {}
    for aa in (0.005, 0.044, 0.10):
        for hh in (0.30, 0.3492, 0.40): out[f"a={aa} h={hh}"] = round(est(sh, hh, aa), 3)
    return out
sensitivity = dict(nov=sens("2026-11-01", "2026-11-30"), dec=sens("2026-12-01", "2026-12-31"))

# --- weekly consumer share since 26 Oct + concentration of the December consumer-wallet claims
weekly = collections.OrderedDict()
for r in rows:
    if r["created_utc"] >= "2026-10-26":
        d = datetime.date.fromisoformat(r["created_utc"][:10]); k = (d - datetime.timedelta(days=d.weekday())).isoformat()
        w_ = weekly.setdefault(k, [0, 0]); w_[0] += 1; w_[1] += r["cons"]
weekly = [dict(week=k, claims=v[0], consumer_share=round(v[1] / v[0], 4), partial=(k == max(weekly))) for k, v in weekly.items()]
dc = collections.Counter(r["claimant"] for r in rows if r["month"] == "2026-12" and r["cons"])
dec_conc = dict(consumer_claims=sum(dc.values()), wallets=len(dc), top3=sum(n for _, n in dc.most_common(3)), top3_share=round(sum(n for _, n in dc.most_common(3)) / sum(dc.values()), 4))

# --- which bounties each kind of signer picks (current pool size of the bounty claimed), Oct-Dec
def pool(sel):
    v = [float(r["bounty_amount_eth"]) for r in sel if r["bounty_amount_eth"] != ""]
    return dict(claims=len(v), median_eth=round(statistics.median(v), 5) if v else None, share_over_0_01_eth=round(sum(1 for x in v if x >= 0.01) / len(v), 4) if v else None)
O = [r for r in rows if r["created_utc"] >= "2026-10-01"]
pools = dict(consumer=pool([r for r in O if r["cons"]]), eoa=pool([r for r in O if r["stack_class"] == "eoa"]), relayed=pool([r for r in O if r["stack_class"] == "relayed"]), selfdeclared=pool([r for r in O if r["gt"]]))
# --- keyword series like the winning 1550 analysis (share of claims that contain agent-related words), same windows it reported
def kwshare(lo_d, hi_d):
    S = [r for r in rows if lo_d <= r["created_utc"][:10] <= hi_d]; return dict(claims=len(S), broad=round(sum(int(r["kw_broad"]) for r in S) / len(S), 4), strict=round(sum(int(r["kw_strict"]) for r in S) / len(S), 4))
kw = dict(jan_aug=kwshare("2026-01-01", "2026-08-31"), nov_1_15=kwshare("2026-11-01", "2026-11-15"), nov_16_30=kwshare("2026-11-16", "2026-11-30"), dec_to_date=kwshare("2026-12-01", "2026-12-31"))

# --- text vs wallet: how often claims signed from each stack mention agent words (Oct-Dec); AI-assisted humans sign from consumer wallets, so a consumer-wallet claim that talks about AI is the 'human using AI tools' bucket
def kwc(sel): return dict(claims=len(sel), broad=round(sum(int(r["kw_broad"]) for r in sel) / len(sel), 4), strict=round(sum(int(r["kw_strict"]) for r in sel) / len(sel), 4), outside_brief_broad=round(sum(int(r["kw_broad"]) for r in sel if r["kw_brief"] == "0") / max(1, sum(1 for r in sel if r["kw_brief"] == "0")), 4))
kw_by_class = dict(consumer=kwc([r for r in O if r["cons"]]), eoa=kwc([r for r in O if r["stack_class"] == "eoa"]), relayed=kwc([r for r in O if r["stack_class"] == "relayed"]), selfdeclared=kwc([r for r in O if r["gt"]]))

# --- churn: who is new, who is gone
dec_rows = [r for r in rows if r["month"] == "2026-12"]; dec_w = {r["claimant"] for r in dec_rows}
fm = lambda w: "<=2026-06" if first[w] <= "2026-06" else first[w]
by_first = collections.Counter(fm(w) for w in dec_w); claims_by_first = collections.Counter(fm(r["claimant"]) for r in dec_rows)
early = {r["claimant"] for r in rows if r["gt_1550"] == "1"}; later_gt = {r["claimant"] for r in rows if r["gt_dec"] == "1" and r["gt_1550"] != "1"}
nov_w = {r["claimant"] for r in rows if r["month"] == "2026-11"}; oct_w = {r["claimant"] for r in rows if r["month"] == "2026-10"}
churn = dict(dec_wallets=len(dec_w), dec_wallets_by_first_claim_month=dict(sorted(by_first.items())), dec_claims_by_first_claim_month=dict(sorted(claims_by_first.items())),
             dec_wallets_first_in_dec=by_first.get("2026-12", 0), dec_claims_from_dec_wallets=claims_by_first.get("2026-12", 0),
             early_disclosers=dict(total=len(early), active_nov=len(early & nov_w), active_dec=len(early & dec_w)), later_disclosers=dict(total=len(later_gt), active_dec=len(later_gt & dec_w)),
             oct_wallets=len(oct_w), oct_wallets_active_dec=len(oct_w & dec_w))
# --- money: bounty pool of the claims that were accepted, Aug-Nov, by signer type (pool = the bounty's current total, so an upper bound of what each win paid)
accd = [r for r in rows if r["accepted"] == "1" and "2026-08" <= r["month"] <= "2026-11" and r["bounty_amount_eth"] != ""]
tot_eth = sum(float(r["bounty_amount_eth"]) for r in accd); win_pool = collections.defaultdict(float); wins = collections.Counter(); all_c = collections.Counter(); sd_claims = 0
for r in rows:
    if "2026-08" <= r["month"] <= "2026-11":
        all_c[r["stack_class"]] += 1; sd_claims += 1 if r["gt"] else 0
for r in accd: win_pool[r["stack_class"]] += float(r["bounty_amount_eth"]); wins[r["stack_class"]] += 1
tc = sum(all_c.values())
money = dict(window="2026-08..2026-11", accepted=len(accd), pool_total_eth=round(tot_eth, 4),
             by_class={k: dict(wins=wins[k], pool_eth=round(win_pool[k], 4), share_of_pool=round(win_pool[k] / tot_eth, 4), share_of_claims=round(all_c[k] / tc, 4)) for k in all_c},
             selfdeclared=dict(wins=sum(1 for r in accd if r["gt"]), pool_eth=round(sum(float(r["bounty_amount_eth"]) for r in accd if r["gt"]), 4), share_of_pool=round(sum(float(r["bounty_amount_eth"]) for r in accd if r["gt"]) / tot_eth, 4), share_of_claims=round(sd_claims / tc, 4)))

# --- sensitivity to the definition of "consumer wallet": the same frozen anchors recomputed when other classes are counted as people-type signers
defs = {"consumer only (headline)": {"consumer"}, "consumer + other 7702 delegates": {"consumer", "7702-other"}, "consumer + relayed": {"consumer", "relayed"}, "consumer + other 7702 + relayed": {"consumer", "7702-other", "relayed"}}
defsens = {}
for name, cs in defs.items():
    isc = lambda r, cs=cs: r["stack_class"] in cs
    a2 = sum(isc(r) for r in rows if r["gt_1550"] == "1" and r["created_utc"] < "2026-11-16") / len(A)
    h2 = sum(isc(r) for r in rows if not r["gt"] and first[r["claimant"]] <= "2026-06" and "2026-07" <= r["month"] <= "2026-09") / len(H)
    e = lambda mon: round(min(1, max(0, (h2 - sum(isc(r) for r in by[mon]) / len(by[mon])) / (h2 - a2))), 4)
    defsens[name] = dict(a=round(a2, 4), h=round(h2, 4), nov=e("2026-11"), dec=e("2026-12"))

# --- how common are relayed claims among declared agents vs the human cohort (why 'relayed' is not counted as a people-type signer)
rel_a = sum(1 for r in rows if r["gt_1550"] == "1" and r["created_utc"] < "2026-11-16" and r["stack_class"] == "relayed") / len(A)
rel_h = sum(1 for r in rows if not r["gt"] and first[r["claimant"]] <= "2026-06" and "2026-07" <= r["month"] <= "2026-09" and r["stack_class"] == "relayed") / len(H)
relay_note = dict(relayed_share_declared_agents=round(rel_a, 4), relayed_share_human_cohort=round(rel_h, 4))

# --- headline windows
def window(lo_d, hi_d):
    S = [r for r in rows if lo_d <= r["created_utc"][:10] <= hi_d]; xs = [r["cons"] for r in S]; s = sum(xs) / len(xs); lo, hi = boot(xs)
    return dict(from_=lo_d, to=hi_d, claims=len(S), consumer_share=round(s, 4), est=round(est(s), 4), lo=round(lo, 4), hi=round(hi, 4), floor=round(sum(r["gt"] for r in S) / len(S), 4))
last = max(r["created_utc"] for r in rows)
head = dict(nov_1_15=window("2026-11-01", "2026-11-15"), nov_16_30=window("2026-11-16", "2026-11-30"), dec_1_to_date=window("2026-12-01", last[:10]), last_claim_utc=last)
labels = collections.Counter(r["stack_label"] for r in rows if r["month"] >= "2026-12")
summary = dict(generated=datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC"), claims_total=len(rows), wallets_total=len({r["claimant"] for r in rows}),
               calibration=dict(a_agent=round(a, 4), n_agent=len(A), h_human=round(h, 4), n_human=len(H), frozen_through="2026-11-15", **wallet_cal),
               headline=head, monthly=monthly, validation_burst=val_burst, hour_of_day=hod, outcomes=outcomes, outcomes_split=outcomes_split, speed=speed, posters=posts,
               december_labels=labels.most_common(12), definition_sensitivity=defsens, relay_note=relay_note, churn=churn, money=money, kw_by_class=kw_by_class, pools=pools, keyword_windows=kw, weekly=weekly, december_concentration=dec_conc, out_of_sample=oos, sensitivity=sensitivity, human_cohort_stability=stab, newer_wallets=newer, selfdeclared_wallets=len({r["claimant"] for r in rows if r["gt"]}), classes=CLASSES)
json.dump(summary, open(OUT, "w"), indent=1)
print("a", round(a, 4), len(A), "h", round(h, 4), len(H), "| wallet-level", wallet_cal)
for m in monthly: print(m["month"], m["claims"], "cons", m["consumer_share"], "floor", m["floor_selfdeclared"], "est", m["est"], (m["lo"], m["hi"]), "kw", m["kw_broad"], m["kw_strict"], "burst", m["burst_share"], "| wallet", m["wallet_consumer_share"], m["wallet_est"], (m["wallet_lo"], m["wallet_hi"]))
print(head)
