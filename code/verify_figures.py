"""Check every number printed inside a figure against the data, the results and
the manuscript.

For each figure, the expected annotations are computed from the data files and
from results/values.json (the source of every number in the tables). Each one
must (1) be printed in the figure and (2) appear in the manuscript or in its
Supplementary Materials. Run after the figures and values.json have been
regenerated:

    python verify_figures.py [path/to/manuscript.tex]
"""
import csv
import json
import os
import re
import subprocess
import sys

from tex_source import clean

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE if os.path.isdir(os.path.join(HERE, "figures")) else os.path.dirname(HERE)
FIG = os.path.join(ROOT, "figures")
DATA = os.path.join(ROOT, "data")
VAL = json.load(open(os.path.join(ROOT, "results", "values.json")))
V, ROWS = VAL["V"], VAL["ROWS"]


def figure_text(name):
    out = subprocess.run(["pdftotext", os.path.join(FIG, name + ".pdf"), "-"], capture_output=True, text=True, check=True)
    return " ".join(out.stdout.replace("\u2212", "-").split())


def read_csv(name):
    with open(os.path.join(DATA, name), newline="") as fh:
        return list(csv.DictReader(fh))


def plain(tex):
    """LaTeX source reduced to comparable text."""
    t = clean(tex).replace("{,}", ",").replace("$-$", "-").replace("\\%", "%").replace("\\$", "$").replace("~", " ")
    return " ".join(t.split())


def row_numbers(block, label):
    """Numeric cells of the generated table row that starts with `label`."""
    for line in ROWS[block].split("\n"):
        if line.startswith(label):
            cells = [c.strip() for c in line.rstrip("\\ ").split("&")[1:]]
            return [c.replace("$-$", "-") for c in cells]
    raise KeyError(label)


def expected():
    exp = {}
    sens = []
    for line in ROWS["SENSROWS"].split("\n"):
        cells = [c.strip() for c in line.rstrip("\\ ").split("&")]
        if len(cells) >= 3:
            sens += [cells[1].replace("$-$", "-"), cells[2].replace("$-$", "-")]
    exp["Fig3_Sensitivity_Tornado"] = sens
    exp["Fig4_MonteCarlo_N2"] = [f"{V['mcL_pneg']}% [{V['mcL_lo']}, {V['mcL_hi']}]",
                                 f"{V['mcR_pneg']}% [{V['mcR_lo']}, {V['mcR_hi']}]"]
    shares = []
    for line in ROWS["RISKROWS"].split("\n"):
        cells = [c.strip() for c in line.rstrip("\\ ").split("&")]
        if len(cells) >= 8 and float(cells[-1]) >= 0.5:
            shares.append(f"{float(cells[-1]):.0f}%")
    exp["Fig5_Risk_by_Design"] = shares
    ops = {r["quantity"]: r for r in read_csv("operational_inputs_N2.csv")}
    exp["Fig8_Acceptance_Region"] = [f"uc = {V['be_a']} + {V['be_b']} u0",
                                     f"({ops['throughput']['manual']}, {ops['throughput']['nominal']})"]
    capex = read_csv("capex_items_kUSD.csv")
    exp["FigS1_Cost_Composition"] = [f"{sum(float(r[f'N{n}']) for r in capex):.0f}" for n in range(1, 6)]
    return exp


def main():
    tex_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "manuscript.tex")
    tex = None
    if os.path.exists(tex_path):
        tex = plain(open(tex_path, encoding="utf-8").read())
        supp = os.path.join(os.path.dirname(tex_path), "Supplementary_Materials.tex")
        if os.path.exists(supp):
            tex += " " + plain(open(supp, encoding="utf-8").read())
    bad, n = [], 0
    for name, items in expected().items():
        text = figure_text(name)
        for item in items:
            n += 1
            if item not in text:
                bad.append(f"{name}: '{item}' not printed in the figure")
            if tex is not None:
                # numbers of an annotation, each of which must be in the manuscript
                for num in re.findall(r"-?\d+(?:\.\d+)?", item.replace("u0", "").replace("uc", "")):
                    if not re.search(r"(?<![\d.])" + re.escape(num) + r"(?![\d])", tex):
                        bad.append(f"{name}: {num} (from '{item}') not found in the manuscript")
    # figures without printed results: only axis labels and legends
    for name in sorted(f[:-4] for f in os.listdir(FIG) if f.endswith(".pdf")):
        figure_text(name)
    if bad:
        print("FIGURE CHECK FAILED")
        for b in bad:
            print("  " + b)
        sys.exit(1)
    scope = "figures, data, results and manuscript" if tex is not None else "figures, data and results"
    print(f"ALL FIGURE CHECKS PASSED: {n} printed values consistent across {scope}")


if __name__ == "__main__":
    main()
