#!/usr/bin/env python3
"""
p4_economics.py -- single source of truth for every economic number in the article
"Configuring Multi-Robot Collaborative Assembly Systems under Demand Uncertainty:
A Simulation-Based Total Cost of Ownership and Risk Screening Framework"
(C. Urrea, Systems, 2026).

Inputs are read from data/: digital-twin throughput series, operational inputs,
itemized capital and operating cost (with the flag of items that scale with
operating hours) and the financial, labor, renewal, Monte Carlo and stress-test
parameters (parameters.json).

Appraisal basis:
* Decision space: the status-quo manual line on one shift (M1), the manual line
  on two and three shifts (M2, M3) and fifteen collaborative cells (N = 1..5
  robots on one to three shifts).
* Common reference: every alternative is appraised against M1 on ten-year,
  after-tax cash flows, so that alternatives on different schedules are
  directly comparable.
* Explicit labor: two operators per shift on the manual line and one per shift
  in the cell; the two incumbent operators fill positions first (day shift,
  then evening); vacant positions are filled by hiring; a surplus incumbent is
  redeployed (base) or released (alternative policy). Evening and night
  positions carry a shift premium.
* Explicit warranty cost on every unit sold at the defect rate of the system
  that made it; the contribution margin is defined before direct assembly
  labor and warranty.
* Renewals: computing platform, depth cameras and network replaced in year 6;
  robot arms replaced when cumulative operating hours reach the rated life.
* Sales are capped by demand and by realized capacity in every year.

Nature of the data: every operational input is a simulation output of the
companion digital twin (doi:10.1109/ACCESS.2026.3754761) or a stated scenario
parameter. No installation was costed and no person supplied data.
"""
import csv
import json
import os
from pathlib import Path

import numpy as np


def _data_dir():
    here = Path(__file__).resolve().parent
    for d in (os.environ.get("P4_DATA"), here / "data", here.parent / "data"):
        if d and (Path(d) / "parameters.json").exists():
            return Path(d)
    raise FileNotFoundError("data/ folder with parameters.json not found")


DATA = _data_dir()
_P = json.loads((DATA / "parameters.json").read_text())


def _rows(name):
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------ technical inputs
_dt = _rows("digital_twin_inputs.csv")
N_RANGE = np.array([int(r["N"]) for r in _dt])
EFFICIENCY = np.array([float(r["coordination_efficiency"]) for r in _dt])
UNITS_SHIFT = np.array([int(r["units_per_shift"]) for r in _dt])
SINGLE_RATE = _P["single_robot_rate_units_per_shift"]
MANUAL_UNITS = _P["manual_units_per_shift"]
DISRUPTED_UNITS = np.array(_P["disrupted_units_per_shift"])

# ------------------------------------------------------------------ capital (k$)
_cx = _rows("capex_items_kUSD.csv")
CAPEX_ITEMS = {r["item"]: np.array([float(r[f"N{n}"]) for n in N_RANGE]) for r in _cx}
CAPEX = np.sum(list(CAPEX_ITEMS.values()), axis=0)
HARDWARE = [r["item"] for r in _cx if r["category"] == "Hardware"]

# ---------------------------------------------------- operating cost (k$/yr, 1 shift)
_ox = _rows("opex_items_single_shift_kUSD_per_year.csv")
OPEX_ITEMS = {r["item"]: (np.array([float(r[f"N{n}"]) for n in N_RANGE]),
                          r["scales_with_operating_hours"] == "1") for r in _ox}
_LAB = _P["labor"]
LABOR_HOURLY_ITEMS = _LAB["hour_dependent_labor_items"]
OPEX_FIXED = np.sum([v for v, h in OPEX_ITEMS.values() if not h], axis=0)
OPEX_HOURLY = np.sum([v for v, h in OPEX_ITEMS.values() if h], axis=0)
OPEX_HOURLY_LABOR = np.sum([OPEX_ITEMS[k][0] for k in LABOR_HOURLY_ITEMS], axis=0)
OPEX_HOURLY_OTHER = OPEX_HOURLY - OPEX_HOURLY_LABOR
OPEX_SINGLE = OPEX_FIXED + OPEX_HOURLY
PM = OPEX_ITEMS["Preventive maintenance"][0]
WEAR_ITEMS = ["Spare parts", "Calibration"]
OPEX_WEAR = np.sum([OPEX_ITEMS[k][0] for k in WEAR_ITEMS], axis=0)

