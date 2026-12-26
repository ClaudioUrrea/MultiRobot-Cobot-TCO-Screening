#!/usr/bin/env python3
"""Recompute every number quoted in the article from the data files and check
that it appears, as printed, in the manuscript source or in the
Supplementary Materials placed next to it.

    python code/verify_numbers.py [path/to/manuscript.tex]

The numbers are recomputed by p4_values.py into a temporary file (the stored
results/values.json is not trusted); every <<token>> value and every row of
every generated table must occur in the manuscript. Also checks for first-
person pronouns. Publisher markup and comments are removed first
(tex_source.py)."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from tex_source import clean

HERE = Path(__file__).resolve().parent
cands = [Path(a) for a in sys.argv[1:]] + [HERE / "manuscript.tex", HERE.parent / "manuscript.tex"]
tex_path = next((p for p in cands if p.exists()), None)
if tex_path is None:
    sys.exit("Manuscript source not found; pass its path as an argument.")
tex = tex_path.read_text(encoding="utf-8")
sup_path = tex_path.with_name("Supplementary_Materials.tex")
sup = sup_path.read_text(encoding="utf-8") if sup_path.exists() else ""
flat = clean(tex) + " " + clean(sup)

with tempfile.TemporaryDirectory() as td:
    env = dict(os.environ, P4_VALUES_OUT=str(Path(td) / "values.json"))
    subprocess.run([sys.executable, str(HERE / "p4_values.py")], check=True, env=env, stdout=subprocess.DEVNULL)
    data = json.loads((Path(td) / "values.json").read_text())

fails = []
for k, v in data["V"].items():
    if clean(v) not in flat:
        fails.append(f"value {k} = {v!r} not found")
for name, rows in data["ROWS"].items():
    for row in rows.split("\n"):
        row = clean(row)
        if row and row not in flat:
            fails.append(f"row of {name} not found: {row[:90]}")
body = clean(tex[tex.find("\\begin{document}"):tex.find("\\reftitle")])
body = re.sub(r"\\cite\{[^}]*\}", "", body)
for w in ("we", "We", "our", "Our", "us", "ours"):
    if re.search(rf"\b{w}\b", body):
        fails.append(f"first-person pronoun: {w}")
if fails:
    print("\n".join(fails))
    sys.exit(f"{len(fails)} CHECKS FAILED")
print(f"ALL CHECKS PASSED: {len(data['V'])} values and "
      f"{sum(len([r for r in x.split(chr(10)) if r.strip()]) for x in data['ROWS'].values())} table rows found in {tex_path.name}")
