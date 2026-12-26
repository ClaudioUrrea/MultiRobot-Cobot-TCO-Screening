#!/usr/bin/env python3
"""Figures for P4 (Systems, 2026). Every plotted value comes from
p4_economics.py, p4_risk.py, p4_systems.py and p4_robustness.py.
Style: figure_style.aplicar()."""
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import figure_style as EF
import p4_economics as E
import p4_risk as R
import p4_systems as S
import p4_robustness as X

EF.aplicar()
C = EF.PALETTE
_here = Path(__file__).resolve().parent
OUT = (_here.parent / "figures") if (_here.parent / "data").exists() and _here.name == "code" else (_here / "figures")
OUT.mkdir(exist_ok=True)
W_FULL, W_085 = 5.6, 4.7
CFG = [f"$N = {n}$" for n in E.N_RANGE]
SHIFT_COL = {"single": C[0], "dual": C[1], "triple": C[2]}
SHIFT_LAB = {"single": "1 shift", "dual": "2 shifts", "triple": "3 shifts"}


def panel(ax, s, x=-0.13):
    ax.text(x, 1.04, s, transform=ax.transAxes, fontweight="bold", va="bottom")


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", metadata={"CreationDate": None})
    plt.close(fig)
    print("saved", name)


def fig_framework():
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(W_FULL, 3.9))
    ax.set_xlim(-0.12, 10.12); ax.set_ylim(0, 6.5); ax.axis("off")

    def box(x, y, w, h, title, lines, fc, ls="-"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                    fc=fc, ec="#404040", lw=0.7, ls=ls, clip_on=False))
        ax.text(x + w / 2, y + h - 0.12, title, ha="center", va="top", fontweight="bold", fontsize=6.9)
        ax.text(x + w / 2, y + h - 0.42, "\n".join(lines), ha="center", va="top", fontsize=5.9, linespacing=1.22)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                    arrowprops=dict(arrowstyle="-|>", lw=0.8, color="#404040", shrinkA=0, shrinkB=0))

    light = ["#dce6f2", "#fbe5d6", "#e2f0d9", "#ede7f6", "#f2f2f2"]
    box(0.0, 4.55, 3.1, 1.35, "Market subsystem", ["Demand level and path", "Part value, contribution margin", "Sales capped by demand"], light[0])
    box(0.0, 2.75, 3.1, 1.6, "Technical subsystem", ["Digital twin of the cell", "Throughput, defects, uptime", "Capacity realization, bounded", "by nominal capacity"], light[1])
    box(0.0, 0.75, 3.1, 1.8, "Work organization", ["Operators per shift: 2 manual, 1 cell", "Incumbents redeployed or released", "Hires; evening and night premiums", "Ergonomic and social indicators,", "as constraints and priced"], light[2])
    box(3.6, 5.35, 2.8, 0.85, "Design alternatives", ["Manual M1 (status quo), M2, M3", "Cells: $N = 1$ to $5$; 1 to 3 shifts"], "white")
    box(3.6, 2.0, 2.8, 3.1, "Appraisal model", ["Common reference: M1",
        "Capital, operating cost, renewals", "Explicit labor and warranty", "After-tax cash flow, 10 years",
        "Monte Carlo: demand and", "capacity sampled separately",
        "Demand paths, adaptive policy"], light[3])
    box(3.6, 0.75, 2.8, 1.0, "Financial parameters", ["Tax, discount rate,", "escalation, salvage"], "white")
    box(6.9, 2.0, 3.1, 3.1, "Decision outputs", ["NPV, TCO, cost per unit", "Loss probability, 95% interval",
        "Probability of being optimal", "Best alternative by demand", "Cost of socio-technical constraints",
        "Acceptance region and pilot rule"], light[0])
    box(6.9, 0.75, 3.1, 1.0, "Credibility assessment", ["Twelve verification checks", "Published-case replication"], light[4], ls="--")
    arrow(3.1, 5.0, 3.6, 4.6); arrow(3.1, 3.55, 3.6, 3.55); arrow(3.1, 1.65, 3.6, 2.3)
    arrow(5.0, 5.35, 5.0, 5.1); arrow(5.0, 1.75, 5.0, 2.0)
    arrow(6.4, 3.55, 6.9, 3.55); arrow(8.45, 1.75, 8.45, 2.0)
    ax.text(5.0, 0.35, "System boundary: one product family and one cell; flows measured against the status-quo manual line (M1)",
            ha="center", va="center", fontsize=6.6, style="italic")
    save(fig, "Fig1_System_Framework")


