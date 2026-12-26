# MultiRobot-Cobot-TCO-Screening

Economic model, digital-twin inputs, published-case data, results and verification scripts for the article

> Urrea, C. Configuring Multi-Robot Collaborative Assembly Systems Under Demand Uncertainty: A Simulation-Based Total Cost of Ownership and Risk Screening Framework. *Systems* **2027**, *15*, 25. https://doi.org/10.3390/systems0004747604

Author: Claudio Urrea ([ORCID 0000-0001-7197-8928](https://orcid.org/0000-0001-7197-8928)), Department of Electrical Engineering, Faculty of Engineering, University of Santiago of Chile.

Archived release (version 2.1.1): Figshare, DOI [10.6084/m9.figshare.35025634](https://doi.org/10.6084/m9.figshare.35025634).
Development repository: <https://github.com/ClaudioUrrea/MultiRobot-Cobot-TCO-Screening>.

## What the deposit contains

The article treats a cell with one to five collaborative robots as a socio-technical production system. Eighteen alternatives (the status-quo manual line on one shift, the manual line on two and three shifts, and fifteen cells with one to five robots on one to three shifts) are appraised against the status quo on ten-year, after-tax cash flows, with explicit operator staffing of every shift, shift premiums, warranty cost on every unit, renewals of computing equipment and robot-arm replacement at rated life. The analyses are: annual statements of the manual and robotic systems; deterministic appraisal with TCO and levelized cost per unit; one-way sensitivity; a Monte Carlo analysis that samples market demand and realized capacity separately for every alternative (common random numbers, exact intervals for loss probabilities, variance attribution by squared standardized coefficients, Shapley/LMG decomposition and first-order indices), repeated under eleven alternative distributional assumptions; coherent scenarios and multi-shift stress tests; demand-constrained design maps under two labor policies, with parameter sweeps of their thresholds and closed-form elasticities; demand paths with an adaptive (phased) investment policy; socio-technical criteria, design maps under socio-technical constraints and priced human factors; and a credibility assessment (twelve verification checks, replication of three published industrial cases, switching values, twin-error tolerance, a two-variable acceptance region with binding demand and a statistical decision rule for a pilot). Every number in the tables, figures and text of the article and of its Supplementary Materials is produced by the code in this repository from the files in `data/`.

**Data sources.** Operational inputs are outputs of the physics-based digital twin of the companion study (Urrea, *IEEE Access* 2026, 14, 182424-182447, doi:10.1109/ACCESS.2026.3754761; archive doi:10.6084/m9.figshare.33090107). Costs, prices and financial parameters are scenario parameters stated in `data/` and compared in the article with official statistics and published installations. The published-case file holds values reported by other authors (Martin et al. 2025, doi:10.1049/cim2.70044; Polonara et al. 2024, doi:10.3390/machines12030196; Titu et al. 2024, doi:10.3390/su16135292).

```
data/
  digital_twin_inputs.csv                   coordination efficiency and throughput, N = 1..5 (companion study)
  digital_twin_technical_indicators.csv     disrupted throughput, latency, utilization by N (companion study)
  operational_inputs_N2.csv                 manual / nominal / disrupted values and human-factors indices (Table 6)
  capex_items_kUSD.csv                      capital expenditure items (Table 7)
  opex_items_single_shift_kUSD_per_year.csv operating-cost items and hour-scaling flag (Table 8)
  parameters.json                           financial, labor, renewal, Monte Carlo, stress-test and demand-path parameters
  published_cases.csv                       values taken from three published industrial cases (Table S2)
code/
  p4_economics.py      cash-flow engine (single source of truth): alternatives, staffing, statements, NPV, TCO, cost per unit
  p4_risk.py           Monte Carlo layer, exact intervals, variance attribution, demand paths and policies
  p4_systems.py        verification checks, published cases, switching values, twin tolerance, 2D break-even,
                       demand maps, adaptive policy, stress tests, socio-technical criteria
  p4_robustness.py     acceptance region with binding demand, region of optimality, pilot decision rule,
                       distributional variants, threshold sweeps and elasticities, constrained design maps,
                       priced human factors
  p4_values.py         every number quoted in the article and the rows of the generated tables (results/values.json)
  tex_source.py        removes comments and publisher markup from a manuscript source before it is checked
  p4_figures.py        Figures 1-8 of the article and Figures S1-S2 of the Supplementary Materials
  figure_style.py      common figure style (TeX Gyre Pagella, U+2212 minus sign, TrueType embedding)
  reproduce_all.py     writes results/ and figures/; optionally verifies a manuscript source
  verify_numbers.py    recomputes every number and table row and checks that each appears in the manuscript source
  verify_figures.py    checks every value printed inside a figure against the data, the results and the manuscript source
                       or in the Supplementary Materials placed next to it
  verify_references.py checks every reference DOI against Crossref (needs internet access)
results/               CSV and JSON outputs (regenerated by reproduce_all.py)
figures/               PDF figures (regenerated by reproduce_all.py)
protocol/
  PILOT_PROTOCOL.md    measurements, sample size and decision rule for a two-robot pilot
SHA256SUMS.txt         SHA-256 checksums of every file in the package
```

## Reproducing the results

Python 3.10 or later. The published results were computed with Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Matplotlib 3.11.2 and fontTools 4.67.0.

```bash
pip install -r requirements.txt
python code/reproduce_all.py                          # results/ and figures/ (several minutes)
python code/reproduce_all.py path/to/manuscript.tex   # also checks every number in the text
python code/p4_systems.py                             # prints the twelve verification checks
```

Place `Supplementary_Materials.tex` next to the manuscript source, because part of the tables is printed there. Comments and publisher markup in the source are ignored.

The Monte Carlo analysis uses fixed seeds (42; 2026 for the convergence check), so all outputs are identical between runs; the figure files are written without a creation timestamp, so the checksums of `SHA256SUMS.txt` also hold after regeneration with the tested library versions listed in `requirements.txt`. The figure style converts the OpenType TeX Gyre Pagella fonts shipped with TeX Live to TrueType on first use; if they are not installed, set `OTF_DIRS` in `code/figure_style.py` to their location.

## Correspondence between results and the article

| Article | Output |
|---|---|
| Table 9 (annual statements) | `results/annual_statements.csv` |
| Table 12, Figure 2, Figure S2 (appraisal of all alternatives) | `results/appraisal_all_alternatives.csv` |
| Figure 3, Table S3 (one-way sensitivity) | `results/one_way_sensitivity_N2.csv` |
| Tables 13-14, Figures 4-5 (Monte Carlo, all alternatives, variants) | `results/monte_carlo_risk_all_alternatives.csv`, `results/monte_carlo_draws_N2.csv` |
| Table S4 (variance attribution by three methods) | `results/variance_attribution_N2.json` |
| Table 15, Table S5 (distributional variants) | `results/distribution_variants_N2.csv` |
| Tables 16-17 (scenarios, stress tests) | `results/scenarios_and_robustness_N2.csv`, `results/multishift_stress_tests.csv` |
| Table 18, Figure 6 (demand maps) | `results/demand_map_bands_*.csv`, `results/demand_map_npv_grid_kUSD.csv` |
| Table 19, Table S6 (thresholds under parameter sweeps, elasticities) | `results/threshold_sweeps.csv`, `results/threshold_elasticities_N2.json` |
| Table 20, Figure 7 (demand paths) | `results/demand_paths_policies.csv` |
| Table 21 (socio-technical criteria) | `results/socio_technical_criteria.csv` |
| Table 22, Table S7 (design maps under socio-technical constraints) | `results/constrained_design_maps.csv` |
| Table 23 (priced human factors and adoption costs, NPV and risk) | `results/human_factor_cases_N2.csv` |
| Table S1 (verification) | `results/verification_checks.csv` |
| Table S2 and Table 24 (published cases) | `data/published_cases.csv`, `results/published_cases_replication.csv` |
| Tables 25-26, Figure 8 (switching values, treatment of the simulation-to-plant gap, acceptance region, region of optimality) | `results/switching_values_N2.csv`, `results/twin_tolerance.csv`, `results/breakeven_2d_*`, `results/acceptance_frontier_by_demand_N2.csv`, `results/best_design_by_outputs_reference_demand.csv` |
| Equation (10), Table S8 (pilot decision rule) | `results/pilot_decision_rule_margins.csv` |
| All numbers quoted in the text | `results/values.json` |

## Versions

**2.1.1 (26 December 2026).** Matches the published article. The inputs, the model and every numerical result are those of version 2.1.0, the version cited in the article.

- Currency is written as "USD" in the figures, the generated table rows and the pilot protocol, as in the published article.
- The verification scripts read the publisher's LaTeX source (`code/tex_source.py`), and the generated rows follow the published tables.
- Text files use LF line endings (`.gitattributes`), so `SHA256SUMS.txt` holds in the archive, in a clone and after regeneration.
- The citation of the article is complete.

**2.1.0 (17 December 2026).** Release cited in the article, kept as tag `v2.1.0` and as version 6 of the Figshare item (https://doi.org/10.6084/m9.figshare.35025634.v6).

## Licenses

Code (`code/`): MIT License, see `LICENSE`.
Data, results and figures (`data/`, `results/`, `figures/`): Creative Commons Attribution 4.0 International, see `LICENSE-DATA`. Values in `data/published_cases.csv` are reproduced from the cited articles for verification; cite those articles when using them.

## How to cite

Cite the article and the archived release (see `CITATION.cff`):

Urrea, C. Configuring Multi-Robot Collaborative Assembly Systems Under Demand Uncertainty: A Simulation-Based Total Cost of Ownership and Risk Screening Framework. *Systems* **2027**, *15*, 25. https://doi.org/10.3390/systems0004747604

Urrea, C. MultiRobot-Cobot-TCO-Screening: Economic Model, Digital-Twin Inputs and Verification Scripts, Version 2.1.1. Figshare, 2026. https://doi.org/10.6084/m9.figshare.35025634
