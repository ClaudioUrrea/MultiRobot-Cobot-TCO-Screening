#!/usr/bin/env python3
"""Compute every number quoted in the manuscript and the rows of the
generated tables. Writes results/values.json; build.py substitutes <<key>>
tokens and %%ROWS%% placeholders from it, so that the text cannot drift from
the code."""
import json
from pathlib import Path

import numpy as np

import p4_economics as E
import p4_risk as R
import p4_systems as S

_H = Path(__file__).resolve().parent
ROOT = _H.parent if _H.name == "code" else _H
RES = ROOT / "results"
RES.mkdir(exist_ok=True)
V, ROWS = {}, {}
L = E.label


def th(x):
    """Thousands separator only from five digits (MDPI style); LaTeX-safe."""
    x = int(round(x))
    s = f"{x:,}" if abs(x) >= 10000 else f"{x}"
    return s.replace(",", "{,}")


def f2(x): return f"{x:.2f}"
def f1(x): return f"{x:.1f}"
def f0(x): return f"{x:.0f}"


def mneg(x, fmt=f2):
    s = fmt(x)
    return s.replace("-", "$-$") if s.startswith("-") else s


def alt_tex(a):
    if a[0] == "manual":
        return f"M{E.K_OF[a[2]]} (manual, {E.K_OF[a[2]]} shift{'s' if E.K_OF[a[2]] > 1 else ''})"
    k = E.K_OF[a[2]]
    return f"$N = {a[1]}$, {k} shift{'s' if k > 1 else ''}"


N2, N1 = ("cell", 2, "single"), ("cell", 1, "single")

# ------------------------------------------------------------ basic parameters
V.update(ref_demand=th(E.REF_DEMAND), h1=f0(E.SHIFTS["single"]), h2=f0(E.SHIFTS["dual"]), h3=f0(E.SHIFTS["triple"]),
         wage=f0(E.WAGE), wage_high=f0(E.WAGE_HIGH), prem2=f0(100 * E.PREMIUM[1]), prem3=f0(100 * E.PREMIUM[2]),
         redeploy=f1(E.REDEPLOY_VALUE), redeploy_share=f0(100 * E.REDEPLOY_VALUE / E.WAGE),
         op_year_h=th(E.HOURS * E.SHIFTS["single"]),
         theta_mean=f"{(R.PERT[0] + 4 * R.PERT[1] + R.PERT[2]) / 6:.3f}",
         life_h=th(E.ROBOT_LIFE_H), arm_year3=str(E.replacement_years("triple")[0] + 1),
         hours_dual=th(E.SHIFTS["dual"] * E.HOURS), hours_triple=th(E.SHIFTS["triple"] * E.HOURS),
         years_life_dual=f1(E.ROBOT_LIFE_H / (E.SHIFTS["dual"] * E.HOURS)),
         years_life_triple=f1(E.ROBOT_LIFE_H / (E.SHIFTS["triple"] * E.HOURS)),
         it_n2=f0(E.IT_COST[1]), it_min=f0(E.IT_COST[0]), it_max=f0(E.IT_COST[4]),
         m1_units=th(E.capacity(E.M1)))

for n in range(1, 6):
    V[f"opex_d{n}"] = f1(E.opex(("cell", n, "dual")))
    V[f"opex_t{n}"] = f1(E.opex(("cell", n, "triple")))

# ------------------------------------------------------------- annual statements
st = {a: E.statement(a) for a in (E.M1, ("manual", 0, "dual"), N2, ("cell", 3, "dual"))}
s0, s2 = st[E.M1], st[N2]
V.update(m1_contrib=f1(s0["contribution"]), m1_labor=f1(s0["line_labor"]), m1_warranty=f1(s0["warranty"]),
         m1_result=f1(s0["result"]), m1_margin=f1(100 * s0["result"] / s0["revenue"]),
         n2_contrib=f1(s2["contribution"]), n2_result=f1(s2["result"]), n2_warranty=f1(s2["warranty"]),
         n2_diff=f1(s2["result"] - s0["result"]), n2_credit=f1(s2["credit"]),
         m2_result=f1(st[("manual", 0, "dual")]["result"]))
rows = []
labels = [("Annual output (units)", "units", th), ("Revenue", "revenue", f1), ("Materials, components and allocated overhead", "materials", f1),
          ("Contribution before direct labor and warranty", "contribution", f1), ("Operators per shift", "op_pershift", None),
          ("Direct assembly labor", "line_labor", f1), ("Redeployed incumbent: wage retained", "redeployed_cost", f1),
          ("Redeployed incumbent: value of work elsewhere", "credit", f1), ("Defect rate (\\%)", "warranty_rate", f1),
          ("Warranty cost", "warranty", f1), ("Line-specific operating cost of the cell", "opex", f1),
          ("Operating result before renewals, depreciation and tax", "result", f1)]