def fig_costs():
    groups = {
        "Robots": ["Robots (UR5e)"], "Grippers and tooling": ["Grippers and tooling"],
        "Cameras and network": ["Depth cameras", "Network"], "Compute": ["Compute platform"],
        "Software": ["Control licenses", "Digital twin platform", "Simulation tools"],
        "Installation": ["Mechanical mounting", "Electrical integration", "Safety enclosure", "Cabling"],
        "Training and commissioning": ["Operator training", "Technician training", "Commissioning"],
        "Contingency": ["Contingency"],
    }
    fig, (a, b) = plt.subplots(1, 2, figsize=(W_FULL, 2.7))
    x, bot = np.arange(5), np.zeros(5)
    cols = C + ["#b0b0b0"]
    for (lbl, keys), col in zip(groups.items(), cols):
        v = np.sum([E.CAPEX_ITEMS[k] for k in keys], axis=0)
        a.bar(x, v, 0.6, bottom=bot, color=col, label=lbl, edgecolor="white", linewidth=0.4)
        bot += v
    for i, t in enumerate(bot):
        a.text(i, t + 8, f"{t:.0f}", ha="center", fontsize=7)
    a.set_xticks(x, CFG); a.set_ylabel("Capital expenditure (k USD)"); a.set_ylim(0, 760)
    a.legend(ncol=2, fontsize=6, loc="upper left", handlelength=1.0, columnspacing=0.8)
    panel(a, "(a)")
    og = {"Maintenance": ["Preventive maintenance", "Spare parts", "Calibration"], "Energy": ["Electricity", "HVAC"],
          "Software": ["License renewals", "Updates and patches"], "Technician and supervision": ["Technician time", "Supervision time"],
          "Insurance and audits": ["Liability insurance", "Safety audits"]}
    bot = np.zeros(5)
    for (lbl, keys), col in zip(og.items(), C):
        v = np.array([sum(E.opex_items_by_schedule(("cell", n, "single"))[k] for k in keys) for n in E.N_RANGE])
        b.bar(x, v, 0.6, bottom=bot, color=col, label=lbl, edgecolor="white", linewidth=0.4)
        bot += v
    for i, t in enumerate(bot):
        b.text(i + 0.33, t, f"{t:.0f}", ha="left", va="center", fontsize=6)
    for s_, mk in (("dual", "D"), ("triple", "^")):
        v = np.array([E.opex(("cell", n, s_)) for n in E.N_RANGE])
        b.plot(x, v, ls="none", marker=mk, ms=3.5, color="black", label=f"Total, {SHIFT_LAB[s_]}")
        for i, t in enumerate(v):
            b.text(i + 0.12, t, f"{t:.0f}", ha="left", va="center", fontsize=5.6)
    b.set_xticks(x, CFG)
    b.set_ylabel("First-year operating cost (k USD/yr)"); b.set_ylim(0, 480)
    b.legend(fontsize=5.8, loc="upper left", handlelength=1.0)
    panel(b, "(b)")
    fig.tight_layout(w_pad=2.0)
    save(fig, "FigS1_Cost_Composition")


def fig_appraisal():
    fig, (a, b) = plt.subplots(1, 2, figsize=(W_FULL, 2.7))
    x = np.arange(6)
    w = 0.26
    for j, s in enumerate(E.SCHEDS):
        v = [0.0 if s == "single" else E.appraise(("manual", 0, s))["npv"] / 1000] + \
            [E.appraise(("cell", n, s))["npv"] / 1000 for n in E.N_RANGE]
        a.bar(x + (j - 1) * w, v, w, color=SHIFT_COL[s], label=SHIFT_LAB[s])
        c = [E.levelized_cost(("manual", 0, s))] + [E.levelized_cost(("cell", n, s)) for n in E.N_RANGE]
        b.bar(x + (j - 1) * w, c, w, color=SHIFT_COL[s], label=SHIFT_LAB[s])
    a.axhline(0, color="black", lw=0.5)
    lab = ["Manual"] + CFG
    a.set_xticks(x, lab, fontsize=6.5); a.set_ylabel("NPV against M1, fully loaded (USD M)")
    a.legend(loc="upper left")
    panel(a, "(a)")
    b.set_xticks(x, lab, fontsize=6.5); b.set_ylabel("Levelized assembly cost (USD/unit)"); b.set_ylim(0, 3.8)
    panel(b, "(b)")
    fig.tight_layout(w_pad=2.0)
    save(fig, "Fig2_Appraisal_Alternatives")


