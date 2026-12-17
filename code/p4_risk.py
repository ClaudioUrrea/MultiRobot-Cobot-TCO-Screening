#!/usr/bin/env python3
"""
p4_risk.py -- probabilistic layer of the article (C. Urrea, Systems, 2026).

* Separate sources of uncertainty: market demand (lognormal), realized cell
  capacity relative to the digital twin (PERT, bounded above by the simulated
  nominal capacity), part value (uniform, optionally correlated with demand
  through a Gaussian copula), capital and operating cost (lognormal).
* Sales are capped every year by demand and by realized capacity, so no draw
  produces more than the cell can make.
* Every alternative (manual schedules and fifteen cells) is evaluated with
  common random numbers, fully loaded and at the reference demand.
* Loss probabilities carry exact (Clopper-Pearson) 95% intervals.
* Variance attribution: squared standardized regression coefficients, the
  Shapley (LMG) decomposition of R^2, which remains defined with correlated
  inputs, and first-order indices estimated by binning.
* Demand paths over the horizon and phased (staged) investment policies.
"""
import itertools
import math

import numpy as np
from scipy import stats

import p4_economics as E

MC = E._P["monte_carlo"]
N_DRAWS, SEED = int(MC["draws"]), int(MC["seed"])
CV_D = MC["demand_cv"]
PERT = MC["capacity_pert"]
PV_LO, PV_HI = MC["part_value_uniform"]
CV_CAPEX, CV_OPEX = MC["capex_cv"], MC["opex_cv"]
INPUT_NAMES = ["Demand", "Capacity realization", "Part value", "Capital expenditure", "Operating cost"]


def pert_params(a, m, b):
    al = 1 + 4 * (m - a) / (b - a)
    be = 1 + 4 * (b - m) / (b - a)
    return al, be


def draws(n=N_DRAWS, seed=SEED, rho=0.0, cv_d=CV_D, demand_dist="lognormal", value_dist="uniform",
          theta_dist="pert", pert=None, value_range=None, cv_capex=CV_CAPEX, cv_opex=CV_OPEX):
    """Standardized draws shared by all alternatives (common random numbers).
    Returns multipliers: demand (mean 1), theta, part value, capex, opex.

    The optional arguments replace one distributional assumption at a time
    (same standard normal draws, mapped through the inverse distribution):
    demand_dist 'lognormal', 'gamma' or 'normal' (truncated at zero), all with
    mean 1 and coefficient of variation cv_d; value_dist 'uniform' or
    'triangular' (symmetric) on value_range; theta_dist 'pert' or 'uniform' on
    the support of `pert`."""
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((n, 5))
    zp = rho * z[:, 0] + math.sqrt(1 - rho ** 2) * z[:, 2]
    if demand_dist == "lognormal":
        s_d = math.sqrt(math.log(1 + cv_d ** 2))
        dm = np.exp(s_d * z[:, 0] - s_d ** 2 / 2)
    elif demand_dist == "gamma":
        k = 1.0 / cv_d ** 2
        dm = stats.gamma.ppf(stats.norm.cdf(z[:, 0]), k, scale=1.0 / k)
    elif demand_dist == "normal":
        dm = stats.truncnorm.ppf(stats.norm.cdf(z[:, 0]), -1.0 / cv_d, np.inf, loc=1.0, scale=cv_d)
    else:
        raise ValueError(demand_dist)
    pt = PERT if pert is None else pert
    u1 = stats.norm.cdf(z[:, 1])
    if theta_dist == "pert":
        al, be = pert_params(*pt)
        theta = pt[0] + (pt[2] - pt[0]) * stats.beta.ppf(u1, al, be)
    elif theta_dist == "uniform":
        theta = pt[0] + (pt[2] - pt[0]) * u1
    else:
        raise ValueError(theta_dist)
    lo, hi = (PV_LO, PV_HI) if value_range is None else value_range
    up = stats.norm.cdf(zp)
    if value_dist == "uniform":
        value = lo + (hi - lo) * up
    elif value_dist == "triangular":
        value = stats.triang.ppf(up, 0.5, loc=lo, scale=hi - lo)
    else:
        raise ValueError(value_dist)
    s_c = math.sqrt(math.log(1 + cv_capex ** 2))
    s_o = math.sqrt(math.log(1 + cv_opex ** 2))
    cm = np.exp(s_c * z[:, 3] - s_c ** 2 / 2)
    om = np.exp(s_o * z[:, 4] - s_o ** 2 / 2)
    return dict(dm=dm, theta=theta, value=value, cm=cm, om=om)