order = [E.M1, ("manual", 0, "dual"), N2, ("cell", 3, "dual")]
for lab, key, fm in labels:
    vals = []
    for a in order:
        if key == "op_pershift":
            vals.append(str(E.OPS_MANUAL if a[0] == "manual" else E.OPS_CELL))
        else:
            v = st[a][key]
            vals.append(fm(v) if key != "credit" else (f"$+${fm(v)}" if v > 0 else "0.0"))
    pre = "\\textbf{" if key == "result" else ""
    post = "}" if key == "result" else ""
    rows.append(f"{pre}{lab}{post} & " + " & ".join(f"{pre}{x}{post}" for x in vals) + " \\\\")
ROWS["STATEMENTROWS"] = "\n".join(rows)

# ------------------------------------------------------------- appraisal table
d_, grid_, best_, bv_, bands, min_dem = S.demand_map()
rows = []
fl = {}
for a in E.ALL_ALTS:
    if a == E.M1:
        rows.append(f"M1 (manual, 1 shift) & {int(E.capacity(a))} & {{--}} & {{--}} & {E.levelized_cost(a):.2f} & {{Reference}} & {{--}} & {{--}} & {{--}} & {{--}} \\\\")
        continue
    ap = E.appraise(a)
    fl[a] = ap
    md = min_dem.get(a)
    if a[0] == "manual":
        rows.append(f"{alt_tex(a)} & {int(E.capacity(a))} & {{--}} & {{--}} & {E.levelized_cost(a):.2f} & {mneg(ap['npv'] / 1000)} & {{--}} & {{--}} & {{--}} & {{None}} \\\\")
    else:
        rows.append(f"{alt_tex(a)} & {int(E.capacity(a))} & {ap['capex']:.0f} & {E.tco(a):.0f} & {E.levelized_cost(a):.2f} & "
                    f"{ap['npv'] / 1000:.2f} & {ap['irr']:.0f} & {ap['payback']:.1f} & {ap['pi']:.2f} & {md / 1000:.0f} \\\\")
    if a in (("manual", 0, "triple"), ("cell", 1, "triple"), ("cell", 2, "triple"), ("cell", 3, "triple"), ("cell", 4, "triple")):
        rows.append("\\addlinespace")
ROWS["APPRAISALROWS"] = "\n".join(rows)
n2 = fl[N2]
V.update(n2_npv=f2(n2["npv"] / 1000), n2_irr=f0(n2["irr"]), n2_pb=f1(n2["payback"]), n2_pi=f2(n2["pi"]),
         n2_tco=f0(E.tco(N2)), n2_lcu=f2(E.levelized_cost(N2)), n2_netcf=f0(n2["netcf"]),
         n1_npv=f2(fl[N1]["npv"] / 1000), n1_irr=f0(fl[N1]["irr"]), n1_pb=f1(fl[N1]["payback"]), n1_pi=f2(fl[N1]["pi"]),
         n1_lcu=f2(E.levelized_cost(N1)),
         m1_lcu=f2(E.levelized_cost(E.M1)), m2_lcu=f2(E.levelized_cost(("manual", 0, "dual"))),
         m3_lcu=f2(E.levelized_cost(("manual", 0, "triple"))),
         m2_npv=mneg(fl[("manual", 0, "dual")]["npv"] / 1000), m3_npv=mneg(fl[("manual", 0, "triple")]["npv"] / 1000),
         n12_npv=f2(fl[("cell", 1, "dual")]["npv"] / 1000), n12_pb=f1(fl[("cell", 1, "dual")]["payback"]),
         n31_npv=f2(fl[("cell", 3, "single")]["npv"] / 1000), n31_pb=f1(fl[("cell", 3, "single")]["payback"]),
         n22_npv=f2(fl[("cell", 2, "dual")]["npv"] / 1000), n22_pb=f1(fl[("cell", 2, "dual")]["payback"]),
         n33_npv=f2(fl[("cell", 3, "triple")]["npv"] / 1000), n33_irr=f0(fl[("cell", 3, "triple")]["irr"]),
         n33_pb=f1(fl[("cell", 3, "triple")]["payback"]), n53_npv=f2(fl[("cell", 5, "triple")]["npv"] / 1000),
         n51_npv=f2(fl[("cell", 5, "single")]["npv"] / 1000), n41_npv=f2(fl[("cell", 4, "single")]["npv"] / 1000),
         lcu_min=f2(min(E.levelized_cost(a) for a in E.DESIGNS)),
         lcu_cell_max=f2(max(E.levelized_cost(a) for a in E.DESIGNS)),
         n2_md=th(min_dem[N2]), n1_md=th(min_dem[N1]),
         n2_capex_robot=f0(E.CAPEX[1] / 2))
