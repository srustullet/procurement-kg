#!/usr/bin/env python3
"""
check_nuts.py - READ-ONLY check of every NUTS code in the ORIGINAL file.

Purpose
-------
Before building the Place nodes (country / NUTS levels) we need to know,
from the full original data (not only the 1,111 contracts in Aura):
  - which NUTS codes exist, at which level (by code length),
  - which names go with each code,
  - whether the same code has several names, or one name has several codes,
  - which country prefixes (PT, ES, DE ...) appear,
  - whether one tax number carries different NUTS codes or country codes in
    different contracts (build_csvs.py keeps the first value and would not report it).

It reads two places in data/contratos2026.csv.gz:
  1. column NUTs                      (contract execution place, blocks "CODE - Name")
  2. columns adjudicante and adjudicatarios (packed organisations; keys NUTsCod= and NUTsDesc=)

It changes nothing. It prints a report and writes one CSV next to the input:
  data/nuts-codes_<YYYYMMDDHHmm>.csv   (data/ is ignored by git)

Run (from the repo root):
  python3 -I scripts/check_nuts.py data/contratos2026.csv.gz

Level by code length (NUTS structure, to be confirmed on the output):
  2 = country, 3 = NUTS 1, 4 = NUTS 2, 5 = NUTS 3
"""

import csv
import gzip
import re
import sys
import datetime
from collections import defaultdict, Counter
from pathlib import Path

# Packed cells can be very long, so lift the csv field size limit.
csv.field_size_limit(sys.maxsize)

LEVELS = {2: "country", 3: "nuts1", 4: "nuts2", 5: "nuts3"}

# Contract.NUTs holds blocks "CODE - Name". A block starts where a code of
# 2 letters + up to 3 letters/digits is followed by " - ". The (?<!\w) part
# stops the pattern from starting in the middle of a word.
BLOCK = re.compile(r"(?<!\w)([A-Z]{2}[0-9A-Z]{0,3}) - ")

# Packed organisation cells use the SAME rules as scripts/build_csvs.py:
# entities are separated by a new line, fields inside one entity are key=value
# separated by "|"; a line that does not start with "key=" continues the previous
# line; a "|" inside a value is kept (only "|key=" splits).
KEY_START = re.compile(r"^[A-Za-z]+=")
FIELD_SPLIT = re.compile(r"\|(?=[A-Za-z]+=)")


def clean(value):
    """Collapse any whitespace to one space (same as build_csvs.py)."""
    return re.sub(r"\s+", " ", value or "").strip()


def parse_entities(cell):
    """Split a packed key=value cell into a list of dicts (copy of build_csvs.py)."""
    lines = []
    for raw in (cell or "").split("\n"):
        raw = raw.strip()
        if not raw:
            continue
        if KEY_START.match(raw) or not lines:
            lines.append(raw)
        else:                                   # continuation of the previous line
            lines[-1] += " " + raw
    entities = []
    for line in lines:
        entity = {}
        for part in FIELD_SPLIT.split(line):
            if "=" in part:
                key, value = part.split("=", 1)
                entity[key.strip()] = clean(value)
        if entity:
            entities.append(entity)
    return entities


def parse_contract_nuts(cell):
    """Return ([(code, name), ...], leftover_text) for one Contract.NUTs cell."""
    cell = cell.strip()
    if not cell:
        return [], ""
    matches = list(BLOCK.finditer(cell))
    blocks = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(cell)
        blocks.append((m.group(1), cell[m.end():end].strip()))
    # Text before the first block (or the whole cell if no block matched)
    # means the pattern did not understand the cell.
    leftover = cell[:matches[0].start()].strip() if matches else cell
    return blocks, leftover


def level_of(code):
    return LEVELS.get(len(code), "other")


