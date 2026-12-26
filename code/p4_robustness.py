#!/usr/bin/env python3
"""
p4_robustness.py -- robustness and decision-rule analyses of the article
(C. Urrea, Systems, 2026). Builds on p4_economics.py, p4_risk.py and
p4_systems.py.

1. acceptance_frontier(), best_design_grid(): the joint acceptance region of
   the two-robot cell as a function of demand, and the region in which the
   two-robot cell is also the NPV-maximizing alternative.
2. pilot_test(): statistical decision rule for a pilot whose measured cell and
   manual outputs carry sampling error.
3. distribution_cases(): risk indicators and variance attribution when one
   distributional assumption at a time is replaced.
4. threshold_sensitivity(), threshold_elasticities(): demand thresholds as
   functions of contribution margin, wage, discount rate and part value.
5. constrained_maps(): design map under socio-technical constraints and the
   NPV that each constraint forgoes.
6. human_factor_cases(): NPV of the two-robot cell with priced human factors
   and adoption costs.
"""
import math

import numpy as np
from scipy import optimize, stats

import p4_economics as E
import p4_risk as R
import p4_systems as S

N2 = ("cell", 2, "single")
ALTS = [a for a in E.ALL_ALTS if a != E.M1]


# ------------------------------------------------- 1. acceptance region and demand
def _npv_n2(u_c, u_0, D):
    return E.npv(E.flows(N2, D, units=u_c, manual_units=u_0))


def acceptance_frontier(D=1e9, manual=np.arange(150, 551, 5)):
    """Cell output (units/shift) at which the NPV of the two-robot cell is zero
    for each manual-line output, at annual demand D. NaN where no cell output
    gives a non-negative NPV (demand caps the sales of the cell)."""
    out = []
    for m in manual:
        f = lambda u: _npv_n2(u, m, D)
        out.append(S._bisect(f, 1.0, 3000.0, 60) if f(3000.0) >= 0 else np.nan)
    return manual, np.array(out)


def max_manual_output(D):
    """Largest manual-line output at which some cell output still gives NPV >= 0
    at demand D."""
    f = lambda m: _npv_n2(3000.0, m, D)
    return S._bisect(f, 50.0, 3000.0, 60) if f(50.0) > 0 else float("nan")


def best_design_grid(D=E.REF_DEMAND, cell=np.arange(200, 701, 5), manual=np.arange(150, 551, 5)):
    """NPV-maximizing alternative at demand D for each pair (manual output, cell
    output of the two-robot cell). The ratio of the cell output to the simulated
    554 units per shift is applied to every cell as its capacity realization."""
    mm, cc = np.meshgrid(manual, cell, indexing="ij")
    m, th = mm.ravel().astype(float), cc.ravel() / E.UNITS_SHIFT[1]
    Dv = np.full(m.shape, float(D))
    V = np.vstack([np.zeros_like(m)] + [R.npv_vec(a, Dv, theta=th, manual_units=m) for a in ALTS])
    idx = V.argmax(0).reshape(mm.shape)
    opts = [E.M1] + ALTS
    npv_n2 = V[1 + ALTS.index(N2)].reshape(mm.shape)
    return manual, cell, idx, opts, npv_n2, V.max(0).reshape(mm.shape)


def optimal_interval(D=E.REF_DEMAND, u_0=E.MANUAL_UNITS):
    """Range of cell output (two-robot cell, units/shift) over which N = 2 on one
    shift is the NPV-maximizing alternative at demand D and manual output u_0."""
    cell = np.arange(150.0, 900.5, 0.5)
    th = cell / E.UNITS_SHIFT[1]
    Dv = np.full(cell.shape, float(D))
    V = np.vstack([np.zeros_like(cell)] + [R.npv_vec(a, Dv, theta=th, manual_units=u_0) for a in ALTS])
    best = V.argmax(0) == 1 + ALTS.index(N2)
    opts = [E.M1] + ALTS
    lo, hi = cell[best][0], cell[best][-1]
    below = opts[V[:, np.searchsorted(cell, lo) - 1].argmax()]
    return lo, hi, below, bool(best[np.searchsorted(cell, lo):np.searchsorted(cell, hi) + 1].all())


