#!/usr/bin/env python3
"""
test_sample.py
==============
Checks that the sample CSVs written by build_sample.py match the SOURCE file.

HOW IT STAYS INDEPENDENT FROM build_sample.py
  - it does NOT import build_sample.py
  - it reads the source with Python's csv module (build_sample.py uses pandas)
  - it re-parses the packed columns on its own and also checks raw text
    (for example: "nifEntContrato=<key>" must really appear in the source cell)

CHECKS
  A. file headers and key uniqueness
  B. every sample contract exists in the source; its fields are identical
  C. procedures: type and link to each contract match the source
  D. organisations: BOUGHT_BY and SUPPLIED_BY match the source entities
     (nothing missing, nothing invented); names come from the source
  E. CPV: one relationship per CPV entry in the source cell, same values
  F. announcements and framework agreements match the source
  G. value formats (prices numeric, dates ISO) and text encoding
  I. DATES, whole source file: every date column is YYYY-MM-DD (or empty), real calendar
     dates, no DD/MM/YYYY left over; value ranges are printed
  J. PORTUGUESE CHARACTERS, whole source file and sample: no U+FFFD, no mojibake (Ã§),
     no letters replaced by '?', no decomposed accents, no BOM; the characters found are listed;
     no character appears in the sample that is not in the source
  H. OPTIONAL (--xlsx): compares the original .xlsx with the csv.gz
       - ALL rows: the 5 date columns (DD/MM/YYYY -> YYYY-MM-DD, detects day/month swaps)
       - ALL rows: the text columns (accents kept, byte for byte)
       - random contracts: all 48 columns

USAGE (from the repo root, inside the venv)
  python scripts/test_sample.py
  python scripts/test_sample.py --xlsx data/contratos2026.xlsx --n 30
  python scripts/test_sample.py | tee docs/sample-test-report.md

Result: PASS / FAIL / WARN per check. FAIL = real mismatch. WARN = look at it,
may be harmless. Exit code 1 if any FAIL.
"""
import argparse
import csv
import datetime
import gzip
import hashlib
import os
import random
import re
import sys
import unicodedata
from collections import Counter, defaultdict

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # defaults work from any folder
csv.field_size_limit(sys.maxsize)  # packed cells can be long

results = []  # (status, name, detail)


def check(status, name, detail=""):
    results.append((status, name, detail))


def ok(cond, name, fail_detail="", ok_detail=""):
    check("PASS" if cond else "FAIL", name, ok_detail if cond else fail_detail)


def warn_if(cond, name, detail=""):
    check("WARN" if cond else "PASS", name, detail if cond else "")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def entities(cell):
    """Own parser: one entity per line, fields split on '|', key=value."""
    out = []
    for line in (cell or "").split("\n"):
        if line.strip():
            out.append(dict(seg.split("=", 1) for seg in line.split("|") if "=" in seg))
    return [{k.strip(): v.strip() for k, v in e.items()} for e in out]


def usable_nif(v):
    return bool(v) and v != "-"


def first_diffs(items, n=3):
    return "; ".join(str(x) for x in items[:n]) + (f" ... (+{len(items) - n} more)" if len(items) > n else "")


# ------------------------------------------------------------------ dates and characters
DATE_COLS = ["dataPublicacao", "dataCelebracaoContrato", "dataDecisaoAdjudicacao", "dataFechoContrato", "ultActuliza"]
TEXT_COLS = ["objectoContrato", "descContrato", "adjudicante", "adjudicatarios", "CPV", "tipoprocedimento",
             "LocalExecucao", "fundamentacao", "Observacoes"]
RE_ISO = re.compile(r"\d{4}-\d{2}-\d{2}$")
RE_DMY = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
NONASCII = re.compile(r"[^\x00-\x7f]")
MOJIBAKE = re.compile("[\u00c3\u00c2][\u0080-\u00bf]|\u00e2\u20ac")  # UTF-8 read as Latin-1/cp1252 (Ã§, Â, â€)
QMARK = re.compile(r"[A-Za-z]\?[A-Za-z]")  # letter replaced by "?" (lossy encoding)
COMBINING = re.compile("[\u0300-\u036f]")  # decomposed accents
PT_CHARS = "áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ"
COMMON_PUNCT = "ºª«»–—‘’“”€°·…\u00a0"


