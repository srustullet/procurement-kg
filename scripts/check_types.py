# check_types.py: for chosen CSV columns, count filled values, values that are not whole numbers, and leading zeros.
import csv
d = "data/import_202612021348/"
checks = [("lots.csv", "NumPropostas"), ("lots.csv", "numLot"), ("announcements.csv", "IDAnuncio"), ("announcements.csv", "idINCM"), ("framework_agreements.csv", "numAcordoQuadro"), ("procedures.csv", "idprocedimento"), ("contracts.csv", "idcontrato"), ("award_criteria.csv", "idprocedimento"), ("award_criteria.csv", "numLot")]
for f, c in checks:
    filled = 0
    not_whole = []
    lead_zero = 0
    for row in csv.DictReader(open(d + f, encoding="utf-8", newline="")):
        v = row[c].strip()
        if not v:
            continue
        filled += 1
        if not v.isdigit():
            not_whole.append(v)
        elif len(v) > 1 and v.startswith("0"):
            lead_zero += 1
    print(f, c, "filled:", filled, "not whole number:", len(not_whole), "leading zero:", lead_zero, "examples:", not_whole[:3])
