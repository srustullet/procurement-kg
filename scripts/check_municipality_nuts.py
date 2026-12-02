#!/usr/bin/env python3
"""
check_municipality_nuts.py - READ-ONLY. Which NUTS 3 code goes with each municipality?

Why: the user wants the new municipality places to be WITHIN a NUTS 3 place
("hierarchy should match the NUTS"). The source has no municipality -> NUTS 3 table, so
we derive it from the data: in most contracts LocalExecucao line i and NUTs line i
describe the same place (check_local.py / pairing check: same line count in ~99.9%).
This script counts, for every municipality, which NUTS codes appear next to it.

It changes nothing. It only writes one report CSV next to the data file.

Usage (from the repo root):
    python3 -I scripts/check_municipality_nuts.py data/contratos2026.csv.gz
    python3 -I scripts/check_municipality_nuts.py data/contratos2026.csv.gz --min-share 0.05

Counting rule: a (municipality, code) pair counts ONCE per contract (repeated lines do not
inflate it). share = contracts with that pair / contracts that mention the municipality.
A contract that mentions the municipality twice with two codes counts for both, so the
shares of one municipality can add up to more than 1.

Output: printed summary + data/municipality-nuts_<YYYYMMDDHHmm>.csv
        columns: district, municipality, code, contracts, share
Assumptions (unverified): UTF-8 file; columns LocalExecucao and NUTs; the NUTs line looks
like "CODE - Name"; only 3-piece lines "Portugal, District, Municipality" are used.
"""
import argparse
import collections
import csv
import gzip
import sys
import time

csv.field_size_limit(sys.maxsize)   # packed cells can be very long


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("path")
    ap.add_argument("--min-share", type=float, default=0.10,
                    help="a code is 'kept' for a municipality if its share is at least this (default 0.10)")
    args = ap.parse_args()

    pair = collections.defaultdict(collections.Counter)  # (district, municipality) -> code -> contracts
    total = collections.Counter()                         # (district, municipality) -> contracts
    aligned = 0

    with gzip.open(args.path, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            a = [l.strip() for l in (r.get("LocalExecucao") or "").splitlines() if l.strip()]
            b = [l.split(" - ")[0].strip() for l in (r.get("NUTs") or "").splitlines() if l.strip()]
            if not a or len(a) != len(b):
                continue                   # only contracts where lines can be paired one to one
            aligned += 1
            seen = set()                   # distinct (municipality, code) pairs of this contract
            for place, code in zip(a, b):
                p = place.split(", ")
                if len(p) == 3 and p[0] == "Portugal" and p[1] != "Distrito não determinado":
                    seen.add(((p[1], p[2]), code))
            for key in {k for k, _ in seen}:
                total[key] += 1
            for key, code in seen:
                pair[key][code] += 1

    # --- report ---------------------------------------------------------------
    print("Aligned contracts used:", aligned)
    print("Municipalities found:", len(total))
    kept_count = collections.Counter()
    weak = []                              # municipalities whose best code has a low share
    rows = []
    for key in sorted(total):
        n = total[key]
        ranked = pair[key].most_common()
        kept = [c for c, k in ranked if k / n >= args.min_share]
        kept_count[min(len(kept), 3)] += 1
        if ranked[0][1] / n < 0.70:
            weak.append((key, n, [(c, round(k / n, 2)) for c, k in ranked[:3]]))
        for c, k in ranked:
            rows.append([key[0], key[1], c, k, round(k / n, 4)])

    print("Codes kept per municipality (share >= %.2f): 1 code: %d | 2 codes: %d | 3 or more: %d | none: %d"
          % (args.min_share, kept_count[1], kept_count[2], kept_count[3], kept_count[0]))
    print("Municipalities whose best code has a share below 0.70:", len(weak))
    for key, n, top in weak[:20]:
        print("  %s / %s (%d contracts): %s" % (key[0], key[1], n, top))

    out = "data/municipality-nuts_%s.csv" % time.strftime("%Y%m%d%H%M")
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["district", "municipality", "code", "contracts", "share"])
        w.writerows(rows)
    print("CSV written:", out)


if __name__ == "__main__":
    main()
