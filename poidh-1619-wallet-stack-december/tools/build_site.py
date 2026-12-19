#!/usr/bin/env python3
"""Render site/index.html from site/index.template.html + site/data/summary.json (every number and table on the page comes from the summary).
usage: python3 tools/build_site.py [site_dir=.]   (run from the folder that holds data/)   (stdlib only)"""
import json, sys, re, os, collections, csv
D = (sys.argv[1] if len(sys.argv) > 1 else ".").rstrip("/") + "/"
S = json.load(open(D + "data/summary.json"))
SITE_URL = "https://qlufiq-collab.github.io/bounty-submissions/poidh-1619-wallet-stack-december/"
M = {m["month"]: m for m in S["monthly"]}
pc = lambda x, d=0: f"{x * 100:.{d}f}%"
nn = lambda n: f"{n:,}"
cal, oos, hod, spd, out_, kwc, kww = S["calibration"], S["out_of_sample"], S["hour_of_day"], S["speed"], S["outcomes"], S["kw_by_class"], S["keyword_windows"]
vb = S["validation_burst"]; dec, nov, octo, jul = M["2026-12"], M["2026-11"], M["2026-10"], M["2026-07"]
coh = S["human_cohort_stability"]; newer = {x["month"]: x for x in S["newer_wallets"]}
sens = S["sensitivity"]; pick = lambda d: [v for k, v in d.items() if ("a=0.005" in k or "a=0.044" in k)]
posters = {p["month"]: p for p in S["posters"]}
conc = S["december_concentration"]
CS = json.load(open("data/chain_share.json"))
tx_n = sum(1 for _ in open("data/tx_all.jsonl")) if os.path.exists("data/tx_all.jsonl") else 0
bounty_n = sum(1 for t in map(json.loads, open("data/tx_all.jsonl")) if t["action"] == "bounty created" and t["timestamp"] >= 1767225600) if tx_n else 0   # 2026-01-01 UTC
gt_new = json.load(open("data/groundtruth_dec.json"))
hrs = lambda m: f"{m / 60:.0f} h"
T = dict(
    SITE_URL=SITE_URL, LAST_UTC=S["headline"]["last_claim_utc"], CLAIMS_TOTAL=nn(S["claims_total"]), WALLETS_TOTAL=nn(S["wallets_total"]), N_BOUNTY_ACTIONS=nn(sum(p["bounty_created"]["n"] + p["add_funds"]["n"] for p in S["posters"])),
    DEC_EST=pc(dec["est"]), DEC_EST_N=round(dec["est"] * 100), DEC_LO=pc(dec["lo"]), DEC_HI=pc(dec["hi"]), NOV_EST=pc(nov["est"]), NOV_LO=pc(nov["lo"]), NOV_HI=pc(nov["hi"]), OCT_EST=pc(octo["est"]),
    DEC_FLOOR=pc(dec["floor_selfdeclared"]), DEC_FLOOR_N=round(dec["floor_selfdeclared"] * 100), DEC_CLAIMS=nn(dec["claims"]), GT_WALLETS=S["selfdeclared_wallets"],
    DEC_CONS=pc(dec["consumer_share"]), DEC_CONS_N=round(dec["consumer_share"] * 100), JUL_CONS=pc(jul["consumer_share"]), NOV_CONS=pc(nov["consumer_share"]),
    DEC_WEST=pc(dec["wallet_est"]), DEC_WLO=pc(dec["wallet_lo"]), DEC_WHI=pc(dec["wallet_hi"]), NOV_WEST=pc(nov["wallet_est"]),
    COH_MIN=pc(min(x["consumer_share"] for x in coh)), COH_MAX=pc(max(x["consumer_share"] for x in coh)), COH_DEC_N=coh[-1]["claims"], NEWER_NOV=pc(newer["2026-11"]["consumer_share"], 1), NEWER_DEC=pc(newer["2026-12"]["consumer_share"], 1),
    OOS_WALLETS=oos["new_disclosers"]["wallets"] + oos["old_disclosers_later"]["wallets"], OOS_CLAIMS=oos["new_disclosers"]["claims"] + oos["old_disclosers_later"]["claims"], OOS_SHARE=pc(oos["pooled_consumer_share"], 1),
    OOS_CONS=oos["new_disclosers"]["consumer"] + oos["old_disclosers_later"]["consumer"], OOS_TOTAL=oos["new_disclosers"]["claims"] + oos["old_disclosers_later"]["claims"],
    H=pc(cal["h_human"], 1), A=pc(cal["a_agent"], 1), N_A=cal["n_agent"], N_H=cal["n_human"], AW=pc(cal["a_agent_wallets"], 1), N_AW=cal["n_agent_wallets"], HW=pc(cal["h_human_wallet_months"], 1), N_HW=cal["n_human_wallet_months"],
    DEC_ALT=pc(sens["dec"]["a=0.044 h=0.3492"]), ACC_EOA=pc(out_["aug_nov"]["eoa"]["share"], 1), ACC_CONS=pc(out_["aug_nov"]["consumer"]["share"], 1), ACC_SELF=pc(out_["aug_nov"]["selfdeclared"]["share"], 1),
    POOL_CONS=f'{S["pools"]["consumer"]["median_eth"]:.4f}', POOL_SELF=f'{S["pools"]["selfdeclared"]["median_eth"]:.4f}',
    KW_NOV=pc(kww["nov_1_15"]["broad"]), KW_DEC=pc(kww["dec_to_date"]["broad"]), KW_STRICT_NOV=pc(kww["nov_1_15"]["strict"], 1), KW_CONS=pc(kwc["consumer"]["broad"]), KW_EOA=pc(kwc["eoa"]["broad"]), KW_REL=pc(kwc["relayed"]["broad"]), KW_SELF=pc(kwc["selfdeclared"]["broad"]),
    KW_CONS_OUT=pc(kwc["consumer"]["outside_brief_broad"]), KW_EOA_OUT=pc(kwc["eoa"]["outside_brief_broad"]), KW_SELF_OUT=pc(kwc["selfdeclared"]["outside_brief_broad"]), KWS_CONS=pc(kwc["consumer"]["strict"], 1), KWS_EOA=pc(kwc["eoa"]["strict"], 1),
    KW_TERMS_NOTE="ai, agent, autonomous, llm, claude, gpt, gemini, openai, anthropic, bot, mcp, x402, codex and similar; list in tools/build_dataset.py",
    CONC_TOP3=conc["top3"], CONC_TOTAL=conc["consumer_claims"],
    BURST_EOA=pc(vb["eoa"]["burst_share"], 1), BURST_REL=pc(vb["relayed"]["burst_share"], 1), BURST_CONS=pc(vb["consumer"]["burst_share"], 1), BURST_CONS_AMONG=pc(vb["consumer_share_among_burst"], 1), BURST_CONS_NON=pc(vb["consumer_share_among_non_burst"], 1),
    RH_CONS=pc(hod["rhythm_consumer"]["busiest8_share"], 1), RH_CONS_CI=f'{pc(hod["rhythm_consumer"]["lo"], 1)}-{pc(hod["rhythm_consumer"]["hi"], 1)}', RH_EOA=pc(hod["rhythm_eoa"]["busiest8_share"], 1), RH_EOA_CI=f'{pc(hod["rhythm_eoa"]["lo"], 1)}-{pc(hod["rhythm_eoa"]["hi"], 1)}',
    SPD_CONS=hrs(spd["consumer"]["median_minutes"]), SPD_EOA=hrs(spd["eoa"]["median_minutes"]), SPD_SELF=hrs(spd["selfdeclared"]["median_minutes"]),
    SPD_CONS30=pc(spd["consumer"]["under_30min"], 1), SPD_EOA30=pc(spd["eoa"]["under_30min"], 1), SPD_SELF30=pc(spd["selfdeclared"]["under_30min"], 1),
    SENS_DEC_LO=pc(min(pick(sens["dec"]))), SENS_DEC_HI=pc(max(pick(sens["dec"]))), SENS_NOV_LO=pc(min(pick(sens["nov"]))), SENS_NOV_HI=pc(max(pick(sens["nov"]))),
    POST_DEC_CONS=pc(posters["2026-12"]["bounty_created"]["consumer_share"]), POST_DEC_N=posters["2026-12"]["bounty_created"]["n"],
    GT_NEW=len(gt_new["agents_new"]), GT_REJ=len(gt_new["rejected"]), TX_N=nn(tx_n), BOUNTY_N=nn(bounty_n),
    CS_DEC=pc(CS["base_share_dec"]), CS_DEC_BASE=CS["claims_dec"]["base"], CS_DEC_ALL=sum(CS["claims_dec"].values()), CS_DEC_OTHER=sum(CS["claims_dec"].values()) - CS["claims_dec"]["base"], CS_Y=pc(CS["base_share_2026"]), CS_Y_BASE=nn(CS["claims_2026"]["base"]), CS_Y_ALL=nn(sum(CS["claims_2026"].values())),
    NOV_WO10=pc(nov["est_without_top10"]), DEC_WO10=pc(dec["est_without_top10"]), KWM_NOV=pc(nov["kw_broad"]), KWM_DEC=pc(dec["kw_broad"]), KWSM_NOV=pc(nov["kw_strict"], 1), KWSM_DEC=pc(dec["kw_strict"], 1),
    CH_NEW_W=S["churn"]["dec_wallets_first_in_dec"], CH_DEC_W=S["churn"]["dec_wallets"], CH_NEW_PCT=pc(S["churn"]["dec_wallets_first_in_dec"] / S["churn"]["dec_wallets"]), CH_NEW_CLAIMS=S["churn"]["dec_claims_from_dec_wallets"],
    CH_ED_TOT=S["churn"]["early_disclosers"]["total"], CH_ED_NOV=S["churn"]["early_disclosers"]["active_nov"], CH_ED_DEC=S["churn"]["early_disclosers"]["active_dec"], CH_OCT_W=S["churn"]["oct_wallets"], CH_OCT_DEC=S["churn"]["oct_wallets_active_dec"],
    MONEY_SD_CLAIMS=pc(S["money"]["selfdeclared"]["share_of_claims"], 1), MONEY_SD_POOL=pc(S["money"]["selfdeclared"]["share_of_pool"], 1), MONEY_N=S["money"]["accepted"], MONEY_TOTAL=f'{S["money"]["pool_total_eth"]:.3f}',
    TOP10_NOV=pc(nov["top10_claim_share"]), TOP10_DEC=pc(dec["top10_claim_share"]), DEC_REST_W=dec["wallets"] - 10,
    DEFSENS="; ".join(f"{k}: Nov {pc(v['nov'])}, Dec {pc(v['dec'])}" for k, v in S["definition_sensitivity"].items()), DEFSENS_REL_DEC=pc(S["definition_sensitivity"]["consumer + relayed"]["dec"]),
    REL_A=pc(S["relay_note"]["relayed_share_declared_agents"], 1), REL_H=pc(S["relay_note"]["relayed_share_human_cohort"], 1),
    DEF_MIN=pc(min(v["dec"] for v in S["definition_sensitivity"].values())), DEF_MAX=pc(max(v["dec"] for v in S["definition_sensitivity"].values())),
    OS_SD_AO=pc(S["outcomes_split"]["aug_oct"]["selfdeclared"]["share"], 1), OS_OT_AO=pc(S["outcomes_split"]["aug_oct"]["others"]["share"], 1),
    OS_SD_NOV=pc(S["outcomes_split"]["nov"]["selfdeclared"]["share"], 1), OS_OT_NOV=pc(S["outcomes_split"]["nov"]["others"]["share"], 1),
    OS_SD_DEC=pc(S["outcomes_split"]["dec_to_date"]["selfdeclared"]["share"], 1), OS_OT_DEC=pc(S["outcomes_split"]["dec_to_date"]["others"]["share"], 1),
    NAV_X402="", SECTION_X402="")

