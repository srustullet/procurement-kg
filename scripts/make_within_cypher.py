"""
make_within_cypher.py  -  step L12-w4 (builds the municipality -> district links)

WHAT IT DOES
- Reads the latest data/local-execucao_*.csv (written by check_local.py).
- Builds the same (district, municipality) pairs as make_municipality_cypher.py
  (same spelling corrections, same exclusions).
- Prints ONE Cypher statement and saves it to data/within-md_<time>.cypher.
  It does NOT touch Aura: you paste the statement into the Aura query window.

WHAT THE CYPHER DOES
- For each pair it finds the municipality node and the district node by key
  and creates (municipality)-[:WITHIN]->(district).
  Direction child -> parent, the same as the existing WITHIN links
  (nuts3 -> nuts2 -> nuts1 -> country).
- A pair whose nodes are not found is silently skipped, so the returned
  number must equal the number of pairs the script prints.
- MERGE on the relationship: running it twice creates nothing new.

USAGE (from the repo root)
  python3 -I scripts/make_within_cypher.py
"""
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

NOT_A_DISTRICT = {"Distrito não determinado", "Portugal Continental"}
NOT_A_MUNICIPALITY = {"Concelho não determinado"}


def q(text):
    """Quote a text for a Cypher string literal."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    files = sorted(glob.glob("data/local-execucao_*.csv"))
    if not files:
        sys.exit("No data/local-execucao_*.csv found. Run check_local.py first.")
    path = files[-1]

    pairs = set()  # (district, municipality), after corrections
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row["country"] != "Portugal":
                continue
            if not row["district"] or not row["municipality"]:
                continue
            district = CORR.get(row["district"], row["district"])
            municipality = CORR.get(row["municipality"], row["municipality"])
            if district in NOT_A_DISTRICT or municipality in NOT_A_MUNICIPALITY:
                continue
            pairs.add((district, municipality))

    ordered = sorted(pairs)
    items = ",".join("[" + q(d) + "," + q(m) + "]" for d, m in ordered)
    cypher = (
        "UNWIND [" + items + "] AS pr\n"
        "MATCH (m:Place {placeKey: 'municipality|' + pr[0] + '|' + pr[1]})\n"
        "MATCH (d:Place {placeKey: 'district|' + pr[0]})\n"
        "MERGE (m)-[:WITHIN]->(d)\n"
        "RETURN count(*) AS links"
    )

    out = time.strftime("data/within-md_%Y%m%d%H%M.cypher")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(cypher + "\n")

    print("Source:", path)
    print(len(ordered), "pairs; statement length", len(cypher), "characters")
    print("Saved to", out, "(open the file and copy the statement from there)")
    print()
    print(cypher)


if __name__ == "__main__":
    main()
