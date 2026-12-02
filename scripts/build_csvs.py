#!/usr/bin/env python3
"""
build_csvs.py  (merged version: practice script + full-model script)

Purpose
-------
Read contract rows (the real file data/contratos2026.csv.gz, or a sample .csv) and
write the node and relationship CSV files that Neo4j Aura Data Importer loads:
8 node files + 10 relationship files (see load-spec).

Which rows
----------
  default     3 real contracts that TOGETHER cover as many columns as possible
              (greedy cover). No cell is copied between rows: a column that none of
              the rows fills stays empty.
  --rows N    N rows instead of 3
  --idcontrato 12111348,12026866   name the contracts yourself
  --idfile data/ids_graph.csv      read the contract ids from a file, one per line
                                   (used to complete the contracts already in Neo4j)
  --all       use EVERY row of the input (for a small sample file, e.g. the
              46-procedure practice sample data/sample-46_202611241231.csv)

Usage (repo root, venv active; standard library only, no pandas needed)
-----------------------------------------------------------------------
    python scripts/build_csvs.py
    python scripts/build_csvs.py --rows 5
    python scripts/build_csvs.py --input data/sample-46_202611241231.csv --all

Output: data/import_<YYYYMMDDHHmm>/ (data/ is ignored by git: raw data stays out of
git). File names inside the folder are stable, because the Importer model refers to them.

Rules kept from the practice script
-----------------------------------
* Packed cells: entities separated by a NEW LINE; fields inside one entity as
  key=value separated by "|". A line that does not start with "key=" continues the
  previous line. A "|" inside a value is kept (only "|key=" splits).
* Everything is written as text; types (numbers, dates) are set in the importer.
  Dates are written as ISO yyyy-mm-dd (input may be ISO or d/m/yyyy).
* New lines inside text fields become one space (one CSV row per record).
* Contract.saving = precoBaseProcedimento - precoContratual, only when both are plain
  numbers, otherwise empty. A calculation, not a field in the source.
* Node files have one row per key. If two rows disagree on a field, the first value is
  kept and the disagreement is counted and printed (this answers "are Procedure
  properties constant per procedure?" on real data).

New in the full model
---------------------
* Organisation key = tax number, or "NOID-" + normalised name (lowercase, no accents or
  punctuation, spaces collapsed). Replaces the practice rule "NOTAX-" + sha1(NAME).
* Extra relationships: BID_ON (concorrentes), INVITED_TO (EntidadesConvidadas),
  PUBLISHED_IN (announcement), UNDER (framework agreement), HAS_CPV {valor, cpvObjeto}.
* Lotes lines are AWARD CRITERIA: Lot (idprocedimento|numLot) -> AwardCriterion.
* award_criteria.csv also carries idprocedimento and numLot as separate columns (the parts of
  criterionKey), so they can be separate properties on the node.

Type nodes (HAS_TYPE)
---------------------
* ONE generic node file, types.csv: typeKey = kind|value, kind = the ORIGINAL column name
  (e.g. tipoprocedimento), value = the original text. The kind is part of the key because the
  same text can exist in two columns (e.g. "Outros" in tipoContrato and in
  criterioAdjudicacaoTipoFator).
* Seven kinds (see TYPE_KINDS): tipoprocedimento (Procedure), tipoContrato / tipoFimContrato /
  TipoMEC (Contract), TipoAnuncio (Announcement), tipoEntidade (Organisation),
  criterioAdjudicacaoTipoFator (AwardCriterion). criterioAdjudicacaoTipo stays a property.
* An empty value creates NO Type node and NO link.
* tipoContrato is the only multi-value column: one cell can hold 2-3 values separated by a
  NEW LINE. The cell is split BEFORE clean() (clean() would turn the new line into a space and
  merge the values), so a contract gets one HAS_TYPE link per value. The Contract property
  tipoContrato keeps the whole text (cleaned), as before.
* Five relationship files, one per start node: rel_procedure_has_type.csv,
  rel_contract_has_type.csv, rel_announcement_has_type.csv, rel_organisation_has_type.csv,
  rel_criterion_has_type.csv. For Procedure, Announcement, Organisation and AwardCriterion the
  link is built from the finished node rows, so it always equals the node property (first
  value wins, as for the property).

Place nodes (EXECUTED_IN, LOCATED_IN, WITHIN)
---------------------------------------------
* ONE generic node file, places.csv: placeKey = kind|code, kind (country, nuts1, nuts2, nuts3,
  district, municipality), code, name. Same rules as the Cypher that was run in Aura (todo L5-L9).
* The countries (all 40 of the table), the nuts1 and the nuts2 nodes (names that are not in the
  contract file) come from a REFERENCE FILE, --places-ref (default data/places_ref.csv, columns
  placeKey,kind,code,name,nutsPrefix), exported from Aura. nuts3 nodes come from the data.
* rel_executed_in.csv: Contract -> nuts3, from Contract.NUTs. The cell holds several blocks
  "CODE - Name" separated by a space (often repeated): split on " - ", code = last 5 characters of
  each piece before the last. One link per DISTINCT code per contract.
* rel_located_in.csv: Organisation -> Place. From NUTsCod: level by code length (2 country, 3
  nuts1, 4 nuts2, 5 nuts3; the country code "PT" goes to country PRT through nutsPrefix).
  From codPais: country|codPais. If codPais is empty, Pais (a name) is matched to the country name.
* rel_within.csv: Place -> parent Place. nuts3 -> nuts2 by left(code,4) if it exists, else nuts1 by
  left(code,3), else the country by left(code,2) = nutsPrefix; nuts2 -> nuts1 by left(code,3);
  nuts1 -> country by left(code,2).
* nuts3 name: the contract-side name wins, then the organisation-side name (a backslash before the slash is removed).
* Administrative places from Contract.LocalExecucao (kinds district, municipality, and foreign
  countries without a code), same rules as the make_*_cypher.py scripts that wrote Aura (todo L12).
  The NODES and the municipality links are computed from EVERY row of the input file (as in
  Aura); EXECUTED_IN uses only the chosen contracts, one link per distinct target, and is ADDED
  to the NUTs links. WITHIN: district -> country Portugal, municipality -> district, and
  municipality -> nuts3 when the share of contracts is >= 0.20 (PTZZZ excluded).
* The extra property nutsPrefix on country nodes in Aura is not written to places.csv (it was
  only a helper for the WITHIN step).

FIELD NAMES THAT HAD PROBLEMS (old name in the importer / practice script -> name used now)
------------------------------------------------------------------------------------------
  Announcement  idAnuncio -> IDAnuncio, tipoAnuncio -> TipoAnuncio (the importer lowercased the first letter)
  Contract      idContrato -> idcontrato; importer camelCase names -> original columns:
                contratEcologico -> ContratEcologico, critMateriais -> CritMateriais,
                localExecucao -> LocalExecucao, nuts -> NUTs,
                precoTotalEfetivo -> PrecoTotalEfetivo;
                English names -> original: basePrice -> precoBaseProcedimento (now on Procedure),
                price -> precoContratual, contractType -> tipoContrato, object -> objectoContrato,
                publicationDate -> dataPublicacao, signedDate -> dataCelebracaoContrato
                dropped: ano (Ano), ocorrencias (Ocorrencias): constant columns
  Procedure     label SourcingEvent -> Procedure; idProcedimento -> idprocedimento; type -> tipoprocedimento;
                procedimentoCentralizado moves here as ProcedimentoCentralizado
  CPV           cpvId -> cpvID; description -> cpvdescricao
  Organisation  id -> key (now a STRING, not an integer); taxNumber -> nif; country -> codPais;
                nutsCode -> NUTsCod; nutsDesc -> NUTsDesc
  FrameworkAgreement  description -> DescrAcordoQuadro
  Relationships orgId -> key; pme -> PME; cpvObjeto kept as original CPVObjeto text (derived principal removed); cpvValue -> valor;
                ANNOUNCED_IN -> PUBLISHED_IN; SUPPLIED_BY -> AWARDED_TO; UNDER_FRAMEWORK -> UNDER
  Files         contract.csv -> contracts.csv, sourcing_event.csv -> procedures.csv,
                organisation.csv -> organisations.csv, rel_announced_in -> rel_published_in,
                rel_supplied_by -> rel_awarded_to, rel_under_framework -> rel_under
"""

