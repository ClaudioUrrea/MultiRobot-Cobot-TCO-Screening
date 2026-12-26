#!/usr/bin/env python3
"""Regenerate every result of the article from the deposited data.

    python code/reproduce_all.py                          # results/ and figures/
    python code/reproduce_all.py path/to/manuscript.tex   # also verify the text

Writes CSV and JSON files to results/, the ten figures (eight of the article
and two of the Supplementary Materials) to figures/, and,
when a manuscript source is given, runs verify_numbers.py against it."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "code" else HERE
sys.path.insert(0, str(HERE))
import p4_economics as E  # noqa: E402
import p4_risk as R  # noqa: E402
import p4_systems as S  # noqa: E402
import p4_robustness as RB  # noqa: E402

RES = ROOT / "results"
RES.mkdir(exist_ok=True)
L = E.label


def write_csv(name, header, rows):
    with open(RES / name, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


# appraisal of every alternative, fully loaded, against M1
d, grid, best, bv, bands, min_dem = S.demand_map()
rows = []
for a in E.ALL_ALTS:
    if a == E.M1:
        continue
    ap = E.appraise(a)
    tot, sch, aut = E.decomposition(a)
    rows.append([L(a), a[0], a[1], a[2], round(E.capacity(a)), round(ap["capex"], 2), round(E.tco(a), 2),
                 round(E.levelized_cost(a), 4), round(ap["npv"], 3), round(ap["irr"], 3), round(ap["payback"], 3),
                 round(ap["pi"], 4), round(sch, 3), round(aut, 3), min_dem.get(a)])
write_csv("appraisal_all_alternatives.csv",
          ["alternative", "technology", "robots", "schedule", "capacity_units_per_year", "capex_kUSD", "tco_kUSD",
           "levelized_cost_usd_per_unit", "npv_kUSD", "irr_pct", "payback_months", "profitability_index",
           "schedule_value_kUSD", "automation_value_kUSD", "break_even_demand_units"], rows)

# annual statements
rows = []
for a in E.ALL_ALTS:
    st = E.statement(a)
    rows.append([L(a)] + [round(float(st[k]), 4) for k in ("units", "revenue", "materials", "contribution", "line_labor",
                                                         "redeployed_cost", "credit", "warranty", "opex", "result")]
                + [st["operators"], st["hires"], st["redeployed"]])
write_csv("annual_statements.csv", ["alternative", "units", "revenue_kUSD", "materials_overhead_kUSD", "contribution_kUSD",
                                    "line_labor_kUSD", "redeployed_wage_kUSD", "redeployed_value_kUSD", "warranty_kUSD",
                                    "cell_opex_kUSD", "operating_result_kUSD", "operators_per_shift", "hires", "redeployed"], rows)

# one-way sensitivity
base, sens = E.sensitivity()
write_csv("one_way_sensitivity_N2.csv", ["input", "npv_minus20_MUSD", "npv_plus20_MUSD", "range_MUSD"],
          [[k, round(a_, 4), round(b_, 4), round(abs(b_ - a_), 4)] for k, (a_, b_) in sens.items()])

# Monte Carlo: risk of every alternative, both settings
SL, drL = R.all_alternatives("loaded")
SRf, _ = R.all_alternatives("ref")
po = R.prob_optimal(SRf)
rows = []
for a in SL:
    for mode, Sd in (("fully_loaded", SL), ("reference_demand", SRf)):
        s = R.summary(Sd[a])
        rows.append([L(a), mode] + [round(float(s[k]), 5) for k in ("mean", "sd", "p5", "p25", "p50", "p75", "p95",
                                                                   "p_neg", "p_neg_lo", "p_neg_hi", "cvar5")]
                    + [s["n_neg"], round(po.get(a, 0.0), 3) if mode == "reference_demand" else ""])
write_csv("monte_carlo_risk_all_alternatives.csv",
          ["alternative", "setting", "mean_MUSD", "sd_MUSD", "p5_MUSD", "p25_MUSD", "p50_MUSD", "p75_MUSD", "p95_MUSD",
           "p_loss_pct", "p_loss_lo95_pct", "p_loss_hi95_pct", "cvar5_MUSD", "n_negative", "p_best_pct"], rows)
N2 = ("cell", 2, "single")
X = np.column_stack([E.capacity(N2) * drL["dm"], drL["theta"], drL["value"], drL["cm"], drL["om"]])
write_csv("monte_carlo_draws_N2.csv", ["demand_units", "capacity_realization", "part_value_usd", "capex_multiplier",
                                       "opex_multiplier", "npv_fully_loaded_kUSD", "npv_reference_demand_kUSD"],
          [[round(x, 6) for x in row] + [round(v, 3), round(w, 3)] for row, v, w in zip(X, SL[N2], SRf[N2])])
att = {f"rho_{r}": {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in R.attribution(rho=r).items()}
       for r in (0.0, -0.5)}
(RES / "variance_attribution_N2.json").write_text(json.dumps(dict(inputs=R.INPUT_NAMES, **att), indent=1))

# scenarios, stress tests
sc = S.coherent_scenarios()
write_csv("scenarios_and_robustness_N2.csv", ["case", "npv_MUSD", "irr_pct", "payback_months"],
          [[k, round(v["npv"], 4), round(v["irr"], 3), round(v["pb"], 3)] for k, v in sc.items()])
st = S.stress_tests()
keys = list(next(iter(st.values())))
write_csv("multishift_stress_tests.csv", ["stress_test"] + [L(a) for a in st],
          [[k] + [round(st[a][k], 4) for a in st] for k in keys])

# demand maps
for pol, w, name in (("redeploy", E.WAGE, "base"), ("release", E.WAGE, "release28"), ("release", E.WAGE_HIGH, "release45")):
    dd, gg, bb, vv, bnd, _ = S.demand_map(policy=pol, wage=w)
    write_csv(f"demand_map_bands_{name}.csv", ["demand_from", "demand_to", "best_alternative", "npv_from_kUSD", "npv_to_kUSD"],
              [[int(a_), int(b_), L(k), round(v0, 3), round(v1, 3)] for a_, b_, k, v0, v1 in bnd])
    if name == "base":
        write_csv("demand_map_npv_grid_kUSD.csv", ["demand"] + [L(a) for a in gg],
                  [[int(x)] + [round(gg[a][j], 3) for a in gg] for j, x in enumerate(dd)])

# demand paths
tab = R.path_table()
rows = []
for k, (mp, row) in tab.items():
    for p, (m, pl) in row.items():
        rows.append([k, p.replace("$", ""), round(m, 5), "" if np.isnan(pl) else round(pl, 3)])
write_csv("demand_paths_policies.csv", ["path", "policy", "mean_npv_MUSD", "p_loss_pct"], rows)

# socio-technical criteria
rows = [[L(r["alt"]), round(r["npv"], 4), r["hires"], r["redeployed"], r["night"], round(r["oph100"], 3), r["reba"], r["inj"],
         r["turn"], r["sync"]] for r in S.socio_technical()]
write_csv("socio_technical_criteria.csv", ["alternative", "npv_MUSD", "hires", "redeployed", "night_positions",
                                           "operator_h_per_100_units", "reba", "injuries_per_1000h", "turnover_pct",
                                           "max_sync_latency_ms"], rows)

# credibility
tests, mc = S.verification_tests()
write_csv("verification_checks.csv", ["check", "deviation", "tolerance", "pass"],
          [[n, f"{dv:.3e}", tol, dv <= tol] for n, dv, tol in tests])
write_csv("published_cases_replication.csv", ["case", "source", "reported", "recomputed", "payback_months", "irr_pct", "pi"],
          [[c["case"], c["key"], ";".join(str(x) for x in c["reported"]), ";".join(f"{x:.2f}" for x in c["recomputed"]),
            round(c["pb"], 2), round(c["irr"], 2), round(c["pi"], 4)] for c in S.published_cases()])
sv, ex = S.switching_values()
write_csv("switching_values_N2.csv", ["input", "switching_value", "base_value", "relative_change"],
          [[k, round(float(v[0]), 4), round(float(v[1]), 4), round(float(v[2]), 4)] for k, v in sv.items()]
          + [[k, "", "", round(v, 2)] for k, v in ex.items()])
write_csv("twin_tolerance.csv", ["design", "cell_overstatement_pct", "manual_understatement_pct"],
          [[L(t["alt"]), round(t["cell_overstatement"], 2), round(t["manual_understatement"], 2)] for t in S.twin_tolerance()])
m_, fr, a0, b0, res = S.breakeven_2d()
write_csv("breakeven_2d_frontier_N2.csv", ["manual_units_per_shift", "cell_units_per_shift_at_npv0"],
          [[int(x), round(y, 3)] for x, y in zip(m_, fr)])
(RES / "breakeven_2d_fit.json").write_text(json.dumps(dict(intercept=a0, slope=b0, max_residual=res), indent=1))
# robustness and decision-rule analyses
rows = []
for D in (1e9, E.REF_DEMAND, 80000):
    mm_, fr_ = RB.acceptance_frontier(D)
    rows += [["not binding" if D > 1e8 else int(D), int(x), "" if np.isnan(y) else round(y, 3)] for x, y in zip(mm_, fr_)]
write_csv("acceptance_frontier_by_demand_N2.csv", ["annual_demand", "manual_units_per_shift", "cell_units_per_shift_at_npv0"], rows)
man2, cell2, idx2, opts2, npv2, best2 = RB.best_design_grid()
write_csv("best_design_by_outputs_reference_demand.csv", ["manual_units_per_shift", "cell_units_per_shift", "best_alternative",
                                                          "npv_best_kUSD", "npv_N2_1_kUSD"],
          [[int(m), int(c), L(opts2[idx2[i, j]]), round(best2[i, j], 3), round(npv2[i, j], 3)]
           for i, m in enumerate(man2) for j, c in enumerate(cell2)])
write_csv("pilot_decision_rule_margins.csv", ["cv_pct", "shifts_per_system", "standard_error", "degrees_of_freedom", "one_sided_margin",
                                              "distance_confirmed_with_80pct_probability"],
          [[100 * cv, n, round(q["se"], 3), round(q["df"], 2), round(q["margin"], 3),
            round(RB.pilot_power_distance(n, 0.80, cv, cv), 3)]
           for cv in (0.10, 0.15, 0.25) for n in (10, 20, 40, 60) for q in [RB.pilot_test(n, n, cv, cv)]])
dcs = RB.distribution_cases()
plain = lambda t: t.replace("\\", "").replace("$", "").replace("--", "-").replace("~", " ")
write_csv("distribution_variants_N2.csv",
          ["case", "loaded_mean_MUSD", "loaded_p5_MUSD", "loaded_p_loss_pct", "ref_mean_MUSD", "ref_p5_MUSD", "ref_p_loss_pct",
           "ref_p_loss_lo95_pct", "ref_p_loss_hi95_pct", "ref_p_best_pct", "r2"] + [f"lmg_{n}" for n in R.INPUT_NAMES]
          + [f"s1_{n}" for n in R.INPUT_NAMES],
          [[plain(c["label"]), round(c["loaded"]["mean"], 4), round(c["loaded"]["p5"], 4), round(c["loaded"]["p_neg"], 3),
            round(c["ref"]["mean"], 4), round(c["ref"]["p5"], 4), round(c["ref"]["p_neg"], 3), round(c["ref"]["p_neg_lo"], 3),
            round(c["ref"]["p_neg_hi"], 3), round(c["p_best"], 2), round(c["r2"], 4)] + [round(x, 4) for x in c["lmg"]]
           + [round(x, 4) for x in c["s1"]] for c in dcs])
rows = []
for pol in ("redeploy", "release"):
    for key, lst in RB.threshold_sensitivity(pol).items():
        rows += [[pol, key, x, t["first"], t["n2"], t["dual"], t["triple"], L(t["ref"])] for x, t in lst]
write_csv("threshold_sweeps.csv", ["labor_policy", "parameter", "value", "investment_threshold", "breakeven_N2_1",
                                   "second_shift_threshold", "third_shift_threshold", "best_at_reference_demand"], rows)
d0, el0 = RB.threshold_elasticities()
(RES / "threshold_elasticities_N2.json").write_text(json.dumps(dict(closed_form_breakeven_demand=d0, elasticities=el0), indent=1))
rows = []
for key, c in RB.constrained_maps().items():
    rows += [[key, int(a_), int(b_), L(k), round(v0, 3), round(v1, 3)] for a_, b_, k, v0, v1 in c["bands"]]
write_csv("constrained_design_maps.csv", ["constraint", "demand_from", "demand_to", "best_alternative", "npv_from_kUSD", "npv_to_kUSD"], rows)
hf, hfi = RB.human_factor_cases()
hfr, hf_pbest, hf_net = RB.human_factor_risk()
hf["net"] = hf_net
write_csv("human_factor_cases_N2.csv", ["case", "npv_loaded_kUSD", "change_kUSD", "mean_npv_reference_MUSD", "p_loss_reference_pct",
                                        "p_loss_lo", "p_loss_hi"],
          [[k, round(v, 3), round(v - hf["base"], 3), round(hfr[k]["mean"], 4), round(hfr[k]["p_neg"], 3),
            round(hfr[k]["p_neg_lo"], 3), round(hfr[k]["p_neg_hi"], 3)] for k, v in hf.items()])
print("results written to", RES)

subprocess.run([sys.executable, str(HERE / "p4_figures.py")], check=True)
subprocess.run([sys.executable, str(HERE / "p4_values.py")], check=True)
if len(sys.argv) > 1:
    subprocess.run([sys.executable, str(HERE / "verify_numbers.py"), sys.argv[1]], check=True)
    subprocess.run([sys.executable, str(HERE / "verify_figures.py"), sys.argv[1]], check=True)
else:
    subprocess.run([sys.executable, str(HERE / "verify_figures.py"), str(HERE / "no_manuscript.tex")], check=True)