def fig_cumulative():
    fig, ax = plt.subplots(figsize=(W_085, 2.7))
    m = np.arange(0, 49)
    for i in range(5):
        alt = ("cell", i + 1, "single")
        cum = E.cumulative_monthly(alt, months=48)
        pb = E.appraise(alt)["payback"]
        ax.plot(m, cum, color=C[i], label=f"{CFG[i]} (1 shift)")
        ax.plot([pb], [0], marker="o", ms=4, color=C[i], zorder=5)
    ax.axhline(0, color="black", lw=0.7)
    ax.set_xlabel("Months from start of production")
    ax.set_ylabel("Cumulative after-tax cash flow (k USD)")
    ax.set_xlim(0, 48); ax.legend(loc="upper left", fontsize=6.5)
    fig.tight_layout()
    save(fig, "FigS2_Cumulative_Cash_Flow")


def fig_tornado():
    base, sens = E.sensitivity()
    fig, ax = plt.subplots(figsize=(W_085, 3.0))
    names = list(sens.keys())[::-1]
    for i, k in enumerate(names):
        lo, hi = sens[k]
        ax.barh(i, lo - base, left=base, color=C[3], height=0.6, label="$-$20%" if i == 0 else None)
        ax.barh(i, hi - base, left=base, color=C[0], height=0.6, label="$+$20%" if i == 0 else None)
        ax.text(min(lo, hi) - 0.015, i, f"{min(lo, hi):.2f}", ha="right", va="center", fontsize=6.5)
        ax.text(max(lo, hi) + 0.015, i, f"{max(lo, hi):.2f}", ha="left", va="center", fontsize=6.5)
    ax.axvline(base, color="black", lw=0.8)
    ax.set_yticks(range(len(names)), names)
    ax.set_xlabel("NPV for $N = 2$ on one shift (USD M)"); ax.set_xlim(0.0, 1.25)
    ax.legend(loc="lower right")
    fig.tight_layout()
    save(fig, "Fig3_Sensitivity_Tornado")


def fig_montecarlo():
    dr = R.draws()
    alt = ("cell", 2, "single")
    vL = R.run(alt, "loaded", dr) / 1000
    vR = R.run(alt, "ref", dr) / 1000
    fig, (a, b) = plt.subplots(1, 2, figsize=(W_FULL, 2.4))
    bins = np.linspace(min(vL.min(), vR.min()), max(vL.max(), vR.max()), 60)
    a.hist(vL, bins=bins, color=C[0], alpha=0.75, label="Fully loaded")
    a.hist(vR, bins=bins, color=C[1], alpha=0.55, label="Demand 100,000")
    sL = R.summary(vL * 1000)
    for q, lab, ls in ((sL["p5"], "5th", ":"), (sL["p50"], "Median", "--"), (sL["p95"], "95th", ":")):
        a.axvline(q, color="black", lw=0.8, ls=ls)
    a.axvline(0, color=C[3], lw=1.0)
    a.set_xlabel("NPV (USD M)"); a.set_ylabel("Number of draws"); a.legend(loc="upper left", fontsize=6)
    panel(a, "(a)")
    for v, col, lab in ((vL, C[0], "Fully loaded"), (vR, C[1], "Demand 100,000")):
        xs = np.sort(v); ys = np.arange(1, len(xs) + 1) / len(xs)
        b.plot(xs, ys, color=col, label=lab)
    b.axvline(0, color=C[3], lw=1.0)
    sR = R.summary(vR * 1000)
    b.text(0.02, 0.62, f"P(NPV < 0):\n{sL['p_neg']:.2f}% [{sL['p_neg_lo']:.2f}, {sL['p_neg_hi']:.2f}]\n"
                       f"{sR['p_neg']:.2f}% [{sR['p_neg_lo']:.2f}, {sR['p_neg_hi']:.2f}]", fontsize=6.2,
           transform=b.transAxes)
    b.set_xlabel("NPV (USD M)"); b.set_ylabel("Cumulative probability"); b.set_ylim(0, 1.02)
    b.legend(loc="lower right", fontsize=6)
    panel(b, "(b)")
    fig.tight_layout(w_pad=2.0)
    save(fig, "Fig4_MonteCarlo_N2")