import argparse
import csv
import glob
import gzip
import os
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime

csv.field_size_limit(sys.maxsize)  # some cells (lots, bidders) are very long

# ---------------------------------------------------------------- configuration
CONTRACT_COLS = [
    "objectoContrato", "descContrato", "tipoContrato", "dataPublicacao",
    "dataCelebracaoContrato", "dataFechoContrato", "precoContratual",
    "PrecoTotalEfetivo", "prazoExecucao", "LocalExecucao", "NUTs", "fundamentacao",
    "fundamentAjusteDireto", "regime", "justifNReducEscrContrato", "tipoFimContrato",
    "CritMateriais", "ContratEcologico", "compraConjunta", "TipoMEC",
    "CausasAlteraPrazo", "CausasAlteraPreco", "estadoContrato", "Observacoes",
    "ultActuliza",
]  # plus the derived properties lotesTruncated (from Info) and saving
PROCEDURE_COLS = [
    "tipoprocedimento", "ProcedimentoCentralizado", "precoBaseProcedimento",
    "precoEstimadoProc", "dataDecisaoAdjudicacao", "linkPecasProc",
]
DATE_COLS = {"dataPublicacao", "dataCelebracaoContrato", "dataFechoContrato",
             "ultActuliza", "dataDecisaoAdjudicacao"}
ORG_COLS = ["nif", "name", "codPais", "NUTsCod", "NUTsDesc", "tipoEntidade",
            "atividadeEntidade", "AliasPais", "Pais"]
CRITERION_COLS = ["criterioLote", "criterioAdjudicacaoPonderacao",
                  "criterioAdjudicacaoTipo", "criterioAdjudicacaoTipoFator",
                  "criterioAdjudicacaoFator"]
OTHER_NEEDED = [
    "idcontrato", "idprocedimento", "adjudicante", "adjudicatarios", "CPV",
    "concorrentes", "EntidadesConvidadas", "Lotes", "Info", "IDAnuncio", "nAnuncio",
    "TipoAnuncio", "idINCM", "numAcordoQuadro", "DescrAcordoQuadro",
]