# ------------------------------------------------------------- 2. pilot decision rule
_LINE = {}


def frontier_line():
    """Intercept and slope of the zero-NPV frontier with demand not binding."""
    if "ab" not in _LINE:
        _, _, a, b, _ = S.breakeven_2d()
        _LINE["ab"] = (a, b)
    return _LINE["ab"]


def pilot_test(n_c=20, n_0=20, cv_c=0.15, cv_0=0.15, u_c=None, u_0=None, slope=None, intercept=None, alpha=0.05):
    """Standard error and one-sided critical margin of the pilot statistic
    g = mean(u_c) - a - b mean(u_0), where u_c = a + b u_0 is the zero-NPV
    frontier and both means are estimated from independent shifts."""
    u_c = E.UNITS_SHIFT[1] if u_c is None else u_c
    u_0 = E.MANUAL_UNITS if u_0 is None else u_0
    if slope is None:
        intercept, slope = frontier_line()
    s_c, s_0 = cv_c * u_c, cv_0 * u_0
    se = math.sqrt(s_c ** 2 / n_c + slope ** 2 * s_0 ** 2 / n_0)
    # Welch-Satterthwaite degrees of freedom
    a_, b_ = s_c ** 2 / n_c, slope ** 2 * s_0 ** 2 / n_0
    df = (a_ + b_) ** 2 / (a_ ** 2 / (n_c - 1) + b_ ** 2 / (n_0 - 1))
    tq = stats.t.ppf(1 - alpha, df)
    g = u_c - intercept - slope * u_0
    return dict(se=se, df=df, t=tq, margin=tq * se, g=g, z=g / se, sd_g=math.sqrt(s_c ** 2 + slope ** 2 * s_0 ** 2))


def pilot_shifts_needed(distance, cv_c=0.15, cv_0=0.15, u_c=None, u_0=None, alpha=0.05):
    """Shifts per system needed for the one-sided margin to fall below a given
    distance between the true pair of outputs and the frontier (units/shift)."""
    for n in range(3, 5000):
        if pilot_test(n, n, cv_c, cv_0, u_c, u_0, alpha=alpha)["margin"] <= distance:
            return n
    return None


def pilot_power(distance, n, cv_c=0.15, cv_0=0.15, alpha=0.05):
    """Probability that a pilot of n shifts per system confirms the investment
    case when the true pair of outputs lies `distance` units per shift above
    the frontier (noncentral t with the Welch degrees of freedom)."""
    q = pilot_test(n, n, cv_c, cv_0, alpha=alpha)
    return float(stats.nct.sf(q["t"], q["df"], distance / q["se"]))


def pilot_power_distance(n, power=0.80, cv_c=0.15, cv_0=0.15, alpha=0.05):
    """True distance above the frontier (units/shift) that a pilot of n shifts
    per system confirms with the given probability."""
    se = pilot_test(n, n, cv_c, cv_0, alpha=alpha)["se"]
    return optimize.brentq(lambda d: pilot_power(d, n, cv_c, cv_0, alpha) - power, 0.0, 50.0 * se)


def pilot_shifts_for_power(distance, power=0.80, cv_c=0.15, cv_0=0.15, alpha=0.05):
    """Shifts per system at which a true distance above the frontier is
    confirmed with the given probability."""
    for n in range(3, 5000):
        if pilot_power(distance, n, cv_c, cv_0, alpha) >= power:
            return n
    return None