cells = [a for a in E.DESIGNS]
V["irr_max_alt"] = alt_tex(max(cells, key=lambda a: fl[a]["irr"]))
V["npv_max_alt"] = alt_tex(max(cells, key=lambda a: fl[a]["npv"]))
dec = {a: E.decomposition(a) for a in E.DESIGNS}
V["sched_m2"] = mneg(dec[("cell", 2, "dual")][1] / 1000)
V["sched_m3"] = mneg(dec[("cell", 2, "triple")][1] / 1000)
V["auto_n22"] = f2(dec[("cell", 2, "dual")][2] / 1000)
V["auto_n33"] = f2(dec[("cell", 3, "triple")][2] / 1000)
st_n22 = E.statement(("cell", 2, "dual"))
V["n22_labor_premium"] = f1(st_n22["line_labor"] - s0["line_labor"])
V["m2_hires_cost"] = f1(E.labor(("manual", 0, "dual"))["cost"] - E.labor(E.M1)["cost"])

# ---------------------------------------------------------------- sensitivity
base, sens = E.sensitivity()
ROWS["SENSROWS"] = "\n".join(f"{k} & {lo:.2f} & {hi:.2f} & {abs(hi - lo):.2f} \\\\" for k, (lo, hi) in sens.items())
co = sens["Cell output (digital twin)"]
V.update(sens_base=f2(base), sens_cell_lo=f2(co[0]), sens_cell_hi=f2(co[1]),
         sens_cell_loss=f0(100 * (1 - co[0] / base)),
         sens_uc_lo=f2(sens["Unit contribution (value $\\times$ margin)"][0]),
         sens_uc_hi=f2(sens["Unit contribution (value $\\times$ margin)"][1]),
         sens_man_hi=f2(sens["Manual-line output (digital twin)"][1]),
         sens_capex_range=f2(abs(sens["Capital expenditure"][1] - sens["Capital expenditure"][0])))

# ---------------------------------------------------------------- Monte Carlo
SL, drL = R.all_alternatives("loaded")
SRf, drR = R.all_alternatives("ref")
po = R.prob_optimal(SRf)
rows = []
for a in E.ALL_ALTS:
    if a == E.M1:
        continue
    sl, sr = R.summary(SL[a]), R.summary(SRf[a])

    def pl(s):
        if s["n_neg"] == 0:
            return f"0 [0, {s['p_neg_hi']:.2f}]"
        if s["p_neg"] >= 10:
            return f"{s['p_neg']:.1f} [{s['p_neg_lo']:.1f}, {s['p_neg_hi']:.1f}]"
        return f"{s['p_neg']:.2f} [{s['p_neg_lo']:.2f}, {s['p_neg_hi']:.2f}]"
    rows.append(f"{alt_tex(a)} & {mneg(sl['mean'])} & {mneg(sl['p5'])} & {pl(sl)} & {mneg(sr['mean'])} & {mneg(sr['p5'])} & {pl(sr)} & {po.get(a, 0):.1f} \\\\")
    if a in (("manual", 0, "triple"), ("cell", 1, "triple"), ("cell", 2, "triple"), ("cell", 3, "triple"), ("cell", 4, "triple")):
        rows.append("\\addlinespace")
ROWS["RISKROWS"] = "\n".join(rows)
sl, sr = R.summary(SL[N2]), R.summary(SRf[N2])
V.update(mcL_mean=f2(sl["mean"]), mcL_sd=f2(sl["sd"]), mcL_p5=f2(sl["p5"]), mcL_p50=f2(sl["p50"]), mcL_p95=f2(sl["p95"]),
         mcL_pneg=f2(sl["p_neg"]), mcL_lo=f2(sl["p_neg_lo"]), mcL_hi=f2(sl["p_neg_hi"]), mcL_nneg=str(sl["n_neg"]),
         mcL_cvar=f2(sl["cvar5"]),
         mcR_mean=f2(sr["mean"]), mcR_p5=f2(sr["p5"]), mcR_p95=f2(sr["p95"]), mcR_pneg=f2(sr["p_neg"]),
         mcR_lo=f2(sr["p_neg_lo"]), mcR_hi=f2(sr["p_neg_hi"]), mcR_nneg=str(sr["n_neg"]), mcR_cvar=f2(sr["cvar5"]),
         popt_n2=f1(po[N2]), popt_n31=f1(po[("cell", 3, "single")]), popt_n12=f1(po[("cell", 1, "dual")]),
         popt_n11=f1(po[N1]), popt_m1=f1(po[E.M1]),
         zero_upper=f2(R.clopper_pearson(0, R.N_DRAWS)[1]), rule3=f2(300 / R.N_DRAWS),
         n11L_pneg=f1(R.summary(SL[N1])["p_neg"]), n11L_mean=f2(R.summary(SL[N1])["mean"]))
