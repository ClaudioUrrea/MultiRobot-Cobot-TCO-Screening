#!/usr/bin/env python3
"""
p4_systems.py -- credibility and system-design analyses of the article
(C. Urrea, Systems, 2026). Builds on p4_economics.py and p4_risk.py.

1. verification_tests(): twelve checks of the computerized model.
2. published_cases(): replication and restatement of three industrial cases.
3. switching_values(), twin_tolerance(), breakeven_2d(): how far the inputs
   may be wrong before the decision changes, jointly for cell and manual output.
4. demand_map(): NPV-maximizing alternative (manual schedules included) by
   annual demand, under redeployment or release of incumbent operators.
5. adaptive policies on demand paths, stress tests, socio-technical criteria.
"""
import csv

import numpy as np

import p4_economics as E
import p4_risk as R

N2 = ("cell", 2, "single")


def _bisect(f, lo, hi, n=200):
    flo = f(lo)
    for _ in range(n):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
    return (lo + hi) / 2


# ------------------------------------------------------- independent implementation
def _independent_npv(n, sched):
    """Second implementation in matrix form, reading every input again from the
    data files (fully loaded design against the one-shift manual line)."""
    import json
    P = json.loads((E.DATA / "parameters.json").read_text())
    cx_rows = list(csv.DictReader(open(E.DATA / "capex_items_kUSD.csv")))
    ox_rows = list(csv.DictReader(open(E.DATA / "opex_items_single_shift_kUSD_per_year.csv")))
    dt = list(csv.DictReader(open(E.DATA / "digital_twin_inputs.csv")))
    k = {"single": 1, "dual": 2, "triple": 3}[sched]
    col = f"N{n}"
    capex = sum(float(r[col]) for r in cx_rows)
    L = P["labor"]
    prem = np.array(L["shift_premium"][:k])
    lab_items = set(L["hour_dependent_labor_items"])
    ox = 0.0
    for r in ox_rows:
        v = float(r[col])
        if r["scales_with_operating_hours"] == "0":
            ox += v
        elif r["item"] in lab_items:
            ox += v * np.sum(1 + prem)
        else:
            ox += v * k
    h1 = P["shifts_per_year"]["single"]
    u_cell = float(dt[n - 1]["units_per_shift"]) * h1 * k
    u_man = P["manual_units_per_shift"] * h1
    hrs = L["hours_per_shift"] * h1
    w = L["wage_usd_per_hour"]
    pos = np.repeat(np.arange(k), L["operators_per_shift_cell"])
    cost_cell = np.sum(w * (1 + np.array(L["shift_premium"])[pos]) * hrs)
    surplus = max(0, L["incumbent_operators"] - len(pos))
    cost_cell += surplus * w * hrs
    credit = surplus * L["redeployment_value_usd_per_hour"] * hrs
    cost_man = L["incumbent_operators"] * w * hrs
    T, r, t, g, s = P["horizon_years"], P["discount_rate"], P["tax_rate"], P["operating_cost_escalation"], P["salvage_fraction"]
    y = np.arange(1, T + 1)
    ramp = (sum(P["ramp_first_three_months"]) + 12 - 3) / 12
    U = np.full(T, u_cell)
    U[0] = min(ramp * u_cell, u_cell)
    v, m, W = P["part_value_usd"], P["contribution_margin"], P["warranty_cost_usd_per_defect"]
    esc = (1 + g) ** (y - 1)
    pre = ((U - u_man) * v * m + W * (P["defect_rate_manual"] * u_man - P["defect_rate_cobot_nominal"] * U)) / 1000 \
        - (cost_cell - cost_man) / 1000 * esc + credit / 1000 * esc - ox * esc
    it = sum(float(r[col]) for r in cx_rows if r["item"] in P["renewals"]["it_items"])
    pre[P["renewals"]["it_refresh_year"] - 1] -= it
    arm = sum(float(r[col]) for r in cx_rows if r["item"] in P["renewals"]["robot_replacement_items"])
    hy, since, life = P["shifts_per_year"][sched] * L["hours_per_shift"], 0.0, P["renewals"]["robot_rated_life_hours"]
    for j in range(T):
        if since + hy >= life:
            pre[j] -= arm
            since += hy - life
        else:
            since += hy
    post = pre - t * np.clip(pre - capex / T, 0, None)
    disc = (1 + r) ** -y
    return -capex + post @ disc + s * capex * disc[-1]