# Output files: name -> header (the order of the columns in each CSV)
FILES = {
    "contracts.csv": ["idcontrato"] + CONTRACT_COLS + ["lotesTruncated", "saving"],
    "procedures.csv": ["idprocedimento"] + PROCEDURE_COLS,
    "organisations.csv": ["key"] + ORG_COLS,
    "cpv.csv": ["cpvID", "cpvdescricao"],
    "announcements.csv": ["IDAnuncio", "nAnuncio", "TipoAnuncio", "idINCM"],
    "framework_agreements.csv": ["numAcordoQuadro", "DescrAcordoQuadro"],
    "lots.csv": ["lotKey", "numLot", "designacaoLote", "NumPropostas"],
    # criterionKey = idprocedimento|numLot|criterioLote (or #position). The first two parts are
    # ALSO written as their own columns, so the Importer can store them as separate properties
    # (the key itself must be typed String in the Importer, never string[]).
    "award_criteria.csv": ["criterionKey", "idprocedimento", "numLot"] + CRITERION_COLS,
    "rel_part_of.csv": ["idcontrato", "idprocedimento"],
    "rel_bought_by.csv": ["idcontrato", "key"],
    "rel_awarded_to.csv": ["idcontrato", "key", "PME"],
    "rel_has_cpv.csv": ["idcontrato", "cpvID", "valor", "cpvObjeto"],
    "rel_bid_on.csv": ["key", "idprocedimento"],
    "rel_invited_to.csv": ["key", "idprocedimento"],
    "rel_published_in.csv": ["idcontrato", "IDAnuncio"],
    "rel_under.csv": ["idcontrato", "numAcordoQuadro"],
    "rel_has_lot.csv": ["idprocedimento", "lotKey"],
    "rel_has_criterion.csv": ["lotKey", "criterionKey"],
    # Generic Type node + HAS_TYPE relationships (see the docstring)
    "types.csv": ["typeKey", "kind", "value"],
    "rel_procedure_has_type.csv": ["idprocedimento", "typeKey"],
    "rel_contract_has_type.csv": ["idcontrato", "typeKey"],
    "rel_announcement_has_type.csv": ["IDAnuncio", "typeKey"],
    "rel_organisation_has_type.csv": ["key", "typeKey"],
    "rel_criterion_has_type.csv": ["criterionKey", "typeKey"],
    # Place nodes + EXECUTED_IN / LOCATED_IN / WITHIN relationships (see the docstring)
    "places.csv": ["placeKey", "kind", "code", "name"],
    "rel_executed_in.csv": ["idcontrato", "placeKey"],
    "rel_located_in.csv": ["key", "placeKey"],
    "rel_within.csv": ["childKey", "parentKey"],
}

# Contract columns that become Type nodes. tipoContrato is the only one whose cell can hold
# several values (separated by a new line).
CONTRACT_TYPE_KINDS = ["tipoContrato", "tipoFimContrato", "TipoMEC"]
MULTI_VALUE_KINDS = {"tipoContrato"}
# Nodes whose type comes from a finished node row:
# (node file, kind = column in that file, id column in that file, relationship file)
NODE_TYPE_SOURCES = [
    ("procedures.csv", "tipoprocedimento", "idprocedimento", "rel_procedure_has_type.csv"),
    ("announcements.csv", "TipoAnuncio", "IDAnuncio", "rel_announcement_has_type.csv"),
    ("organisations.csv", "tipoEntidade", "key", "rel_organisation_has_type.csv"),
    ("award_criteria.csv", "criterioAdjudicacaoTipoFator", "criterionKey", "rel_criterion_has_type.csv"),
]
TYPE_REL_FILES = ["rel_contract_has_type.csv"] + [source[3] for source in NODE_TYPE_SOURCES]

KEY_START = re.compile(r"^[A-Za-z]+=")          # a line that begins a new entity
FIELD_SPLIT = re.compile(r"\|(?=[A-Za-z]+=)")   # "|" followed by "key="


# ---------------------------------------------------------------- small helpers
def open_input(path):
    """Open a .csv or a .csv.gz as text."""
    if path.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", newline="")
    return open(path, "r", encoding="utf-8", newline="")


def clean(value):
    """Collapse any whitespace (new lines, tabs) to one space: keeps each CSV row on one line."""
    return re.sub(r"\s+", " ", value or "").strip()


def split_values(value):
    """Split a multi-value cell on its NEW LINES, clean each part, drop empty parts and
    repeated parts. Must run on the RAW cell: clean() would merge the lines into one text."""
    parts = (clean(part) for part in (value or "").split("\n"))
    return list(dict.fromkeys(part for part in parts if part))


def iso_date(value):
    """Return yyyy-mm-dd from an ISO date or from d/m/yyyy; anything else is returned as is."""
    value = clean(value)
    if re.match(r"^\d{4}-\d{2}-\d{2}", value):
        return value[:10]
    match = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if match:
        day, month, year = match.groups()
        return f"{year}-{int(month):02d}-{int(day):02d}"
    return value


def to_number(text):
    """Float or None (used for the derived saving)."""
    try:
        return float(clean(text))
    except ValueError:
        return None


def normalise_name(name):
    """Lowercase, remove accents and punctuation, collapse spaces (used for placeholder keys)."""
    text = unicodedata.normalize("NFKD", name)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def org_key(tax, name):
    """(key, nif): tax number when usable, else ('NOID-' + normalised name, '')."""
    tax = clean(tax)
    if tax not in ("", "-"):
        return tax, tax
    return "NOID-" + (normalise_name(name) or "unknown"), ""