def npv_vec(alt, D, theta=1.0, value=E.PART_VALUE, cm=1.0, om=1.0, policy="redeploy", wage=E.WAGE,
            margin=None, discount=None, manual_units=None, ramp_factor=None, capex_add=0.0, extra=0.0):
    """Vectorized NPV (k$) of a constant alternative against M1 for arrays of
    draws. D may be (n,) (constant demand) or (n, T) (demand path). margin and
    discount override the base contribution margin and discount rate;
    manual_units (scalar or (n,)) overrides the manual-line output per shift.
    For a cell, ramp_factor overrides the year-one ramp factor, capex_add (k$)
    is added to the initial capital and extra (k$/yr, year-1 prices, escalated)
    is an additional annual pre-tax benefit, as in p4_economics.flows."""
    D = np.atleast_1d(np.asarray(D, dtype=float))
    n = D.shape[0]
    T = E.HORIZON
    if D.ndim == 1:
        D = np.repeat(D[:, None], T, axis=1)
    m = E.MARGIN if margin is None else margin
    r = E.DISCOUNT if discount is None else discount
    theta = np.broadcast_to(np.asarray(theta, dtype=float), (n,))
    value = np.broadcast_to(np.asarray(value, dtype=float), (n,))
    cm = np.broadcast_to(np.asarray(cm, dtype=float), (n,))
    om = np.broadcast_to(np.asarray(om, dtype=float), (n,))
    tech, N, s = alt
    u0 = np.broadcast_to(np.asarray(E.MANUAL_UNITS if manual_units is None else manual_units, dtype=float), (n,))
    cap0 = u0 * E.SHIFTS["single"]
    cap = theta * E.units_shift(alt) * E.SHIFTS[s] if tech == "cell" else u0 * E.SHIFTS[s]
    cap = np.broadcast_to(cap, (n,))
    U = np.minimum(cap[:, None], D)
    if tech == "cell":
        U[:, 0] = np.minimum((E.YEAR1_RAMP if ramp_factor is None else ramp_factor) * cap, D[:, 0])
    elif alt != E.M1:
        U[:, 0] = np.minimum(cap0 + E.YEAR1_RAMP * (cap - cap0), D[:, 0])
    U0 = np.minimum(cap0[:, None], D)
    esc = (1 + E.OPEX_ESC) ** np.arange(T)
    La, L0 = E.labor(alt, policy, wage), E.labor(E.M1, policy, wage)
    pre = ((U - U0) * value[:, None] * m / 1000.0
           + E.WARRANTY * (E.DEFECT_MANUAL * U0 - E.defect_rate(alt) * U) / 1000.0
           - (La["cost"] - L0["cost"]) * esc + La["credit"] * esc)
    capex = np.zeros(n)
    if tech == "cell":
        pre -= E.opex(alt) * om[:, None] * esc
        pre[:, E.IT_YEAR - 1] -= E.IT_COST[N - 1] * cm
        for yr in E.replacement_years(s):
            pre[:, yr] -= E.ARM_COST[N - 1] * cm
        capex = E.CAPEX[N - 1] * cm + capex_add
        pre += extra * esc
    dep = capex / T
    F = pre - E.TAX_RATE * np.maximum(0.0, pre - dep[:, None])
    disc = (1 + r) ** -np.arange(1, T + 1)
    return F @ disc - capex + E.SALVAGE_FRAC * capex * disc[-1]


def clopper_pearson(k, n, a=0.05):
    lo = 0.0 if k == 0 else stats.beta.ppf(a / 2, k, n - k + 1)
    hi = 1.0 if k == n else stats.beta.ppf(1 - a / 2, k + 1, n - k)
    return 100 * lo, 100 * hi


