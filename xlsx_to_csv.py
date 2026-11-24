"""Convert the BASE contracts xlsx to CSV (comma-delimited, UTF-8).
Usage: python scripts/xlsx_to_csv.py data/contratos2026.xlsx data/contratos2026.csv
"""
import csv
import datetime
import sys

import openpyxl


def convert(src, dst):
    wb = openpyxl.load_workbook(src, read_only=True)
    ws = wb[wb.sheetnames[0]]
    n = 0
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        for row in ws.iter_rows(values_only=True):
            w.writerow(
                "" if v is None
                else v.date().isoformat() if isinstance(v, datetime.datetime)
                else v
                for v in row
            )
            n += 1
    print(f"{n} rows written to {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python scripts/xlsx_to_csv.py INPUT.xlsx OUTPUT.csv")
    convert(sys.argv[1], sys.argv[2])
