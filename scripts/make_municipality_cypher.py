"""
make_municipality_cypher.py  -  step L12-w2 (builds the municipality write for Aura)

WHAT IT DOES
- Reads the latest data/local-execucao_*.csv (written by check_local.py).
- Keeps the lines whose country is "Portugal" and that have a district AND a
  municipality (3-piece lines).
- Applies the approved spelling corrections to district and municipality.
- Drops "Distrito não determinado", "Portugal Continental" (not districts) and
  "Concelho não determinado" (not a municipality).
- Prints ONE Cypher statement (MERGE: running it twice creates nothing new)
  and saves it to data/municipalities_<time>.cypher. It does NOT touch Aura:
  you paste the statement into the Aura query window yourself.

NODE CREATED
  (:Place {placeKey: 'municipality|<district>|<name>',
           kind: 'municipality', name: '<name>'})
  The district is part of the key, so two municipalities with the same name
  in different districts stay separate.

USAGE (from the repo root)
  python3 -I scripts/make_municipality_cypher.py
"""
import csv
import glob
import sys
import time

# Approved spelling corrections (wrong spelling -> correct spelling).
# Same table as make_district_cypher.py.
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

# Values that are not real districts / municipalities.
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
        "MERGE (p:Place {placeKey: 'municipality|' + pr[0] + '|' + pr[1]})\n"
        "ON CREATE SET p.kind = 'municipality', p.name = pr[1]\n"
        "RETURN count(p) AS municipalities"
    )

    out = time.strftime("data/municipalities_%Y%m%d%H%M.cypher")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(cypher + "\n")

    print("Source:", path)
    print(len(ordered), "municipalities;",
          len({d for d, _ in ordered}), "districts;",
          "statement length", len(cypher), "characters")
    print("Saved to", out, "(open the file and copy the statement from there)")
    print()
    print(cypher)


if __name__ == "__main__":
    main()
