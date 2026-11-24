#!/usr/bin/env python3
"""
build_sample.py
===============
Builds a balanced sample of contracts from data/contratos2026.csv.gz and writes
node and relationship CSVs for Aura Data Importer.

WHAT IT DOES (in order)
  1. Reads only the columns we need (all as text, nothing is converted).
  2. Parses the "packed" columns. Format (confirmed from real cells):
       - one entity per LINE (separator: newline)
       - fields inside an entity separated by "|"
       - each field is key=value (split on the FIRST "=")
  3. Picks the sample, balanced by procedure type AND CPV division:
       - the target is split equally across procedure types
         (types with fewer contracts give all they have; the leftover quota
         goes to the bigger types)
       - inside a type we pick round-robin across CPV divisions
         (first 2 digits of the Principal CPV), so no division dominates
       - then we add other contracts of the SAME procedure (up to
         --max-extra per procedure) so the graph is connected
  4. Writes the CSVs (UTF-8) to --outdir.
  5. Prints counts and a 1:1 check of nAnuncio vs IDAnuncio on the FULL file.

ORGANISATION KEY
  - tax number when usable.
  - when the tax number is empty or "-": placeholder "NONIF:" + normalised name
    (upper case, no accents, only A-Z and 0-9). ASSUMPTION: change org_key()
    if you prefer another rule.
  - the real tax number is also kept in property `nif` (empty for placeholders).
  - if one tax number has several name spellings, the most common one in the
    sample is used.

USAGE (from the repo root, inside the venv)
  python scripts/build_sample.py
  python scripts/build_sample.py --target 800 --max-extra 5

Raw data and the output stay out of git (data/ is in .gitignore).
"""
import argparse
import csv
import os
import random
import re
import unicodedata
from collections import Counter, defaultdict

import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # defaults work from any folder
SEED = 42  # fixed seed: same sample every run
NEO4J_NODE_LIMIT = 50000  # the stricter of the two numbers we found; check the console

# Only these columns are read from the big file.
COLS = [
    "idcontrato", "idprocedimento", "tipoprocedimento", "tipoContrato",
    "objectoContrato", "precoContratual", "precoBaseProcedimento",
    "dataPublicacao", "dataCelebracaoContrato",
    "adjudicante", "adjudicatarios", "CPV",
    "nAnuncio", "IDAnuncio", "TipoAnuncio",
    "numAcordoQuadro", "DescrAcordoQuadro",
]


# ---------------------------------------------------------------- helpers
def parse_packed(cell):
    """'k=v|k=v\\nk=v|k=v' -> [ {k: v, ...}, {k: v, ...} ]. Empty cell -> []."""
    out = []
    if not isinstance(cell, str) or not cell.strip():
        return out
    for entity in cell.split("\n"):
        d = {}
        for seg in entity.split("|"):
            if "=" in seg:  # segments without "=" (e.g. a stray "|" in a name) are skipped
                k, v = seg.split("=", 1)
                d[k.strip()] = v.strip()
        if d:
            out.append(d)
    return out


def org_key(nif, name):
    """Return (key, nif). Placeholder key when there is no usable tax number."""
    nif = (nif or "").strip()
    if nif and nif != "-":
        return nif, nif
    norm = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().upper()
    norm = re.sub(r"[^A-Z0-9]+", " ", norm).strip() or "SEM NOME"
    return "NONIF:" + norm[:80], ""


def principal_division(cpv_cell):
    """First 2 digits of the Principal CPV; 'NA' if the contract has none."""
    for e in parse_packed(cpv_cell):
        if e.get("CPVObjeto") == "Principal" and e.get("cpvID"):
            return e["cpvID"][:2]
    return "NA"


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {os.path.basename(path):32s} {len(rows):>6} rows")


