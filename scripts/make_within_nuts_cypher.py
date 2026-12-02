"""
make_within_nuts_cypher.py  -  step L12-w6 (municipality -> NUTS 3 links)

WHAT IT DOES
- Reads the latest data/municipality-nuts_*.csv (written by
  check_municipality_nuts.py; columns district, municipality, code, contracts,
  share).
- Keeps the rows with share >= 0.20 (the limit chosen on 2026-12-02) and drops
  code PTZZZ (Extra-Regio, not a real NUTS 3 region).
- Applies the approved spelling corrections to district and municipality, so
  the names match the municipality nodes already in Aura.
- Splits the result into parts of at most --max-chars characters of data
  (default 9,000), prints ONE part (default part 1) and saves every part to
  data/within-nuts_<time>_partN.cypher. It does NOT touch Aura.

WHAT THE CYPHER DOES
- For each row it finds the municipality node and the nuts3 node by key and
  creates (municipality)-[:WITHIN]->(nuts3). Direction child -> parent, like
  the existing WITHIN links.
- A row whose nodes are not found is silently skipped, so the returned number
  must equal the number of links the script prints for that part.
- MERGE on the relationship: running a part twice creates nothing new.

KNOWN LIMIT
- The shares in the CSV were computed per spelling found in the file. If a
  municipality appears with two spellings, the corrected rows are merged here
  as a set; their shares are not recomputed.

USAGE (from the repo root)
  python3 -I scripts/make_within_nuts_cypher.py            # prints part 1
  python3 -I scripts/make_within_nuts_cypher.py --part 2   # prints part 2
"""
import argparse
import csv
import glob
import sys
import time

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

MIN_SHARE = 0.20
NOT_A_DISTRICT = {"Distrito não determinado", "Portugal Continental"}
NOT_A_MUNICIPALITY = {"Concelho não determinado"}


def q(text):
    """Quote a text for a Cypher string literal."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, default=1, help="part to print (default 1)")
    ap.add_argument("--max-chars", type=int, default=9000,
                    help="max characters of data per part (default 9000)")
    args = ap.parse_args()

    files = sorted(glob.glob("data/municipality-nuts_*.csv"))
    if not files:
        sys.exit("No data/municipality-nuts_*.csv found. "
                 "Run check_municipality_nuts.py first.")
    path = files[-1]

    triples = set()  # (district, municipality, code), after corrections
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["code"] == "PTZZZ" or float(row["share"]) < MIN_SHARE:
                continue
            district = CORR.get(row["district"], row["district"])
            municipality = CORR.get(row["municipality"], row["municipality"])
            if district in NOT_A_DISTRICT or municipality in NOT_A_MUNICIPALITY:
                continue
            triples.add((district, municipality, row["code"]))

    ordered = sorted(triples)

    # Split into parts so each statement stays a manageable size.
    parts, current, size = [], [], 0
    for d, m, c in ordered:
        item = "[" + q(d) + "," + q(m) + "," + q(c) + "]"
        if current and size + len(item) + 1 > args.max_chars:
            parts.append(current)
            current, size = [], 0
        current.append(item)
        size += len(item) + 1
    if current:
        parts.append(current)

    stamp = time.strftime("%Y%m%d%H%M")
    statements = []
    for i, items in enumerate(parts, start=1):
        cypher = (
            "UNWIND [" + ",".join(items) + "] AS t\n"
            "MATCH (m:Place {placeKey: 'municipality|' + t[0] + '|' + t[1]})\n"
            "MATCH (n:Place {placeKey: 'nuts3|' + t[2]})\n"
            "MERGE (m)-[:WITHIN]->(n)\n"
            "RETURN count(*) AS links"
        )
        statements.append(cypher)
        with open("data/within-nuts_%s_part%d.cypher" % (stamp, i), "w",
                  encoding="utf-8") as fh:
            fh.write(cypher + "\n")

    print("Source:", path)
    print(len(ordered), "links in total (share >= %.2f, PTZZZ excluded)" % MIN_SHARE)
    for i, items in enumerate(parts, start=1):
        print("  part %d: %d links, statement length %d characters"
              % (i, len(items), len(statements[i - 1])))
    print("All parts saved to data/within-nuts_%s_partN.cypher" % stamp)
    if not 1 <= args.part <= len(parts):
        sys.exit("--part must be between 1 and %d" % len(parts))
    print()
    print("PART %d of %d:" % (args.part, len(parts)))
    print(statements[args.part - 1])


if __name__ == "__main__":
    main()