# ------------------------------------------------------------- 1. verification
def verification_tests():
    tests = []
    alt = N2
    D = E.capacity(alt)
    cx = E.CAPEX[1]
    r, T, t = E.DISCOUNT, E.HORIZON, E.TAX_RATE
    A = (1 - (1 + r) ** -T) / r
    p = E.statement(alt)["result"] - E.statement(E.M1)["result"]

    f = E.flows(alt, D, escalation=0.0, ramp=False, renewals=False)
    eng = E.npv(f, tax=0.0, salvage=0.0)
    tests.append(("Closed form: annuity without tax, escalation, ramp, renewals or salvage", abs(eng - (-cx + p * A)), 1e-6))

    eng = E.npv(f)
    closed = -cx + (p - t * (p - cx / T)) * A + E.SALVAGE_FRAC * cx / (1 + r) ** T
    tests.append(("Closed form: with tax and straight-line depreciation", abs(eng - closed), 1e-6))

    tests.append(("Statement identity: difference of annual statements against engine flow",
                  float(np.max(np.abs(f["pre"] - p))), 1e-9))

    f = E.flows(alt, D)
    i_ = E.irr(f) / 100
    tests.append(("NPV evaluated at the computed IRR", abs(E.npv(f, discount=i_)), 1e-3))

    pb = E.payback(f)
    cum = E.cumulative_monthly(alt, months=int(np.ceil(pb)) + 1)
    m = int(np.floor(pb))
    tests.append(("Cumulative cash flow at the computed payback month", abs(cum[m] + (cum[m + 1] - cum[m]) * (pb - m)), 1e-6))

    f0 = E.flows(alt, D, margin=0.0, warranty=0.0, redeploy_value=0.0)
    disc = (1 + r) ** -np.arange(1, T + 1)
    closed0 = -cx + np.sum(f0["pre"] * disc) + E.SALVAGE_FRAC * cx * disc[-1]
    ok0 = np.all(f0["pre"] < 0)
    tests.append(("Zero-benefit case against discounted cost (no tax credit)", abs(E.npv(f0) - closed0) + (0 if ok0 else 1), 1e-6))

    k = 3.7
    a = E.npv(E.flows(alt, D))
    b = E.npv(E.flows(alt, D, value=k * E.PART_VALUE, wage=k * E.WAGE, warranty=k * E.WARRANTY,
                      redeploy_value=k * E.REDEPLOY_VALUE, capex_mult=k, opex_mult=k, it_cost_mult=1.0))
    tests.append(("Homogeneity: every monetary input scaled by 3.7", abs(b - k * a), 1e-6))

    g = np.linspace(0.5, 1.5, 21)
    v = lambda **kw: [E.appraise(alt, D, **{kk: (vv * x) for kk, vv in kw.items()})["npv"] for x in g]
    mono = [np.all(np.diff([E.appraise(alt, 1e9, units=E.UNITS_SHIFT[1] * x)["npv"] for x in g]) >= 0),
            np.all(np.diff(v(value=E.PART_VALUE)) >= 0),
            np.all(np.diff(v(capex_mult=1.0)) <= 0),
            np.all(np.diff(v(opex_mult=1.0)) <= 0),
            np.all(np.diff(v(discount=E.DISCOUNT)) <= 0),
            np.all(np.diff([E.appraise(alt, D, manual_units=E.MANUAL_UNITS * x)["npv"] for x in g]) <= 0)]
    tests.append(("Monotonicity in cell output, price, capital, operating cost, discount rate and manual output",
                  float(not all(mono)), 0.5))

    dev = 0.0
    for alt2 in E.DESIGNS:
        dev = max(dev, abs(_independent_npv(alt2[1], alt2[2]) - E.appraise(alt2)["npv"]))
    tests.append(("Matrix re-implementation from the data files, fifteen designs", dev, 1e-6))

    dev = 0.0
    for alt2 in E.ALL_ALTS:
        if alt2 == E.M1:
            continue
        for Dd in (60000, 100000, 250000, E.capacity(alt2)):
            dev = max(dev, abs(E.npv(E.flows(alt2, Dd, theta=0.9, value=14.0, capex_mult=1.1, opex_mult=0.95))
                               - R.npv_vec(alt2, np.array([Dd]), 0.9, 14.0, 1.1, 0.95)[0]))
    tests.append(("Vectorized Monte Carlo engine against scalar engine, seventeen alternatives", dev, 1e-6))

    s1 = R.summary(R.run(alt, "loaded", R.draws()))
    s2 = R.summary(R.run(alt, "loaded", R.draws(n=int(R.MC["convergence_draws"]), seed=int(R.MC["convergence_seed"]))))
    tests.append(("Monte Carlo loss probability, $10^4$ vs.\\ $10^5$ draws (percentage points)", abs(s1["p_neg"] - s2["p_neg"]), 0.5))
    tests.append(("Monte Carlo 5th percentile, $10^4$ vs.\\ $10^5$ draws", abs(s1["p5"] - s2["p5"]) * 1000, 15.0))
    return tests, dict(s10k=s1, s100k=s2)