def fig_risk_designs():
    SL, _ = R.all_alternatives("loaded")
    SR, _ = R.all_alternatives("ref")
    po = R.prob_optimal(SR)
    alts = [a for a in E.DESIGNS]
    fig, (a, b) = plt.subplots(2, 1, figsize=(W_FULL, 4.2), sharex=True)
    x = np.arange(len(alts))
    for ax, Sd in ((a, SL), (b, SR)):
        for j, alt in enumerate(alts):
            s = R.summary(Sd[alt])
            col = SHIFT_COL[alt[2]]
            ax.plot([j, j], [s["p5"], s["p95"]], color=col, lw=1.2)
            ax.plot(j, s["mean"], marker="o", ms=3.5, color=col)
        ax.axhline(0, color="black", lw=0.5)
    a.set_ylabel("NPV, fully loaded\n(USD M)")
    b.set_ylabel("NPV at demand\n100,000 (USD M)")
    for j, alt in enumerate(alts):
        p = po.get(alt, 0)
        if p >= 0.5:
            b.text(j, R.summary(SR[alt])["p95"] + 0.12, f"{p:.0f}%", ha="center", fontsize=6)
    b.set_xticks(x, [f"{a_[1]}/{E.K_OF[a_[2]]}" for a_ in alts], fontsize=6.5)
    b.set_xlabel("Design (robots / shifts)")
    hs = [Line2D([], [], color=SHIFT_COL[s], marker="o", ms=3.5, lw=1.2, label=SHIFT_LAB[s]) for s in E.SCHEDS]
    a.legend(handles=hs, loc="upper left", fontsize=6.5)
    panel(a, "(a)", -0.09); panel(b, "(b)", -0.09)
    fig.tight_layout(h_pad=1.2)
    save(fig, "Fig5_Risk_by_Design")


def fig_demand():
    d, grid, best, bv, bands, _ = S.demand_map()
    dk = d / 1000
    fig, (a, b) = plt.subplots(1, 2, figsize=(W_FULL, 2.7), gridspec_kw=dict(width_ratios=[1.25, 1]))
    sty = {"single": "-", "dual": "--", "triple": ":"}
    for alt, v in grid.items():
        a.plot(dk, v / 1000, sty[alt[2]], color="#c8c8c8", lw=0.6, zorder=1)
    for lo, hi, k, *_ in bands:
        m = (d >= lo) & (d <= hi)
        col = "#6d6d6d" if k[0] == "manual" else C[(k[1] - 1) % len(C)]
        a.plot(dk[m], bv[m] / 1000, sty[k[2]], color=col, lw=1.8, zorder=3)
    a.axhline(0, color="black", lw=0.5)
    ref = E.REF_DEMAND
    a.plot([ref / 1000], [E.appraise(("cell", 2, "single"), ref)["npv"] / 1000], "o", ms=4, mfc="white", mec="black", zorder=4)
    a.annotate("Reference demand\n($N = 2$, 1 shift)", (ref / 1000, E.appraise(("cell", 2, "single"), ref)["npv"] / 1000),
               xytext=(160, -0.8), fontsize=6.3, arrowprops=dict(arrowstyle="-", lw=0.5))
    a.set_xlabel("Annual demand (thousand units)"); a.set_ylabel("NPV against M1 (USD M)")
    a.set_xlim(20, 600); a.set_ylim(-1.2, 6.0)
    hs = [Line2D([], [], color=C[n], lw=1.8, label=f"$N = {n + 1}$") for n in range(5)]
    hs += [Line2D([], [], color="black", lw=0.9, ls=sty[s], label=SHIFT_LAB[s]) for s in E.SCHEDS]
    a.legend(handles=hs, ncol=2, fontsize=6, loc="upper left", handlelength=1.6, columnspacing=0.8)
    panel(a, "(a)")
    shade = {"single": "#ffffff", "dual": "#eeeeee", "triple": "#d9d9d9"}
    for pol, w, col, ls, lab in (("redeploy", E.WAGE, C[0], "-", "Redeploy (base)"),
                                 ("release", E.WAGE, C[1], "--", "Release, USD 28/h"),
                                 ("release", E.WAGE_HIGH, C[2], ":", "Release, USD 45/h")):
        dd, _, bb, _, bnd, _ = S.demand_map(policy=pol, wage=w)
        nb = np.array([0 if k[0] == "manual" else k[1] for k in bb])
        if pol == "redeploy":
            for lo, hi, k, *_ in bnd:
                if k[0] == "cell":
                    b.axvspan(lo / 1000, hi / 1000 + 1, color=shade[k[2]], lw=0, zorder=0)
        b.step(dd / 1000, nb + {"-": 0, "--": 0.06, ":": -0.06}[ls], where="post", color=col, lw=1.2, ls=ls, zorder=2, label=lab)
    b.set_yticks(range(6), ["None", "1", "2", "3", "4", "5"])
    b.set_xlabel("Annual demand (thousand units)"); b.set_ylabel("NPV-maximizing number of robots")
    b.set_xlim(20, 600); b.set_ylim(-0.4, 6.9)
    b.legend(loc="upper left", fontsize=5.8)
    panel(b, "(b)")
    fig.tight_layout(w_pad=1.2)
    save(fig, "Fig6_Demand_Map")