def summary(v):
    """Risk indicators of an NPV sample (k$)."""
    q = np.percentile(v, [5, 25, 50, 75, 95]) / 1000
    k = int(np.sum(v < 0))
    lo, hi = clopper_pearson(k, len(v))
    tail = np.sort(v)[: max(1, int(0.05 * len(v)))]
    return dict(mean=v.mean() / 1000, sd=v.std() / 1000, p5=q[0], p25=q[1], p50=q[2], p75=q[3], p95=q[4],
                n_neg=k, p_neg=100 * k / len(v), p_neg_lo=lo, p_neg_hi=hi, cvar5=tail.mean() / 1000,
                p_gt05=100 * np.mean(v > 500), p_gt1=100 * np.mean(v > 1000))


def run(alt, mode="loaded", dr=None, demand=None, **kw):
    """NPV sample for one alternative. mode 'loaded': mean demand at the design's
    nominal capacity; 'ref': mean demand at the reference level (or `demand`)."""
    dr = draws() if dr is None else dr
    dbar = E.capacity(alt) if mode == "loaded" else (E.REF_DEMAND if demand is None else demand)
    return npv_vec(alt, dbar * dr["dm"], dr["theta"], dr["value"], dr["cm"], dr["om"], **kw)


def all_alternatives(mode="loaded", rho=0.0, cv_d=CV_D, demand=None, policy="redeploy", dr=None):
    dr = draws(rho=rho, cv_d=cv_d) if dr is None else dr
    out = {}
    for alt in E.ALL_ALTS:
        if alt == E.M1:
            continue
        out[alt] = run(alt, mode, dr, demand, policy=policy)
    return out, dr


def prob_optimal(samples):
    alts = list(samples)
    M = np.vstack([np.zeros(len(next(iter(samples.values()))))] + [samples[a] for a in alts])
    idx = M.argmax(0)
    opts = [E.M1] + alts
    return {opts[j]: 100 * np.mean(idx == j) for j in range(len(opts))}


# ---------------------------------------------------------- variance attribution
def _std(X):
    return (X - X.mean(0)) / X.std(0)


def _r2(y, X):
    if X.shape[1] == 0:
        return 0.0
    A = np.column_stack([np.ones(len(y)), X])
    b, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ b
    return 1 - res @ res / np.sum((y - y.mean()) ** 2)


def src2(y, X):
    Z, yz = _std(X), (y - y.mean()) / y.std()
    A = np.column_stack([np.ones(len(yz)), Z])
    b, *_ = np.linalg.lstsq(A, yz, rcond=None)
    return b[1:] ** 2, _r2(y, X)


def lmg(y, X):
    """Shapley decomposition of R^2 (LMG): average increase in R^2 when an input
    is added, over all orderings. Shares sum to R^2 even with correlated inputs."""
    p = X.shape[1]
    cache = {}

    def r2(S):
        S = tuple(sorted(S))
        if S not in cache:
            cache[S] = _r2(y, X[:, list(S)])
        return cache[S]
    out = np.zeros(p)
    for i in range(p):
        others = [j for j in range(p) if j != i]
        for k in range(p):
            for S in itertools.combinations(others, k):
                w = math.factorial(k) * math.factorial(p - k - 1) / math.factorial(p)
                out[i] += w * (r2(S + (i,)) - r2(S))
    return out


def first_order(y, X, bins=50):
    """First-order indices Var(E[Y|X_i])/Var(Y) by equal-count binning."""
    out = []
    vy = y.var()
    for i in range(X.shape[1]):
        order = np.argsort(X[:, i])
        groups = np.array_split(y[order], bins)
        m = np.array([g.mean() for g in groups])
        w = np.array([len(g) for g in groups]) / len(y)
        out.append(np.sum(w * (m - y.mean()) ** 2) / vy)
    return np.array(out)


def attribution(alt=("cell", 2, "single"), mode="loaded", rho=0.0, dr=None):
    dr = draws(rho=rho) if dr is None else dr
    y = run(alt, mode, dr)
    dbar = E.capacity(alt) if mode == "loaded" else E.REF_DEMAND
    X = np.column_stack([dbar * dr["dm"], dr["theta"], dr["value"], dr["cm"], dr["om"]])
    s, r2 = src2(y, X)
    return dict(src2=s, r2=r2, lmg=lmg(y, X), s1=first_order(y, X))