# --------------------------------------------------------- 2. published cases
def generic_npv(capex, benefit, opex):
    """NPV, IRR, payback and PI of a generic project on the common basis of this
    article (ten years, 8%, 27% tax, 3% escalation, 15% salvage, same ramp)."""
    T = E.HORIZON
    pre = np.array([benefit * (E.YEAR1_RAMP if y == 0 else 1.0) - opex * (1 + E.OPEX_ESC) ** y for y in range(T)])
    f = dict(pre=pre, tranches=[(capex, 0, 0)], T=T)
    v = E.npv(f)
    return v, E.irr(f), E.payback(f), 1 + v / capex


def published_cases():
    rows = list(csv.DictReader(open(E.DATA / "published_cases.csv")))
    out = []
    for rw in rows:
        cx, ben, ox = float(rw["capex"]), float(rw["annual_benefit"]), float(rw["annual_opex"])
        key = rw["source_key"]
        if key == "martin2025":
            rep = [float(v) for v in rw["reported_value"].split(";")]
            rec = [-cx + (ben - ox), -cx + 2 * (ben - ox)]
        elif key == "polonara2024":
            rep = [float(rw["reported_value"])]
            rec = [cx / (3656.0 / 10000.0)]
        else:
            rep = [float(v) for v in rw["reported_value"].split(";")]
            rec = [2 * ben, 85594.38 + 2 * ox]
        npv, irr, pb, pi = generic_npv(cx / 1000, ben / 1000, ox / 1000)
        out.append(dict(case=rw["case"], key=key, robots=int(rw["robots"]), capex=cx,
                        capex_per_robot=cx / int(rw["robots"]), reported=rep, recomputed=rec,
                        max_dev=max(abs(a - b) for a, b in zip(rep, rec)),
                        simple_pb=12 * cx / (ben - ox), npv=npv, irr=irr, pb=pb, pi=pi))
    return out


def own_designs_common():
    out = []
    for n in range(1, 6):
        a = E.appraise(("cell", n, "single"))
        out.append(dict(case=f"N = {n}", capex=E.CAPEX[n - 1], capex_per_robot=E.CAPEX[n - 1] / n,
                        npv=a["npv"], irr=a["irr"], pb=a["payback"], pi=a["pi"]))
    return out


