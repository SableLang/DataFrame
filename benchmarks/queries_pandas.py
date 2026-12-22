"""db-benchmark's queries for pandas: those of its pandas/*.py at the commit prepare.py fetches."""
import datetime
import os

import pandas as pd

KEPT = {"as_index": False, "sort": False, "observed": True, "dropna": False}


def correlated(x):
    made = x[["id2", "id4", "v1", "v2"]].groupby(["id2", "id4"], **KEPT).apply(lambda x: x["v1"].corr(x["v2"]) ** 2)
    return made.rename(columns={None: "r2"})


GROUPBY = {
    "1": lambda x: x.groupby("id1", **KEPT).agg({"v1": "sum"}),
    "2": lambda x: x.groupby(["id1", "id2"], **KEPT).agg({"v1": "sum"}),
    "3": lambda x: x.groupby("id3", **KEPT).agg({"v1": "sum", "v3": "mean"}),
    "4": lambda x: x.groupby("id4", **KEPT).agg({"v1": "mean", "v2": "mean", "v3": "mean"}),
    "5": lambda x: x.groupby("id6", **KEPT).agg({"v1": "sum", "v2": "sum", "v3": "sum"}),
    "6": lambda x: x.groupby(["id4", "id5"], **KEPT).agg({"v3": ["median", "std"]}),
    "7": lambda x: x.groupby("id3", **KEPT).agg({"v1": "max", "v2": "min"}).assign(range=lambda x: x["v1"] - x["v2"])[["id3", "range"]],
    "8": lambda x: x[~x["v3"].isna()][["id6", "v3"]].sort_values("v3", ascending=False).groupby("id6", **KEPT).head(2),
    "9": correlated,
    "10": lambda x: x.groupby(["id1", "id2", "id3", "id4", "id5", "id6"], **KEPT).agg({"v3": "sum", "v1": "size"}),
}
JOIN = {
    "1": lambda x, y: x.merge(y, on="id1"),
    "2": lambda x, y: x.merge(y, on="id2"),
    "3": lambda x, y: x.merge(y, how="left", on="id2"),
    "4": lambda x, y: x.merge(y, on="id5"),
    "5": lambda x, y: x.merge(y, on="id3"),
}

WIDE = {
    "1": lambda x: (x + 1)[lambda y: y["c0"] > 3],
    "2": lambda x: x.groupby("c0", **KEPT).agg({n: "sum" for n in x.columns[1:]}),
}


def prepare(data, suite, name):
    """A function that runs the query and gives its result, a frame. The tables of
    db-benchmark are in memory before; those of TPC-H are read each time."""
    if suite == "tpch":
        return tpc_h(data, name)
    if suite == "wide":
        x = pd.DataFrame({f"c{at}": [row % 7 for row in range(100)] for at in range(4000)})
        return lambda: WIDE[name](x)
    if suite.startswith("groupby"):
        x = pd.read_feather(data / f"{suite}.arrow")
        return lambda: GROUPBY[name](x)
    other = {"1": "small", "5": "big"}.get(name, "medium")
    x, y = (pd.read_feather(data / f"{suite}-{table}.arrow") for table in ("x", other))
    return lambda: JOIN[name](x, y)


class Dates:
    """pandas with its Timestamp a date: some of the queries compare a column of dates
    with one, which pandas 3.1 no longer does."""

    Timestamp = staticmethod(datetime.date.fromisoformat)

    def __getattr__(self, name):
        return getattr(pd, name)


def tpc_h(data, name):
    import importlib
    import sys
    os.environ["PATH_TABLES"] = str(data / "tpch")
    sys.path.insert(0, str(data / "sources" / "polars-benchmark"))
    from queries.pandas import utils
    tables = {"line_item": "lineitem", "part_supp": "partsupp"}
    for table in ("line_item", "orders", "customer", "region", "nation", "supplier", "part", "part_supp"):
        setattr(utils, f"get_{table}_ds", lambda table=table: utils._read_ds(tables.get(table, table)))
    found = []
    utils.run_query = lambda number, query: found.append(query)
    module = importlib.import_module(f"queries.pandas.q{name}")
    module.pd = Dates()
    module.q()
    return found[0]


def summary(frame):
    """The rows, and what the columns of numbers add up to."""
    frame = frame.set_axis(["_".join(c) if isinstance(c, tuple) else str(c) for c in frame.columns], axis=1)
    sums = frame.select_dtypes("number").astype("float64").sum()
    return len(frame), sums.to_dict()


def write(frame, path):
    frame.reset_index(drop=True).to_feather(path, compression="uncompressed")