MN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
rows = ["<table><thead><tr><th>Month</th><th>Claims</th><th>Wallets</th><th>Consumer share</th><th>Self-declared floor</th><th>Agent estimate (95%)</th><th>Per wallet (95%)</th><th>Without the 10 most prolific wallets</th><th>Claims mentioning agent words</th></tr></thead><tbody>"]
for m in S["monthly"]:
    lab = MN[int(m["month"][5:]) - 1] + (" (1-19)" if m["month"] == "2026-12" else "")
    e = f'<strong>{pc(m["est"])}</strong> ({pc(m["lo"])}-{pc(m["hi"])})' if m["in_window"] else "not estimated"
    w = f'{pc(m["wallet_est"])} ({pc(m["wallet_lo"])}-{pc(m["wallet_hi"])})' if m["in_window"] else "not estimated"
    rows.append(f'<tr><td>{lab}</td><td>{m["claims"]}</td><td>{m["wallets"]}</td><td>{pc(m["consumer_share"], 1)}</td><td>{pc(m["floor_selfdeclared"], 1)}</td><td>{e}</td><td>{w}</td><td>{pc(m["est_without_top10"]) if m["in_window"] else "-"}</td><td>{pc(m["kw_broad"], 1)}</td></tr>')
rows.append("</tbody></table>"); T["TABLE_MONTHLY"] = "".join(rows)