n_zero = sum(1 for a in E.DESIGNS if R.summary(SL[a])["n_neg"] == 0)
V["n_zero_loaded"] = str(n_zero)
# variants
rows = []
var = []
for lab, kw in (("Base: independent, CV 16.5\\%", {}), ("$\\rho = -0.25$", dict(rho=-0.25)), ("$\\rho = -0.50$", dict(rho=-0.5)),
                ("$\\rho = -0.75$", dict(rho=-0.75)), ("Demand CV 10\\%", dict(cv_d=0.10)), ("Demand CV 25\\%", dict(cv_d=0.25))):
    dr = R.draws(**kw)
    a_ = R.summary(R.run(N2, "loaded", dr))
    b_ = R.summary(R.run(N2, "ref", dr))
    var.append((lab, a_, b_))

    def pl2(s):
        return f"0 [0, {s['p_neg_hi']:.2f}]" if s["n_neg"] == 0 else f"{s['p_neg']:.2f} [{s['p_neg_lo']:.2f}, {s['p_neg_hi']:.2f}]"
    rows.append(f"{lab} & {a_['mean']:.2f} & {a_['p5']:.2f} & {a_['p95']:.2f} & {pl2(a_)} & {b_['mean']:.2f} & {mneg(b_['p5'])} & {pl2(b_)} \\\\")
ROWS["VARIANTROWS"] = "\n".join(rows)
V.update(rho5_pneg=f2(var[2][1]["p_neg"]), rho5_p5=f2(var[2][1]["p5"]), rho5_p95=f2(var[2][1]["p95"]),
         rho5_mean=f2(var[2][1]["mean"]), rho5R_pneg=f2(var[2][2]["p_neg"]),
         cv25_pneg=f2(var[5][1]["p_neg"]), cv25R_pneg=f2(var[5][2]["p_neg"]), cv25R_p5=mneg(var[5][2]["p5"]),
         cv10_hi=f2(var[4][1]["p_neg_hi"]))
# convergence
tests, mcconv = S.verification_tests()
_cd = abs(mcconv['s10k']['p_neg'] - mcconv['s100k']['p_neg'])
V["conv_pneg_diff"] = "less than 0.01" if _cd < 0.005 else f"{_cd:.2f}"
V.update(conv_pneg10=f2(mcconv["s10k"]["p_neg"]), conv_pneg100=f2(mcconv["s100k"]["p_neg"]),
         conv_p5_diff=f"{abs(mcconv['s10k']['p5'] - mcconv['s100k']['p5']) * 1000:.1f}")
# attribution
att = {(m, r): R.attribution(mode=m, rho=r) for m in ("loaded",) for r in (0.0, -0.5)}
rows = []
for j, nm in enumerate(R.INPUT_NAMES):
    a0, a5 = att[("loaded", 0.0)], att[("loaded", -0.5)]
    rows.append(f"{nm} & {100 * a0['src2'][j]:.1f} & {100 * a0['lmg'][j]:.1f} & {100 * a0['s1'][j]:.1f} & "
                f"{100 * a5['src2'][j]:.1f} & {100 * a5['lmg'][j]:.1f} & {100 * a5['s1'][j]:.1f} \\\\")
a0, a5 = att[("loaded", 0.0)], att[("loaded", -0.5)]
rows.append("\\midrule")
rows.append(f"Sum & {100 * a0['src2'].sum():.1f} & {100 * a0['lmg'].sum():.1f} & {100 * a0['s1'].sum():.1f} & "
            f"{100 * a5['src2'].sum():.1f} & {100 * a5['lmg'].sum():.1f} & {100 * a5['s1'].sum():.1f} \\\\")
