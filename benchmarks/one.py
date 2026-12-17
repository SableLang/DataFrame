#!/usr/bin/env python3
"""Runs one query with Polars or pandas, as benchmarks/sable's program does with this package.

    python one.py polars|pandas DATA SUITE QUERY RUNS [RESULT]
"""
import gc
import importlib
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


def main():
    library, data, suite, name, runs, *result = sys.argv[1:]
    module = importlib.import_module(f"queries_{library}")
    query = module.prepare(pathlib.Path(data), suite, name)
    made = None
    for _ in range(int(runs)):
        made = None
        gc.collect()
        start = time.perf_counter()
        made = query()
        print(f"seconds {time.perf_counter() - start}", flush=True)
    rows, sums = module.summary(made)
    print(f"rows {rows}")
    if result:
        module.write(made, result[0])
    else:
        for column, value in sums.items():
            print(f"sum {column} {value}")


if __name__ == "__main__":
    main()
