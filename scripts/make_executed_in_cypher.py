"""
make_executed_in_cypher.py  -  step L12-w7 (Contract -[:EXECUTED_IN]-> Place from LocalExecucao)

WHAT IT DOES
- Reads the ORIGINAL file (csv.gz) and keeps only the contracts whose id is in
  the ids file (the ~1,111 contracts loaded in Aura).
- Splits each LocalExecucao cell on real line breaks (one place per line) and
  turns every line into ONE target place:
    "Portugal"                          -> country Portugal
    "Portugal, <district>"              -> district node
    "Portugal, <district>, <municip.>"  -> municipality node
    "Portugal, Portugal Continental"    -> nuts1 PT1   (key nuts1|PT1)
    "Portugal, Distrito não determinado[, ...]" -> country Portugal only
    "Portugal, <district>, Concelho não determinado" -> district node
    "<other country>[, ...]"            -> country node of that name (the
                                           pieces after the country are ignored)
  Approved spelling corrections are applied first.
- Each (contract, target) pair is counted once, even if a line is repeated.
- Prints a summary and ONE part (default 1) of the Cypher; all parts are saved
  to data/executed-in_<time>_partN.cypher. It does NOT touch Aura.
- The 1,058 old EXECUTED_IN links (Contract -> nuts3, from the NUTs column) are
  left untouched (decision "keep both", 2026-12-02).

WHAT THE CYPHER DOES
- Rows are grouped by target: [type, target, [contract ids]].
  type 'key'     -> the Place with that placeKey (district, municipality, nuts1)
  type 'country' -> the Place of kind country with that name
- Contracts are matched with toString(idcontrato), so it works whether the id is
  stored as a number or as text in Aura.
- MERGE on the relationship: running a part twice creates nothing new.
- A target or contract not found is silently skipped, so the returned number
  must equal the links the script prints for that part.

ASSUMPTIONS (unverified): the ids file has the contract id in its FIRST column
(an 'idcontrato' header row is skipped if present); the source file is UTF-8
with the columns idcontrato and LocalExecucao.

USAGE (from the repo root)
  python3 -I scripts/make_executed_in_cypher.py data/contratos2026.csv.gz data/ids_graph.csv
  python3 -I scripts/make_executed_in_cypher.py data/contratos2026.csv.gz data/ids_graph.csv --part 2
"""
import argparse
import csv
import gzip
import sys
import time
from collections import Counter, defaultdict

csv.field_size_limit(sys.maxsize)

# Approved spelling corrections (same table as make_municipality_cypher.py).
CORR = {
    "Braganca": "Bragança",
    "Suiça": "Suíça",
    "Timor Leste": "Timor-Leste",
    "Oliveira de Azemeis": "Oliveira de Azeméis",
    "Almodovar": "Almodôvar",
    "Alfandega da Fé": "Alfândega da Fé",
    "Freixo Espada a Cinta": "Freixo de Espada à Cinta",
    "Vila Real Sto Antonio": "Vila Real de Santo António",
    "Fig. Castelo Rodrigo": "Figueira de Castelo Rodrigo",
    "Vila Nova de Foz Coa": "Vila Nova de Foz Côa",
    "Castanheira de Pera": "Castanheira de Pêra",
    "Angra do Heroismo": "Angra do Heroísmo",
    "Constancia": "Constância",
    "Ferreira do Zezere": "Ferreira do Zêzere",
    "Grandola": "Grândola",
    "Sta Marta de Penaguião": "Santa Marta de Penaguião",
    "Pedrogão Grande": "Pedrógão Grande",
    "República Checa": "Chéquia",
}

NO_DISTRICT = "Distrito não determinado"
NO_MUNICIPALITY = "Concelho não determinado"
CONTINENT = "Portugal Continental"
IDS_PER_ROW = 400   # a target with more contracts is split in several rows


