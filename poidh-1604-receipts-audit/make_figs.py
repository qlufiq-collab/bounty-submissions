#!/usr/bin/env python3
"""Two data figures from calc_output.json and the absorption numbers quoted in index.html (matplotlib)."""
import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
c = json.load(open("calc_output.json"))
INK, MUTED, BLUE, ORANGE, RED, GREY = "#1f2933", "#52606d", "#1b6ca8", "#c25e00", "#b42318", "#9aa5b1"
plt.rcParams.update({"font.family": "Inter", "font.size": 13, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
                     "xtick.color": MUTED, "ytick.color": INK})

# ---- Figure 1: dose ladder (log scale)
t = c["one_dry_5s_touch"]; lo, hi = t["EFSA measured low (2.3%)"]["ng_per_kg"], t["Zalko 2011 human explants (46%)"]["ng_per_kg"]
cen = t["EFSA working value (10%)"]["ng_per_kg"]
bu = c["cashier_bottom_up_ng_per_kg_day"]; td = c["cashier_top_down_excess_ng_per_kg_day"]["overall"]
rows = [
 ("One dry 5-second receipt touch", lo, hi, cen, BLUE),
 ("One touch with sanitiser-wet hands (x10 transfer)", lo * 10, hi * 10, cen * 10, BLUE),
 ("Cashier, extra dose: bottom-up (10 h at the till)", bu["EFSA measured low (2.3%)"], bu["Zalko 2011 human explants (46%)"], bu["EFSA working value (10%)"], ORANGE),
 ("Cashier, extra dose: top-down from urine (Ndaw 2016)", td[0], td[1], None, ORANGE),
 ("Everyone's food and drink, adult mean (EFSA)", 126, 132, None, GREY),
 ("Oral dose that cut insulin sensitivity in a 2026 trial", 50000, 50000, None, RED),
]
fig, ax = plt.subplots(figsize=(11.5, 6.2), dpi=150)
for i, (lab, a, b, m, col) in enumerate(rows[::-1]):
    y = i
    if a == b: ax.plot([a], [y], "o", color=col, ms=11)
    else:
        ax.plot([a, b], [y, y], "-", color=col, lw=9, solid_capstyle="round", alpha=.85)
        if m: ax.plot([m], [y], "o", color="white", ms=7, mec=INK, mew=1.5, zorder=5)
    ax.text(0.105, y + 0.27, lab, va="bottom", ha="left", fontsize=11.5, zorder=6, bbox=dict(fc="white", ec="none", pad=1.5))
for x, lab, col in ((0.2, "EFSA 2023 limit\n0.2", RED), (200, "BfR 2023 limit\n200", RED)):
    ax.axvline(x, color=col, ls="--", lw=1.6); ax.text(x * 1.12, len(rows) - 0.35, lab, color=col, fontsize=11, va="bottom")
ax.set_xscale("log"); ax.set_xlim(0.1, 3e5); ax.set_ylim(-0.6, len(rows) + 0.6); ax.set_yticks([])
ax.set_xlabel("Absorbed BPA dose, ng per kg body weight per day (70 kg adult, log scale)")
fig.suptitle("How big is the receipt dose? Bars = range across studies; white dot = EFSA's 10% skin-absorption value", x=0.03, ha="left", fontsize=13.5)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.grid(axis="x", color="#e4e7eb", lw=.8); ax.set_axisbelow(True)
fig.subplots_adjust(left=0.03, right=0.97, top=0.88, bottom=0.12)
fig.savefig("fig1_dose_ladder.png"); plt.close(fig)

# ---- Figure 2: skin absorption, same chemical, different studies
data = [  # (label, value or (lo,hi), kind)
 ("BPA  Zalko 2011, viable human explants", 46, "abs"),
 ("BPA  Reale 2021, ex vivo, receptor fluid", 25, "abs"),
 ("BPA  Tsykhotska 2026, dermal delivery", 16.1, "del"),
 ("BPA  EFSA 2023 working value", 10, "efsa"),
 ("BPA  EFSA 2023, published range", (2.3, 8.6), "efsa"),
 ("BPA  Tsykhotska 2026, absorbed", 5.1, "abs"),
 ("BPS  Tsykhotska 2026, dermal delivery", 8.7, "del"),
 ("BPS  Tsykhotska 2026, absorbed (reported as <1, so at most)", 1.0, "abs"),
 ("BPS  Reale 2021, absorbed", 0.4, "abs"),
 ("Pergafast 201  Tsykhotska 2026, dermal delivery", 3.5, "del"),
 ("Pergafast 201  Tsykhotska 2026, absorbed (reported as <1, so at most)", 1.0, "abs"),
]
col = {"abs": BLUE, "del": ORANGE, "efsa": GREY}
fig, ax = plt.subplots(figsize=(11.5, 6.2), dpi=150)
n = len(data)
for i, (lab, v, k) in enumerate(data):
    y = n - 1 - i
    if isinstance(v, tuple): ax.plot(list(v), [y, y], "-", color=col[k], lw=9, solid_capstyle="round")
    else: ax.plot([v], [y], "<" if "<1" in lab else "o", color=col[k], ms=11)
    ax.text(-1.5, y, lab, ha="right", va="center", fontsize=11.5)
ax.set_xlim(-0.6, 50); ax.set_ylim(-0.7, n - 0.3); ax.set_yticks([])
ax.set_xlabel("Share of the applied dose that crossed the skin (%)")
fig.suptitle("There is no single 'skin absorption' number: 0.4% to 46%, depending on chemical, lab and definition", x=0.02, ha="left", fontsize=13.5)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.grid(axis="x", color="#e4e7eb", lw=.8); ax.set_axisbelow(True)
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], marker="o", ls="", color=BLUE, label="absorbed dose"), Line2D([], [], marker="o", ls="", color=ORANGE, label="dermal delivery (absorbed + retained in skin)"),
                   Line2D([], [], marker="o", ls="", color=GREY, label="EFSA assessment")], loc="lower right", frameon=False, fontsize=11)
fig.subplots_adjust(left=0.52, right=0.97, top=0.88, bottom=0.12)
fig.savefig("fig2_skin_absorption.png"); plt.close(fig)
print("ok")
