"""
check_lots.py  -  READ-ONLY check: do the lots of a procedure belong to one contract or are they
shared by the contracts of the procedure?

WHY
- The model now has (Procedure)-[:HAS_LOT]->(Lot), with lotKey = idprocedimento|numLot.
  That treats a lot as a part of the procedure. The earlier check found that lots look split
  between the contracts of a procedure (95.1%), which would mean a lot belongs to one contract.
  This script measures it again with a clear definition, on the whole original file.

WHAT IT DOES (changes nothing; no file is written, nothing goes to Aura)
- Reads the original csv.gz (columns idcontrato, idprocedimento, Lotes).
- In each Lotes cell it collects the numLot values (the cell has one line per award criterion,
  "key=value|key=value", several lines per lot). A contract's lots = the set of its numLot values.
- Keeps the procedures that have 2 or more contracts WITH lots (only there can lots be shared).
- For each lot (idprocedimento + numLot) counts in how many contracts of the procedure it appears.
- Classifies each procedure:
    disjoint  = no numLot shared by two contracts (each lot sits in one contract)
    identical = all its contracts have exactly the same set of numLot
    mixed     = something shared, not identical
- numLot "0" and missing numLot are counted apart: they may mean "no lot", not a real lot.
- Prints a few example procedure ids per class so they can be checked in the original file.

USAGE (from the repo root)
  python3 -I scripts/check_lots.py data/contratos2026.csv.gz
Assumption (unverified): UTF-8; columns idcontrato, idprocedimento, Lotes; the lots appear as
numLot=<value> (the format build_csvs.py parses).
"""
import csv
import gzip
import re
import sys
from collections import Counter, defaultdict

csv.field_size_limit(sys.maxsize)

NUMLOT = re.compile(r"numLot=([^|\n]*)")
NO_LOT = {"", "0"}          # values that may mean "no lot" (counted apart)


def main(path):
    # procedure -> {contract id -> set of numLot values}
    by_proc = defaultdict(dict)
    rows = with_lotes = 0
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for name in ("idcontrato", "idprocedimento", "Lotes"):
            if name not in (reader.fieldnames or []):
                sys.exit("Column %s not found. Header: %s" % (name, reader.fieldnames))
        for row in reader:
            rows += 1
            cell = row["Lotes"] or ""
            if "numLot=" not in cell:
                continue
            with_lotes += 1
            lots = {v.strip() for v in NUMLOT.findall(cell)}
            by_proc[row["idprocedimento"].strip()][row["idcontrato"].strip()] = lots

    print("Contracts read:", rows, "| with a numLot in Lotes:", with_lotes)
    print("Procedures with lots:", len(by_proc))

    one = Counter()                 # procedures with exactly 1 contract with lots
    classes = Counter()
    examples = defaultdict(list)
    lots_total = lots_in_one = lots_in_many = 0
    nolot_procs = 0                 # multi-contract procedures where a "no lot" value appears
    for pid, contracts in by_proc.items():
        if len(contracts) < 2:
            one["x"] += 1
            continue
        sets = list(contracts.values())
        seen = Counter()            # real lot -> number of contracts holding it
        has_nolot = False
        for s in sets:
            for lot in s:
                if lot in NO_LOT:
                    has_nolot = True
                else:
                    seen[lot] += 1
        if has_nolot:
            nolot_procs += 1
        for lot, n in seen.items():
            lots_total += 1
            if n == 1:
                lots_in_one += 1
            else:
                lots_in_many += 1
        if all(s == sets[0] for s in sets):
            kind = "identical"
        elif all(n == 1 for n in seen.values()):
            kind = "disjoint"
        else:
            kind = "mixed"
        classes[kind] += 1
        if len(examples[kind]) < 5:
            examples[kind].append(pid)

    multi = sum(classes.values())
    print("\nProcedures with only 1 contract with lots (cannot tell):", one["x"])
    print("Procedures with 2+ contracts with lots:", multi)
    for kind in ("disjoint", "identical", "mixed"):
        share = 100.0 * classes[kind] / multi if multi else 0.0
        print("  %-9s %7d  (%.1f%%)  examples: %s"
              % (kind, classes[kind], share, ", ".join(examples[kind]) or "-"))
    print("  of these, procedures where numLot 0 or empty appears:", nolot_procs)
    print("\nReal lots (numLot not 0 or empty) in those procedures:", lots_total)
    if lots_total:
        print("  in exactly 1 contract : %d (%.1f%%)" % (lots_in_one, 100.0 * lots_in_one / lots_total))
        print("  in 2+ contracts       : %d (%.1f%%)" % (lots_in_many, 100.0 * lots_in_many / lots_total))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -I scripts/check_lots.py data/contratos2026.csv.gz")
    main(sys.argv[1])