# ------------------------------------------------------- 3. switching values
def switching_values(alt=N2):
    D = 1e9                                   # demand not binding: contract at least the cell's output
    i = alt[1] - 1
    nv = lambda **kw: E.appraise(alt, D, **kw)["npv"]
    out = {}
    f = _bisect(lambda x: nv(units=E.UNITS_SHIFT[i] * x), 0.2, 1.0)
    out["Cell output"] = (E.UNITS_SHIFT[i] * f, E.UNITS_SHIFT[i], f - 1)
    f = _bisect(lambda x: nv(manual_units=E.MANUAL_UNITS * x), 1.0, 3.0)
    out["Manual-line output"] = (E.MANUAL_UNITS * f, E.MANUAL_UNITS, f - 1)
    f = _bisect(lambda x: nv(margin=E.MARGIN * x), 0.1, 1.0)
    out["Unit contribution"] = (E.PART_VALUE * E.MARGIN * f, E.PART_VALUE * E.MARGIN, f - 1)
    f = _bisect(lambda x: nv(opex_mult=x), 1.0, 10.0)
    out["Operating cost"] = (E.opex(alt) * f, E.opex(alt), f - 1)
    f = _bisect(lambda x: nv(capex_mult=x), 1.0, 20.0)
    out["Capital expenditure"] = (E.CAPEX[i] * f, E.CAPEX[i], f - 1)
    ir = E.appraise(alt)["irr"] / 100
    out["Discount rate"] = (100 * ir, 100 * E.DISCOUNT, ir / E.DISCOUNT - 1)
    extra = dict(no_warranty=E.appraise(alt, warranty=0.0)["npv"],
                 no_redeploy=E.appraise(alt, redeploy_value=0.0)["npv"],
                 no_both=E.appraise(alt, warranty=0.0, redeploy_value=0.0)["npv"])
    return out, extra


def twin_tolerance():
    """Largest overstatement of simulated cell throughput and understatement of
    manual output that keep NPV >= 0 (fully loaded, demand not binding)."""
    out = []
    for alt in E.DESIGNS:
        i = alt[1] - 1
        nv = lambda **kw: E.appraise(alt, 1e9, **kw)["npv"]
        if nv(units=E.UNITS_SHIFT[i] * 0.05) > 0:
            uf = 0.0
        else:
            uf = _bisect(lambda x: nv(units=E.UNITS_SHIFT[i] * x), 0.05, 1.0)
        mf = _bisect(lambda x: nv(manual_units=E.MANUAL_UNITS * x), 1.0, 12.0) if nv(manual_units=E.MANUAL_UNITS * 12) < 0 else 12.0
        out.append(dict(alt=alt, cell_overstatement=100 * (1 - uf), manual_understatement=100 * (mf - 1)))
    return out


def breakeven_2d(alt=N2, manual=np.arange(150, 501, 5)):
    """Cell output (units/shift) at which NPV = 0 for each manual-line output,
    demand not binding. Returns the frontier and a linear fit."""
    i = alt[1] - 1
    fr = []
    for m in manual:
        nv = lambda u: E.appraise(alt, 1e9, units=u, manual_units=m)["npv"]
        fr.append(_bisect(nv, 1.0, 3000.0))
    fr = np.array(fr)
    b, a = np.polyfit(manual, fr, 1)
    resid = np.max(np.abs(fr - (a + b * manual)))
    return manual, fr, a, b, resid


def npv_grid_2d(alt=N2, cell=np.arange(200, 701, 10), manual=np.arange(150, 551, 10)):
    return cell, manual, np.array([[E.appraise(alt, 1e9, units=u, manual_units=m)["npv"] for u in cell] for m in manual])


# ------------------------------------------------------------- 4. demand map
def demand_map(demands=None, policy="redeploy", wage=E.WAGE, allowed=None, **kw):
    """NPV-maximizing alternative by annual demand. `allowed` restricts the
    alternatives (a predicate on the alternative); further keyword arguments
    (margin, discount, value) are passed to the vectorized engine."""
    if demands is None:
        demands = np.arange(20_000, 600_001, 1_000)
    alts = [a for a in E.ALL_ALTS if a != E.M1 and (allowed is None or allowed(a))]
    grid = {a: R.npv_vec(a, demands.astype(float), policy=policy, wage=wage, **kw) for a in alts}
    M = np.vstack([np.zeros(len(demands))] + [grid[a] for a in alts])
    opts = [E.M1] + alts
    best = [opts[j] for j in M.argmax(0)]
    bv = M.max(0)
    bands, st = [], 0
    for k in range(1, len(demands) + 1):
        if k == len(demands) or best[k] != best[st]:
            bands.append((demands[st], demands[k - 1], best[st], bv[st], bv[k - 1]))
            st = k
    min_dem = {}
    for a in alts:
        pos = np.where(grid[a] >= 0)[0]
        min_dem[a] = demands[pos[0]] if len(pos) else None
    return demands, grid, best, bv, bands, min_dem


