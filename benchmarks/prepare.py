#!/usr/bin/env python3
"""Makes the data of the benchmarks (#29).

    python benchmarks/prepare.py --data DIRECTORY [--rows 1e7,1e8]

- db-benchmark's tables, by its own R scripts, which need R with data.table; then
  as Arrow files of the types that its script for Polars gives the columns.
- TPC-H's tables at scale factor 1, by tpchgen-cli; then as the Parquet files that
  polars-benchmark makes of them.

Both projects are fetched at one commit into DIRECTORY/sources, where run.py finds
Polars's and pandas's queries of TPC-H too. What is there already is kept.
"""
import argparse
import io
import pathlib
import shutil
import subprocess
import sys
import tarfile
import urllib.request

import polars as pl

SOURCES = {
    "db-benchmark": ("duckdblabs/db-benchmark", "8bcbaa3bd952a14a236b2fe42dc3c3aea486c6fd"),
    "polars-benchmark": ("pola-rs/polars-benchmark", "a252141a8bd4ad1998f20c7421c173223346a13d"),
}


def fetch(data):
    for name, (repository, commit) in SOURCES.items():
        folder = data / "sources" / name
        if folder.exists():
            continue
        with urllib.request.urlopen(f"https://codeload.github.com/{repository}/tar.gz/{commit}", timeout=120) as answer:
            archive = answer.read()
        making = folder.with_suffix(".part")
        shutil.rmtree(making, ignore_errors=True)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(making, filter="data")
        next(making.iterdir()).rename(folder)
        making.rmdir()
        print(f"fetched {repository} at {commit}")


def arrow(source, target, types, texts):
    """As groupby-polars.py and join-polars.py make the file that Polars maps."""
    if target.exists():
        return
    making = target.with_suffix(".part")
    (pl.scan_csv(source, schema_overrides=types)
       .with_columns(pl.col(texts).cast(pl.Categorical))
       .sink_ipc(making, compression="uncompressed"))
    making.rename(target)
    print(f"wrote {target}")


def db_benchmark(data, rows):
    scripts = data / "sources" / "db-benchmark" / "_data"
    name = f"{rows:.0e}".replace("e+0", "e")
    small, medium = (f"{rows / by:.0e}".replace("e+0", "e") for by in (1e6, 1e3))
    grouped = data / f"G1_{name}_1e2_0_0.csv"
    joined = [data / f"J1_{name}_{n}_0_0.csv" for n in ("NA", small, medium, name)]
    if not grouped.exists():
        subprocess.run(["Rscript", scripts / "groupby-datagen.R", name, "1e2", "0", "0"], cwd=data, check=True)
    if not all(p.exists() for p in joined):
        subprocess.run(["Rscript", scripts / "join-datagen.R", name, "0", "0", "0"], cwd=data, check=True)
    whole = {n: pl.Int32 for n in ("id4", "id5", "id6", "v1", "v2")}
    arrow(grouped, data / f"groupby-{name}.arrow", {**whole, "v3": pl.Float64}, ["id1", "id2", "id3"])
    for table, source, keys in zip(("x", "small", "medium", "big"), joined, (3, 1, 2, 3)):
        types = {f"id{k + 1}": pl.Int32 for k in range(keys)} | {"v1" if table == "x" else "v2": pl.Float32}
        arrow(source, data / f"join-{name}-{table}.arrow", types, [f"id{k + 4}" for k in range(keys)])


def tpc_h(data):
    tables = data / "tpch" / "scale-1.0"
    if (tables / "supplier.parquet").exists():
        return
    tables.mkdir(parents=True, exist_ok=True)
    tool = pathlib.Path(sys.executable).parent / "tpchgen-cli"
    subprocess.run([tool, "tbl", f"--output-dir={tables}", "-s", "1"], check=True)
    # As its scripts/prepare_data.py does it, which the Polars here no longer runs.
    sys.path.insert(0, str(data / "sources" / "polars-benchmark"))
    from scripts.prepare_data import table_columns
    for table, columns in sorted(table_columns.items()):
        rows = pl.scan_csv(tables / f"{table}.tbl", has_header=False, separator="|", try_parse_dates=True, new_columns=columns, extra_columns="ignore")
        rows.sink_parquet(tables / f"{table}.parquet")
        (tables / f"{table}.tbl").unlink()
    print(f"wrote {tables}")


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--data", type=pathlib.Path, required=True)
    ask.add_argument("--rows", default="1e7,1e8")
    options = ask.parse_args()
    data = options.data.resolve()
    data.mkdir(parents=True, exist_ok=True)
    fetch(data)
    tpc_h(data)
    for rows in options.rows.split(","):
        db_benchmark(data, float(rows))


if __name__ == "__main__":
    main()