# -------------------------------------------- 3. distributional assumptions
CASES = [
    ("Base case", {}),
    ("Demand--price correlation $\\rho = -0.5$", dict(rho=-0.5)),
    ("Demand--price correlation $\\rho = +0.5$", dict(rho=0.5)),
    ("Demand CV 10\\%", dict(cv_d=0.10)),
    ("Demand CV 25\\%", dict(cv_d=0.25)),
    ("Demand gamma instead of lognormal", dict(demand_dist="gamma")),
    ("Demand normal, truncated at zero", dict(demand_dist="normal")),
    ("Part value triangular on [USD~12, USD~18]", dict(value_dist="triangular")),
    ("Part value uniform on [USD~10.5, USD~19.5]", dict(value_range=(10.5, 19.5))),
    ("Capacity realization uniform on $[0.75, 1.00]$", dict(theta_dist="uniform")),
    ("Capacity realization PERT on $[0.60, 1.00]$, mode 0.85", dict(pert=(0.60, 0.85, 1.00))),
    ("Cost dispersion doubled (CV 30\\% and 20\\%)", dict(cv_capex=0.30, cv_opex=0.20)),
]


def distribution_cases():
    """Risk indicators of the two-robot cell and LMG variance shares when one
    distributional assumption at a time is replaced (10,000 common draws)."""
    out = []
    for lab, kw in CASES:
        dr = R.draws(**kw)
        yl = R.run(N2, "loaded", dr)
        sl = R.summary(yl)
        SRf, _ = R.all_alternatives("ref", dr=dr)
        sr = R.summary(SRf[N2])
        po = R.prob_optimal(SRf)
        X = np.column_stack([E.capacity(N2) * dr["dm"], dr["theta"], dr["value"], dr["cm"], dr["om"]])
        lm = R.lmg(yl, X)
        s1 = R.first_order(yl, X)
        r2 = R._r2(yl, X)
        out.append(dict(label=lab, kw=kw, loaded=sl, ref=sr, p_best=po[N2], r2=r2, lmg=lm, s1=s1,
                        market=lm[0] + lm[2], capacity=lm[1], cost=lm[3] + lm[4],
                        market_share=(lm[0] + lm[2]) / lm.sum(), cost_share=(lm[3] + lm[4]) / lm.sum()))
    return out


# ------------------------------------------------- 4. thresholds and parameters
def _thresholds(**kw):
    """Demand thresholds of the design map: first demand at which any investment
    pays, break-even demand of the two-robot cell, first demand at which a
    two-shift and a three-shift design lead, and the best design at the
    reference demand."""
    d, grid, best, bv, bands, min_dem = S.demand_map(**kw)
    first = next((b[0] for b in bands if b[2] != E.M1), None)
    dual = next((b[0] for b in bands if b[2][0] == "cell" and b[2][2] == "dual"), None)
    triple = next((b[0] for b in bands if b[2][0] == "cell" and b[2][2] == "triple"), None)
    ref = best[int(np.searchsorted(d, E.REF_DEMAND))]
    return dict(first=first, n2=min_dem[N2], dual=dual, triple=triple, ref=ref)


SWEEPS = {
    "margin": ("Contribution margin (\\%)", [0.16, 0.18, 0.20, 0.22, 0.24, 0.26, 0.28, 0.30], 100.0),
    "wage": ("Loaded wage (USD/h)", [20.0, 24.0, 28.0, 32.0, 36.0, 40.0, 45.0], 1.0),
    "discount": ("Discount rate (\\%)", [0.06, 0.08, 0.10, 0.12, 0.14], 100.0),
}


def threshold_sensitivity(policy="redeploy"):
    out = {}
    for key, (lab, vals, scale) in SWEEPS.items():
        rows = []
        for x in vals:
            rows.append((x, _thresholds(policy=policy, **{key: x})))
        out[key] = rows
    return out