# --------------------------------------------------------------------- schedule
SCHEDS = ("single", "dual", "triple")
K_OF = {"single": 1, "dual": 2, "triple": 3}
SHIFTS = {k: float(v) for k, v in _P["shifts_per_year"].items()}
H1 = SHIFTS["single"]                       # effective shifts per shift slot and year
HOURS = _LAB["hours_per_shift"]
PREMIUM = list(_LAB["shift_premium"])
WAGE, WAGE_HIGH = _LAB["wage_usd_per_hour"], _LAB["wage_high_usd_per_hour"]
OPS_MANUAL, OPS_CELL = _LAB["operators_per_shift_manual"], _LAB["operators_per_shift_cell"]
INCUMBENTS = _LAB["incumbent_operators"]
REDEPLOY_VALUE = _LAB["redeployment_value_usd_per_hour"]

# ------------------------------------------------------------- revenue and cost
PART_VALUE, MARGIN = _P["part_value_usd"], _P["contribution_margin"]
DEFECT_MANUAL, DEFECT_COBOT = _P["defect_rate_manual"], _P["defect_rate_cobot_nominal"]
DEFECT_DISRUPTED = _P["defect_rate_cobot_disrupted"]
WARRANTY = _P["warranty_cost_usd_per_defect"]

DISCOUNT, HORIZON, SALVAGE_FRAC = _P["discount_rate"], int(_P["horizon_years"]), _P["salvage_fraction"]
TAX_RATE, OPEX_ESC = _P["tax_rate"], _P["operating_cost_escalation"]
RAMP = _P["ramp_first_three_months"]
YEAR1_RAMP = (sum(RAMP) + (12 - len(RAMP))) / 12.0
REF_DEMAND = _P["reference_demand_units"]

_RN = _P["renewals"]
IT_YEAR = int(_RN["it_refresh_year"])
IT_COST = np.sum([CAPEX_ITEMS[k] for k in _RN["it_items"]], axis=0)
ROBOT_LIFE_H = _RN["robot_rated_life_hours"]
ARM_COST = np.sum([CAPEX_ITEMS[k] for k in _RN["robot_replacement_items"]], axis=0)
EXPANSION_PREMIUM = _RN["expansion_premium"]

# ------------------------------------------------------------------ alternatives
M1 = ("manual", 0, "single")
MANUAL_ALTS = [("manual", 0, s) for s in SCHEDS]
DESIGNS = [("cell", n, s) for n in range(1, 6) for s in SCHEDS]
ALL_ALTS = MANUAL_ALTS + DESIGNS


def label(alt):
    tech, n, s = alt
    k = K_OF[s]
    return f"M{k}" if tech == "manual" else f"N{n}-{k}"


def units_shift(alt, units=None, manual_units=None):
    tech, n, _ = alt
    if tech == "manual":
        return MANUAL_UNITS if manual_units is None else manual_units
    return UNITS_SHIFT[n - 1] if units is None else units


def capacity(alt, theta=1.0, units=None, manual_units=None):
    """Annual output (units/yr) at full load."""
    f = theta if alt[0] == "cell" else 1.0
    return f * units_shift(alt, units, manual_units) * SHIFTS[alt[2]]


def defect_rate(alt, d_cell=None):
    return DEFECT_MANUAL if alt[0] == "manual" else (DEFECT_COBOT if d_cell is None else d_cell)


# ------------------------------------------------------------------------ labor
def labor(alt, policy="redeploy", wage=WAGE, prem=None, redeploy_value=REDEPLOY_VALUE):
    """Annual operator cost (k$, year-1 prices) and redeployment credit for an
    alternative. Positions are filled shift by shift; incumbents take the first
    positions, hires the rest; surplus incumbents are redeployed or released."""
    prem = PREMIUM if prem is None else prem
    tech, _, s = alt
    per_shift = OPS_MANUAL if tech == "manual" else OPS_CELL
    shifts = [j for j in range(K_OF[s]) for _ in range(per_shift)]
    hours = HOURS * H1                                         # paid effective hours per position-year
    cost = sum(wage * (1 + prem[j]) * hours for j in shifts) / 1000.0
    n_pos = len(shifts)
    surplus = max(0, INCUMBENTS - n_pos)
    hires = max(0, n_pos - INCUMBENTS)
    credit = 0.0
    if policy == "redeploy":
        cost += surplus * wage * hours / 1000.0
        credit = surplus * redeploy_value * hours / 1000.0
    return dict(cost=cost, credit=credit, positions=n_pos, hires=hires,
                redeployed=surplus if policy == "redeploy" else 0,
                released=surplus if policy == "release" else 0,
                night=sum(1 for j in shifts if j == 2), evening=sum(1 for j in shifts if j == 1))


