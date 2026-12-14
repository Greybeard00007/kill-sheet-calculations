"""Check that the committed workbook is what build.py makes today.

Usage:  python check_workbook.py [workbook.xlsx]

Builds the workbook in memory and compares every cell (values and formulas) and
the sheet list with the committed file. Exits 1 and lists the first differences
if they disagree - run `python build.py` and commit the result.
"""

import sys
import tempfile
from pathlib import Path

import openpyxl

import build


def differences(committed_path, limit=20):
    """List of human-readable differences between the committed and a fresh workbook."""
    with tempfile.TemporaryDirectory() as tmp:
        fresh_path = Path(tmp) / "fresh.xlsx"
        build.build_workbook().save(fresh_path)
        fresh = openpyxl.load_workbook(fresh_path)
    committed = openpyxl.load_workbook(committed_path)
    found = []
    if committed.sheetnames != fresh.sheetnames:
        found.append(f"sheets differ: committed {committed.sheetnames} vs built {fresh.sheetnames}")
    for name in fresh.sheetnames:
        if name not in committed.sheetnames:
            continue
        a, b = committed[name], fresh[name]
        rows, cols = max(a.max_row, b.max_row), max(a.max_column, b.max_column)
        for row in range(1, rows + 1):
            for col in range(1, cols + 1):
                old, new = a.cell(row, col).value, b.cell(row, col).value
                if old != new:
                    found.append(f"{name}!{a.cell(row, col).coordinate}: committed {old!r} vs built {new!r}")
                    if len(found) >= limit:
                        return found
    return found


def main(path):
    found = differences(path)
    if found:
        print(f"{path} is out of date with build.py:")
        for line in found:
            print("  " + line)
        print("Run `python build.py` and commit the workbook.")
        sys.exit(1)
    print(f"{path} matches build.py")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else build.OUT)
