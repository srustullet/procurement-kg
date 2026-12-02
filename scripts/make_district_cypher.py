"""
make_district_cypher.py  -  step L12-w1 (builds the district write for Aura)

WHAT IT DOES
- Reads the latest data/local-execucao_*.csv (written by check_local.py).
- Keeps the lines whose country is "Portugal" and that have a district.
- Applies the approved spelling corrections.
- Drops the two values that are not districts:
  "Distrito não determinado" and "Portugal Continental".
- Prints ONE Cypher statement (MERGE, so running it twice creates nothing new)
  and saves it to data/districts_<time>.cypher. It does NOT touch Aura:
  you paste the statement into the Aura query window yourself.

NODE CREATED
  (:Place {placeKey: 'district|<name>', kind: 'district', name: '<name>'})
  No 'code' property: districts have no official code in this data.

USAGE (from the repo root)
  python3 -I scripts/make_district_cypher.py
"""
import csv
import glob
import sys
import time

# Approved spelling corrections (wrong spelling -> correct spelling).
# Applied to district and municipality names alike.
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

# Values found in the district position that are not real districts.
NOT_A_DISTRICT = {"Distrito não determinado", "Portugal Continental"}


def main():
    files = sorted(glob.glob("data/local-execucao_*.csv"))
    if not files:
        sys.exit("No data/local-execucao_*.csv found. Run check_local.py first.")
    path = files[-1]

    districts = set()
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            # Only Portuguese places with at least a district piece.
            if row["country"] != "Portugal" or not row["district"]:
                continue
            name = CORR.get(row["district"], row["district"])
            if name in NOT_A_DISTRICT:
                continue
            districts.add(name)

    names = sorted(districts)
    items = ",".join("'" + n.replace("'", "\\'") + "'" for n in names)
    cypher = (
        "UNWIND [" + items + "] AS n\n"
        "MERGE (p:Place {placeKey: 'district|' + n})\n"
        "ON CREATE SET p.kind = 'district', p.name = n\n"
        "RETURN count(p) AS districts"
    )

    out = time.strftime("data/districts_%Y%m%d%H%M.cypher")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(cypher + "\n")

    print("Source:", path)
    print(len(names), "districts; statement length", len(cypher), "characters")
    if len(cypher) > 1000:
        print("WARNING: longer than 1,000 characters")
    print("Saved to", out)
    print()
    print(cypher)


if __name__ == "__main__":
    main()
