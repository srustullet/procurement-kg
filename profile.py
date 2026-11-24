"""Profile every column of a CSV file.

For each column this reports: how many cells are empty, how many distinct values exist,
what kind of values it holds (number, date, flag, packed text, text) and a few examples.
Goal: decide, column by column, whether it is a NODE, a PROPERTY, or needs splitting first.

Usage:
    python scripts/profile.py data/contratos2026.csv                      # all rows
    python scripts/profile.py data/contratos2026.csv --max-rows 5000      # quick test
    python scripts/profile.py data/contratos2026.csv --out docs/column-profile.md
"""
import argparse
import csv
import gzip
import re
import sys
from collections import Counter

# Some cells hold very long text. Raise Python's default limit so reading does not fail.
csv.field_size_limit(10_000_000)

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")           # 2026-02-23
FLAGS = {"sim", "não", "nao", "true", "false", "yes", "no"}
COUNTER_LIMIT = 1000   # keep exact value counts only while a column has few distinct values


def is_number(text):
    """True if the text can be read as a number (9000, 2099393.64)."""
    try:
        float(text)
        return True
    except ValueError:
        return False


def kind_of(text):
    """Classify one value. Order matters: check 'packed' before 'number'."""
    if "|" in text and "=" in text:
        return "packed"            # key=value|key=value
    if DATE_RE.match(text):
        return "date"
    if is_number(text):
        return "number"
    if text.lower() in FLAGS:
        return "flag"
    return "text"


class ColumnStats:
    """Collects the numbers for one column, one cell at a time."""

    def __init__(self, name):
        self.name = name
        self.total = 0                 # cells seen
        self.empty = 0                 # cells that were ""
        self.distinct = set()          # hashes of values (uses less memory than storing the text)
        self.examples = []             # first 3 distinct non-empty values
        self.counts = Counter()        # exact value counts; set to None when too many values
        self.kinds = Counter()         # kind of each DISTINCT value (faster than every cell)
        self.max_len = 0

    def add(self, value):
        self.total += 1
        if value == "":
            self.empty += 1
            return
        self.max_len = max(self.max_len, len(value))
        if self.counts is not None:
            self.counts[value] += 1
            if len(self.counts) > COUNTER_LIMIT:
                self.counts = None     # too many distinct values: stop counting to save memory
        h = hash(value)
        if h not in self.distinct:     # first time we see this value
            self.distinct.add(h)
            self.kinds[kind_of(value)] += 1
            if len(self.examples) < 3:
                self.examples.append(value)

    # ----- results -----
    @property
    def filled(self):
        return self.total - self.empty

    @property
    def pct_empty(self):
        return 100 * self.empty / self.total if self.total else 0

    @property
    def main_kind(self):
        return self.kinds.most_common(1)[0][0] if self.kinds else "-"

    def hint(self):
        """A rough first guess. It is a hint to check by hand, not a decision."""
        d = len(self.distinct)
        if self.filled == 0:
            return "always empty: ignore"
        if self.main_kind == "packed":
            return "packed: split first"
        if self.name.lower().startswith("id"):
            return "named id*: node key candidate"
        if d <= 20:
            return "few values: category or flag"
        if d / self.filled >= 0.99:
            return "unique per row: ID or free text"
        if self.main_kind in ("number", "date"):
            return f"{self.main_kind}: property"
        return "repeats often: possible node, check"


def short(text, n=40):
    """Make a value safe for a table: one line, no pipes, cut to n characters."""
    text = text.replace("\n", " ").replace("|", "¦")
    return text[:n] + ("…" if len(text) > n else "")


def open_text(path):
    """Open a plain .csv or a compressed .csv.gz as text, so both work."""
    if path.endswith(".gz"):
        return gzip.open(path, "rt", newline="", encoding="utf-8")
    return open(path, newline="", encoding="utf-8")


def profile(path, max_rows):
    with open_text(path) as f:
        reader = csv.reader(f)
        header = next(reader)
        stats = [ColumnStats(name) for name in header]
        rows = 0
        for row in reader:
            row += [""] * (len(header) - len(row))   # pad short rows so zip() does not drop columns
            for col, value in zip(stats, row):
                col.add(value)
            rows += 1
            if rows % 50_000 == 0:
                print(f"  {rows} rows read...", file=sys.stderr)
            if max_rows and rows >= max_rows:
                break
    return rows, stats


def build_report(path, rows, stats):
    lines = [f"# Column profile: {path}", "", f"Rows profiled: {rows}", "",
             "Hints are rough guesses to check by hand. 'distinct' counts exact distinct values.", "",
             "| # | Column | % empty | Distinct | Main kind | Hint | Examples |",
             "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(stats):
        ex = " ; ".join(short(e) for e in s.examples)
        lines.append(f"| {i} | {s.name} | {s.pct_empty:.1f} | {len(s.distinct)} | {s.main_kind} | {s.hint()} | {ex} |")
    lines += ["", "## Most frequent values (columns with 30 distinct values or fewer)", ""]
    for s in stats:
        if s.counts is not None and 0 < len(s.counts) <= 30:
            top = ", ".join(f"{short(v, 30)} ({n})" for v, n in s.counts.most_common(5))
            lines.append(f"- **{s.name}**: {top}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv_path")
    parser.add_argument("--max-rows", type=int, default=0, help="stop after N rows (0 = all)")
    parser.add_argument("--out", help="also write the report to this markdown file")
    args = parser.parse_args()

    rows, stats = profile(args.csv_path, args.max_rows)
    report = build_report(args.csv_path, rows, stats)
    print(report)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"Report written to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