rows.append(f"$R^2$ of the linear regression & \\multicolumn{{3}}{{c}}{{{100 * a0['r2']:.1f}}} & \\multicolumn{{3}}{{c}}{{{100 * a5['r2']:.1f}}} \\\\")
ROWS["ATTRROWS"] = "\n".join(rows)
V.update(att_r2=f1(100 * a0["r2"]), att_r2c=f1(100 * a5["r2"]), att_src_sum_c=f1(100 * a5["src2"].sum()),
         att_dem_s1=f1(100 * a0["s1"][0]), att_dem_lmg=f1(100 * a0["lmg"][0]), att_price_lmg=f1(100 * a0["lmg"][2]),
         att_theta_lmg=f1(100 * a0["lmg"][1]), att_capex_lmg=f1(100 * a0["lmg"][3]), att_opex_lmg=f1(100 * a0["lmg"][4]),
         att_market=f0(100 * (a0["lmg"][0] + a0["lmg"][2])), att_cost=f0(100 * (a0["lmg"][3] + a0["lmg"][4])),
         att_s1_sum=f1(100 * a0["s1"].sum()), att_s1_dem_c=f1(100 * a5["s1"][0]), att_s1_price_c=f1(100 * a5["s1"][2]),
         att_lmg_dem_c=f1(100 * a5["lmg"][0]), att_lmg_price_c=f1(100 * a5["lmg"][2]), att_src_price_c=f1(100 * a5["src2"][2]))

# ------------------------------------------------------- scenarios and stress
sc = S.coherent_scenarios()
yL = SL[N2]
rank = lambda v: 100 * np.mean(yL < v * 1000)
V.update(down_npv=f2(sc["Downturn"]["npv"]), down_irr=f0(sc["Downturn"]["irr"]), down_pb=f1(sc["Downturn"]["pb"]),
         down_rank=f1(rank(sc["Downturn"]["npv"])), grow_npv=f2(sc["Growth"]["npv"]), grow_irr=f0(sc["Growth"]["irr"]),
         grow_pb=f1(sc["Growth"]["pb"]), grow_rank=f1(rank(sc["Growth"]["npv"])),
         dis_npv=f2(sc["Disrupted operating rate"]["npv"]), dis_irr=f0(sc["Disrupted operating rate"]["irr"]),
         dis_pb=f1(sc["Disrupted operating rate"]["pb"]),
         rel28_npv=f2(sc["Release at 28"]["npv"]), rel28_irr=f0(sc["Release at 28"]["irr"]), rel28_pb=f1(sc["Release at 28"]["pb"]),
         rel45_npv=f2(sc["Release at 45"]["npv"]), rel45_irr=f0(sc["Release at 45"]["irr"]), rel45_pb=f1(sc["Release at 45"]["pb"]))
ROWS["SCENROWS"] = "\n".join([
    f"Downturn (demand $-$30\\%, capacity realization 0.85, price $-$15\\%, costs $+$10\\%) & {sc['Downturn']['npv']:.2f} & {sc['Downturn']['irr']:.0f} & {sc['Downturn']['pb']:.1f} \\\\",
    f"Base case (fully loaded) & {n2['npv'] / 1000:.2f} & {n2['irr']:.0f} & {n2['payback']:.1f} \\\\",
    f"Growth (demand $+$25\\%, price $+$10\\%, costs $-$5\\%) & {sc['Growth']['npv']:.2f} & {sc['Growth']['irr']:.0f} & {sc['Growth']['pb']:.1f} \\\\",
    "\\addlinespace",
    f"Disrupted operating rate (547 units/shift, 0.8\\% defects) & {sc['Disrupted operating rate']['npv']:.2f} & {sc['Disrupted operating rate']['irr']:.0f} & {sc['Disrupted operating rate']['pb']:.1f} \\\\",
    f"Surplus incumbent released, \\${E.WAGE:.0f}/h & {sc['Release at 28']['npv']:.2f} & {sc['Release at 28']['irr']:.0f} & {sc['Release at 28']['pb']:.1f} \\\\",
    f"Surplus incumbent released, \\${E.WAGE_HIGH:.0f}/h & {sc['Release at 45']['npv']:.2f} & {sc['Release at 45']['irr']:.0f} & {sc['Release at 45']['pb']:.1f} \\\\"])
stz = S.stress_tests()
keys = list(next(iter(stz.values())).keys())
rows = []
for k in keys:
    rows.append(f"{k} & " + " & ".join(f"{stz[a][k]:.2f}" for a in stz) + " \\\\")