def parse_entities(cell):
    """Split a packed key=value cell into a list of dicts (one per entity)."""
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


def parse_bidders(cell):
    """concorrentes: one bidder per line, 'taxnumber-name'. Returns (tax, name) pairs."""
    bidders = []
    for raw in (cell or "").split("\n"):
        raw = raw.strip()
        if not raw:
            continue
        match = re.match(r"^(\d{5,})-(.*)$", raw)
        if match:
            bidders.append((match.group(1), clean(match.group(2))))
        elif raw.startswith("-"):
            bidders.append(("", clean(raw[1:])))
        else:
            bidders.append(("", clean(raw)))     # no usable tax number
    return bidders


# ---------------------------------------------------------------- places
NUTS_CODE = re.compile(r"^[A-Z]{2}[A-Z0-9]{3}$")      # a NUTS 3 code: 5 characters
PLACE_LEVELS = {2: "country", 3: "nuts1", 4: "nuts2", 5: "nuts3"}   # level by code length


def parse_nuts_blocks(cell):
    """Contract.NUTs -> ([(code, name), ...], number_of_bad_codes).
    The cell is "CODE - Name CODE - Name ...": split on " - "; the code of block i is the last 5
    characters of piece i; the name of block i is piece i+1 without its last 5 characters (the next
    code), except for the last piece, which is only a name. Same parsing as the Aura check L5-proof."""
    pieces = clean(cell).split(" - ")
    blocks, bad = [], 0
    for i in range(len(pieces) - 1):
        code = pieces[i][-5:]
        name = pieces[i + 1] if i + 1 == len(pieces) - 1 else pieces[i + 1][:-5]
        if NUTS_CODE.match(code):
            blocks.append((code, name.strip()))
        else:
            bad += 1
    return blocks, bad


