"""
select_sample.py: pick a small, balanced sample of contracts from the full file.

WHAT IT DOES
1. Reads the full contracts file (data/contratos2026.csv.gz by default).
2. Adds two helper columns for stratification only:
   - tipoprocedimento (already in the file): the procedure type.
   - cpv_division: first 2 digits of the FIRST cpvID found in the packed
     CPV column (example: cpvID=72210000-0 -> division 72).
3. Picks the same number of contracts from every procedure type
   (--per-type, default 3), spreading each pick across different CPV
   divisions (round-robin) so one division does not dominate.
4. Writes ALL 48 original columns, unchanged, to data/sample_<N>_<timestamp>.csv.

NOTES
- Fixed random seed (--seed 42): same input, same sample.
- A procedure type with fewer contracts than --per-type gives all it has.
- The CPV division uses the first CPV entry, not necessarily the Principal
  one. Good enough for balancing; not used as data in the graph.
- Output goes to data/, which .gitignore excludes (raw data stays out of git).
- Timestamp is read from your computer clock (format YYYYMMDDHHmm).

USAGE (from the repo root, inside the venv)
    python scripts/select_sample.py
    python scripts/select_sample.py --per-type 3 --seed 42
"""
import argparse
import random
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

# --- Arguments (all optional) ---------------------------------------------
parser = argparse.ArgumentParser(description="Balanced sample of contracts")
parser.add_argument("--input", default="data/contratos2026.csv.gz",
                    help="full contracts file (csv or csv.gz)")
parser.add_argument("--per-type", type=int, default=3,
                    help="contracts to pick per procedure type")
parser.add_argument("--seed", type=int, default=42, help="random seed")
args = parser.parse_args()

# --- 1. Read everything as text so nothing is changed (ids, dates, prices) -
# keep_default_na=False: empty cells stay empty strings, not NaN.
df = pd.read_csv(args.input, dtype=str, keep_default_na=False)
print(f"Rows read: {len(df)}; columns: {len(df.columns)}")

# --- 2. Helper column for stratification ------------------------------------
# Regex takes the first two digits after 'cpvID='; no match -> 'none'.
def cpv_division(packed: str) -> str:
    m = re.search(r"cpvID=(\d{2})", packed)
    return m.group(1) if m else "none"

df["cpv_division"] = df["CPV"].map(cpv_division)

# --- 3. Pick per procedure type, round-robin across CPV divisions ----------
rng = random.Random(args.seed)
picked_index = []

for ptype, group in df.groupby("tipoprocedimento"):
    # Shuffle the divisions and the rows inside each division.
    by_div = {d: g.index.tolist() for d, g in group.groupby("cpv_division")}
    for rows in by_div.values():
        rng.shuffle(rows)
    divisions = list(by_div)
    rng.shuffle(divisions)

    chosen = []
    # Take one row from each division in turn until we have enough.
    while len(chosen) < args.per_type and any(by_div.values()):
        for d in divisions:
            if by_div[d] and len(chosen) < args.per_type:
                chosen.append(by_div[d].pop())
    picked_index.extend(chosen)
    print(f"  {ptype}: {len(chosen)} picked (of {len(group)})")

# --- 4. Write the sample with the ORIGINAL columns only --------------------
sample = df.loc[picked_index].drop(columns=["cpv_division"])
stamp = datetime.now().strftime("%Y%m%d%H%M")
out = Path("data") / f"sample-{len(sample)}_{stamp}.csv"
sample.to_csv(out, index=False)

print(f"\nSample: {len(sample)} contracts -> {out}")
print("Procedure types:", sample["tipoprocedimento"].nunique())
print("Distinct CPV divisions (first CPV):",
      df.loc[picked_index, "cpv_division"].nunique())
