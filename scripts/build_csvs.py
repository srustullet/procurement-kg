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
}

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
def build(rows):
    """Turn the chosen contract rows into the rows of every output file."""
    out = {name: [] for name in FILES}
    seen = {name: set() for name in FILES}       # relationship files: no duplicate rows
    node_index = {name: {} for name in FILES}    # node files: key -> position in out[file]
    orgs = {}                                    # organisation key -> properties
    conflicts = Counter()                        # (file, column) -> disagreements between rows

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
    return out, conflicts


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

    out, conflicts = build(rows)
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