# ------------------------------------------------------------------ demand paths
def paths(kind, n=N_DRAWS, seed=SEED, dbar=None):
    """Annual demand paths (n, T)."""
    P = E._P["demand_paths"]
    T = E.HORIZON
    dbar = E.REF_DEMAND if dbar is None else dbar
    if kind == "constant":
        return np.full((1, T), float(dbar))
    if kind == "growth_example":
        g = P["growth_example"]
        return np.array([g + [g[-1]] * (T - len(g))], dtype=float)
    if kind == "moderate_growth":
        y0 = dbar / (1 + P["moderate_growth_rate"]) ** 4.5
        return np.array([[y0 * (1 + P["moderate_growth_rate"]) ** y for y in range(T)]])
    if kind == "decline":
        d = [dbar if y < P["decline_start_year"] - 1 else dbar * (1 - P["decline_rate"]) ** (y - P["decline_start_year"] + 2)
             for y in range(T)]
        return np.array([d])
    if kind == "fluctuating":
        rng = np.random.default_rng(seed + 7)
        s = math.sqrt(math.log(1 + P["fluctuation_cv"] ** 2))
        phi = P["fluctuation_ar1"]
        e = rng.standard_normal((n, T))
        x = np.zeros((n, T))
        x[:, 0] = e[:, 0]
        for t in range(1, T):
            x[:, t] = phi * x[:, t - 1] + math.sqrt(1 - phi ** 2) * e[:, t]
        return dbar * np.exp(s * x - s ** 2 / 2)
    raise ValueError(kind)


def policy_npv(plan_fn, path, **kw):
    """NPV (k$) of a possibly time-varying plan on a single demand path.
    plan_fn(path) returns a list of alternatives, one per year."""
    f = E.flows(plan_fn(path), path, **kw)
    return E.npv(f)


def staged(n_initial, n_final, trigger_capacity_share=1.0, sched="single"):
    """Install n_initial robots now; add robots up to n_final in the first year
    whose demand exceeds `trigger_capacity_share` of the current capacity."""
    def plan(path):
        out, n = [], n_initial
        for y in range(E.HORIZON):
            while n < n_final and path[y] > trigger_capacity_share * E.capacity(("cell", n, sched)):
                n += 1
            out.append(("cell", n, sched))
        return out
    return plan


def deferred(n, start_demand, sched="single"):
    """Stay manual until demand reaches start_demand, then install n robots."""
    def plan(path):
        out, on = [], False
        for y in range(E.HORIZON):
            on = on or path[y] >= start_demand
            out.append(("cell", n, sched) if on else E.M1)
        return out
    return plan


def fixed(alt):
    return lambda path: [alt] * E.HORIZON


POLICIES = {
    "N = 1 now": fixed(("cell", 1, "single")),
    "N = 2 now": fixed(("cell", 2, "single")),
    "N = 3 now": fixed(("cell", 3, "single")),
    "Staged: N = 1 now, + 1 robot when demand exceeds capacity": staged(1, 2),
    "Staged: N = 2 now, + 1 robot when demand exceeds capacity": staged(2, 3),
    "Deferred: N = 2 when demand reaches 60,000": deferred(2, 60000),
}


def path_table(kinds=("constant", "moderate_growth", "growth_example", "decline", "fluctuating")):
    out = {}
    for kind in kinds:
        P = paths(kind, n=2000 if kind == "fluctuating" else 1)
        row = {}
        for name, pf in POLICIES.items():
            v = np.array([policy_npv(pf, p) for p in P])
            row[name] = (v.mean() / 1000, 100 * np.mean(v < 0) if len(v) > 1 else float("nan"))
        out[kind] = (P.mean(0), row)
    return out


if __name__ == "__main__":
    dr = draws()
    for alt in [("cell", 2, "single")]:
        y = run(alt, "loaded", dr)
        print("N2-1 loaded", {k: round(v, 3) for k, v in summary(y).items()})
        y = run(alt, "ref", dr)
        print("N2-1 ref", {k: round(v, 3) for k, v in summary(y).items()})
    a = attribution()
    print("attr", {k: np.round(v, 3) for k, v in a.items()})