# ------------------------------------------------------------ operating cost of the cell
def opex(alt, prem=None, pm_usage=False, wear_mult=1.0, opex_mult=1.0):
    """First-year line-specific operating cost of the cell (k$/yr). Hour-dependent
    items scale with the number of shift slots; technician and supervision time
    on evening and night slots carry the shift premium."""
    tech, n, s = alt
    if tech == "manual":
        return 0.0
    prem = PREMIUM if prem is None else prem
    i, k = n - 1, K_OF[s]
    lab_factor = sum(1 + prem[j] for j in range(k))
    fixed = OPEX_FIXED[i] + (PM[i] * (k - 1) if pm_usage else 0.0)
    other = (OPEX_HOURLY_OTHER[i] - OPEX_WEAR[i]) * k + OPEX_WEAR[i] * k * wear_mult
    return opex_mult * (fixed + other + OPEX_HOURLY_LABOR[i] * lab_factor)


def opex_items_by_schedule(alt):
    """Itemized first-year operating cost on the alternative's schedule (k$/yr)."""
    tech, n, s = alt
    i, k = n - 1, K_OF[s]
    lab_factor = sum(1 + PREMIUM[j] for j in range(k))
    out = {}
    for name, (vals, hourly) in OPEX_ITEMS.items():
        if not hourly:
            out[name] = vals[i]
        elif name in LABOR_HOURLY_ITEMS:
            out[name] = vals[i] * lab_factor
        else:
            out[name] = vals[i] * k
    return out


# ------------------------------------------------------------- general engine
def _as_path(demand):
    if np.isscalar(demand):
        return np.full(HORIZON, float(demand))
    d = np.asarray(demand, dtype=float)
    if len(d) < HORIZON:
        d = np.concatenate([d, np.full(HORIZON - len(d), d[-1])])
    return d[:HORIZON]