def fig_paths():
    import p4_risk as RR
    kinds = [("constant", "Constant"), ("moderate_growth", "Moderate growth"), ("growth_example", "Ramp 30,000 to 80,000"),
             ("decline", "End-of-program decline"), ("fluctuating", "Fluctuating (mean of 2000)")]
    tab = RR.path_table([k for k, _ in kinds])
    fig, (a, b) = plt.subplots(1, 2, figsize=(W_FULL, 3.0), gridspec_kw=dict(width_ratios=[1, 1.15]))
    yrs = np.arange(1, E.HORIZON + 1)
    sty = ["-", "--", "-.", ":", (0, (1, 1))]
    for (k, lab), ls, col in zip(kinds, sty, C):
        a.plot(yrs, tab[k][0] / 1000, ls=ls, color=col, label=lab)
    P = RR.paths("fluctuating", n=200)
    for p in P[:25]:
        a.plot(yrs, p / 1000, color=C[4], lw=0.3, alpha=0.35, zorder=0)
    a.set_xlabel("Year"); a.set_ylabel("Annual demand (thousand units)"); a.set_ylim(0, 190)
    a.legend(fontsize=5.6, loc="upper left")
    panel(a, "(a)")
    pols = list(RR.POLICIES)
    w = 0.8 / len(pols)
    x = np.arange(len(kinds))
    for j, p in enumerate(pols):
        v = [tab[k][1][p][0] for k, _ in kinds]
        b.bar(x + (j - (len(pols) - 1) / 2) * w, v, w, color=C[j], label=p.replace("$", ""))
    b.axhline(0, color="black", lw=0.5)
    b.set_xticks(x, ["Constant", "Moderate\ngrowth", "Ramp\n30k-80k", "Decline", "Fluctuating"], fontsize=6.2)
    b.set_ylabel("NPV against M1 (USD M)")
    b.legend(fontsize=5.4, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=2, handlelength=1.0)
    panel(b, "(b)")
    fig.tight_layout(w_pad=1.5)
    save(fig, "Fig7_Demand_Paths")