def threshold_elasticities(alt=N2):
    """Elasticity of the closed-form break-even demand (Equation for D*) with
    respect to its parameters, by central differences of 1%."""
    r, T, s = E.DISCOUNT, E.HORIZON, E.SALVAGE_FRAC

    def dstar(v=E.PART_VALUE, m=E.MARGIN, w=E.WAGE, rr=r, cap=1.0, op=1.0, u0=E.MANUAL_UNITS, vr=E.REDEPLOY_VALUE):
        A = (1 - (1 + rr) ** -T) / rr
        C = E.CAPEX[alt[1] - 1] * cap
        p_star = C * (1 - s * (1 + rr) ** -T) / A
        vm = v * m
        La = E.labor(alt, "redeploy", w, None, vr)
        L0 = E.labor(E.M1, "redeploy", w, None, vr)
        num = 1000 * (p_star - La["credit"] + (La["cost"] - L0["cost"]) + E.opex(alt) * op) \
            + u0 * E.H1 * (vm - E.WARRANTY * E.DEFECT_MANUAL)
        return num / (vm - E.WARRANTY * E.DEFECT_COBOT)
    base = dstar()
    el = {}
    for k, x0 in (("v", E.PART_VALUE), ("m", E.MARGIN), ("rr", r), ("cap", 1.0), ("op", 1.0), ("u0", E.MANUAL_UNITS),
                  ("vr", E.REDEPLOY_VALUE)):
        hi, lo = dstar(**{k: x0 * 1.01}), dstar(**{k: x0 * 0.99})
        el[k] = (hi - lo) / (0.02 * base)
    return base, el


def best_at_reference(margins=np.arange(0.14, 0.321, 0.01), wages=np.arange(18.0, 50.1, 2.0), policy="redeploy"):
    """NPV-maximizing alternative at the reference demand over a grid of
    contribution margin and wage."""
    D = np.array([float(E.REF_DEMAND)])
    opts = [E.M1] + ALTS
    idx = np.zeros((len(margins), len(wages)), dtype=int)
    for i, m in enumerate(margins):
        for j, w in enumerate(wages):
            v = [0.0] + [R.npv_vec(a, D, policy=policy, wage=w, margin=m)[0] for a in ALTS]
            idx[i, j] = int(np.argmax(v))
    return margins, wages, idx, opts


# --------------------------------------------- 5. socio-technical constraints
CONSTRAINTS = {
    "none": None,
    "no_night": lambda a: a[2] != "triple",
    "latency": lambda a: a[0] == "manual" or a[1] <= 2,
    "both": lambda a: a[2] != "triple" and (a[0] == "manual" or a[1] <= 2),
}


def constrained_maps(demands=None):
    """Design map under socio-technical constraints: no night positions (no
    three-shift alternative), synchronization latency within the budget of the
    twin (at most two robots), and both. Returns, for each constraint, the
    bands and the NPV forgone against the unconstrained map."""
    if demands is None:
        demands = np.arange(20_000, 600_001, 1_000)
    out = {}
    base = None
    for key, pred in CONSTRAINTS.items():
        d, grid, best, bv, bands, _ = S.demand_map(demands, allowed=pred)
        if key == "none":
            base = bv
        loss = base - bv
        bind = np.where(loss > 1e-9)[0]
        out[key] = dict(d=d, best=best, bv=bv, bands=bands, loss=loss,
                        first_binding=int(d[bind[0]]) if len(bind) else None,
                        max_loss=float(loss.max()), max_loss_at=int(d[int(loss.argmax())]),
                        max_rel=float(np.max(loss[bind] / base[bind])) if len(bind) else 0.0)
    return out


# ------------------------------------------------- 6. priced human factors
TURNOVER_COST_SHARE = 0.20      # replacement cost as a share of annual pay
INJURY_UNIT = 1.0               # k$ per projected injury (unit price for the shadow value)
CHANGE_PROGRAM = 25.0           # k$, participation and change-management program at start
TRAINING_MULT = 3.0             # training and commissioning items tripled