ROWS["STRESSROWS"] = "\n".join(rows)
st33 = stz[("cell", 3, "triple")]
st22 = stz[("cell", 2, "dual")]
V.update(stress33_all=f2(st33["All five combined"]), stress33_base=f2(st33["Base case"]),
         stress33_loss=f0(100 * (1 - st33["All five combined"] / st33["Base case"])),
         stress22_loss=f0(100 * (1 - st22["All five combined"] / st22["Base case"])),
         stress33_pm=f2(st33["Preventive maintenance proportional to operating hours"]),
         stress_n2_obs=f2(stz[N2]["Obsolescence: seven-year life, no salvage"]),
         stress33_obs_loss=f0(100 * (1 - st33["Obsolescence: seven-year life, no salvage"] / st33["Base case"])))

# ---------------------------------------------------------------- demand map
SCH = {"single": "One shift", "dual": "Two shifts", "triple": "Three shifts"}
rows = []
for lo, hi, k, v0, v1 in bands:
    rng = f"{lo / 1000:.0f}--{hi / 1000:.0f}"
    if k == E.M1:
        rows.append(f"{rng} & No investment (M1) & {{--}} & {{--}} & {{--}} \\\\")
    else:
        rows.append(f"{rng} & $N = {k[1]}$ & {SCH[k[2]]} & {v0 / 1000:.2f} & {v1 / 1000:.2f} \\\\")
ROWS["DEMANDROWS"] = "\n".join(rows)
bd = {E.label(b[2]): b for b in bands}
V.update(map_noinv=th(bd["N1-1"][0]), map_n2_lo=th(bd["N2-1"][0]), map_n2_hi=th(bd["N2-1"][1]),
         map_dual_first=th(bd["N1-2"][0]), map_dual_first_hi=th(bd["N1-2"][1]),
         map_n31_lo=th(bd["N3-1"][0]),
         map_dual_dom=th(bd["N2-2"][0]), map_triple=th(bd["N3-3"][0]),
         map_n2_cap=th(E.capacity(N2)), map_n12_cap=th(E.capacity(("cell", 1, "dual"))))
cf, pstar = S.closed_form_threshold()
V.update(cf_threshold=th(cf))
bands28 = S.demand_map(policy="release", wage=E.WAGE)[4]
bands45 = S.demand_map(policy="release", wage=E.WAGE_HIGH)[4]
b28 = {E.label(b[2]): b for b in bands28}
b45 = {E.label(b[2]): b for b in bands45}
dual28 = min(b[0] for b in bands28 if b[2][0] == "cell" and b[2][2] != "single")
dual45 = min(b[0] for b in bands45 if b[2][0] == "cell" and b[2][2] != "single")
V["rel45_triple"] = th(min(b[0] for b in bands45 if b[2][0] == "cell" and b[2][2] == "triple"))
V.update(rel28_noinv=th(b28["N1-1"][0]), rel28_dual=th(dual28), rel45_dual=th(dual45),
         rel28_n2_hi=th(b28["N2-1"][1]), rel45_first=th(bands45[0][0]))
ROWS["DEMANDROWS_RELEASE"] = ""
d_ref = E.REF_DEMAND
nv_ref = {a: E.appraise(a, d_ref)["npv"] for a in E.ALL_ALTS if a != E.M1}
V.update(ref_n2_npv=f2(nv_ref[N2] / 1000), ref_n31_npv=f2(nv_ref[("cell", 3, "single")] / 1000),
         ref_n12_npv=f2(nv_ref[("cell", 1, "dual")] / 1000), ref_n22_npv=f2(nv_ref[("cell", 2, "dual")] / 1000))
# R2.18: margin of unserved demand
V["n2_excess"] = th(bd["N2-1"][1] - E.capacity(N2))

# ------------------------------------------------------------------ demand paths
tab = R.path_table()
names = list(R.POLICIES)
kinds = [("constant", "Constant at 100{,}000"), ("moderate_growth", "Growth of 5\\% per year (mean 100{,}000)"),
         ("growth_example", "Ramp from 30{,}000 to 80{,}000 in three years"),
         ("decline", "Constant, then $-$15\\% per year from year 6"), ("fluctuating", "Fluctuating, AR(1), 2000 paths")]
rows = []
for k, lab in kinds:
    vals = [tab[k][1][p][0] for p in names]
    bi = int(np.argmax(vals))
    cells_ = [(f"\\textbf{{{mneg(v)}}}" if j == bi else mneg(v)) for j, v in enumerate(vals)]
    rows.append(f"{lab} & " + " & ".join(cells_) + " \\\\")