def flows(plan, demand, theta=1.0, value=PART_VALUE, margin=MARGIN, wage=WAGE, policy="redeploy",
          capex_mult=1.0, opex_mult=1.0, d_cell=None, prem=None, pm_usage=False, wear=False,
          renewals=True, ramp=True, escalation=None, units=None, manual_units=None,
          redeploy_value=REDEPLOY_VALUE, warranty=WARRANTY, life_years=None, it_cost_mult=1.0,
          robot_life_h=None, ramp_factor=None, capex_add=0.0, extra=0.0):
    """Incremental pre-tax cash flows against M1, year by year.

    plan: one alternative (constant over the horizon) or a list with one
    alternative per year. Returns a dict with pre-tax flows, the capital
    tranches (amount, time index, first year of use) and the components.
    ramp_factor overrides the year-one ramp factor, capex_add (k$) is added to
    the initial capital of a cell, and extra (k$/yr, year-1 prices, escalated)
    is an additional annual pre-tax benefit credited while a cell operates."""
    T = HORIZON if life_years is None else life_years
    if isinstance(plan, tuple):
        plan = [plan] * T
    D = _as_path(demand)[:T]
    g = OPEX_ESC if escalation is None else escalation
    rho1 = (YEAR1_RAMP if ramp_factor is None else ramp_factor) if ramp else 1.0
    L0 = labor(M1, policy, wage, prem, redeploy_value)
    comp = {k: np.zeros(T) for k in ("units", "units0", "contrib", "warranty", "labor", "credit", "opex", "renew", "extra")}
    tranches = []
    prev, first_cell_year, cum_h = M1, None, 0.0
    life = ROBOT_LIFE_H if robot_life_h is None else robot_life_h
    since = 0.0
    for y in range(T):
        alt = plan[y]
        cap0 = capacity(M1, manual_units=manual_units)
        cap = capacity(alt, theta, units, manual_units)
        # capital tranches and ramp
        r = 1.0
        if alt[0] == "cell" and prev[0] != "cell":
            tranches.append((CAPEX[alt[1] - 1] * capex_mult + capex_add, y, y))
            first_cell_year = y
            cum_h = 0.0
            since = 0.0
            r = rho1
            u = min(r * cap, D[y])
        elif alt[0] == "cell" and alt[1] > prev[1]:
            add = (CAPEX[alt[1] - 1] - CAPEX[prev[1] - 1]) * (1 + EXPANSION_PREMIUM) * capex_mult
            tranches.append((add, y, y))
            cap_prev = capacity(("cell", prev[1], alt[2]), theta, None, manual_units)
            u = min(cap_prev + rho1 * (cap - cap_prev), D[y])
        elif alt[0] == "manual" and alt != M1 and prev != alt and y == 0:
            u = min(cap0 + rho1 * (cap - cap0), D[y])
        else:
            u = min(cap, D[y])
        u0 = min(cap0, D[y])
        esc = (1 + g) ** y
        La = labor(alt, policy, wage, prem, redeploy_value)
        comp["units"][y], comp["units0"][y] = u, u0
        comp["contrib"][y] = (u - u0) * value * margin / 1000.0
        comp["warranty"][y] = warranty * (DEFECT_MANUAL * u0 - defect_rate(alt, d_cell) * u) / 1000.0
        comp["labor"][y] = (La["cost"] - L0["cost"]) * esc
        comp["credit"][y] = La["credit"] * esc
        if alt[0] == "cell":
            hours_y = SHIFTS[alt[2]] * HOURS
            wm = (1 + (cum_h + hours_y / 2) / _P["stress_tests"]["wear_doubling_hours"]) if wear else 1.0
            comp["opex"][y] = opex(alt, prem, pm_usage, wm, opex_mult) * esc
            comp["extra"][y] = extra * esc
            if renewals:
                if first_cell_year is not None and y - first_cell_year + 1 == IT_YEAR:
                    comp["renew"][y] += IT_COST[alt[1] - 1] * capex_mult * it_cost_mult
                if since + hours_y >= life:
                    comp["renew"][y] += ARM_COST[alt[1] - 1] * capex_mult
                    since = since + hours_y - life
                else:
                    since += hours_y
            cum_h += hours_y
        prev = alt
    pre = (comp["contrib"] + comp["warranty"] - comp["labor"] + comp["credit"] - comp["opex"] - comp["renew"]
           + comp["extra"])
    return dict(pre=pre, tranches=tranches, T=T, **comp)


def after_tax(f, tax=None):
    """After-tax flows: straight-line depreciation of each tranche over the rest of
    the horizon; no tax credit for losses."""
    t = TAX_RATE if tax is None else tax
    T = f["T"]
    dep = np.zeros(T)
    for amt, _, y0 in f["tranches"]:
        dep[y0:] += amt / (T - y0)
    pre = f["pre"]
    return pre - t * np.maximum(0.0, pre - dep)


def npv(f, discount=None, tax=None, salvage=None):
    d = DISCOUNT if discount is None else discount
    s = SALVAGE_FRAC if salvage is None else salvage
    T = f["T"]
    F = after_tax(f, tax)
    pv = np.sum(F / (1 + d) ** np.arange(1, T + 1))
    cap = sum(a / (1 + d) ** t for a, t, _ in f["tranches"])
    salv = s * sum(a for a, _, _ in f["tranches"]) / (1 + d) ** T
    return pv - cap + salv


def initial_capex(f):
    return sum(a for a, t, _ in f["tranches"] if t == 0)


def irr(f, tax=None):
    if not f["tranches"] or npv(f, 1e-6, tax) <= 0:
        return float("nan")
    lo, hi = 1e-6, 10.0
    for _ in range(200):
        r = (lo + hi) / 2
        if npv(f, r, tax) > 0:
            lo = r
        else:
            hi = r
    return 100 * lo


