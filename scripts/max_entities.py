#!/usr/bin/env python3
"""max_entities.py - for each packed column, find the contract with the MOST entities.

Why: packed-columns.md only says "5 or more". This script gives the real maximum,
so we know the worst case to expect in the graph (e.g. most HAS_CPV on one contract).

Usage (from the repo folder):
    python3 scripts/max_entities.py data/contratos2026.csv.gz
    python3 scripts/max_entities.py data/contratos2026.csv.gz --show CPV   # also print that cell

Read-only: it does not write anything.
"""
import argparse
import csv
import gzip

# Column -> marker that appears once per entity inside the cell.
# Marker None = the cell has one entity per non-empty line (concorrentes: taxnumber-name).
MARKERS = {
    "adjudicante": "nifEntContrato=",
    "adjudicatarios": "nifEntContrato=",
    "CPV": "cpvID=",
    "Lotes": "criterioAdjudicacaoPonderacao=",  # present in 100% of Lotes entities
    "EntidadesConvidadas": "NIPCEntidade=",
    "concorrentes": None,
}


def count_entities(cell, marker):
    """Number of entities in one cell."""
    if not cell:
        return 0
    if marker is None:
        # one bidder per line; skip empty lines
        return sum(1 for line in cell.splitlines() if line.strip())
    return cell.count(marker)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", help="contratos2026.csv.gz (or .csv)")
    ap.add_argument("--show", choices=list(MARKERS), help="print the cell of the max row for this column")
    args = ap.parse_args()

    # Cells can be very large (Lotes), so lift the csv field size limit.
    csv.field_size_limit(10**9)

    opener = gzip.open if args.path.endswith(".gz") else open
    # best[col] = (max entities, idcontrato, the cell text)
    best = {col: (-1, None, "") for col in MARKERS}
    rows = 0

    with opener(args.path, "rt", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows += 1
            for col, marker in MARKERS.items():
                n = count_entities(row.get(col, ""), marker)
                if n > best[col][0]:  # strictly greater: keeps the first row with the max
                    best[col] = (n, row.get("idcontrato"), row.get(col, ""))

    print(f"rows read: {rows}")
    print(f"{'column':<22}{'max entities':>13}  idcontrato")
    for col, (n, idc, _) in best.items():
        print(f"{col:<22}{n:>13}  {idc}")

    if args.show:
        n, idc, cell = best[args.show]
        print(f"\n--- {args.show} of idcontrato {idc} ({n} entities) ---")
        print(cell)


if __name__ == "__main__":
    main()