ROWS["PATHROWS"] = "\n".join(rows)
ge = tab["growth_example"][1]
V.update(path_ge_n1=f2(ge[names[0]][0]), path_ge_n2=f2(ge[names[1]][0]), path_ge_n3=mneg(ge[names[2]][0]),
         path_ge_ad=f2(ge[names[3]][0]), path_mg_n2=f2(tab["moderate_growth"][1][names[1]][0]),
         path_dec_n2=f2(tab["decline"][1][names[1]][0]), path_fl_n2=f2(tab["fluctuating"][1][names[1]][0]),
         path_fl_ad=f2(tab["fluctuating"][1][names[3]][0]), path_fl_n3_loss=f1(tab["fluctuating"][1][names[2]][1]),
         path_const_n2=f2(tab["constant"][1][names[1]][0]))
ge_plan = S.adaptive(R.paths("growth_example")[0])
first = next(i for i, a in enumerate(ge_plan) if a[0] == "cell")
up = next(i for i, a in enumerate(ge_plan) if a[0] == "cell" and a[1] == 2)
V.update(ge_first_year=str(first + 1), ge_up_year=str(up + 1))

# ------------------------------------------------------------ socio-technical
rows = []
for r in S.socio_technical():
    a = r["alt"]
    lab = "M1 (status quo)" if a == E.M1 else alt_tex(a)
    rows.append(f"{lab} & {r['npv']:.2f} & {r['hires']} & {r['redeployed']} & {r['night']} & {r['oph100']:.2f} & "
                f"{r['reba']} & {r['inj']} & {r['turn']} & {r['sync']} \\\\")
ROWS["SOCIOROWS"] = "\n".join(rows).replace("& n.s. ", "& {n.s.} ").replace("& -- ", "& {--} ")

# ------------------------------------------------------------- credibility
LAB = ["Closed form: annuity without tax, escalation, ramp, renewals or salvage",
       "Closed form: with tax and straight-line depreciation shield",
       "Annual statements: difference between alternatives against engine cash flow",
       "NPV evaluated at the computed IRR",
       "Cumulative cash flow at the computed payback month",
       "Zero-benefit case against discounted cost (no tax credit for losses)",
       "Homogeneity: every monetary input scaled by 3.7",
       "Monotonicity in cell output, price, capital, operating cost, discount rate and manual output (violations)",
       "Matrix re-implementation from the data files, fifteen designs (largest deviation)",
       "Vectorized Monte Carlo engine against scalar engine, seventeen alternatives (largest deviation)",
       "Monte Carlo loss probability, $10^4$ vs.\\ $10^5$ draws (percentage points)",
       "Monte Carlo 5th percentile, $10^4$ vs.\\ $10^5$ draws"]


def sci(x):
    if x == 0:
        return "0"
    if x < 1e-3:
        m, e = f"{x:.1e}".split("e")
        return f"${m}\\times10^{{{int(e)}}}$"
    return f"{x:.2f}" if x < 10 else f"{x:.1f}"


assert len(tests) == len(LAB)
rows = []
for lab, (_, dev, tol) in zip(LAB, tests):
    assert dev <= tol, lab
    rows.append(f"{lab} & {sci(dev)} & Pass \\\\")
ROWS["VERIFROWS"] = "\n".join(rows)
V["n_checks"] = str(len(tests))
V["n_checks_word"] = {12: "twelve", 11: "eleven", 10: "ten"}[len(tests)]
V["n_checks_word_cap"] = V["n_checks_word"].capitalize()

cases = S.published_cases()
rows = []
for c in cases:
    if c["key"] == "martin2025":
        rep = "Cash flow after years 1, 2: $-$30{,}805.02, 6389.96 / $-$30{,}805.02, 6389.96"
    elif c["key"] == "polonara2024":
        rep = "Break-even: about 123{,}000 / " + th(c["recomputed"][0]) + " parts"
    else:
        rep = "Two-year test: 638{,}067.84 vs.\\ 88{,}686.92 / identical"
    rows.append(f"{c['case']}~\\cite{{{c['key']}}} & {rep} & {c['pb']:.1f} & {c['irr']:.0f} & {c['pi']:.2f} \\\\")
rows.append("\\addlinespace")
own = S.own_designs_common()
for d in own:
    rows.append(f"This paper, ${d['case']}$, 1 shift & {{--}} & {d['pb']:.1f} & {d['irr']:.0f} & {d['pi']:.2f} \\\\")
ROWS["CASEROWS"] = "\n".join(rows)
V.update(case_pi=", ".join(f"{c['pi']:.2f}" for c in cases[:-1]) + f" and {cases[-1]['pi']:.2f}",
         case_pb=", ".join(f"{c['pb']:.1f}" for c in cases[:-1]) + f" and {cases[-1]['pb']:.1f}",
         own_pi_lo=f2(min(d["pi"] for d in own)), own_pi_hi=f2(max(d["pi"] for d in own)),
         own_pb_lo=f1(min(d["pb"] for d in own)), own_pb_hi=f1(max(d["pb"] for d in own)),
         polonara_rec=th(cases[1]["recomputed"][0]))