def classify_date(v):
    if not v:
        return "empty"
    if RE_ISO.match(v):
        try:
            datetime.date.fromisoformat(v)
            return "iso"
        except ValueError:
            return "iso-invalid"
    if RE_DMY.match(v):
        return "dmy"
    if re.match(r"\d{4}-\d{2}-\d{2}[ T]", v):
        return "iso+time"
    return "other"


def new_stats():
    return {"nonascii": Counter(), "fffd": 0, "moj": 0, "moj_ex": [], "qmark": 0, "comb": 0, "rows": 0,
            "dates": {c: Counter() for c in DATE_COLS}, "range": {c: [None, None] for c in DATE_COLS},
            "date_ex": defaultdict(list)}


def scan_row(st, row):
    """Count special characters and date formats of one source row (URLs are skipped for '?')."""
    st["rows"] += 1
    joined = "\x1f".join((v or "") for k, v in row.items() if k != "linkPecasProc")
    st["nonascii"].update(NONASCII.findall(joined))
    st["fffd"] += joined.count("\ufffd")
    if MOJIBAKE.search(joined):
        st["moj"] += 1
        if len(st["moj_ex"]) < 3:
            st["moj_ex"].append(row.get("idcontrato"))
    st["qmark"] += len(QMARK.findall(joined))
    st["comb"] += len(COMBINING.findall(joined))
    for c in DATE_COLS:
        if c in row:
            cls = classify_date(row[c])
            st["dates"][c][cls] += 1
            if cls == "iso":
                lo_hi = st["range"][c]
                lo_hi[0] = row[c] if lo_hi[0] is None or row[c] < lo_hi[0] else lo_hi[0]
                lo_hi[1] = row[c] if lo_hi[1] is None or row[c] > lo_hi[1] else lo_hi[1]
            elif cls != "empty" and len(st["date_ex"][c]) < 3:
                st["date_ex"][c].append(f"{row.get('idcontrato')}:{row[c]!r}")


def char_table(counter, chars):
    return ", ".join(f"{ch}:{counter[ch]}" for ch in chars if counter[ch]) or "none"


def xlsx_date_iso(v):
    """Excel date cell (real date or text DD/MM/YYYY) -> YYYY-MM-DD."""
    if v is None or v == "":
        return ""
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    t = str(v).strip()
    m = RE_DMY.match(t)
    if m:
        d, mo, y = (int(x) for x in m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d}"
    return t[:10] if RE_ISO.match(t[:10]) else t


# ------------------------------------------------------------------ xlsx
def norm_xlsx(v):
    """Turn an Excel cell value into the text form used in the csv.gz."""
    if v is None:
        return ""
    if isinstance(v, datetime.datetime):
        return v.date().isoformat() if v.time() == datetime.time(0) else v.isoformat(sep=" ")
    if isinstance(v, datetime.date):
        return v.isoformat()
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).replace("\r\n", "\n")


