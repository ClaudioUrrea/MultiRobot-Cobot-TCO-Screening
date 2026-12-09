# Pilot protocol for a two-robot cell

This protocol tests the investment case of the article (Section 5.5) on a physical two-robot collaborative cell operated on one shift. It states what to measure, how many shifts to record, the acceptance criterion and how the measurements enter the model of this repository.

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
| Other operating-cost items | k$/yr | Matching rows of `data/opex_items_single_shift_kUSD_per_year.csv` |
| Installed capital | k$ | Matching rows of `data/capex_items_kUSD.csv` |

## 3. Sample size

With a shift-to-shift coefficient of variation of 15% in output, 20 shifts estimate mean output to within ±6.6% (95% confidence). This half-width is small compared with the 39% margin between the simulated cell output (554 units per shift) and the acceptance frontier at the simulated manual output (335 units per shift).

## 4. Acceptance criterion

The investment case of two robots on one shift is confirmed if the mean measured outputs satisfy

    u_c >= 162 + 0.762 * u_0

where `u_c` is the cell output and `u_0` the manual output, both in units per shift. The line is the zero-NPV frontier of Figure 12 of the article (`results/breakeven_2d_frontier_N2.csv`, fit in `results/breakeven_2d_fit.json`). At the simulated manual output of 228 units per shift, the criterion requires at least 335 units per shift from the cell. Single-variable thresholds are not used as a joint criterion.

## 5. Updating the model

1. Enter the measured values in the files listed in Section 2.
2. Replace the capacity-realization distribution (`capacity_pert` in `data/parameters.json`) with the measured ratio of cell output to simulated output and its sampling interval.
3. Run `python code/reproduce_all.py` to recompute the appraisal, the demand-constrained design map, the risk analysis and the acceptance region with the measured inputs.

## 6. Reporting

Report the mean and standard deviation of each quantity over the recorded shifts, the number of shifts, the product mix, the position of the measured pair (u_0, u_c) relative to the frontier, and the recomputed NPV and loss probability of the two-robot cell.