sv, ex = S.switching_values()
fmt = {"Cell output": ("Cell output (digital twin)", "{:.0f} units/shift", "{:.0f} units/shift"),
       "Manual-line output": ("Manual-line output (digital twin)", "{:.0f} units/shift", "{:.0f} units/shift"),
       "Unit contribution": ("Unit contribution (value $\\times$ margin)", "\\${:.2f}", "\\${:.2f}"),
       "Operating cost": ("Operating cost", "\\${:.1f}k/yr", "\\${:.0f}k/yr"),
       "Capital expenditure": ("Capital expenditure", "\\${:.0f}k", "\\${:.0f}k"),
       "Discount rate": ("Discount rate", "{:.0f}\\%", "{:.1f}\\%")}
rows = []
for k, (lab, fb, fs) in fmt.items():
    val, base_, ch = sv[k]
    sign = "$+$" if ch > 0 else "$-$"
    rows.append(f"{lab} & {fb.format(base_)} & {fs.format(val)} & {sign}{abs(100 * ch):.0f}\\% \\\\")
rows.append(f"Warranty cost per defect & \\$30 & None (NPV \\${ex['no_warranty'] / 1000:.2f}M at zero) & {{--}} \\\\")
rows.append(f"Redeployment value & \\${E.REDEPLOY_VALUE:.1f}/h & None (NPV \\${ex['no_redeploy'] / 1000:.2f}M at zero) & {{--}} \\\\")
ROWS["SWITCHROWS"] = "\n".join(rows)
V.update(sw_cell=f0(sv["Cell output"][0]), sw_cell_pct=f0(-100 * sv["Cell output"][2]),
         sw_man=f0(sv["Manual-line output"][0]), sw_man_pct=f0(100 * sv["Manual-line output"][2]),
         sw_uc=f2(sv["Unit contribution"][0]), sw_uc_pct=f0(-100 * sv["Unit contribution"][2]),
         sw_opex_pct=f0(100 * sv["Operating cost"][2]), sw_capex_pct=f0(100 * sv["Capital expenditure"][2]),
         sw_capex_x=f1(1 + sv["Capital expenditure"][2]), sw_irr=f1(sv["Discount rate"][0]),
         sw_nowarr=f2(ex["no_warranty"] / 1000), sw_norede=f2(ex["no_redeploy"] / 1000), sw_noboth=f2(ex["no_both"] / 1000))
tt = S.twin_tolerance()
ttd = {E.label(t["alt"]): t for t in tt}
over = [t["cell_overstatement"] for t in tt]
V.update(tol_n11=f0(ttd["N1-1"]["cell_overstatement"]), tol_n21=f0(ttd["N2-1"]["cell_overstatement"]),
         tol_n31=f0(ttd["N3-1"]["cell_overstatement"]),
         tol_min_other=f0(min(t["cell_overstatement"] for t in tt if E.label(t["alt"]) != "N1-1")),
         tol_max=f0(max(over)), tol_man_n11=f0(ttd["N1-1"]["manual_understatement"]),
         tol_man_n21=f0(ttd["N2-1"]["manual_understatement"]))
m_, fr, a0, b0, res = S.breakeven_2d()
cmb = E.appraise(N2, 1e9, units=sv["Cell output"][0], manual_units=sv["Manual-line output"][0])["npv"]
V.update(be_a=f0(a0), be_b=f"{b0:.3f}", be_resid=f2(res), be_at228=f0(a0 + b0 * E.MANUAL_UNITS),
         be_comb_npv=mneg(cmb / 1000), be_req_at_swman=f0(a0 + b0 * sv["Manual-line output"][0]),
         be_margin=f0(100 * (1 - (a0 + b0 * E.MANUAL_UNITS) / E.UNITS_SHIFT[1])))
# pilot precision
cvp, npil = 0.15, 20
V.update(pilot_cv=f0(100 * cvp), pilot_n=str(npil), pilot_hw=f1(100 * 1.96 * cvp / np.sqrt(npil)))

# ------------------------------------------------------------- abstract words
import os
Path(os.environ.get("P4_VALUES_OUT", RES / "values.json")).write_text(json.dumps(dict(V=V, ROWS=ROWS), indent=1))
print(f"{len(V)} values, {len(ROWS)} row blocks written")