def closed_form_threshold(alt=("cell", 1, "single")):
    """Pre-tax closed-form approximation of the demand at which a single-shift
    cell breaks even against M1 (no tax, escalation, ramp or renewals)."""
    r, T, s = E.DISCOUNT, E.HORIZON, E.SALVAGE_FRAC
    A = (1 - (1 + r) ** -T) / r
    C = E.CAPEX[alt[1] - 1]
    p_star = C * (1 - s * (1 + r) ** -T) / A
    vm = E.PART_VALUE * E.MARGIN
    cap0 = E.capacity(E.M1)
    La = E.labor(alt)
    num = 1000 * (p_star - La["credit"] + E.opex(alt)) + cap0 * (vm - E.WARRANTY * E.DEFECT_MANUAL)
    return num / (vm - E.WARRANTY * E.DEFECT_COBOT), p_star


# ------------------------------------------------- 5. adaptive policy and paths
_MAP_CACHE = {}


def map_best(D, policy="redeploy"):
    if policy not in _MAP_CACHE:
        d, _, best, *_ = demand_map(policy=policy)
        _MAP_CACHE[policy] = (d, best)
    d, best = _MAP_CACHE[policy]
    j = int(np.clip(np.searchsorted(d, D, side="right") - 1, 0, len(d) - 1))
    return best[j]


def adaptive(path):
    """Rolling re-optimization: at the start of each year, choose the alternative
    that maximizes NPV over the whole horizon, holding past decisions fixed and
    assuming that demand stays at the current year's level. Robots are added,
    never removed; the schedule may change without capital."""
    T = E.HORIZON
    hist = []
    for y in range(T):
        cur = hist[-1] if hist else E.M1
        n_cur = cur[1] if cur[0] == "cell" else 0
        cands = ([E.M1] if n_cur == 0 else []) + [a for a in E.DESIGNS if a[1] >= n_cur]
        assumed = np.concatenate([np.asarray(path[:y], dtype=float), np.full(T - y, float(path[y]))])
        best, bv = None, -np.inf
        for c in cands:
            v = E.npv(E.flows(hist + [c] * (T - y), assumed))
            if v > bv + 1e-9:
                best, bv = c, v
        hist.append(best)
    return hist


R.POLICIES = {
    "Install $N = 1$ now": R.fixed(("cell", 1, "single")),
    "Install $N = 2$ now": R.fixed(("cell", 2, "single")),
    "Install $N = 3$ now": R.fixed(("cell", 3, "single")),
    "Adaptive: re-optimize each year": adaptive,
}


def stress_tests(alts=(("cell", 2, "single"), ("cell", 2, "dual"), ("cell", 3, "dual"), ("cell", 3, "triple"))):
    ST = E._P["stress_tests"]
    out = {}
    for a in alts:
        D = E.capacity(a)
        v = lambda **kw: E.npv(E.flows(a, D, **{k: x for k, x in kw.items() if k != "salvage"}),
                               salvage=kw.get("salvage")) / 1000
        out[a] = {
            "Base case": v(),
            "Preventive maintenance proportional to operating hours": v(pm_usage=True),
            "Wear-out: hour-dependent maintenance doubles at rated life": v(wear=True),
            "Shift premiums doubled (20\\% evening, 30\\% night)": v(prem=[0.0, 0.20, 0.30]),
            "Robot arm life of 20,000 operating hours": v(robot_life_h=ST["short_robot_life_hours"]),
            "Obsolescence: seven-year life, no salvage": v(life_years=ST["obsolescence_life_years"], salvage=0.0),
            "All five combined": v(pm_usage=True, wear=True, prem=[0.0, 0.20, 0.30],
                                   robot_life_h=ST["short_robot_life_hours"],
                                   life_years=ST["obsolescence_life_years"], salvage=0.0),
        }
    return out