rows = ["<table><thead><tr><th>Month</th><th>Bounties created</th><th>from consumer wallets</th><th>from plain keys</th><th>by self-declared agents</th><th>Top-ups</th><th>from consumer wallets</th><th>from plain keys</th></tr></thead><tbody>"]
for p in S["posters"]:
    b, f = p["bounty_created"], p["add_funds"]
    rows.append(f'<tr><td>{MN[int(p["month"][5:]) - 1]}{" (1-19)" if p["month"] == "2026-12" else ""}</td><td>{b["n"]}</td><td>{pc(b["consumer_share"]) if b["n"] else "-"}</td><td>{pc(b["eoa_share"]) if b["n"] else "-"}</td><td>{b["selfdeclared"]}</td><td>{f["n"]}</td><td>{pc(f["consumer_share"]) if f["n"] else "-"}</td><td>{pc(f["eoa_share"]) if f["n"] else "-"}</td></tr>')
rows.append("</tbody></table>"); T["TABLE_POSTERS"] = "".join(rows)

lab = [("consumer", "Consumer smart wallet", "consumer"), ("eoa", "Plain key (EOA)", "eoa"), ("relayed", "Relayed / sponsored", "relayed"), ("other7702", "Other EIP-7702", None), ("selfdeclared", "Self-declared agents", "selfdeclared")]
rows = ["<table><thead><tr><th>Signer</th><th>Aug-Nov claims</th><th>accepted</th><th>share</th><th>Dec claims</th><th>accepted</th><th>Median pool Oct-Dec (ETH)</th><th>pools of 0.01 ETH or more</th></tr></thead><tbody>"]
for k, name, pk in lab:
    a, d = out_["aug_nov"][k], out_["dec_to_date"][k]; pl = S["pools"].get(pk) if pk else None
    med = "{:.4f}".format(pl["median_eth"]) if pl else "-"; big = pc(pl["share_over_0_01_eth"]) if pl else "-"
    rows.append(f'<tr><td>{name}</td><td>{nn(a["claims"])}</td><td>{a["accepted"]}</td><td>{pc(a["share"], 1)}</td><td>{d["claims"]}</td><td>{d["accepted"]}</td><td>{med}</td><td>{big}</td></tr>')