def human_factor_cases(alt=N2):
    """NPV (k$) of the two-robot cell when human factors and adoption costs are
    priced: projected turnover and injuries of the line operators, a larger
    training and change-management budget, and slower acceptance (longer ramp)."""
    import csv
    ops = {r["quantity"]: r for r in csv.DictReader(open(E.DATA / "operational_inputs_N2.csv"))}
    D = E.capacity(alt)
    hours = E.HOURS * E.H1
    k = E.K_OF[alt[2]]
    pay = E.WAGE * hours / 1000.0                                  # k$ per operator-year
    to0, to1 = float(ops["turnover_projected"]["manual"]) / 100, float(ops["turnover_projected"]["nominal"]) / 100
    in0, in1 = float(ops["injuries_projected"]["manual"]), float(ops["injuries_projected"]["nominal"])
    ops0, ops1 = E.OPS_MANUAL, E.OPS_CELL * k
    turnover_saving = TURNOVER_COST_SHARE * pay * (ops0 * to0 - ops1 * to1)
    injuries_avoided = (ops0 * in0 - ops1 * in1) * hours / 1000.0   # projected injuries per year
    train = sum(E.CAPEX_ITEMS[i][alt[1] - 1] for i in ("Operator training", "Technician training"))
    base = E.npv(E.flows(alt, D))
    ramp6 = (0.4 + 0.5 + 0.6 + 0.7 + 0.8 + 0.9 + 6) / 12.0
    out = {
        "base": base,
        "turnover": E.npv(E.flows(alt, D, extra=turnover_saving)),
        "injury_unit": E.npv(E.flows(alt, D, extra=injuries_avoided * INJURY_UNIT)),
        "training": E.npv(E.flows(alt, D, capex_add=(TRAINING_MULT - 1) * train)),
        "program": E.npv(E.flows(alt, D, capex_add=CHANGE_PROGRAM)),
        "ramp6": E.npv(E.flows(alt, D, ramp_factor=ramp6)),
        "adverse": E.npv(E.flows(alt, D, capex_add=(TRAINING_MULT - 1) * train + CHANGE_PROGRAM, ramp_factor=ramp6)),
    }
    info = dict(turnover_saving=turnover_saving, injuries_avoided=injuries_avoided, train=train, ramp6=ramp6, pay=pay)
    return out, info



def _adoption(alt):
    """Adoption-cost arguments of a cell: tripled training, the change program and a six-month ramp."""
    train = sum(E.CAPEX_ITEMS[i][alt[1] - 1] for i in ("Operator training", "Technician training"))
    return dict(capex_add=(TRAINING_MULT - 1) * train + CHANGE_PROGRAM, ramp_factor=(0.4 + 0.5 + 0.6 + 0.7 + 0.8 + 0.9 + 6) / 12.0)


def human_factor_risk(alt=N2):
    """Monte Carlo risk of the two-robot cell at the reference demand when the
    human factors are priced: the base case, each benefit and each adoption
    cost, the three adoption costs together, and those costs with both benefits.
    Returns the risk summary of each case and the share of draws in which the
    cell remains the best alternative when the adoption costs apply to every cell."""
    out, info = human_factor_cases(alt)
    dr = R.draws()
    D = E.REF_DEMAND * dr["dm"]
    kw = dict(theta=dr["theta"], value=dr["value"], cm=dr["cm"], om=dr["om"])
    ad = _adoption(alt)
    train = sum(E.CAPEX_ITEMS[i][alt[1] - 1] for i in ("Operator training", "Technician training"))
    benefits = info["turnover_saving"] + info["injuries_avoided"] * INJURY_UNIT
    cases = {
        "base": {},
        "turnover": dict(extra=info["turnover_saving"]),
        "injury_unit": dict(extra=info["injuries_avoided"] * INJURY_UNIT),
        "training": dict(capex_add=(TRAINING_MULT - 1) * train),
        "program": dict(capex_add=CHANGE_PROGRAM),
        "ramp6": dict(ramp_factor=ad["ramp_factor"]),
        "adverse": ad,
        "net": dict(extra=benefits, **ad),
    }
    risk = {k: R.summary(R.npv_vec(alt, D, **kw, **c)) for k, c in cases.items()}
    samples = {a: R.npv_vec(a, D, **kw, **(_adoption(a) if a[0] == "cell" else {})) for a in E.ALL_ALTS if a != E.M1}
    p_best = R.prob_optimal(samples)[alt]
    det_net = E.npv(E.flows(alt, E.capacity(alt), extra=benefits, **ad))
    return risk, p_best, det_net