# Spelling corrections approved on 2026-12-02 (same table as the make_*_cypher.py scripts).
PLACE_CORRECTIONS = {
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
CONTINENT = "Portugal Continental"           # means NUTS 1 PT1, not a district
MIN_NUTS_SHARE = 0.20                        # municipality -> nuts3 limit


def cell_lines(cell):
    """Non-empty lines of a RAW cell (clean() would remove the line breaks)."""
    return [l.strip() for l in (cell or "").splitlines() if l.strip()]


def place_target(line):
    """One LocalExecucao line "Country, District, Municipality" -> (type, target).
    type "key": target is a placeKey; type "country": target is a country NAME."""
    pieces = [PLACE_CORRECTIONS.get(p.strip(), p.strip()) for p in line.split(", ")]
    if pieces[0] != "Portugal":
        return "country", pieces[0]
    if len(pieces) == 1 or pieces[1] == NO_DISTRICT:
        return "country", "Portugal"
    if pieces[1] == CONTINENT:
        return "key", "nuts1|PT1"
    if len(pieces) == 2 or pieces[2] == NO_MUNICIPALITY:
        return "key", "district|" + pieces[1]
    return "key", f"municipality|{pieces[1]}|{pieces[2]}"


def scan_admin_places(rows):
    """Read EVERY row: collect country names, districts, municipalities and the
    municipality -> nuts3 links (share of the municipality's contracts >= MIN_NUTS_SHARE).
    Only contracts with as many NUTs lines as LocalExecucao lines count for the share."""
    countries, districts, municipalities = set(), set(), set()
    pair, total = Counter(), Counter()
    for row in rows:
        places = cell_lines(row.get("LocalExecucao", ""))
        for line in set(places):
            kind, target = place_target(line)
            if kind == "country":
                countries.add(target)
            elif target.startswith(("district|", "municipality|")):
                parts = target.split("|")
                districts.add(parts[1])
                if parts[0] == "municipality":
                    municipalities.add((parts[1], parts[2]))
        codes = [l.split(" - ")[0].strip() for l in cell_lines(row.get("NUTs", ""))]
        if not places or len(places) != len(codes):
            continue
        seen = set()
        for line, code in zip(places, codes):
            p = line.split(", ")                      # raw spelling, as in the share report
            if len(p) == 3 and p[0] == "Portugal" and p[1] != NO_DISTRICT:
                seen.add(((p[1], p[2]), code))
        total.update({m for m, _ in seen})
        pair.update(seen)
    nuts_links = set()
    for (raw, code), count in pair.items():
        district, municipality = (PLACE_CORRECTIONS.get(x, x) for x in raw)
        if (code != "PTZZZ" and (district, municipality) in municipalities
                and round(count / total[raw], 4) >= MIN_NUTS_SHARE):
            nuts_links.add((district, municipality, code))
    return {"countries": countries, "districts": districts,
            "municipalities": municipalities, "nuts_links": nuts_links}


def add_admin_places(admin, nodes, within, country_by_name, stats):
    """Add the LocalExecucao nodes and their WITHIN rows to `nodes` and `within`."""
    for name in sorted(admin["countries"]):
        if name not in country_by_name:               # no code in the data: key by name
            key = "country|" + name
            nodes[key] = [key, "country", "", name]
            country_by_name[name] = key
    portugal = country_by_name.get("Portugal")
    for district in sorted(admin["districts"]):
        key = "district|" + district
        nodes[key] = [key, "district", "", district]
        if portugal:
            within.append([key, portugal])
        else:
            stats["places without a parent"] += 1
    for district, municipality in sorted(admin["municipalities"]):
        key = f"municipality|{district}|{municipality}"
        nodes[key] = [key, "municipality", "", municipality]
        within.append([key, "district|" + district])
    for district, municipality, code in sorted(admin["nuts_links"]):
        if "nuts3|" + code in nodes:
            within.append([f"municipality|{district}|{municipality}", "nuts3|" + code])
        else:
            stats["municipality links to a missing nuts3 node"] += 1


def load_place_ref(path):
    """Read the reference file exported from Aura: placeKey,kind,code,name,nutsPrefix."""
    if not path or not os.path.exists(path):
        print(f"WARNING: places reference file not found ({path}): place files stay empty.")
        return {}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return {r["placeKey"]: r for r in csv.DictReader(handle)}


def build_places(orgs, contract_names, place_ref, admin=None):
    """Build the Place nodes and the LOCATED_IN and WITHIN rows from the finished organisation
    records (`orgs`) and the names found in Contract.NUTs (`contract_names`: code -> name).
    Returns (node_rows, located_rows, within_rows, country_by_name, stats)."""
    stats = Counter()
    nodes = {}                    # placeKey -> [placeKey, kind, code, name]
    prefix_to_country = {}        # NUTS prefix (PT) -> country code (PRT)
    country_by_name = {}          # Portuguese country name -> placeKey

    # Countries, nuts1 and nuts2 come from the reference file (all of them, as in Aura).
    for ref in place_ref.values():
        if ref["kind"] in ("country", "nuts1", "nuts2"):
            nodes[ref["placeKey"]] = [ref["placeKey"], ref["kind"], ref["code"], ref["name"]]
        if ref["kind"] == "country":
            if ref.get("nutsPrefix"):
                prefix_to_country[ref["nutsPrefix"]] = ref["code"]
            country_by_name[ref["name"]] = ref["placeKey"]

    def ensure(code, name):
        """Create the node for this code if missing; a name already set is never replaced."""
        kind = PLACE_LEVELS.get(len(code))
        if kind is None or kind == "country":
            return None
        key = f"{kind}|{code}"
        if key not in nodes:
            nodes[key] = [key, kind, code, name]
        elif name and not nodes[key][3]:
            nodes[key][3] = name
        return key

    for code, name in contract_names.items():            # contract-side names first
        ensure(code, name)

    located = []
    for key, rec in orgs.items():
        code = rec["NUTsCod"]
        if code:
            kind = PLACE_LEVELS.get(len(code))
            if kind == "country":                          # "PT" -> country|PRT
                ccode = prefix_to_country.get(code)
                target = f"country|{ccode}" if ccode else None
            else:
                target = ensure(code, rec["NUTsDesc"].replace("\\/", "/")) if kind else None
            if target in nodes:
                located.append([key, target])
            else:
                stats["organisations: NUTsCod without a Place"] += 1
        if rec["codPais"]:
            target = "country|" + rec["codPais"]
        elif rec["Pais"] and rec["Pais"] in country_by_name:
            target = country_by_name[rec["Pais"]]
        else:
            target = None
        if target in nodes:
            located.append([key, target])
        elif rec["codPais"] or rec["Pais"]:
            stats["organisations: country not in the reference table"] += 1

    within = []
    for key, (_, kind, code, _name) in nodes.items():
        if kind not in ("nuts1", "nuts2", "nuts3"):    # admin places are linked separately
            continue
        candidates = {"nuts3": [("nuts2", code[:4]), ("nuts1", code[:3])],
                      "nuts2": [("nuts1", code[:3])], "nuts1": []}[kind]
        parent = next((f"{k}|{c}" for k, c in candidates if f"{k}|{c}" in nodes), None)
        if parent is None and prefix_to_country.get(code[:2]):
            parent = "country|" + prefix_to_country[code[:2]]
        if parent in nodes:
            within.append([key, parent])
        else:
            stats["places without a parent"] += 1
    if admin:
        add_admin_places(admin, nodes, within, country_by_name, stats)
    return list(nodes.values()), located, within, country_by_name, stats


# ---------------------------------------------------------------- choosing rows
def coverage_items(row, columns):
    """Names of everything this row 'covers': every filled column plus a few extra facts."""
    items = {col for col in columns if clean(row.get(col, ""))}
    adj = row.get("adjudicatarios", "") or ""
    extra = {
        "x:PME present": "adjudicatarioPME=" in adj,
        "x:2+ suppliers": adj.count("nifEntContrato=") >= 2,
        "x:2+ CPV": (row.get("CPV", "") or "").count("cpvID=") >= 2,
        "x:2+ bidders": len([l for l in (row.get("concorrentes", "") or "").split("\n") if l.strip()]) >= 2,
        "x:2+ award criteria": (row.get("Lotes", "") or "").count("numLot=") >= 2,
        "x:invited without tax number": "NIPCEntidade=-" in (row.get("EntidadesConvidadas", "") or ""),
    }
    return items | {name for name, present in extra.items() if present}


def pick_rows(path, count):
    """Pass 1: score every row. Greedy: add the row that covers the most NEW items, `count` times."""
    all_items, row_items = {}, []
    with open_input(path) as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames)
        for row in reader:
            mask = 0
            for item in coverage_items(row, columns):
                mask |= 1 << all_items.setdefault(item, len(all_items))
            row_items.append((row["idcontrato"], mask))
    covered, chosen = 0, []
    for _ in range(count):
        best = max((r for r in row_items if r[0] not in chosen_ids(chosen)),
                   key=lambda r: bin(r[1] & ~covered).count("1"))
        chosen.append(best)
        covered |= best[1]
    names = {bit: name for name, bit in all_items.items()}
    missing = sorted(name for bit, name in names.items() if not covered >> bit & 1)
    return [c[0] for c in chosen], missing