def fig_breakeven2d():
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import Patch
    cell, man, G = S.npv_grid_2d()
    m, fr, a0, b0, _ = S.breakeven_2d()
    sv, _ = S.switching_values()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(W_FULL * 1.18, 2.95), gridspec_kw=dict(width_ratios=[1.12, 1.0]))
    # (a) NPV surface, frontier, pilot band, demand cut-offs
    cs = ax.contourf(man, cell, G.T / 1000, levels=[-3, -1, -0.5, 0, 0.25, 0.5, 0.75, 1.0, 1.5], cmap="RdYlBu", alpha=0.75)
    ax.contour(man, cell, G.T / 1000, levels=[0], colors="black", linewidths=1.2)
    cb = fig.colorbar(cs, ax=ax, pad=0.02, fraction=0.05); cb.set_label("NPV, $N = 2$, 1 shift (USD M)")
    cb.ax.tick_params(labelsize=6.5)
    mm = np.arange(150, 551, 5.0)
    up, lo = [], []
    for x in mm:
        y0 = a0 + b0 * x
        yu, yl = y0, y0
        for _ in range(30):
            yu = y0 + X.pilot_test(20, 20, 0.15, 0.15, yu, x, b0, a0)["margin"]
            yl = y0 - X.pilot_test(20, 20, 0.15, 0.15, yl, x, b0, a0)["margin"]
        up.append(yu); lo.append(yl)
    ax.fill_between(mm, lo, up, color="0.25", alpha=0.28, lw=0)
    for D, ls in ((E.REF_DEMAND, "--"), (80000, ":")):
        xm = X.max_manual_output(D)
        ax.plot([xm, xm], [a0 + b0 * xm, 700], ls=ls, color="black", lw=0.9)
        ax.text(xm - 6, 690, f"{D / 1000:.0f}k", rotation=90, fontsize=6, va="top", ha="right")
    ax.plot(E.MANUAL_UNITS, E.UNITS_SHIFT[1], "o", ms=5, mfc="white", mec="black")
    ax.annotate("Digital twin\n(228, 554)", (E.MANUAL_UNITS, E.UNITS_SHIFT[1]), xytext=(158, 615), fontsize=6.3,
                arrowprops=dict(arrowstyle="-", lw=0.5))
    sc, sm = sv["Cell output"][0], sv["Manual-line output"][0]
    ax.plot([sm], [sc], "x", ms=6, mew=1.4, color=C[3])
    ax.annotate("One-at-a-time\nthresholds combined", (sm, sc), xytext=(400, 245), fontsize=6.3,
                arrowprops=dict(arrowstyle="-", lw=0.5))
    ax.plot(E.MANUAL_UNITS, E.DISRUPTED_UNITS[1], "s", ms=3, color="black")
    ax.text(160, 215, f"NPV = 0: $u_c$ = {a0:.0f} + {b0:.3f} $u_0$", fontsize=6.5)
    ax.set_xlabel("Manual-line output $u_0$ (units/shift)"); ax.set_ylabel("Cell output $u_c$ (units/shift)")
    ax.set_xlim(150, 550); ax.set_ylim(200, 700)
    panel(ax, "(a)", x=-0.2)
    # (b) NPV-maximizing alternative at the reference demand
    man2, cell2, idx, opts, _, _ = X.best_design_grid()
    shown = [E.M1, ("manual", 0, "dual"), ("cell", 2, "dual"), ("cell", 3, "single"), ("cell", 1, "dual"), ("cell", 2, "single")]
    cols = ["#d9d9d9", "#9e9e9e", "#f4c7a1", "#b7d7a8", "#c9b3d9", "#9ec5e8"]
    labs = ["M1 (no investment)", "M2", "$N = 2$, 2 shifts", "$N = 3$, 1 shift", "$N = 1$, 2 shifts", "$N = 2$, 1 shift"]
    code = np.full(idx.shape, -1)
    for k, a in enumerate(shown):
        code[idx == opts.index(a)] = k
    assert (code >= 0).all(), sorted({E.label(opts[i]) for i in np.unique(idx[code < 0])})
    bx.pcolormesh(man2, cell2, code.T, cmap=ListedColormap(cols), norm=BoundaryNorm(np.arange(-0.5, 6.5), 6), shading="nearest",
                  rasterized=True)
    bx.plot(mm, a0 + b0 * mm, color="black", lw=1.0)
    bx.plot(E.MANUAL_UNITS, E.UNITS_SHIFT[1], "o", ms=5, mfc="white", mec="black")
    bx.plot(E.MANUAL_UNITS, E.DISRUPTED_UNITS[1], "s", ms=3, color="black")
    bx.set_xlabel("Manual-line output $u_0$ (units/shift)")
    bx.set_xlim(150, 550); bx.set_ylim(200, 700); bx.set_yticklabels([])
    bx.legend(handles=[Patch(fc=c, ec="0.4", lw=0.4, label=l) for c, l in zip(cols[::-1], labs[::-1])], loc="lower right",
              fontsize=5.8, frameon=True, framealpha=0.92, edgecolor="0.6", borderpad=0.4, handlelength=1.2)
    panel(bx, "(b)", x=-0.06)
    fig.tight_layout(w_pad=0.6)
    save(fig, "Fig8_Acceptance_Region")


if __name__ == "__main__":
    for f in (fig_framework, fig_costs, fig_appraisal, fig_cumulative,
              fig_tornado, fig_montecarlo, fig_risk_designs, fig_demand, fig_paths, fig_breakeven2d):
        # Fig1-Fig8: figures of the article in order of citation; FigS1-FigS2: Supplementary Materials
        f()