def adoption_costs_keep_order():
    """True if the larger training budget, the change-management program and the
    six-month ramp, applied to every cell, leave the order of the alternatives
    by NPV unchanged, fully loaded and at the reference demand."""
    ramp6 = (0.4 + 0.5 + 0.6 + 0.7 + 0.8 + 0.9 + 6) / 12.0

    def adverse(alt, D):
        if alt[0] == "manual":
            return E.npv(E.flows(alt, D))
        train = sum(E.CAPEX_ITEMS[i][alt[1] - 1] for i in ("Operator training", "Technician training"))
        return E.npv(E.flows(alt, D, capex_add=(TRAINING_MULT - 1) * train + CHANGE_PROGRAM, ramp_factor=ramp6))

    same = True
    for demand in (E.capacity, lambda a: E.REF_DEMAND):
        base = sorted(ALTS, key=lambda a: -E.npv(E.flows(a, demand(a))))
        same &= base == sorted(ALTS, key=lambda a: -adverse(a, demand(a)))
    return same

if __name__ == "__main__":
    for D in (1e9, 100000, 80000, 60000):
        m, fr = acceptance_frontier(D)
        ok = ~np.isnan(fr)
        b, a = np.polyfit(m[ok], fr[ok], 1)
        print(f"D={D:.0f}: frontier u_c = {a:.1f} + {b:.3f} u_0 on u_0 <= {m[ok].max()}; max manual {max_manual_output(D):.1f}; "
              f"at 228: {np.interp(228, m, fr):.1f}")
    print("optimal interval at ref", optimal_interval())
    print("optimal interval at 80k", optimal_interval(80000))
    for n in (10, 20, 40):
        print(n, {k: round(v, 2) for k, v in pilot_test(n, n).items()})
    print("shifts needed for distance 20, 40, 80:", [pilot_shifts_needed(x) for x in (20, 40, 80)])
    for c in distribution_cases():
        print(f"{c['label'][:48]:48s} L: mean {c['loaded']['mean']:.2f} ploss {c['loaded']['p_neg']:.2f} | R: mean {c['ref']['mean']:.2f} "
              f"ploss {c['ref']['p_neg']:.2f} pbest {c['p_best']:.1f} | R2 {c['r2']:.2f} market {100*c['market']:.0f} cap {100*c['capacity']:.0f} cost {100*c['cost']:.0f}")
    ts = threshold_sensitivity()
    for k, rows in ts.items():
        for x, t in rows:
            print(k, x, t["first"], t["n2"], t["dual"], t["triple"], E.label(t["ref"]))
    ts = threshold_sensitivity("release")
    for x, t in ts["wage"]:
        print("release wage", x, t["first"], t["n2"], t["dual"], t["triple"], E.label(t["ref"]))
    print(threshold_elasticities())
    mg, wg, idx, opts = best_at_reference()
    for i, m_ in enumerate(mg):
        print(f"{m_:.2f}", " ".join(E.label(opts[j]) for j in idx[i]))
    cm = constrained_maps()
    for k, v in cm.items():
        print(k, v["first_binding"], round(v["max_loss"]), v["max_loss_at"], round(100 * v["max_rel"], 1),
              [(b[0], b[1], E.label(b[2])) for b in v["bands"]][-4:])
    print(human_factor_cases())
