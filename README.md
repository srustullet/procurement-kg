# Procurement knowledge graph

Portuguese public contracts (217,517 contracts in 2026) modelled as a knowledge graph in Neo4j: who buys, who wins and what was bought.

Career project · Python + Neo4j Aura Free · built in one day (2026-11-24) as a proof of concept for a knowledge-graph job interview · private

## Why I built it
I wanted to show, with real public data, how I go from a messy spreadsheet to a graph model: first understand every column, say how sure I am, then model.

## What it shows
- Data understanding before modelling: a column profile and a data dictionary with a confidence level for every field (`data/data-dictionary.md`, `docs/column-profile.md`).
- Packed cells (`key=value|key=value`) found, documented and split before loading (`docs/packed-columns.md`, `scripts/inspect_packed.py`).
- Graph schema with constraints for Aura (`scripts/create_schema.py`) and a CSV build for the load (`scripts/build_csvs.py`).
- Honest gaps: the publisher gives no official field definitions, and the dictionary says so.

## Data source
- Dataset: "Contratos Públicos - Portal Base - IMPIC - Contratos de 2012 a 2026" on dados.gov.pt
- Page: https://dados.gov.pt/en/datasets/contratos-publicos-portal-base-impic-contratos-de-2012-a-2026/
- Licence shown on the page: "Outra (Domínio Público)" (public domain)
- Updated every two weeks (per the dataset page)
- One xlsx file per year. This project starts with 2026 (82 MB xlsx, 217,517 contracts, 48 columns, one sheet; the CSV is 369 MB).
- The raw data files are not stored in this repo (git-ignored); only `data/data-dictionary.md` is committed.

## Setup
Python 3 in a virtual environment:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Run order
1. Download the xlsx:

       ./scripts/download.sh

2. Convert to CSV:

       python scripts/xlsx_to_csv.py data/contratos2026.xlsx data/contratos2026.csv

## Repo layout
- `scripts/` download, conversion, profiling, packed-column, schema and CSV build scripts
- `data/data-dictionary.md` the data dictionary (raw data files are git-ignored)
- `docs/` column profile and packed-column report
- The `.py` and `.sh` files at the root are identical copies of `scripts/` (to clean up)

## Known notes
- Several columns (`adjudicante`, `adjudicatarios`, `CPV`, `Lotes`, `EntidadesConvidadas`) pack many fields into one cell as `key=value|key=value`. They must be split before loading.
- The download URL contains a date stamp and may change when the publisher updates the file.

## Status
- [x] Download script
- [x] xlsx to csv script
- [x] Column profile (`docs/column-profile.md`)
- [x] Data dictionary (`data/data-dictionary.md`)
- [x] Aura schema and CSV build (`scripts/create_schema.py`, `scripts/build_csvs.py`)
- [ ] Load spec and data model docs: referenced in commits and in the dictionary (`docs/load-spec.md`), not in the repo yet
- [ ] Sample load into Neo4j Aura Free, with one query screenshot
