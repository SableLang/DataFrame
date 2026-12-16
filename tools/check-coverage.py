#!/usr/bin/env python3
"""Fails when the tests cover too little of the package.

    sable test --coverage
    python3 -I tools/check-coverage.py [LCOV]

Reads the LCOV file 'sable test --coverage' writes (target/coverage/lcov.info
unless another is named), adds up the lines and branches of every file, and
compares them with the thresholds of AGENTS.md: 85% of lines and 70% of
branches. Exit status 1 when either is below its threshold or there is no
report, 0 otherwise. A package with no lines or no branches yet has nothing
uncovered, and passes.
"""

import pathlib
import sys

# What is counted: its name, LCOV's records for found and hit, the threshold.
THRESHOLDS = [("lines", "LF", "LH", 85), ("branches", "BRF", "BRH", 70)]


def main():
    path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "target/coverage/lcov.info")
    if not path.is_file():
        print(f"no coverage report at {path}: run 'sable test --coverage' first")
        return 1

    totals = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        record, _, value = line.partition(":")
        if record in ("LF", "LH", "BRF", "BRH"):
            totals[record] = totals.get(record, 0) + int(value)

    failed = False
    for name, found_record, hit_record, threshold in THRESHOLDS:
        found, hit = totals.get(found_record, 0), totals.get(hit_record, 0)
        if found == 0:
            print(f"{name}: none to cover")
            continue
        # Whole numbers, so that nothing just below a threshold rounds up to it.
        enough = hit * 100 >= threshold * found
        failed = failed or not enough
        print(
            f"{name}: {hit * 100 / found:.2f}% ({hit} of {found}), "
            f"{'at least' if enough else 'BELOW'} {threshold}%"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
