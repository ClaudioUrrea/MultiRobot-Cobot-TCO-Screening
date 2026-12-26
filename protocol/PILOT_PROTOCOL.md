# Pilot protocol for a two-robot cell

This protocol tests the investment case of the article (*Systems* 2027, 15, 25; Section 5.5) on a physical two-robot collaborative cell operated on one shift. It states what to measure, how many shifts to record, the decision rule and how the measurements enter the model of this repository.

## 1. Setup

- Cell: two collaborative arms (UR5e class) sharing one workspace, one depth-camera array and one computing platform, staffed by one operator per shift.
- Comparator: the manual line assembling the same product family with two operators per shift.
- Product mix: identical in both systems during the recording period.
- Recording period: at least 20 effective shifts of steady-state operation after the ramp-up (the first three months in the model).

## 2. Measurements per shift

| Quantity | Unit | Replaces in the model |
|---|---|---|
| Cell output | units/shift | `units_per_shift` for N = 2 in `data/digital_twin_inputs.csv` |
| Manual output (same product mix) | units/shift | `manual_units_per_shift` in `data/parameters.json` |
| Defects, cell and manual line | % of units | `defect_rate_cobot_nominal`, `defect_rate_manual` in `data/parameters.json` |
| Uptime of the cell | % of scheduled time | Context for the cell output |
| Technician and supervision time | h/shift | `Technician time`, `Supervision time` in `data/opex_items_single_shift_kUSD_per_year.csv` |
| Other operating-cost items | k USD/yr | Matching rows of `data/opex_items_single_shift_kUSD_per_year.csv` |
| Installed capital | k USD | Matching rows of `data/capex_items_kUSD.csv` |

## 3. Decision rule

The zero-NPV frontier of the two-robot cell on one shift is the line

    u_c = 162 + 0.762 * u_0

where `u_c` is the cell output and `u_0` the manual output, both in units per shift (Figure 8a of the article; `results/breakeven_2d_frontier_N2.csv`, fit in `results/breakeven_2d_fit.json`). With mean outputs `m_c` and `m_0` measured over `n_c` and `n_0` shifts and sample standard deviations `s_c` and `s_0`, compute

    g     = m_c - 162 - 0.762 * m_0
    se(g) = sqrt(s_c^2 / n_c + 0.762^2 * s_0^2 / n_0)

and the 95th percentile `t` of Student's distribution with the Welch degrees of freedom (`pilot_test` in `code/p4_robustness.py`).

- `g > t * se(g)`: the investment case is confirmed.
- `g < -t * se(g)`: the investment case is refuted.
- Otherwise the pilot is inconclusive and is extended. When one extension is planned in advance, use the 97.5th percentile at each look.

Single-variable thresholds are not used as a joint criterion. When demand is binding, the region is also closed on the side of high manual output (`results/acceptance_frontier_by_demand_N2.csv`).

## 4. Sample size and choice of design

With a shift-to-shift coefficient of variation of 15% in both outputs, 20 shifts per system estimate each mean to within ±7.0% (95% confidence) and give a one-sided margin of 33 units per shift near the simulated outputs, which lie 219 units above the frontier. A pilot of that length confirms the investment case with a probability of 80% when the true pair lies 50 units per shift above the frontier; the same power at 25 units takes 77 shifts per system (`pilot_power_distance` and `pilot_shifts_for_power` in `code/p4_robustness.py`; `results/pilot_decision_rule_margins.csv`). A true pair within the margin of the frontier has an NPV between −USD 0.11 M and USD 0.10 M, so an inconclusive pilot indicates a marginal investment.

The measured cell output also indicates the design to install at the committed demand. At 100,000 units per year and the simulated manual output, two robots on one shift are the NPV-maximizing design when the cell produces at least 483 units per shift; between 335 and 483 units, a neighboring design has a higher NPV (Figure 8b; `results/best_design_by_outputs_reference_demand.csv`).

## 5. Updating the model

1. Enter the measured values in the files listed in Section 2.
2. Replace the capacity-realization distribution (`capacity_pert` in `data/parameters.json`) with the measured ratio of cell output to simulated output and its sampling interval.
3. Run `python code/reproduce_all.py` to recompute the appraisal, the demand-constrained design map, the risk analysis and the acceptance region with the measured inputs.

## 6. Reporting

Report the mean and standard deviation of each quantity over the recorded shifts, the number of shifts, the product mix, the statistic g, its standard error and the decision, and the recomputed NPV and loss probability of the two-robot cell.