def payback(f, tax=None):
    """Month in which cumulative after-tax cash flow recovers the initial capital
    (ramp weights in the first year)."""
    cx = initial_capex(f)
    if cx <= 0:
        return float("nan")
    F = after_tax(f, tax)
    cum = 0.0
    for m in range(1, 12 * f["T"] + 1):
        y = (m - 1) // 12
        if m <= 3:
            step = F[0] / 12.0 * RAMP[m - 1] / YEAR1_RAMP
        elif m <= 12:
            step = F[0] / 12.0 / YEAR1_RAMP
        else:
            step = F[y] / 12.0
        if step > 0 and cum + step >= cx:
            return m - 1 + (cx - cum) / step
        cum += step
    return float("nan")


def cumulative_monthly(alt, demand=None, months=42):
    f = flows(alt, capacity(alt) if demand is None else demand)
    F = after_tax(f)
    out, cum = [-initial_capex(f)], -initial_capex(f)
    for m in range(1, months + 1):
        y = (m - 1) // 12
        if m <= 3:
            step = F[0] / 12.0 * RAMP[m - 1] / YEAR1_RAMP
        elif m <= 12:
            step = F[0] / 12.0 / YEAR1_RAMP
        else:
            step = F[y] / 12.0
        cum += step
        out.append(cum)
    return np.array(out)


def tco(alt, discount=None):
    """Pre-tax present value of the cell's own costs over the horizon: capital,
    operating cost, renewals, net of salvage (Equation 1 of the article)."""
    if alt[0] == "manual":
        return 0.0
    d = DISCOUNT if discount is None else discount
    f = flows(alt, capacity(alt))
    disc = (1 + d) ** -np.arange(1, HORIZON + 1)
    cx = CAPEX[alt[1] - 1]
    return cx + np.sum((f["opex"] + f["renew"]) * disc) - SALVAGE_FRAC * cx * disc[-1]


def levelized_cost(alt, demand=None, discount=None, policy="redeploy"):
    """Pre-tax levelized cost of assembly per unit ($/unit): present value of the
    line's capital, operating cost, renewals, operator labor and warranty, net of
    salvage, divided by the present value of units sold."""
    d = DISCOUNT if discount is None else discount
    D = capacity(alt) if demand is None else demand
    disc = (1 + d) ** -np.arange(1, HORIZON + 1)
    f = flows(alt, D, policy=policy, ramp=False)
    u = f["units"]
    tech, n, s = alt
    per_shift = OPS_MANUAL if tech == "manual" else OPS_CELL
    shifts = [j for j in range(K_OF[s]) for _ in range(per_shift)]
    lab = sum(WAGE * (1 + PREMIUM[j]) * HOURS * H1 for j in shifts) / 1000.0
    esc = (1 + OPEX_ESC) ** np.arange(HORIZON)
    warr = WARRANTY * defect_rate(alt) * u / 1000.0
    cost = np.sum((lab * esc + f["opex"] + f["renew"] + warr) * disc)
    if tech == "cell":
        cx = CAPEX[n - 1]
        cost += cx - SALVAGE_FRAC * cx * disc[-1]
    return 1000.0 * cost / np.sum(u * disc)


# ------------------------------------------------------------ convenience wrappers
def appraise(alt, demand=None, **kw):
    """NPV (k$), IRR (%), payback (months), PI and mean after-tax CF for a constant
    alternative; demand defaults to its own nominal capacity (fully loaded)."""
    D = capacity(alt) if demand is None else demand
    f = flows(alt, D, **{k: v for k, v in kw.items() if k not in ("discount", "tax", "salvage")})
    v = npv(f, kw.get("discount"), kw.get("tax"), kw.get("salvage"))
    cx = initial_capex(f)
    return dict(npv=v, irr=irr(f, kw.get("tax")), payback=payback(f, kw.get("tax")),
                pi=(1 + v / cx) if cx > 0 else float("nan"), capex=cx,
                netcf=after_tax(f, kw.get("tax")).mean(), flows=f)


def results_fully_loaded():
    return {alt: appraise(alt) for alt in ALL_ALTS if alt != M1}


def decomposition(alt, demand=None):
    """NPV against M1 = schedule value (M_k against M1) + automation value
    (cell against M_k), all at the same demand."""
    D = capacity(alt) if demand is None else demand
    mk = ("manual", 0, alt[2])
    total = appraise(alt, D)["npv"]
    sched = 0.0 if mk == M1 else appraise(mk, D)["npv"]
    return total, sched, total - sched