def chosen_ids(chosen):
    return [c[0] for c in chosen]


def read_id_file(path):
    """Read contract ids from a text/CSV file, one per line.
    Accepts a Neo4j export (header line, quoted values, one column): every line whose
    cleaned value is all digits is an id; other lines (the header) are skipped."""
    ids = []
    with open(path, encoding="utf-8-sig") as handle:
        for line in handle:
            value = line.strip().strip('"').strip()
            if value.endswith(".0"):                 # ids exported as floats by a spreadsheet
                value = value[:-2]
            if value.isdigit():
                ids.append(value)
    if not ids:
        sys.exit(f"No numeric ids found in {path}")
    return list(dict.fromkeys(ids))                  # remove duplicates, keep order


def load_rows(path, ids):
    """Read the full rows of the chosen contracts (ids=None means every row)."""
    wanted, found = (set(ids) if ids is not None else None), []
    with open_input(path) as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in CONTRACT_COLS + PROCEDURE_COLS + OTHER_NEEDED if c not in reader.fieldnames]
        if missing:
            sys.exit(f"Missing columns in the file: {missing}")
        for row in reader:
            if wanted is None or row["idcontrato"] in wanted:
                found.append(row)
    return found


# ---------------------------------------------------------------- building CSV rows
def build(rows, place_ref=None, admin=None):
    """Turn the chosen contract rows into the rows of every output file."""
    out = {name: [] for name in FILES}
    seen = {name: set() for name in FILES}       # relationship files: no duplicate rows
    node_index = {name: {} for name in FILES}    # node files: key -> position in out[file]
    orgs = {}                                    # organisation key -> properties
    conflicts = Counter()                        # (file, column) -> disagreements between rows
    contract_names = {}                          # NUTS code -> name seen in Contract.NUTs (first wins)
    place_stats = Counter()                      # problems found while building places
    local_targets = []                           # (idcontrato, type, target) from LocalExecucao

    def add(file, values):
        key = tuple(values)
        if key not in seen[file]:
            seen[file].add(key)
            out[file].append(values)

    def add_node(file, values):
        """One row per key; a later row only fills cells that are still empty."""
        position = node_index[file].get(values[0])
        if position is None:
            node_index[file][values[0]] = len(out[file])
            out[file].append(list(values))
            return
        current = out[file][position]
        for i, value in enumerate(values):
            if value and not current[i]:
                current[i] = value
            elif value and current[i] != value:
                conflicts[(file, FILES[file][i])] += 1

    def add_org(tax, name, extra=None):
        key, nif = org_key(tax, name)
        record = orgs.setdefault(key, {col: "" for col in ORG_COLS})
        for col, value in {"nif": nif, "name": name, **(extra or {})}.items():
            if value and not record[col]:        # first non-empty value wins
                record[col] = value
            elif value and record[col] != value and col == "name":
                conflicts[("organisations.csv", "name")] += 1
        return key

    def add_type(kind, value):
        """Create the Type node kind|value (one row per key) and return its typeKey."""
        type_key = f"{kind}|{value}"
        add_node("types.csv", [type_key, kind, value])
        return type_key

    for row in rows:
        cid, pid = clean(row["idcontrato"]), clean(row["idprocedimento"])

        # Contract (with the derived properties) and Procedure
        contract = [cid]
        for col in CONTRACT_COLS:
            contract.append(iso_date(row.get(col, "")) if col in DATE_COLS else clean(row.get(col, "")))
        base, price = to_number(row.get("precoBaseProcedimento", "")), to_number(row.get("precoContratual", ""))
        contract.append("true" if clean(row.get("Info", "")) else "")          # lotesTruncated
        contract.append("" if base is None or price is None else f"{base - price:.2f}")  # saving
        add_node("contracts.csv", contract)
        add_node("procedures.csv", [pid] + [
            iso_date(row.get(c, "")) if c in DATE_COLS else clean(row.get(c, ""))
            for c in PROCEDURE_COLS])
        add("rel_part_of.csv", [cid, pid])

        # Places: EXECUTED_IN from Contract.NUTs, one link per distinct code.
        blocks, bad = parse_nuts_blocks(row.get("NUTs", ""))
        place_stats["Contract.NUTs: bad codes"] += bad
        for code, name in blocks:
            contract_names.setdefault(code, name)
            add("rel_executed_in.csv", [cid, "nuts3|" + code])

        # Places from LocalExecucao: resolved after the Place nodes exist (see below).
        for line in cell_lines(row.get("LocalExecucao", "")):
            local_targets.append((cid,) + place_target(line))

        # Contract types: one HAS_TYPE per value. Empty cell = no node, no link.
        # tipoContrato is split on its new lines from the RAW cell (before clean()).
        for kind in CONTRACT_TYPE_KINDS:
            raw = row.get(kind, "")
            values = split_values(raw) if kind in MULTI_VALUE_KINDS else [clean(raw)]
            for value in values:
                if value:
                    add("rel_contract_has_type.csv", [cid, add_type(kind, value)])

        # Buyer(s)
        for ent in parse_entities(row.get("adjudicante", "")):
            key = add_org(ent.get("nifEntContrato", ""), ent.get("descEntContrato", ""), {
                "codPais": ent.get("codPaisEntContrato", ""), "NUTsCod": ent.get("NUTsCod", ""),
                "NUTsDesc": ent.get("NUTsDesc", ""), "tipoEntidade": ent.get("tipoEntidade", ""),
                "atividadeEntidade": ent.get("atividadeEntidade", "")})
            add("rel_bought_by.csv", [cid, key])

        # Supplier(s) with the PME flag on the relationship
        for ent in parse_entities(row.get("adjudicatarios", "")):
            key = add_org(ent.get("nifEntContrato", ""), ent.get("descEntContrato", ""), {
                "codPais": ent.get("codPaisEntContrato", ""), "NUTsCod": ent.get("NUTsCod", ""),
                "NUTsDesc": ent.get("NUTsDesc", ""), "tipoEntidade": ent.get("tipoEntidade", ""),
                "atividadeEntidade": ent.get("atividadeEntidade", "")})
            add("rel_awarded_to.csv", [cid, key, ent.get("adjudicatarioPME", "")])

        # CPV codes: valor and cpvObjeto live on the relationship
        for ent in parse_entities(row.get("CPV", "")):
            cpv = ent.get("cpvID", "")
            if cpv:
                add_node("cpv.csv", [cpv, ent.get("cpvdescricao", "")])
                # cpvObjeto = original subfield CPVObjeto ("Principal" / "Complementar"), kept as text.
                # The derived true/false "principal" was removed: it duplicated this value.
                add("rel_has_cpv.csv", [cid, cpv, ent.get("cpvValor", ""), ent.get("CPVObjeto", "")])

        # Bidders and invited entities point to the PROCEDURE
        for tax, name in parse_bidders(row.get("concorrentes", "")):
            add("rel_bid_on.csv", [add_org(tax, name), pid])
        for ent in parse_entities(row.get("EntidadesConvidadas", "")):
            key = add_org(ent.get("NIPCEntidade", ""), ent.get("Entidade", ""), {
                "AliasPais": ent.get("AliasPais", ""), "Pais": ent.get("Pais", "")})
            add("rel_invited_to.csv", [key, pid])

        # Announcement and framework agreement (both optional)
        if clean(row.get("IDAnuncio", "")):
            ida = clean(row["IDAnuncio"])
            add_node("announcements.csv", [ida, clean(row.get("nAnuncio", "")),
                                           clean(row.get("TipoAnuncio", "")), clean(row.get("idINCM", ""))])
            add("rel_published_in.csv", [cid, ida])
        if clean(row.get("numAcordoQuadro", "")):
            num = clean(row["numAcordoQuadro"])
            add_node("framework_agreements.csv", [num, clean(row.get("DescrAcordoQuadro", ""))])
            add("rel_under.csv", [cid, num])

        # Lotes lines = award criteria; lot = procedure + numLot
        lots_seen = set()
        for position, ent in enumerate(parse_entities(row.get("Lotes", "")), start=1):
            if not any(k in ent for k in CRITERION_COLS + ["numLot"]):
                continue                          # junk fragment, ignore
            num_lot = ent.get("numLot") or "NA"
            lot_key = f"{pid}|{num_lot}"
            if lot_key not in lots_seen:
                lots_seen.add(lot_key)
                add_node("lots.csv", [lot_key, num_lot, ent.get("designacaoLote", ""), ent.get("NumPropostas", "")])
                add("rel_has_lot.csv", [pid, lot_key])
            crit_key = f"{lot_key}|{ent.get('criterioLote') or '#' + str(position)}"
            add_node("award_criteria.csv", [crit_key, pid, num_lot] + [ent.get(c, "") for c in CRITERION_COLS])
            add("rel_has_criterion.csv", [lot_key, crit_key])

    for key, record in orgs.items():
        out["organisations.csv"].append([key] + [record[c] for c in ORG_COLS])

    # Types of Procedure, Announcement, Organisation and AwardCriterion: read from the
    # finished node rows, so the link always equals the node property. Must run AFTER the
    # organisation rows are written above. Empty value = no node, no link.
    for node_file, kind, id_col, rel_file in NODE_TYPE_SOURCES:
        id_pos, kind_pos = FILES[node_file].index(id_col), FILES[node_file].index(kind)
        for node_row in out[node_file]:
            value = clean(node_row[kind_pos])
            if value:
                add(rel_file, [node_row[id_pos], add_type(kind, value)])

    # Places: nodes, LOCATED_IN and WITHIN, built from the finished organisation records
    # (must run AFTER the organisation rows above). Without a reference file all stay empty.
    if place_ref:
        node_rows, located_rows, within_rows, country_by_name, stats = build_places(
            orgs, contract_names, place_ref, admin)
        for values in node_rows:
            add_node("places.csv", values)
        for values in located_rows:
            add("rel_located_in.csv", values)
        for values in within_rows:
            add("rel_within.csv", values)
        place_stats.update(stats)
        for cid, kind, target in local_targets:        # add() drops repeated links
            key = country_by_name.get(target) if kind == "country" else target
            if key in node_index["places.csv"]:
                add("rel_executed_in.csv", [cid, key])
            else:
                place_stats["LocalExecucao lines without a Place"] += 1
    else:                                         # no reference: executed_in would point to nothing
        out["rel_executed_in.csv"].clear()
    return out, conflicts, place_stats


