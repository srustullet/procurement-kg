"""
make_country_cypher.py  -  step L12-w3 (builds the foreign-country write for Aura)

WHAT IT DOES
- Reads the latest data/local-execucao_*.csv (written by check_local.py).
- Collects every country name that is not "Portugal" (first piece of the line),
  after applying the approved spelling corrections
  (Suiça -> Suíça, Timor Leste -> Timor-Leste, República Checa -> Chéquia).
- Prints ONE Cypher statement and saves it to data/countries_<time>.cypher.
  It does NOT touch Aura: you paste the statement into the Aura query window.

WHAT THE CYPHER DOES
- A name that already matches the name of an existing country node
  (kind 'country') is skipped, so the 40 existing country nodes (key
  country|<code>) are not duplicated.
- A name with no match gets a new node:
  (:Place {placeKey: 'country|<name>', kind: 'country', name: '<name>'})
  No 'code' property: the data has no country code for these names.
- MERGE on the key, so running it twice creates nothing new.

USAGE (from the repo root)
  python3 -I scripts/make_country_cypher.py
"""
import csv
import glob
import sys
import time

# Approved spelling corrections for country names only.
CORR = {
    "Suiça": "Suíça",
    "Timor Leste": "Timor-Leste",
    "República Checa": "Chéquia",
}


def q(text):
    """Quote a text for a Cypher string literal."""
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    files = sorted(glob.glob("data/local-execucao_*.csv"))
    if not files:
        sys.exit("No data/local-execucao_*.csv found. Run check_local.py first.")
    path = files[-1]

    names = set()
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            country = row["country"].strip()
            if not country or country == "Portugal":
                continue
            names.add(CORR.get(country, country))

    ordered = sorted(names)
    items = ",".join(q(n) for n in ordered)
    cypher = (
        "UNWIND [" + items + "] AS n\n"
        "WITH n WHERE NOT EXISTS { MATCH (:Place {kind: 'country', name: n}) }\n"
        "MERGE (p:Place {placeKey: 'country|' + n})\n"
        "ON CREATE SET p.kind = 'country', p.name = n\n"
        "RETURN count(p) AS new_countries"
    )

    out = time.strftime("data/countries_%Y%m%d%H%M.cypher")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(cypher + "\n")

    print("Source:", path)
    print(len(ordered), "foreign names; statement length", len(cypher), "characters")
    print("Saved to", out, "(open the file and copy the statement from there)")
    print()
    print(cypher)


if __name__ == "__main__":
    main()
