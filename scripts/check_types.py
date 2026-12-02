"""check_types.py - read-only check of five type columns in the ORIGINAL file.

Why: before adding the generic node Type (relationship HAS_TYPE) we must know
three things:
  1. the exact distinct values of tipoprocedimento, tipoContrato,
     tipoFimContrato, TipoMEC and TipoAnuncio (docs/column-profile.md
     expects 18, 29, 5, 7 and 5);
  2. whether some values are several values joined in one cell, or spelling /
     whitespace variants (printed with repr(), so a line break shows as \n
     and double spaces are visible; in Aura the 4 merged tipoContrato values
     such as 'Aquisição de bens móveis Aquisição de serviços' may come from a
     line break in the source cell: unknown until this runs);
  3. whether tipoprocedimento is the same for every contract of one
     procedure (needed to put HAS_TYPE on Procedure instead of Contract).

It only reads the file. It writes nothing.

Usage (from the repo root):
    python3 -I scripts/check_types.py data/contratos2026.csv.gz
"""
import csv
import gzip
import sys
from collections import Counter

# Packed columns (Lotes, concorrentes...) can have very long cells:
# lift the default csv field size limit.
csv.field_size_limit(sys.maxsize)

path = sys.argv[1]

# The five top-level type columns we want to profile (original names, case
# included). tipoEntidade and criterioAdjudicacaoTipoFator are inside packed
# columns, so they are not checked here.
columns = [
    "tipoprocedimento",
    "tipoContrato",
    "tipoFimContrato",
    "TipoMEC",
    "TipoAnuncio",
]

# One Counter per column: value -> number of contracts.
counts = {c: Counter() for c in columns}

# idprocedimento -> first tipoprocedimento seen; used to detect disagreement.
first_type = {}
procedures_with_disagreement = set()

# newline="" is required by the csv module so that line breaks inside
# quoted cells are kept as part of the cell (and do not split the row).
# Encoding utf-8 is an assumption (likely, the accents print correctly in
# docs/column-profile.md); if the script fails, tell Claude the error.
with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        for c in columns:
            counts[c][row[c]] += 1

        proc_id = row["idprocedimento"]
        proc_type = row["tipoprocedimento"]
        if proc_id not in first_type:
            first_type[proc_id] = proc_type
        elif first_type[proc_id] != proc_type:
            procedures_with_disagreement.add(proc_id)

# Report 1 and 2: distinct values with counts, most frequent first.
for c in columns:
    print(f"\n{c}: {len(counts[c])} distinct values")
    for value, n in counts[c].most_common():
        print(f"  {n:>8}  {value!r}")

# Report 3: procedures whose contracts disagree on tipoprocedimento.
print(
    f"\nProcedures: {len(first_type)}; "
    f"with 2+ different tipoprocedimento: {len(procedures_with_disagreement)}"
)