# ---------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description="Build Neo4j import CSVs from a small subset.")
    parser.add_argument("--input", default="data/contratos2026.csv.gz", help=".csv or .csv.gz")
    parser.add_argument("--out", default=None, help="output folder (default data/import_<time>)")
    parser.add_argument("--rows", type=int, default=3, help="rows to pick by greedy cover")
    parser.add_argument("--idcontrato", help="comma-separated contract ids (skips the greedy pick)")
    parser.add_argument("--idfile", help="text/CSV file with contract ids, one per line "
                                         "(e.g. exported from Neo4j); skips the greedy pick")
    parser.add_argument("--all", action="store_true", help="use every row of the input")
    parser.add_argument("--places-ref", default="data/places_ref.csv",
                        help="CSV exported from Aura: placeKey,kind,code,name,nutsPrefix")
    args = parser.parse_args()

    missing = []
    if args.all:
        ids = None
    elif args.idfile:
        ids = read_id_file(args.idfile)
        print(f"Read {len(ids)} ids from {args.idfile}")
    elif args.idcontrato:
        ids = [i.strip() for i in args.idcontrato.split(",") if i.strip()]
    else:
        print(f"Pass 1: scoring every row to pick {args.rows} contracts (can take a minute)...")
        ids, missing = pick_rows(args.input, args.rows)
    if ids is not None:
        print("Chosen idcontrato:", ", ".join(ids))

    rows = load_rows(args.input, ids)
    if not rows:
        sys.exit("No contract found in the file; check the ids.")
    if ids is not None and len(rows) != len(set(ids)):
        # Not fatal: list the ids that are not in the file and carry on with the others.
        found = {r["idcontrato"] for r in rows}
        not_found = [i for i in dict.fromkeys(ids) if i not in found]
        print(f"WARNING: {len(not_found)} ids are not in the file (first 10): {not_found[:10]}")
    print(f"Input: {args.input} ({len(rows)} rows used)")

    place_ref = load_place_ref(args.places_ref)
    admin = None
    if place_ref:
        print("Reading every row for the LocalExecucao places (can take a minute)...")
        with open_input(args.input) as handle:
            admin = scan_admin_places(csv.DictReader(handle))
    out, conflicts, place_stats = build(rows, place_ref, admin)
    outdir = args.out or os.path.join("data", "import_" + datetime.now().strftime("%Y%m%d%H%M"))
    os.makedirs(outdir, exist_ok=True)
    print(f"\nWriting to {outdir}/")
    for name, header in FILES.items():
        with open(os.path.join(outdir, name), "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(out[name])
        print(f"  {name:28s} {len(out[name]):5d} rows")

    # Coverage: share of non-empty cells per column. A column that stays near 0% is empty
    # in the original file too (the script copies everything the file has, nothing is dropped).
    for name in ("contracts.csv", "organisations.csv"):
        header, table = FILES[name], out[name]
        print(f"\nCoverage {name} ({len(table)} rows): non-empty cells per column")
        for position, column in enumerate(header):
            filled = sum(1 for r in table if str(r[position]).strip() != "")
            print(f"  {column:28s} {filled:6d}  {100 * filled / max(len(table), 1):5.1f}%")

    print("\nChecks")
    print("  organisations with NOID- key:", sum(r[0].startswith("NOID-") for r in out["organisations.csv"]))
    print("  contracts without supplier:",
          len(out["contracts.csv"]) - len({r[0] for r in out["rel_awarded_to.csv"]}))
    # Type check: Type nodes per kind and HAS_TYPE links per relationship file
    print("  Type nodes:", len(out["types.csv"]), "| per kind:",
          dict(sorted(Counter(r[1] for r in out["types.csv"]).items())))
    print("  HAS_TYPE links:", sum(len(out[f]) for f in TYPE_REL_FILES), "| per file:",
          {f: len(out[f]) for f in TYPE_REL_FILES})
    # Place check: nodes per kind, links per file, problems found
    print("  Place nodes:", len(out["places.csv"]), "| per kind:",
          dict(sorted(Counter(r[1] for r in out["places.csv"]).items())))
    print("  EXECUTED_IN:", len(out["rel_executed_in.csv"]), "| LOCATED_IN:",
          len(out["rel_located_in.csv"]), "| WITHIN:", len(out["rel_within.csv"]))
    for problem, count in sorted(place_stats.items()):
        if count:
            print(f"  PLACE PROBLEM {problem}: {count}")
    if conflicts:
        print("  rows that disagree on a field (first value kept):")
        for (file, column), count in sorted(conflicts.items()):
            print(f"    {file}.{column}: {count}")
    else:
        print("  rows that disagree on a field: none")
    if missing:
        print("\nNot covered by these rows (stay empty):", ", ".join(missing))
    print("\nDone. Open the output folder and check the files before loading.")


if __name__ == "__main__":
    main()