# ------------------------------------------------------------- annual cost statement
def statement(alt, demand=None, policy="redeploy", wage=WAGE):
    """Steady-state annual statement (k$, year-1 prices, no ramp or renewals)."""
    D = capacity(alt) if demand is None else demand
    tech, n, s = alt
    u = min(capacity(alt), D)
    rev = u * PART_VALUE / 1000.0
    mat = u * PART_VALUE * (1 - MARGIN) / 1000.0
    per_shift = OPS_MANUAL if tech == "manual" else OPS_CELL
    shifts = [j for j in range(K_OF[s]) for _ in range(per_shift)]
    line_lab = sum(wage * (1 + PREMIUM[j]) * HOURS * H1 for j in shifts) / 1000.0
    La = labor(alt, policy, wage)
    redeployed_cost = La["redeployed"] * wage * HOURS * H1 / 1000.0
    warr = WARRANTY * defect_rate(alt) * u / 1000.0
    ox = opex(alt)
    result = rev - mat - line_lab - redeployed_cost + La["credit"] - warr - ox
    return dict(units=u, revenue=rev, materials=mat, contribution=rev - mat, operators=len(shifts),
                op_hours_shift=per_shift * HOURS, line_labor=line_lab, redeployed=La["redeployed"],
                redeployed_cost=redeployed_cost, credit=La["credit"], hires=La["hires"],
                warranty_rate=100 * defect_rate(alt), warranty=warr, opex=ox, result=result)


# ------------------------------------------------------------------ sensitivity
def sensitivity(alt=("cell", 2, "single"), demand=None, f=_P["one_way_change"]):
    D = capacity(alt) if demand is None else demand
    base = appraise(alt, D)["npv"] / 1000

    def v(**kw):
        return appraise(alt, kw.pop("D", D), **kw)["npv"] / 1000
    i = alt[1] - 1
    res = {
        "Cell output (digital twin)": [v(units=UNITS_SHIFT[i] * k) for k in (1 - f, 1 + f)],
        "Manual-line output (digital twin)": [v(manual_units=MANUAL_UNITS * k) for k in (1 - f, 1 + f)],
        "Unit contribution (value $\\times$ margin)": [v(margin=MARGIN * k) for k in (1 - f, 1 + f)],
        "Operating cost": [v(opex_mult=k) for k in (1 - f, 1 + f)],
        "Capital expenditure": [v(capex_mult=k) for k in (1 - f, 1 + f)],
        "Discount rate": [v(discount=DISCOUNT * k) for k in (1 - f, 1 + f)],
        "Tax rate": [v(tax=TAX_RATE * k) for k in (1 - f, 1 + f)],
        "Warranty cost per defect": [v(warranty=WARRANTY * k) for k in (1 - f, 1 + f)],
        "Redeployment value": [v(redeploy_value=REDEPLOY_VALUE * k) for k in (1 - f, 1 + f)],
    }
    return base, dict(sorted(res.items(), key=lambda kv: -abs(kv[1][1] - kv[1][0])))


if __name__ == "__main__":
    print("M1 labor", labor(M1))
    for alt in ALL_ALTS:
        if alt == M1:
            continue
        a = appraise(alt)
        print(f"{label(alt):6s} cap={capacity(alt):8.0f} capex={a['capex']:5.0f} NPV={a['npv']/1000:6.2f} "
              f"IRR={a['irr']:6.1f} PB={a['payback']:5.1f} PI={a['pi']:5.2f} TCO={tco(alt):6.0f} "
              f"LCU={levelized_cost(alt):5.2f}")
    print("M1 LCU", levelized_cost(M1))


def replacement_years(sched, life=None, T=None):
    """Years (0-based) in which robot arms are replaced for a cell installed in
    year 1 and run on `sched` throughout."""
    life = ROBOT_LIFE_H if life is None else life
    T = HORIZON if T is None else T
    out, since = [], 0.0
    hy = SHIFTS[sched] * HOURS
    for y in range(T):
        if since + hy >= life:
            out.append(y)
            since = since + hy - life
        else:
            since += hy
    return out
