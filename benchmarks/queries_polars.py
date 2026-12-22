"""db-benchmark's queries for Polars: those of its polars/*.py at the commit prepare.py fetches."""
import polars as pl
from polars import col

THREE = ["id1", "id2", "id3", "id4", "id5", "id6"]


def load(data, suite, name):
    if suite.startswith("groupby"):
        return pl.scan_ipc(data / f"{suite}.arrow")
    other = {"1": "small", "5": "big"}.get(name, "medium")
    return pl.scan_ipc(data / f"{suite}-x.arrow"), pl.scan_ipc(data / f"{suite}-{other}.arrow")


GROUPBY = {
    "1": lambda x: x.group_by("id1").agg(pl.sum("v1")),
    "2": lambda x: x.group_by(["id1", "id2"]).agg(pl.sum("v1")),
    "3": lambda x: x.group_by("id3").agg([pl.sum("v1"), pl.mean("v3")]),
    "4": lambda x: x.group_by("id4").agg([pl.mean("v1"), pl.mean("v2"), pl.mean("v3")]),
    "5": lambda x: x.group_by("id6").agg([pl.sum("v1"), pl.sum("v2"), pl.sum("v3")]),
    "6": lambda x: x.group_by(["id4", "id5"]).agg([pl.median("v3").alias("median"), pl.std("v3").alias("deviation")]),
    "7": lambda x: x.group_by("id3").agg([(pl.max("v1") - pl.min("v2")).alias("range")]),
    "8": lambda x: x.drop_nulls("v3").group_by("id6").agg(col("v3").top_k(2)).explode("v3"),
    "9": lambda x: x.group_by(["id2", "id4"]).agg((pl.corr("v1", "v2", method="pearson") ** 2).alias("r2")),
    "10": lambda x: x.group_by(THREE).agg([pl.sum("v3"), pl.len().alias("rowCount")]),
}
JOIN = {
    "1": lambda x, y: x.join(y, on="id1"),
    "2": lambda x, y: x.join(y, on="id2"),
    "3": lambda x, y: x.join(y, how="left", on="id2"),
    "4": lambda x, y: x.join(y, on="id5"),
    "5": lambda x, y: x.join(y, on="id3"),
}

WIDE = {
    "1": lambda x, names: x.with_columns([col(n) + 1 for n in names]).filter(col("c0") > 3),
    "2": lambda x, names: x.group_by("c0").agg([pl.sum(n) for n in names[1:]]),
}


def prepare(data, suite, name):
    """A function that runs the query and gives its result, a frame."""
    if suite == "tpch":
        import importlib
        import sys
        sys.path.insert(0, str(data / "sources" / "polars-benchmark"))
        module = importlib.import_module(f"queries.polars.q{name}")
        names = ("customer", "lineitem", "nation", "orders", "part", "partsupp", "region", "supplier")
        tables = {n: pl.scan_parquet(data / "tpch" / "scale-1.0" / f"{n}.parquet") for n in names}
        query = module.q(**tables)
    elif suite == "wide":
        names = [f"c{at}" for at in range(4000)]
        query = WIDE[name](pl.DataFrame({n: [row % 7 for row in range(100)] for n in names}).lazy(), names)
    elif suite.startswith("groupby"):
        query = GROUPBY[name](load(data, suite, name))
    else:
        query = JOIN[name](*load(data, suite, name))
    return lambda: query.collect(engine="streaming")


def summary(frame):
    """The rows, and what the columns of numbers add up to."""
    sums = frame.select(pl.col(pl.Int64, pl.Int32, pl.UInt32, pl.Float64, pl.Float32).cast(pl.Float64).sum())
    return frame.height, dict(zip(sums.columns, sums.row(0))) if sums.width else {}


def write(frame, path):
    frame.write_ipc(path)