def main(path):
    # code -> name -> number of contracts (each pair counted once per contract)
    c_names = defaultdict(Counter)
    # code -> name -> number of organisation entities; code -> set of tax numbers
    o_names = defaultdict(Counter)
    o_nifs = defaultdict(set)
    # tax number -> set of NUTS codes / country codes seen for it in different contracts.
    # build_csvs.py keeps the FIRST value and only counts disagreements on the name, so a
    # disagreement on these two fields would pass unnoticed there.
    nif_codes = defaultdict(set)
    nif_pais = defaultdict(set)

    rows = 0
    cells_empty = 0
    cells_blocks = Counter()      # how many blocks per contract cell (1, 2, 3+)
    cells_unparsed = []           # examples of cells the pattern did not fully understand
    unparsed_n = 0
    org_entities = 0
    org_without_code = 0

    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        needed = {"NUTs", "adjudicante", "adjudicatarios"}
        missing = needed - set(reader.fieldnames or [])
        if missing:
            sys.exit(f"Missing columns {sorted(missing)}. Header found: {reader.fieldnames}")

        for row in reader:
            rows += 1

            # ---- 1. Contract.NUTs
            blocks, leftover = parse_contract_nuts(row["NUTs"])
            if not row["NUTs"].strip():
                cells_empty += 1
            else:
                cells_blocks[min(len(set(blocks)), 3)] += 1
            if leftover:
                unparsed_n += 1
                if len(cells_unparsed) < 5:
                    cells_unparsed.append(row["NUTs"][:200])
            for code, name in set(blocks):          # once per contract
                c_names[code][name] += 1

            # ---- 2. Organisations (buyer and suppliers)
            for col in ("adjudicante", "adjudicatarios"):
                for ent in parse_entities(row[col]):
                    org_entities += 1
                    nif = ent.get("nifEntContrato", "")
                    usable_nif = bool(nif) and nif != "-"
                    # country code of the entity (checked per tax number below)
                    pais = ent.get("codPaisEntContrato", "")
                    if usable_nif and pais:
                        nif_pais[nif].add(pais)
                    code = ent.get("NUTsCod", "")
                    name = ent.get("NUTsDesc", "")
                    if not code:
                        org_without_code += 1
                        continue
                    o_names[code][name] += 1
                    if usable_nif:
                        o_nifs[code].add(nif)
                        nif_codes[nif].add(code)

    # ------------------------------------------------------------------ report
    print(f"Rows read: {rows}")
    print(f"\n== Contract.NUTs")
    print(f"empty cells: {cells_empty}")
    print(f"cells by number of distinct blocks: 1: {cells_blocks[1]}, 2: {cells_blocks[2]}, 3 or more: {cells_blocks[3]}")
    print(f"cells with text the pattern did not understand: {unparsed_n}")
    for ex in cells_unparsed:
        print(f"  example: {ex!r}")
    print(f"distinct codes: {len(c_names)}")

    print(f"\n== Organisations (adjudicante + adjudicatarios)")
    print(f"entities: {org_entities}; without NUTsCod: {org_without_code}")
    print(f"distinct codes: {len(o_names)}")

    # Same tax number, different location values in different contracts?
    for label, table in (("NUTsCod", nif_codes), ("codPaisEntContrato", nif_pais)):
        many = {n: v for n, v in table.items() if len(v) > 1}
        print(f"{label}: tax numbers that have one: {len(table)}; with 2 or more different values: {len(many)}")
        for n, v in list(many.items())[:5]:
            print(f"  example {n}: {sorted(v)}")

    all_codes = sorted(set(c_names) | set(o_names), key=lambda c: (c[:2], len(c), c))

    # distinct codes per source, per prefix and level
    print("\n== Distinct codes per prefix and level (contracts / organisations)")
    table = defaultdict(lambda: [0, 0])
    for code in all_codes:
        key = (code[:2], level_of(code))
        if code in c_names:
            table[key][0] += 1
        if code in o_names:
            table[key][1] += 1
    for (prefix, level), (cn, on) in sorted(table.items()):
        print(f"  {prefix} {level:8s} contracts {cn:4d}   organisations {on:4d}")

    # one code with several names (inside one source, or different between sources)
    print("\n== Codes with more than one name")
    n_conflict = 0
    for code in all_codes:
        names = set(c_names.get(code, {})) | set(o_names.get(code, {}))
        names.discard("")
        if len(names) > 1:
            n_conflict += 1
            print(f"  {code}: {sorted(names)}")
    print(f"  total: {n_conflict}")

    # one name under several codes (across both sources)
    print("\n== Names under more than one code")
    by_name = defaultdict(set)
    for code in all_codes:
        for name in list(c_names.get(code, {})) + list(o_names.get(code, {})):
            if name:
                by_name[name.casefold()].add(code)
    n_multi = 0
    for name, codes in sorted(by_name.items()):
        if len(codes) > 1:
            n_multi += 1
            print(f"  {name}: {sorted(codes)}")
    print(f"  total: {n_multi}")

    # full table + CSV
    stamp = datetime.datetime.now().strftime("%Y%m%d%H%M")
    out = Path(path).parent / f"nuts-codes_{stamp}.csv"
    print("\n== All codes: code | level | contracts | organisation entities | name in contracts | name in organisations")
    with open(out, "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(["code", "prefix", "level", "contracts", "org_entities",
                    "org_tax_numbers", "name_contracts", "name_organisations"])
        for code in all_codes:
            cn = " / ".join(sorted(c_names.get(code, {})))
            on = " / ".join(sorted(o_names.get(code, {})))
            c_total = sum(c_names.get(code, {}).values())
            o_total = sum(o_names.get(code, {}).values())
            w.writerow([code, code[:2], level_of(code), c_total, o_total,
                        len(o_nifs.get(code, ())), cn, on])
            print(f"{code} | {level_of(code)} | {c_total} | {o_total} | {cn} | {on}")
    print(f"\nCSV written: {out}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -I scripts/check_nuts.py data/contratos2026.csv.gz")
    main(sys.argv[1])