def q(text):
    """Quote a text for a Cypher string literal."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def target_of(line):
    """Return (type, target) for one LocalExecucao line."""
    pieces = [p.strip() for p in line.split(", ")]
    country = CORR.get(pieces[0], pieces[0])
    if country != "Portugal":
        return ("country", country)
    if len(pieces) == 1:
        return ("country", "Portugal")
    district = CORR.get(pieces[1], pieces[1])
    if district == CONTINENT:
        return ("key", "nuts1|PT1")
    if district == NO_DISTRICT:
        return ("country", "Portugal")
    if len(pieces) == 2:
        return ("key", "district|" + district)
    municipality = CORR.get(pieces[2], pieces[2])
    if municipality == NO_MUNICIPALITY:
        return ("key", "district|" + district)
    return ("key", "municipality|" + district + "|" + municipality)


def read_ids(path):
    ids = set()
    with open(path, encoding="utf-8", newline="") as fh:
        for i, row in enumerate(csv.reader(fh)):
            if not row:
                continue
            value = row[0].strip()
            if i == 0 and value.lower() == "idcontrato":
                continue
            if value:
                ids.add(value)
    return ids


def id_literal(value):
    """Digits stay numbers (shorter); anything else is quoted."""
    return value if value.isdigit() else q(value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="original csv.gz")
    ap.add_argument("idfile", help="ids of the contracts loaded in Aura")
    ap.add_argument("--part", type=int, default=1, help="part to print (default 1)")
    ap.add_argument("--max-chars", type=int, default=9000,
                    help="max characters of data per part (default 9000)")
    args = ap.parse_args()

    ids = read_ids(args.idfile)
    print("Ids loaded from", args.idfile, ":", len(ids),
          "(Aura has 1,111 contracts); first 3:", sorted(ids)[:3])

    by_target = defaultdict(set)   # (type, target) -> contract ids
    seen = set()                   # contracts of the ids file found in the source
    no_place = 0
    with gzip.open(args.source, "rt", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            cid = (row.get("idcontrato") or "").strip()
            if cid not in ids:
                continue
            seen.add(cid)
            cell = (row.get("LocalExecucao") or "").strip()
            lines = [ln.strip() for ln in cell.splitlines() if ln.strip()]
            if not lines:
                no_place += 1
                continue
            for ln in set(lines):
                by_target[target_of(ln)].add(cid)

    print("Contracts of the ids file found in the source:", len(seen),
          "| without any place:", no_place)

    total = sum(len(v) for v in by_target.values())
    per_type = Counter()
    for (typ, target), cids in by_target.items():
        kind = "country" if typ == "country" else target.split("|")[0]
        per_type[kind] += len(cids)
    print("Links in total:", total, "| by target kind:", dict(sorted(per_type.items())))

    # Build the rows (split big targets), then pack them into parts.
    rows = []   # (text of the row, number of links in the row)
    for (typ, target), cids in sorted(by_target.items()):
        ordered = sorted(cids, key=lambda s: (len(s), s))
        for i in range(0, len(ordered), IDS_PER_ROW):
            chunk = ordered[i:i + IDS_PER_ROW]
            text = ("[" + q(typ) + "," + q(target) + ",["
                    + ",".join(id_literal(c) for c in chunk) + "]]")
            rows.append((text, len(chunk)))

    parts, current, size, links = [], [], 0, 0
    for text, n in rows:
        if current and size + len(text) + 1 > args.max_chars:
            parts.append((current, links))
            current, size, links = [], 0, 0
        current.append(text)
        size += len(text) + 1
        links += n
    if current:
        parts.append((current, links))

    stamp = time.strftime("%Y%m%d%H%M")
    statements = []
    for i, (items, n) in enumerate(parts, start=1):
        cypher = (
            "UNWIND [" + ",".join(items) + "] AS r\n"
            "MATCH (p:Place) WHERE (r[0] = 'key' AND p.placeKey = r[1]) "
            "OR (r[0] = 'country' AND p.kind = 'country' AND p.name = r[1])\n"
            "UNWIND r[2] AS id\n"
            "MATCH (c:Contract) WHERE toString(c.idcontrato) = toString(id)\n"
            "MERGE (c)-[:EXECUTED_IN]->(p)\n"
            "RETURN count(*) AS links"
        )
        statements.append(cypher)
        with open("data/executed-in_%s_part%d.cypher" % (stamp, i), "w",
                  encoding="utf-8") as fh:
            fh.write(cypher + "\n")
        print("  part %d: %d links, statement length %d characters"
              % (i, n, len(cypher)))
    print("All parts saved to data/executed-in_%s_partN.cypher" % stamp)

    if not parts:
        sys.exit("Nothing to write.")
    if not 1 <= args.part <= len(parts):
        sys.exit("--part must be between 1 and %d" % len(parts))
    print()
    print("PART %d of %d:" % (args.part, len(parts)))
    print(statements[args.part - 1])


if __name__ == "__main__":
    main()