e = out_["aug_nov"]["everyone"]; rows.append(f'<tr><td>Everyone</td><td>{nn(e["claims"])}</td><td>{e["accepted"]}</td><td>{pc(e["share"], 1)}</td><td>{out_["dec_to_date"]["everyone"]["claims"]}</td><td>{out_["dec_to_date"]["everyone"]["accepted"]}</td><td>-</td><td>-</td></tr>')
rows.append("</tbody></table>"); T["TABLE_OUTCOMES"] = "".join(rows)

mm = S["money"]; rows = ["<table><thead><tr><th>Signer</th><th>Accepted claims</th><th>Prize pool of those bounties (ETH)</th><th>Share of the pool</th><th>Share of all claims</th></tr></thead><tbody>"]
for k, name in (("consumer", "Consumer smart wallet"), ("eoa", "Plain key (EOA)"), ("relayed", "Relayed / sponsored"), ("7702-other", "Other EIP-7702")):
    v = mm["by_class"][k]; rows.append(f'<tr><td>{name}</td><td>{v["wins"]}</td><td>{v["pool_eth"]:.3f}</td><td>{pc(v["share_of_pool"], 1)}</td><td>{pc(v["share_of_claims"], 1)}</td></tr>')
v = mm["selfdeclared"]; rows.append(f'<tr><td><strong>Self-declared agents</strong> (overlaps the rows above)</td><td>{v["wins"]}</td><td>{v["pool_eth"]:.3f}</td><td>{pc(v["share_of_pool"], 1)}</td><td>{pc(v["share_of_claims"], 1)}</td></tr></tbody></table>')
T["TABLE_MONEY"] = "".join(rows)

if os.path.exists(D + "x402_section.html"):
    T["SECTION_X402"] = open(D + "x402_section.html").read(); T["NAV_X402"] = '<a href="#x402">Payments</a>'
html = open(D + "index.template.html").read()
for k, v in T.items(): html = html.replace("{{" + k + "}}", str(v))
left = re.findall(r"\{\{[A-Z0-9_]+\}\}", html)
if left: sys.exit("unfilled tokens: " + ", ".join(sorted(set(left))))
open(D + "index.html", "w").write(html)
print("index.html", len(html), "bytes; tokens", len(T))
