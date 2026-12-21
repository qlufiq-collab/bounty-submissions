#!/usr/bin/env python3
"""Every derived number in the 1604 report, from the published inputs below (stdlib only; python3 calc.py).
Inputs are quoted from the abstracts/full texts linked in index.html; assumptions are marked ASSUMPTION."""
import json

BW = 70.0                      # kg adult. ASSUMPTION (same body weight the competing entries use)
TDI_EFSA = 0.2                 # ng/kg bw/day, EFSA 2023 (PMC10113887)
TDI_BFR = 200.0                # ng/kg bw/day = 0.2 ug/kg, BfR opinion 018/2023
DIET_MEAN = (126.0, 132.0)     # ng/kg/day, EFSA 2023 Table 22 (from EFSA 2015), mean adults 18-65 (men 126, women 132)
TRANSFER_UG = 1.0              # ug per 5 s dry hold, Biedermann 2010 (range 0.2-6; ~10x if wet/greasy)
CASHIER_MAX_UG_DAY = 71.0      # ug/day transferred, 10 h/day at the till, Biedermann 2010 projection
ABSORB = {                     # fraction of applied BPA absorbed through skin in 24 h
    "EFSA measured low (2.3%)": 0.023, "Tsykhotska 2026 absorbed (5.1%)": 0.051,
    "EFSA measured high (8.6%)": 0.086, "EFSA working value (10%)": 0.10,
    "Reale 2021 (25%)": 0.25, "Zalko 2011 human explants (46%)": 0.46}
NDAW_BPA_UG_L = (8.92, 3.54)   # median urinary total BPA, cashiers vs controls, Ndaw 2016 (n=90 / 44)
NDAW_BPA_UG_G = (6.76, 2.89)   # same, creatinine-adjusted
URINE_L_DAY = (1.0, 2.0)       # ASSUMPTION: adult urine volume
CREAT_G_DAY = (1.0, 1.8)       # ASSUMPTION: adult creatinine excretion
RCT_ORAL_NG_KG = 50_000.0      # 50 ug/kg/day x 5 days, JCEM 2026 (PMC13466951)
RCT_URINE_RISE_UG_L = 268.7    # +268,700 pg/mL, same trial
EHRLICH_RISE_UG_L = 5.8 - 1.8  # geometric means before/after 2 h bare-hand handling, JAMA 2014

out = {}
def r(x, n=2): return round(x, n)

touch = {}
for k, f in ABSORB.items():
    d = TRANSFER_UG * 1000 * f / BW                     # ng/kg
    touch[k] = dict(ng_per_kg=r(d), x_efsa_tdi=r(d / TDI_EFSA, 1), pct_of_mean_diet=r(100 * d / (sum(DIET_MEAN) / 2), 2))
out["one_dry_5s_touch"] = touch
d10 = TRANSFER_UG * 1000 * 0.10 / BW
out["one_wet_touch_x10_at_EFSA_10pct"] = dict(ng_per_kg=r(10 * d10), pct_of_mean_diet=r(100 * 10 * d10 / 129, 1))
out["entry10880_check_1ug_counted_as_100pct_absorbed"] = dict(ng_per_kg=r(TRANSFER_UG * 1000 / BW), x_efsa_tdi=r(TRANSFER_UG * 1000 / BW / TDI_EFSA, 1),
        note="the '~71x' in that table equals 100% absorption of the transferred 1 ug; at EFSA's 10% it is ~7x")
bu = {k: r(CASHIER_MAX_UG_DAY * 1000 * f / BW, 1) for k, f in ABSORB.items()}
out["cashier_bottom_up_ng_per_kg_day"] = bu
ex_vol = [(NDAW_BPA_UG_L[0] - NDAW_BPA_UG_L[1]) * v * 1000 / BW for v in URINE_L_DAY]
ex_cr = [(NDAW_BPA_UG_G[0] - NDAW_BPA_UG_G[1]) * c * 1000 / BW for c in CREAT_G_DAY]
out["cashier_top_down_excess_ng_per_kg_day"] = dict(by_urine_volume=[r(x, 0) for x in ex_vol], by_creatinine=[r(x, 0) for x in ex_cr],
        overall=[r(min(ex_vol + ex_cr), 0), r(max(ex_vol + ex_cr), 0)])
lo, hi = min(ex_vol + ex_cr), max(ex_vol + ex_cr)
diet = sum(DIET_MEAN) / 2
out["verdict_flip_by_yardstick"] = {
    "adult_mean_diet_x_EFSA_TDI": r(diet / TDI_EFSA, 0), "adult_mean_diet_fraction_of_BfR_TDI": r(diet / TDI_BFR, 2),
    "cashier_total_(diet+excess)_ng_per_kg_day": [r(diet + lo, 0), r(diet + hi, 0)],
    "cashier_total_fraction_of_BfR_TDI": [r((diet + lo) / TDI_BFR, 2), r((diet + hi) / TDI_BFR, 2)],
    "shopper_one_touch_(10%)_fraction_of_BfR_TDI": r(d10 / TDI_BFR, 4)}
out["oral_RCT_scale"] = dict(oral_dose_x_mean_diet=r(RCT_ORAL_NG_KG / diet, 0), oral_dose_x_cashier_excess=[r(RCT_ORAL_NG_KG / hi, 0), r(RCT_ORAL_NG_KG / lo, 0)],
        oral_dose_x_EFSA_TDI=int(RCT_ORAL_NG_KG / TDI_EFSA), urine_rise_ratio_vs_Ehrlich=r(RCT_URINE_RISE_UG_L / EHRLICH_RISE_UG_L, 0))
out["BPS_over_BPA_skin_uptake_ratio"] = {"Reale 2021 absorbed 0.4/25": r(0.4 / 25, 3), "Liu 2019 permeability 0.009/0.036": r(0.009 / 0.036, 2),
        "Tsykhotska 2026 dermal delivery 8.7/16.1": r(8.7 / 16.1, 2), "Tsykhotska 2026 absorbed (<1)/5.1": "<" + str(r(1 / 5.1, 2))}
out["cashier_51_ng_median_scaled_by_BPS_ratio"] = {"ratio 0.016": r(51 * 0.016, 1), "ratio 0.25": r(51 * 0.25, 1), "ratio 0.54": r(51 * 0.54, 1)}
print(json.dumps(out, indent=1, ensure_ascii=False))
json.dump(out, open("calc_output.json", "w"), indent=1)
