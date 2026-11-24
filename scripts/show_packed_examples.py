#!/usr/bin/env python3
"""
show_packed_examples.py

Purpose
-------
Print raw examples of the "packed" columns of data/contratos2026.csv.gz so we can
SEE how several entities (suppliers, CPV codes, bidders, invited entities, lots)
are separated inside one cell. Nothing is written to the database or to disk.

How to run (from the repo root, inside your venv)
-------------------------------------------------
    python scripts/show_packed_examples.py data/contratos2026.csv.gz

Output
------
For each packed column, up to 2 example cells that hold 2 or more entities, shown
with Python's repr() so invisible separators (| ; newline, tab) become visible.
Each example is cut at 700 characters. Copy the whole output back into the chat.
"""

import csv
import gzip
import sys

# Cells can be very long (many lots or bidders), so lift the default csv limit.
csv.field_size_limit(sys.maxsize)

# For each packed column: a marker text that appears once per entity.
# If the marker appears 2+ times in a cell, the cell holds 2+ entities.
# 'concorrentes' has no key=value markers, so we use a length rule instead.
MARKERS = {
    "adjudicante": "nifEntContrato=",
    "adjudicatarios": "nifEntContrato=",
    "CPV": "cpvID=",
    "Lotes": "criterioAdjudicacaoPonderacao=",
    "EntidadesConvidadas": "NIPCEntidade=",
    "concorrentes": None,
}
MAX_EXAMPLES = 2      # examples to keep per column
MAX_CHARS = 700       # truncate each example to keep the output short
LONG_CELL = 150       # concorrentes: a cell longer than this probably holds 3+ bidders


def detect_delimiter(first_line: str) -> str:
    """Pick the delimiter that splits the header line into the most fields."""
    best, best_count = ",", 0
    for candidate in [",", ";", "\t", "|"]:
        count = len(first_line.split(candidate))
        if count > best_count:
            best, best_count = candidate, count
    return best


def main(path: str) -> None:
    examples = {col: [] for col in MARKERS}  # column -> list of (idcontrato, cell)

    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        first_line = handle.readline()
        delimiter = detect_delimiter(first_line)
        handle.seek(0)  # go back to the start so csv.DictReader reads the header
        reader = csv.DictReader(handle, delimiter=delimiter)
        print(f"Delimiter detected: {delimiter!r}; columns in header: {len(reader.fieldnames)}")

        for row in reader:
            # Stop early once every column has enough examples.
            if all(len(found) >= MAX_EXAMPLES for found in examples.values()):
                break
            for col, marker in MARKERS.items():
                if len(examples[col]) >= MAX_EXAMPLES:
                    continue
                cell = row.get(col) or ""
                if marker is not None:
                    holds_many = cell.count(marker) >= 2
                else:
                    holds_many = len(cell) > LONG_CELL
                if holds_many:
                    examples[col].append((row.get("idcontrato"), cell))

    for col, found in examples.items():
        print("\n" + "=" * 70)
        print(f"COLUMN: {col}  ({len(found)} example(s) with 2+ entities)")
        for idcontrato, cell in found:
            shown = cell[:MAX_CHARS] + ("...[cut]" if len(cell) > MAX_CHARS else "")
            print(f"\n  idcontrato={idcontrato}  length={len(cell)}")
            print("  " + repr(shown))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/show_packed_examples.py data/contratos2026.csv.gz")
    main(sys.argv[1])
