"""Inspect the 'packed' columns of the contracts CSV.

Several columns store many fields in one cell:
  - one cell can hold SEVERAL entities, one per line (newline between them)
  - inside one entity, fields are separated by |  and look like key=value
  - the column 'concorrentes' is different: each line is  TAXNUMBER-Company name

This script answers, for the whole file:
  1. How many entities does a cell hold (0, 1, 2...)?          -> one-to-many or many-to-many?
  2. Which keys appear inside each packed column?              -> which properties exist
  3. How many distinct tax numbers are buyers / suppliers / bidders / invited?
  4. Do the same tax numbers appear in several roles?          -> one Organisation node or several?
  5. Does one tax number have several different names?         -> is the tax number a safe key?

Usage:
    python scripts/inspect_packed.py data/contratos2026.csv.gz
    python scripts/inspect_packed.py data/contratos2026.csv.gz --max-rows 5000
    python scripts/inspect_packed.py data/contratos2026.csv.gz --out docs/packed-columns.md
"""
import argparse
import csv
import gzip
import sys
from collections import Counter, defaultdict

csv.field_size_limit(10_000_000)

KV_COLUMNS = ["adjudicante", "adjudicatarios", "CPV", "Lotes", "EntidadesConvidadas"]  # key=value|key=value
NIF_NAME_COLUMN = "concorrentes"                                                      # 123456789-Company name
ALL_COLUMNS = KV_COLUMNS + [NIF_NAME_COLUMN]


def open_text(path):
    """Open a plain .csv or a compressed .csv.gz as text."""
    if path.endswith(".gz"):
        return gzip.open(path, "rt", newline="", encoding="utf-8")
    return open(path, newline="", encoding="utf-8")


def split_entities(cell):
    """A cell can hold several entities, one per line. Returns a list of non-empty lines."""
    return [line for line in cell.split("\n") if line.strip()]


def parse_fields(entity):
    """'a=1|b=2' -> {'a': '1', 'b': '2'}. Splits on the FIRST '=' of each part only."""
    out = {}
    for part in entity.split("|"):
        key, sep, value = part.partition("=")
        if sep:
            out[key] = value
    return out


def parse_nif_name(entity):
    """'502407697-Hewlett-Packard Portugal, s.A.' -> ('502407697', 'Hewlett-Packard Portugal, s.A.').
    Splits on the FIRST hyphen only, because company names can contain hyphens.
    Returns None as tax number if the part before the hyphen is not 9 digits."""
    nif, _, name = entity.partition("-")
    nif = nif.strip()
    return (nif if nif.isdigit() and len(nif) == 9 else None), name.strip()


def analyse(path, max_rows):
    with open_text(path) as f:
        reader = csv.reader(f)
        header = next(reader)
        pos = {name: i for i, name in enumerate(header)}
        for col in ALL_COLUMNS:
            if col not in pos:
                sys.exit(f"Column {col} not found in the file")

        per_cell = {c: Counter() for c in ALL_COLUMNS}      # how many entities per cell
        entity_count = Counter()                            # total entities per column
        keys_seen = {c: Counter() for c in KV_COLUMNS}      # key names inside entities
        nifs = {k: set() for k in ("buyers", "suppliers", "bidders", "invited")}
        names = {"buyers": defaultdict(set), "suppliers": defaultdict(set)}
        missing_nif = Counter()
        principal_per_cell = Counter()                      # CPV entries marked Principal per contract
        cpv_ids = set()
        rows = 0

        for row in reader:
            row += [""] * (len(header) - len(row))
            for col in ALL_COLUMNS:
                ents = split_entities(row[pos[col]])
                per_cell[col][min(len(ents), 5)] += 1       # 5 means "5 or more"
                entity_count[col] += len(ents)

            for col in KV_COLUMNS:
                for ent in split_entities(row[pos[col]]):
                    fields = parse_fields(ent)
                    keys_seen[col].update(fields.keys())
                    if col in ("adjudicante", "adjudicatarios"):
                        role = "buyers" if col == "adjudicante" else "suppliers"
                        nif = fields.get("nifEntContrato", "")
                        if nif and nif != "-":     # "-" is a placeholder (foreign companies, individuals), not a real key
                            nifs[role].add(nif)
                            names[role][nif].add(fields.get("descEntContrato", ""))
                        else:
                            missing_nif[role] += 1
                    elif col == "EntidadesConvidadas":
                        nif = fields.get("NIPCEntidade", "")
                        if nif and nif != "-":
                            nifs["invited"].add(nif)
                        else:
                            missing_nif["invited"] += 1
                    elif col == "CPV" and fields.get("cpvID"):
                        cpv_ids.add(fields["cpvID"])

            principal = sum(1 for ent in split_entities(row[pos["CPV"]]) if parse_fields(ent).get("CPVObjeto") == "Principal")
            principal_per_cell[min(principal, 3)] += 1

            for ent in split_entities(row[pos[NIF_NAME_COLUMN]]):
                nif, _ = parse_nif_name(ent)
                if nif:
                    nifs["bidders"].add(nif)
                else:
                    missing_nif["bidders"] += 1

            rows += 1
            if rows % 50_000 == 0:
                print(f"  {rows} rows read...", file=sys.stderr)
            if max_rows and rows >= max_rows:
                break
    return rows, per_cell, entity_count, keys_seen, nifs, names, missing_nif, principal_per_cell, cpv_ids


