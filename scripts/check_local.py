#!/usr/bin/env python3
"""
check_local.py - READ-ONLY check of the column LocalExecucao in the ORIGINAL file.

Why: in Aura the text went through clean(), which turns line breaks into spaces,
so we cannot tell whether a space in "Portugal Portugal" was a real line break.
This script reads the original csv.gz and reports what the cells really contain.

What it does NOT do: it changes nothing (no write to Aura, no change to the input).
It only writes one report CSV next to the data file.

Usage (from the repo root):
    python3 -I scripts/check_local.py data/contratos2026.csv.gz

Output: a printed report and data/local-execucao_<YYYYMMDDHHmm>.csv
        (one row per distinct place line; columns below).
Assumption (unverified): the file is UTF-8 and the column is named LocalExecucao.
"""
import csv
import gzip
import sys
import time
from collections import Counter

# Cells can be long (packed columns): lift the csv field size limit.
csv.field_size_limit(sys.maxsize)

COLUMN = "LocalExecucao"


def main(path):
    # --- counters -----------------------------------------------------------
    rows = 0                       # contracts read
    empty = 0                      # empty LocalExecucao cells
    lines_per_cell = Counter()     # how many real lines a cell holds
    cells_with_repeat = 0          # cells where the same line appears twice
    glued_lines = 0                # lines that still contain " Portugal" inside (hypothesis test)
    line_contracts = Counter()     # place line -> number of contracts that hold it
    level_of = {}                  # place line -> number of ", " pieces
    examples_multi = []            # a few short multi-line cells, shown with repr()

    # newline="" is required so the csv module keeps line breaks inside quoted cells.
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if COLUMN not in (reader.fieldnames or []):
            sys.exit("Column %s not found. Header: %s" % (COLUMN, reader.fieldnames))
        for row in reader:
            rows += 1
            cell = (row.get(COLUMN) or "").strip()
            if not cell:
                empty += 1
                continue
            # Real separator = line break inside the cell (to be confirmed by this run).
            lines = [ln.strip() for ln in cell.splitlines() if ln.strip()]
            lines_per_cell[len(lines)] += 1
            if len(lines) != len(set(lines)):
                cells_with_repeat += 1
            if len(lines) > 1 and len(examples_multi) < 8 and len(cell) < 120:
                examples_multi.append(cell)
            for ln in set(lines):          # set: count each place once per contract
                line_contracts[ln] += 1
                level_of[ln] = len(ln.split(", "))
                if " Portugal" in ln:
                    glued_lines += 1

    # --- report -------------------------------------------------------------
    print("Contracts read:", rows)
    print("Empty %s cells: %d | filled: %d" % (COLUMN, empty, rows - empty))
    print("\nLines per filled cell (real line breaks) : cells")
    for k in sorted(lines_per_cell):
        print("  %3d : %d" % (k, lines_per_cell[k]))
    print("Cells with the same line repeated:", cells_with_repeat)
    print("Distinct place lines:", len(line_contracts))
    print("Lines that still contain ' Portugal' (glued places):", glued_lines)

    by_level = Counter(level_of.values())
    print("\nDistinct lines by number of ', ' pieces (1=country, 2=district, 3=municipality):")
    for k in sorted(by_level):
        print("  %d pieces : %d distinct lines" % (k, by_level[k]))

    print("\nLines that do not start with 'Portugal' (top 40 by contracts):")
    not_pt = [(n, ln) for ln, n in line_contracts.items() if not ln.startswith("Portugal")]
    for n, ln in sorted(not_pt, reverse=True)[:40]:
        print("  %6d  %r" % (n, ln))
    print("  total distinct:", len(not_pt))

    print("\nExamples of short multi-line cells (repr shows the real separator):")
    for ex in examples_multi:
        print("  ", repr(ex))

    # Distinct districts and municipalities (Portuguese lines only).
    districts, municipalities = set(), set()
    for ln in line_contracts:
        parts = ln.split(", ")
        if parts[0] == "Portugal" and len(parts) >= 2:
            districts.add(parts[1])
        if parts[0] == "Portugal" and len(parts) == 3:
            municipalities.add((parts[1], parts[2]))
    print("\nDistinct districts: %d | distinct (district, municipality): %d"
          % (len(districts), len(municipalities)))

    # --- CSV for later steps (one row per distinct line) ---------------------
    out = "data/local-execucao_%s.csv" % time.strftime("%Y%m%d%H%M")
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "pieces", "country", "district", "municipality", "contracts"])
        for ln, n in sorted(line_contracts.items(), key=lambda t: (-t[1], t[0])):
            p = ln.split(", ")
            w.writerow([ln, len(p), p[0],
                        p[1] if len(p) > 1 else "",
                        p[2] if len(p) > 2 else "", n])
    print("\nCSV written:", out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -I scripts/check_local.py data/contratos2026.csv.gz")
    main(sys.argv[1])