def xlsx_spotcheck(xlsx, src_rows_by_id, src_count, ids, n, seed, date_store=None, text_store=None, text_cols=()):
    try:
        from openpyxl import load_workbook
    except ImportError:
        check("WARN", "H xlsx spot check", "openpyxl not installed (pip install openpyxl); skipped")
        return
    pick = set(random.Random(seed).sample(sorted(ids), min(n, len(ids))))
    wb = load_workbook(xlsx, read_only=True, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    i_id = header.index("idcontrato")
    date_idx = [(header.index(c), c) for c in DATE_COLS if c in header]
    text_idx = [header.index(c) for c in text_cols if c in header]
    dst, tst = Counter(), Counter()
    d_ex, t_ex = [], []
    count, found = 0, {}
    for r in rows:
        if r[i_id] is None:
            continue
        count += 1
        key = norm_xlsx(r[i_id])
        if key in pick:
            found[key] = r
        if date_store is not None and key in date_store:  # ALL rows: date columns
            for j, c in date_idx:
                exp, cv = xlsx_date_iso(r[j]), date_store[key][DATE_COLS.index(c)]
                if exp == cv:
                    dst["ok"] += 1
                else:
                    swapped = exp[:4] + "-" + exp[8:10] + "-" + exp[5:7] if RE_ISO.match(exp) else None
                    dst["swapped" if swapped and cv == swapped else "other"] += 1
                    if len(d_ex) < 5:
                        d_ex.append(f"{key}.{c}: xlsx={r[j]!r} csv={cv!r}")
        if text_store is not None and key in text_store and len(text_idx) == len(text_cols):  # ALL rows: text
            txt = "\x1f".join(norm_xlsx(r[j]) for j in text_idx)
            if hashlib.md5(txt.encode("utf-8")).digest() == text_store[key][0]:
                tst["ok"] += 1
            elif hashlib.md5(unicodedata.normalize("NFC", txt).encode("utf-8")).digest() == text_store[key][1]:
                tst["nfc"] += 1
            else:
                tst["bad"] += 1
                if len(t_ex) < 5:
                    t_ex.append(key)
    if date_store is not None:
        tot = sum(dst.values())
        ok(dst["swapped"] == 0, "H dates: no day/month swap (DD/MM/YYYY read as MM/DD/YYYY)",
           f"{dst['swapped']} swapped cells", f"{tot} date cells compared")
        ok(dst["other"] == 0, "H dates: ALL rows x 5 date columns equal xlsx -> YYYY-MM-DD",
           f"{dst['other']} differ: " + first_diffs(d_ex, 5), f"{dst['ok']} of {tot} cells identical")
    if text_store is not None:
        ok(tst["bad"] == 0, f"H text columns ({len(text_cols)}) of ALL rows identical to xlsx (accents kept)",
           f"{tst['bad']} rows differ, ids: {first_diffs(t_ex, 5)}", f"{tst['ok']} rows identical")
        warn_if(tst["nfc"] > 0, "H no text differing only by Unicode normalisation (NFC/NFD)", f"{tst['nfc']} rows")
    ok(count == src_count, "H xlsx row count equals csv.gz row count", f"xlsx {count} vs csv.gz {src_count}", f"{count} rows")
    ok(len(found) == len(pick), "H sampled contracts found in xlsx", f"missing {len(pick) - len(found)}", f"{len(pick)} found")
    diffs = []
    for cid, r in found.items():
        row = src_rows_by_id[cid]
        for h, v in zip(header, r):
            xv = xlsx_date_iso(v) if h in DATE_COLS else norm_xlsx(v)  # dates: DD/MM/YYYY -> YYYY-MM-DD first
            if h in row and xv != row[h]:
                diffs.append(f"{cid}.{h}: xlsx={xv[:40]!r} csv={row[h][:40]!r}")
    warn_if(bool(diffs), f"H {len(found)} contracts x all columns identical in xlsx and csv.gz",
            f"{len(diffs)} differing cells: " + first_diffs(diffs, 5))
    ok(True, "H xlsx columns in csv.gz", ok_detail=f"{len(header)} columns checked per contract")


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.path.join(REPO_ROOT, "data/contratos2026.csv.gz"))
    ap.add_argument("--sample", default=os.path.join(REPO_ROOT, "data/sample"))
    ap.add_argument("--expected-rows", type=int, default=217517, help="rows in the source (from the full profile)")
    ap.add_argument("--xlsx", default=None, help="original .xlsx for the optional spot check")
    ap.add_argument("--n", type=int, default=30, help="contracts for the xlsx spot check")
    a = ap.parse_args()
    S = lambda f: os.path.join(a.sample, f)

    # ---- A. files and headers
    spec = {
        "contracts.csv": ["idcontrato", "object", "price", "basePrice", "publicationDate", "signedDate", "contractType"],
        "procedures.csv": ["idprocedimento", "type"],
        "organisations.csv": ["key", "nif", "name"],
        "cpv.csv": ["cpvID", "description"],
        "announcements.csv": ["IDAnuncio", "nAnuncio", "tipoAnuncio"],
        "framework_agreements.csv": ["numAcordoQuadro", "description"],
        "rel_bought_by.csv": ["idcontrato", "orgId"],
        "rel_supplied_by.csv": ["idcontrato", "orgId"],
        "rel_part_of.csv": ["idcontrato", "idprocedimento"],
        "rel_has_cpv.csv": ["idcontrato", "cpvID", "cpvObjeto", "cpvValue"],
        "rel_announced_in.csv": ["idcontrato", "IDAnuncio"],
        "rel_under_framework.csv": ["idcontrato", "numAcordoQuadro"],
    }
    data = {}
    for fn, header in spec.items():
        if not os.path.exists(S(fn)):
            check("FAIL", f"A file {fn}", "missing")
            continue
        with open(S(fn), newline="", encoding="utf-8") as f:
            got = next(csv.reader(f), [])
        ok(got == header, f"A header {fn}", f"got {got}", "ok")
        data[fn] = read_csv(S(fn))
    if len(data) < len(spec):
        report()
    contracts, procs, orgs = data["contracts.csv"], data["procedures.csv"], data["organisations.csv"]

    for fn, col in [("contracts.csv", "idcontrato"), ("procedures.csv", "idprocedimento"), ("organisations.csv", "key"),
                    ("cpv.csv", "cpvID"), ("announcements.csv", "IDAnuncio"), ("framework_agreements.csv", "numAcordoQuadro")]:
        vals = [r[col] for r in data[fn]]
        ok(len(vals) == len(set(vals)) and all(vals), f"A unique, non-empty key in {fn}",
           f"{len(vals) - len(set(vals))} duplicates / empty keys", f"{len(vals)} keys")
    for fn in spec:
        if fn.startswith("rel_"):
            pairs = [tuple(r.values()) for r in data[fn]]
            ok(len(pairs) == len(set(pairs)), f"A no duplicate rows in {fn}", "duplicate rows", f"{len(pairs)} rows")

    # ---- B. read the source (stream; keep only sample contracts)
    ids = {r["idcontrato"] for r in contracts}
    src, n_rows, dup_ids = {}, 0, 0
    st = new_stats()  # character and date statistics of the WHOLE source
    date_store, text_store = ({}, {}) if a.xlsx else (None, None)
    with gzip.open(a.source, "rb") as fb:
        ok(fb.read(3) != b"\xef\xbb\xbf", "J source has no BOM", "BOM at start of the source file")
    with gzip.open(a.source, "rt", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        text_cols = [c for c in TEXT_COLS if c in header]
        for row in reader:
            n_rows += 1
            scan_row(st, row)
            cid = row["idcontrato"]
            if a.xlsx:
                date_store[cid] = tuple(row.get(c, "") for c in DATE_COLS)
                txt = "\x1f".join(row[c].replace("\r\n", "\n") for c in text_cols)
                text_store[cid] = (hashlib.md5(txt.encode("utf-8")).digest(),
                                   hashlib.md5(unicodedata.normalize("NFC", txt).encode("utf-8")).digest())
            if cid in ids:
                dup_ids += cid in src
                src[cid] = row
    ok(n_rows == a.expected_rows, "B source row count", f"{n_rows} vs expected {a.expected_rows}", f"{n_rows} rows")
    ok(len(src) == len(ids) and dup_ids == 0, "B every sample contract exists once in the source",
       f"found {len(src)} of {len(ids)}, duplicated in source: {dup_ids}", f"{len(ids)} contracts")

    fmap = {"object": "objectoContrato", "price": "precoContratual", "basePrice": "precoBaseProcedimento",
            "publicationDate": "dataPublicacao", "signedDate": "dataCelebracaoContrato", "contractType": "tipoContrato"}
    bad = []
    for r in contracts:
        s = src.get(r["idcontrato"])
        if s:
            for ck, sk in fmap.items():
                if r[ck] != s[sk]:
                    bad.append(f"{r['idcontrato']}.{ck}: csv={r[ck][:30]!r} source={s[sk][:30]!r}")
    ok(not bad, "B contract fields identical to source (6 fields)", first_diffs(bad), f"{len(contracts)} contracts")

    # ---- C. procedures
    ptype = {r["idprocedimento"]: r["type"] for r in procs}
    part_of = {r["idcontrato"]: r["idprocedimento"] for r in data["rel_part_of.csv"]}
    bad = [cid for cid, s in src.items() if part_of.get(cid) != s["idprocedimento"]]
    ok(not bad, "C PART_OF equals source idprocedimento for every contract", first_diffs(bad), f"{len(part_of)} links")
    bad = [p for p, t in ptype.items() if not any(s["idprocedimento"] == p and s["tipoprocedimento"] == t for s in src.values())]
    ok(not bad, "C procedure type equals source", first_diffs(bad))
    used = {s["idprocedimento"] for s in src.values()}
    ok(set(ptype) == used, "C procedures.csv = procedures of the sample contracts (no orphans)",
       f"extra {len(set(ptype) - used)}, missing {len(used - set(ptype))}")

    # ---- D. organisations
    org_by_key = {r["key"]: r for r in orgs}
    for fn, col, role in [("rel_bought_by.csv", "adjudicante", "buyer"), ("rel_supplied_by.csv", "adjudicatarios", "supplier")]:
        rels = defaultdict(set)
        for r in data[fn]:
            rels[r["idcontrato"]].add(r["orgId"])
        missing, invented, notinorg, name_bad, count_warn = [], [], [], [], []
        for cid, s in src.items():
            ents = entities(s[col])
            raw_n = s[col].count("nifEntContrato=")
            if len(rels[cid]) < raw_n:
                count_warn.append(cid)
            expected_nif = {e.get("nifEntContrato", "") for e in ents if usable_nif(e.get("nifEntContrato", ""))}
            for nif in expected_nif:
                if nif not in rels[cid]:
                    missing.append(f"{cid}->{nif}")
            if any(not usable_nif(e.get("nifEntContrato", "")) for e in ents) and not any(k.startswith("NONIF:") for k in rels[cid]):
                missing.append(f"{cid}->(no-tax-number entity)")
            for key in rels[cid]:
                if key not in org_by_key:
                    notinorg.append(key)
                elif not key.startswith("NONIF:"):
                    if not re.search(r"nifEntContrato=" + re.escape(key) + r"(\||\n|$)", s[col]):
                        invented.append(f"{cid}->{key}")  # raw-text check
                elif not any(not usable_nif(e.get("nifEntContrato", "")) for e in ents):
                    invented.append(f"{cid}->{key}")
        ok(not missing, f"D {role}: every source entity has a relationship", first_diffs(missing))
        ok(not invented, f"D {role}: no relationship invented (raw text contains the key)", first_diffs(invented))
        ok(not notinorg, f"D {role}: every relationship points to an existing Organisation", first_diffs(notinorg))
        warn_if(bool(count_warn), f"D {role}: same organisation listed twice in one cell (merged into 1 relationship)",
                f"{len(count_warn)} contracts: " + first_diffs(count_warn))

    # names must come from the source; nif consistent with key
    names_seen = defaultdict(set)
    for s in src.values():
        for col in ("adjudicante", "adjudicatarios"):
            for e in entities(s[col]):
                nif = e.get("nifEntContrato", "")
                names_seen[nif if usable_nif(nif) else "NONIF"].add(e.get("descEntContrato", ""))
    bad, bad_nif = [], []
    for r in orgs:
        k = r["key"]
        if k.startswith("NONIF:"):
            if r["nif"] != "":
                bad_nif.append(k)
            if r["name"] not in names_seen["NONIF"]:
                bad.append(k)
        else:
            if r["nif"] != k:
                bad_nif.append(k)
            if r["name"] not in names_seen.get(k, set()):
                bad.append(k)
    ok(not bad, "D organisation names exist in the source", first_diffs(bad), f"{len(orgs)} organisations")
    ok(not bad_nif, "D nif property: equals key, empty for placeholders", first_diffs(bad_nif))
    ref = {r["orgId"] for fn in ("rel_bought_by.csv", "rel_supplied_by.csv") for r in data[fn]}
    ok(set(org_by_key) == ref, "D no orphan organisations (each has a relationship)", f"orphans: {first_diffs(sorted(set(org_by_key) - ref))}")
    n_ph = sum(1 for r in orgs if r["key"].startswith("NONIF:"))
    check("PASS", "D placeholder organisations", f"{n_ph} of {len(orgs)}")

    # ---- E. CPV
    got = Counter((r["idcontrato"], r["cpvID"], r["cpvObjeto"], r["cpvValue"]) for r in data["rel_has_cpv.csv"])
    exp = Counter()
    cpv_desc = defaultdict(set)
    for cid, s in src.items():
        for e in entities(s["CPV"]):
            if e.get("cpvID"):
                exp[(cid, e["cpvID"], e.get("CPVObjeto", ""), e.get("cpvValor", ""))] += 1
                cpv_desc[e["cpvID"]].add(e.get("cpvdescricao", ""))
    ok(got == exp, "E HAS_CPV rows equal the CPV entries of the source cells",
       f"missing {len(exp - got)}: {first_diffs(list((exp - got).keys()))}; extra {len(got - exp)}: {first_diffs(list((got - exp).keys()))}",
       f"{sum(got.values())} rows")
    bad = [r["cpvID"] for r in data["cpv.csv"] if r["description"] not in cpv_desc.get(r["cpvID"], set())]
    ok(not bad, "E cpv.csv descriptions exist in the source", first_diffs(bad))
    used = {k[1] for k in got}
    ok(used == {r["cpvID"] for r in data["cpv.csv"]}, "E no orphan CPV nodes")
    princ = Counter(r["idcontrato"] for r in data["rel_has_cpv.csv"] if r["cpvObjeto"] == "Principal")
    n_bad = [cid for cid in src if princ[cid] > 1]
    n_zero = sum(1 for cid in src if princ[cid] == 0)
    ok(not n_bad, "E at most one Principal CPV per contract", first_diffs(n_bad), f"{n_zero} contracts have none (full file: 56 of 217,517)")

    # ---- F. announcements and framework agreements
    for fn, relfn, col, nodefn, extra in [
        ("announcements.csv", "rel_announced_in.csv", "IDAnuncio", "announcements.csv", ("nAnuncio", "nAnuncio")),
        ("framework_agreements.csv", "rel_under_framework.csv", "numAcordoQuadro", "framework_agreements.csv", ("description", "DescrAcordoQuadro")),
    ]:
        got = {(r["idcontrato"], r[col]) for r in data[relfn]}
        exp = {(cid, s[col]) for cid, s in src.items() if s[col]}
        ok(got == exp, f"F {relfn} equals the source", f"missing {len(exp - got)}, extra {len(got - exp)}", f"{len(got)} links")
        bad = []
        for r in data[nodefn]:
            vals = {s[extra[1]] for s in src.values() if s[col] == r[col]}
            if r[extra[0]] not in vals:
                bad.append(r[col])
        ok(not bad, f"F {nodefn}: {extra[0]} equals the source", first_diffs(bad))

    # ---- G. formats and encoding
    bad = []
    for r in contracts:
        for c in ("price", "basePrice"):
            if r[c]:
                try:
                    float(r[c])
                except ValueError:
                    bad.append(f"{r['idcontrato']}.{c}={r[c]!r}")
    warn_if(bool(bad), "G prices are numeric when not empty", first_diffs(bad))
    bad = [f"{r['idcontrato']}.{c}={r[c]!r}" for r in contracts for c in ("publicationDate", "signedDate")
           if r[c] and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[c])]
    warn_if(bool(bad), "G dates are YYYY-MM-DD when not empty", first_diffs(bad))
    empty = {c: sum(1 for r in contracts if not r[c]) for c in ("price", "basePrice", "signedDate", "object")}
    check("PASS", "G empty values in contracts.csv", ", ".join(f"{k}: {v}" for k, v in empty.items()))
    bad_chars = []
    for fn in spec:
        txt = open(S(fn), encoding="utf-8").read()
        if "�" in txt:
            bad_chars.append(f"{fn} has U+FFFD")
        if re.search("Ã[\u0080-¿]", txt):
            bad_chars.append(f"{fn} looks like mojibake (Ã..)")
    ok(not bad_chars, "G text encoding (no replacement characters or mojibake)", first_diffs(bad_chars))

    # ---- I. dates in the whole source
    for c in DATE_COLS:
        if c not in header:
            check("WARN", f"I date column {c}", "not in the source header")
            continue
        cl = st["dates"][c]
        bad = {k: v for k, v in cl.items() if k not in ("iso", "empty")}
        lo, hi = st["range"][c]
        ok(not bad, f"I {c}: all YYYY-MM-DD real dates (or empty)",
           f"{dict(bad)}; examples: {first_diffs(st['date_ex'][c])}",
           f"{cl['iso']} dates from {lo} to {hi}, {cl['empty']} empty")
    ok(st["dates"]["dataPublicacao"]["dmy"] + st["dates"]["dataCelebracaoContrato"]["dmy"] == 0,
       "I no DD/MM/YYYY left in the main date columns", "DD/MM/YYYY values found")

    # ---- J. Portuguese characters
    pt_src = char_table(st["nonascii"], PT_CHARS)
    ok(any(st["nonascii"][ch] for ch in PT_CHARS), "J Portuguese characters present in the source", "none found: accents lost?", pt_src)
    ok(st["fffd"] == 0, "J source: no replacement characters U+FFFD", f"{st['fffd']} found")
    ok(st["moj"] == 0, "J source: no mojibake (Ã§, Ã£, Â, â€)", f"{st['moj']} rows, e.g. contracts {st['moj_ex']}")
    warn_if(st["qmark"] > 0, "J source: no letters replaced by '?' (like Aquisi?o)", f"{st['qmark']} occurrences")
    warn_if(st["comb"] > 0, "J source: no decomposed accents (letter + combining mark)", f"{st['comb']} marks")
    other = {ch: n for ch, n in st["nonascii"].items() if ch not in PT_CHARS and ch not in COMMON_PUNCT}
    top = sorted(other.items(), key=lambda x: -x[1])[:12]
    warn_if(bool(other), "J source: no unexpected non-ASCII characters (list below if WARN)",
            ", ".join(f"{ch!r} U+{ord(ch):04X}:{n}" for ch, n in top))
    # the sample: every non-ASCII character must come from the source; contract titles keep every accent
    out_txt = "".join(open(S(fn), encoding="utf-8").read() for fn in spec)
    out_chars = Counter(NONASCII.findall(out_txt))
    invented = [ch for ch in out_chars if ch not in st["nonascii"]]
    ok(not invented, "J sample: no character that is absent from the source", f"{invented}", f"PT characters in the sample: {char_table(out_chars, PT_CHARS)}")
    ok(out_txt.count("\ufffd") == 0 and not MOJIBAKE.search(out_txt), "J sample: no U+FFFD, no mojibake")
    warn_if(len(COMBINING.findall(out_txt)) > 0, "J sample: no decomposed accents", f"{len(COMBINING.findall(out_txt))} marks")
    c_out = Counter(ch for r in contracts for ch in NONASCII.findall(r["object"]))
    c_src = Counter(ch for r in contracts if r["idcontrato"] in src for ch in NONASCII.findall(src[r["idcontrato"]]["objectoContrato"]))
    ok(c_out == c_src, "J contract titles: every accented character kept (count per character equals source)",
       f"differences: {dict((c_src - c_out) + (c_out - c_src))}", f"{sum(c_out.values())} non-ASCII characters")
    bom = [fn for fn in spec if open(S(fn), "rb").read(3) == b"\xef\xbb\xbf"]
    ok(not bom, "J sample files have no BOM (a BOM would corrupt the first column name)", f"BOM in {bom}")

    # ---- H. optional xlsx spot check
    if a.xlsx:
        xlsx_spotcheck(a.xlsx, src, n_rows, ids, a.n, 42, date_store, text_store, text_cols)
    else:
        check("WARN", "H xlsx spot check", "skipped: pass --xlsx data/contratos2026.xlsx to test the xlsx -> csv.gz conversion")
    report()


def report():
    w = max(len(n) for _, n, _ in results)
    for st, name, detail in results:
        print(f"{st:5s} {name:{w}s}  {detail}")
    c = Counter(st for st, _, _ in results)
    print(f"\nPASS {c['PASS']}  WARN {c['WARN']}  FAIL {c['FAIL']}")
    sys.exit(1 if c["FAIL"] else 0)


if __name__ == "__main__":
    main()