def short(text, n=60):
    return text.replace("\n", " ").replace("|", "¦")[:n]


def build_report(path, result):
    rows, per_cell, entity_count, keys_seen, nifs, names, missing_nif, principal_per_cell, cpv_ids = result
    L = [f"# Packed columns: {path}", "", f"Rows read: {rows}", "",
         "## 1. Entities per cell (how many items one contract holds)",
         "", "| Column | 0 (empty) | 1 | 2 | 3 | 4 | 5 or more | Total entities |", "|---|---|---|---|---|---|---|---|"]
    for col in ALL_COLUMNS:
        c = per_cell[col]
        L.append(f"| {col} | " + " | ".join(str(c[i]) for i in range(6)) + f" | {entity_count[col]} |")

    L += ["", "## 2. Keys found inside each packed column (share of entities that have the key)", ""]
    for col in KV_COLUMNS:
        total = entity_count[col] or 1
        items = ", ".join(f"`{k}` {100 * n / total:.0f}%" for k, n in keys_seen[col].most_common())
        L.append(f"- **{col}**: {items}")

    L += ["", "## 3. Distinct tax numbers per role", "", "| Role | Distinct tax numbers | Entities without a usable tax number |", "|---|---|---|"]
    for role in ("buyers", "suppliers", "bidders", "invited"):
        L.append(f"| {role} | {len(nifs[role])} | {missing_nif[role]} |")

    L += ["", "## 4. Overlap between roles (same tax number in several roles?)", "", "| Pair | Shared tax numbers |", "|---|---|"]
    pairs = [("buyers", "suppliers"), ("suppliers", "bidders"), ("suppliers", "invited"), ("bidders", "invited")]
    for a, b in pairs:
        L.append(f"| {a} and {b} | {len(nifs[a] & nifs[b])} |")
    union = set().union(*nifs.values())
    L.append(f"| all four roles together (Organisation node estimate) | {len(union)} |")

    L += ["", "## 5. Tax numbers with more than one name (is the tax number a safe key?)", ""]
    for role in ("buyers", "suppliers"):
        multi = {n: v for n, v in names[role].items() if len(v) > 1}
        L.append(f"- **{role}**: {len(multi)} of {len(names[role])} tax numbers have 2 or more names")
        for n, v in list(multi.items())[:3]:
            L.append(f"  - {n}: " + " / ".join(short(x, 50) for x in sorted(v)))

    L += ["", "## 6. CPV", "", f"- Distinct cpvID codes: {len(cpv_ids)}",
          "- Contracts by number of CPV entries marked `Principal` (3 = 3 or more): " + ", ".join(f"{k}: {principal_per_cell[k]}" for k in sorted(principal_per_cell))]
    return "\n".join(L) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv_path")
    parser.add_argument("--max-rows", type=int, default=0, help="stop after N rows (0 = all)")
    parser.add_argument("--out", help="also write the report to this markdown file")
    args = parser.parse_args()
    report = build_report(args.csv_path, analyse(args.csv_path, args.max_rows))
    print(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"Report written to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