def coherent_scenarios(alt=N2):
    ST = E._P["stress_tests"]
    out = {}
    D = E.capacity(alt)
    for name, key in (("Downturn", "downturn"), ("Growth", "growth")):
        p = ST[key]
        f = E.flows(alt, D * p["demand"], theta=p["capacity"], value=E.PART_VALUE * p["value"],
                    capex_mult=p["costs"], opex_mult=p["costs"])
        v = E.npv(f)
        out[name] = dict(npv=v / 1000, irr=E.irr(f), pb=E.payback(f))
    f = E.flows(alt, D, units=E.DISRUPTED_UNITS[alt[1] - 1], d_cell=E.DEFECT_DISRUPTED)
    out["Disrupted operating rate"] = dict(npv=E.npv(f) / 1000, irr=E.irr(f), pb=E.payback(f))
    for w in (E.WAGE, E.WAGE_HIGH):
        f = E.flows(alt, D, policy="release", wage=w)
        out[f"Release at {w:.0f}"] = dict(npv=E.npv(f) / 1000, irr=E.irr(f), pb=E.payback(f))
    return out


# ---------------------------------------------------- 6. socio-technical criteria
SOCIO_ALTS = [E.M1, ("manual", 0, "dual"), ("cell", 1, "single"), ("cell", 2, "single"), ("cell", 3, "single"),
              ("cell", 1, "dual"), ("cell", 2, "dual"), ("cell", 3, "dual"), ("cell", 3, "triple")]


def socio_technical():
    tech = {int(r["N"]): r for r in csv.DictReader(open(E.DATA / "digital_twin_technical_indicators.csv"))}
    ops = {r["quantity"]: r for r in csv.DictReader(open(E.DATA / "operational_inputs_N2.csv"))}
    rows = []
    for a in SOCIO_ALTS:
        L = E.labor(a)
        u = E.units_shift(a)
        per = E.OPS_MANUAL if a[0] == "manual" else E.OPS_CELL
        row = dict(alt=a, npv=0.0 if a == E.M1 else E.appraise(a)["npv"] / 1000,
                   hires=L["hires"], redeployed=L["redeployed"], night=L["night"], evening=L["evening"],
                   oph100=100 * per * E.HOURS / u)
        if a[0] == "manual":
            row.update(reba=ops["reba"]["manual"], inj=ops["injuries_projected"]["manual"],
                       turn=ops["turnover_projected"]["manual"], sync="--")
        else:
            n = a[1]
            row.update(reba=ops["reba"]["nominal"] if n == 2 else "n.s.",
                       inj=ops["injuries_projected"]["nominal"] if n == 2 else "n.s.",
                       turn=ops["turnover_projected"]["nominal"] if n == 2 else "n.s.",
                       sync=tech[n]["dt_sync_max_ms"])
        rows.append(row)
    return rows


if __name__ == "__main__":
    tests, mc = verification_tests()
    for name, dev, tol in tests:
        print(f"{name[:85]:85s} {dev:.3g} {tol} {dev <= tol}")
    for c in published_cases():
        print(c["case"], c["reported"], [round(x, 2) for x in c["recomputed"]], round(c["pb"], 1), round(c["irr"]), round(c["pi"], 2))
    for d in own_designs_common():
        print(d["case"], round(d["pb"], 1), round(d["irr"]), round(d["pi"], 2), round(d["capex_per_robot"]))
    sv, ex = switching_values()
    print({k: tuple(round(x, 3) for x in v) for k, v in sv.items()}, {k: round(v) for k, v in ex.items()})
    for t in twin_tolerance():
        print(E.label(t["alt"]), round(t["cell_overstatement"], 1), round(t["manual_understatement"], 1))
    m, fr, a, b, res = breakeven_2d()
    print("2D frontier: u_cell = %.1f + %.3f u_manual (max resid %.2f)" % (a, b, res))
    print("closed form N1 threshold", closed_form_threshold())
    for b_ in demand_map()[4]:
        print(b_[0], b_[1], E.label(b_[2]), round(b_[3] / 1000, 2), round(b_[4] / 1000, 2))
    print(coherent_scenarios())
