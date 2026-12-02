# split_xlsx.py — count rows of an Excel file, optionally filter, split into smaller files
# Usage: python split_xlsx.py contratos2026.xlsx 50000
import sys
import pandas as pd

src = sys.argv[1]                  # input Excel file
rows_per_file = int(sys.argv[2])   # how many rows go into each output file

# Read the first sheet into a table (DataFrame)
df = pd.read_excel(src)

# 1. COUNT: total rows and column names
print("Total rows:", len(df))
print("Columns:", list(df.columns))
print(df.head())                   # first 5 rows, to see what the data looks like

# 2. FILTER (optional): keep only the rows you need.
#    Uncomment one line and replace the column name with a real one from "Columns":
# df = df[df["fecha"] >= "2026-06-01"]          # keep rows from a date onwards
# df = df[df["estado"] == "activo"]             # keep rows with a given value
# df = df[["col1", "col2", "col3"]]             # keep only some columns
print("Rows after filter:", len(df))

# 3. SPLIT: write chunks of rows_per_file rows each
base = src.rsplit(".", 1)[0]       # "contratos2026.xlsx" -> "contratos2026"
for i, start in enumerate(range(0, len(df), rows_per_file), 1):
    part = df.iloc[start:start + rows_per_file]       # rows start .. start+N
    out = f"{base}_part{i:03d}.csv.gz"                # compressed CSV, saves disk
    part.to_csv(out, index=False)                     # pandas compresses .gz automatically
    print("Wrote", out, "-", len(part), "rows")
