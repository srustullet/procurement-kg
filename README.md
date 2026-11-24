# Procurement knowledge graph

Goal: understand a public Portuguese procurement dataset and model it as a knowledge graph in Neo4j (Aura Free).

## Data source
- Dataset: "Contratos Públicos - Portal Base - IMPIC - Contratos de 2012 a 2026" on dados.gov.pt
- Page: https://dados.gov.pt/en/datasets/contratos-publicos-portal-base-impic-contratos-de-2012-a-2026/
- Licence shown on the page: "Outra (Domínio Público)" (public domain)
- Updated every two weeks (per the dataset page)
- One xlsx file per year. This project starts with 2026 (82 MB xlsx, 217,517 contracts, 48 columns, one sheet; the CSV is 369 MB).
- The raw data is not stored in this repo (`data/` is git-ignored).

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
- `scripts/` download and conversion scripts
- `data/` downloaded and converted files (not committed)
- `docs/` data dictionary and data model (to be added)

## Known notes
- Several columns (`adjudicante`, `adjudicatarios`, `CPV`, `Lotes`) pack many fields into one cell as `key=value|key=value`. They must be split before loading.
- The download URL contains a date stamp and may change when the publisher updates the file.

## Status
- [x] Download script
- [x] xlsx to csv script
- [ ] Column profile
- [ ] Data dictionary (docs/data-dictionary.md)
- [ ] Graph model (docs/data-model.md)
- [ ] Sample load into Neo4j Aura Free