# ---------------------------------------------------------------- sampling
def pick_balanced(df, target, max_extra, rng):
    """Return the row positions (iloc) of the sample."""
    df = df.assign(_type=df["tipoprocedimento"].replace("", "(vazio)"))
    df["_div"] = df["CPV"].map(principal_division)

    # type -> division -> list of row positions
    groups = defaultdict(lambda: defaultdict(list))
    for pos, (t, d) in enumerate(zip(df["_type"], df["_div"])):
        groups[t][d].append(pos)

    types = sorted(groups, key=lambda t: sum(len(v) for v in groups[t].values()))
    remaining, picked = target, []
    for i, t in enumerate(types):
        quota = remaining // (len(types) - i)  # small types first, leftovers flow on
        divs = groups[t]
        for d in divs:
            rng.shuffle(divs[d])
        keys = sorted(divs)
        chosen = []
        while len(chosen) < quota and any(divs[d] for d in keys):
            rng.shuffle(keys)
            for d in keys:  # one contract per division per pass
                if divs[d] and len(chosen) < quota:
                    chosen.append(divs[d].pop())
        picked += chosen
        remaining -= len(chosen)

    # Add other contracts of the same procedure so the graph is connected.
    by_proc = defaultdict(list)
    for pos, p in enumerate(df["idprocedimento"]):
        by_proc[p].append(pos)
    chosen_set = set(picked)
    for pos in list(picked):
        others = [x for x in by_proc[df["idprocedimento"].iat[pos]] if x not in chosen_set]
        rng.shuffle(others)
        for x in others[:max_extra]:
            chosen_set.add(x)
    return sorted(chosen_set), df


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=os.path.join(REPO_ROOT, "data/contratos2026.csv.gz"))
    ap.add_argument("--outdir", default=os.path.join(REPO_ROOT, "data/sample"))
    ap.add_argument("--target", type=int, default=800,
                    help="contracts picked by balance (the final total is higher after adding same-procedure contracts)")
    ap.add_argument("--max-extra", type=int, default=5,
                    help="max extra contracts added per picked procedure")
    a = ap.parse_args()

    print("Reading", a.input)
    # keep_default_na=False: otherwise pandas turns texts such as "NA", "None" or "null"
    # into empty values, which would silently change the data.
    df = pd.read_csv(a.input, dtype=str, usecols=COLS, keep_default_na=False, na_values=[])
    print(f"  {len(df)} contracts read")

    # Check 1:1 between nAnuncio and IDAnuncio on the FULL file (decides the Announcement key).
    pairs = df[(df.IDAnuncio != "") & (df.nAnuncio != "")][["IDAnuncio", "nAnuncio"]].drop_duplicates()
    n1 = pairs.groupby("IDAnuncio").nAnuncio.nunique().max()
    n2 = pairs.groupby("nAnuncio").IDAnuncio.nunique().max()
    print(f"  1:1 check IDAnuncio<->nAnuncio: max nAnuncio per IDAnuncio = {n1}, max IDAnuncio per nAnuncio = {n2}")
    print("  ->", "1:1 confirmed" if n1 == 1 and n2 == 1 else "NOT 1:1: tell Claude before loading")
    print("  contracts with IDAnuncio but empty nAnuncio:", int(((df.IDAnuncio != "") & (df.nAnuncio == "")).sum()))

    rng = random.Random(SEED)
    pos, df = pick_balanced(df, a.target, a.max_extra, rng)
    sub = df.iloc[pos]
    print(f"Sample: {len(sub)} contracts, {sub.idprocedimento.nunique()} procedures")
    print("Contracts per procedure type:")
    for t, n in sub["_type"].value_counts().items():
        print(f"  {n:>5}  {t}")

    # ---- build nodes and relationships
    contracts, procedures, cpvs, announcements, frameworks = [], {}, {}, {}, {}
    org_names, org_nif = defaultdict(Counter), {}
    r_bought, r_supplied, r_proc, r_cpv, r_ann, r_fw = [], [], [], [], [], []

    for r in sub.to_dict("records"):
        cid = r["idcontrato"]
        contracts.append([cid, r["objectoContrato"], r["precoContratual"], r["precoBaseProcedimento"],
                          r["dataPublicacao"], r["dataCelebracaoContrato"], r["tipoContrato"]])
        if r["idprocedimento"]:
            procedures[r["idprocedimento"]] = r["tipoprocedimento"]
            r_proc.append([cid, r["idprocedimento"]])
        for role, col, rel in (("buyer", "adjudicante", r_bought), ("supplier", "adjudicatarios", r_supplied)):
            seen = set()  # a contract should link to an organisation once per role
            for e in parse_packed(r[col]):
                key, nif = org_key(e.get("nifEntContrato"), e.get("descEntContrato"))
                org_names[key][e.get("descEntContrato", "")] += 1
                org_nif[key] = nif
                if key not in seen:
                    seen.add(key)
                    rel.append([cid, key])
        for e in parse_packed(r["CPV"]):
            if e.get("cpvID"):
                cpvs.setdefault(e["cpvID"], e.get("cpvdescricao", ""))
                r_cpv.append([cid, e["cpvID"], e.get("CPVObjeto", ""), e.get("cpvValor", "")])
        if r["IDAnuncio"]:
            announcements.setdefault(r["IDAnuncio"], [r["nAnuncio"], r["TipoAnuncio"]])
            r_ann.append([cid, r["IDAnuncio"]])
        if r["numAcordoQuadro"]:
            frameworks.setdefault(r["numAcordoQuadro"], r["DescrAcordoQuadro"])
            r_fw.append([cid, r["numAcordoQuadro"]])

    orgs = [[k, org_nif[k], org_names[k].most_common(1)[0][0]] for k in sorted(org_names)]

    # ---- write
    os.makedirs(a.outdir, exist_ok=True)
    p = lambda f: os.path.join(a.outdir, f)
    print("Writing to", a.outdir)
    write_csv(p("contracts.csv"), ["idcontrato", "object", "price", "basePrice", "publicationDate", "signedDate", "contractType"], contracts)
    write_csv(p("procedures.csv"), ["idprocedimento", "type"], [[k, v] for k, v in procedures.items()])
    write_csv(p("organisations.csv"), ["key", "nif", "name"], orgs)
    write_csv(p("cpv.csv"), ["cpvID", "description"], [[k, v] for k, v in cpvs.items()])
    write_csv(p("announcements.csv"), ["IDAnuncio", "nAnuncio", "tipoAnuncio"], [[k] + v for k, v in announcements.items()])
    write_csv(p("framework_agreements.csv"), ["numAcordoQuadro", "description"], [[k, v] for k, v in frameworks.items()])
    write_csv(p("rel_bought_by.csv"), ["idcontrato", "orgId"], r_bought)
    write_csv(p("rel_supplied_by.csv"), ["idcontrato", "orgId"], r_supplied)
    write_csv(p("rel_part_of.csv"), ["idcontrato", "idprocedimento"], r_proc)
    write_csv(p("rel_has_cpv.csv"), ["idcontrato", "cpvID", "cpvObjeto", "cpvValue"], r_cpv)
    write_csv(p("rel_announced_in.csv"), ["idcontrato", "IDAnuncio"], r_ann)
    write_csv(p("rel_under_framework.csv"), ["idcontrato", "numAcordoQuadro"], r_fw)

    nodes = len(contracts) + len(procedures) + len(orgs) + len(cpvs) + len(announcements) + len(frameworks)
    rels = len(r_bought) + len(r_supplied) + len(r_proc) + len(r_cpv) + len(r_ann) + len(r_fw)
    print(f"TOTAL nodes {nodes}, relationships {rels} (stricter Aura limit: {NEO4J_NODE_LIMIT} nodes)")
    print("Placeholder organisations (no tax number):", sum(1 for o in orgs if o[0].startswith("NONIF:")))


if __name__ == "__main__":
    main()
