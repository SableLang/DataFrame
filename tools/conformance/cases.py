"""The cases of src/*Cases.sb as Polars and pandas work them out.

Each is named as there. 'polars' makes the whole frame that is expected, its
names, types and rows in their order. 'pandas' makes the columns that pandas has
the operation for, or is a text that says why there are none. Where this package
has another result than a library's own call gives, the case asks the library for
the package's and 'differs' says what is different and why: check.py prints those
(--differences), and docs/conformance.md has them.
"""
import datetime as dt

import numpy as np
import pandas as pd
import polars as pl
from polars import col

CASES = {}


class Case:
    def __init__(self, polars, pandas, differs, ordered, tolerance):
        self.polars, self.pandas, self.differs = polars, pandas, differs
        self.ordered, self.tolerance = ordered, tolerance


def case(name, polars, pandas, *differs, ordered=True, tolerance=1e-9):
    """'polars' takes the Tables and makes a frame or an Error; 'pandas' a dict of columns."""
    assert name not in CASES, name
    CASES[name] = Case(polars, pandas, differs, ordered, tolerance)


def select(name, polars, pandas, *differs, **more):
    """Columns made of the main frame's: a dict of Polars's expressions."""
    case(name, lambda t: t.main.select(**polars), pandas, *differs, **more)


class Error:
    """What the case must throw: an error with the text in it."""

    def __init__(self, text):
        self.text = text


NAN = (
    "pandas",
    "NaN and null",
    "NaN is a value and not a null, as in Polars. In pandas a NaN of a float column is what stands for a "
    "missing value, so columns that have one are compared with Polars only.",
)


def keyed(d, by="key"):
    return d.groupby(by, sort=False, dropna=False)


# Expressions.

i, j, x, y, f = col("int"), col("small"), col("x"), col("y"), col("f")
key, text, flag, flag2 = col("key"), col("text"), col("flag"), col("flag2")
money, rate = col("money"), col("rate")
at, there, day, took = col("at"), col("there"), col("day"), col("took")

select("expr.add", dict(ints=i + j, floats=x + y, widened=col("tiny").cast(pl.Int64) + i, mixed=i + x, single=f + 1.5, left=1 + i),
       lambda t: dict(ints=t.d.int + t.d.small, floats=t.d.x + t.d.y, mixed=t.d.int + t.d.x, left=1 + t.d.int), tolerance=1e-6)
select("expr.subtract", dict(ints=i - j, floats=x - y, widened=col("uint").cast(pl.Int64) - i, left=10 - x),
       lambda t: dict(ints=t.d.int - t.d.small, floats=t.d.x - t.d.y, left=10 - t.d.x))
select("expr.multiply", dict(ints=i * j, floats=x * y, single=f * f, half=i * 0.5),
       lambda t: dict(ints=t.d.int * t.d.small, floats=t.d.x * t.d.y, half=t.d.int * 0.5), tolerance=1e-6)
select("expr.divide", dict(ints=i / j, floats=x / y, single=f / 2, zero=i / 0),
       lambda t: dict(floats=t.d.x / t.d.y), tolerance=1e-6)
select("expr.floorDivide", dict(ints=i // j, floats=y // 0.5, negative=i // -7),
       lambda t: dict(floats=t.d.y // 0.5, negative=t.d.int // -7),
       ("pandas", "integers by zero", "`floorDivided` and `%` of integers by zero are null, as in Polars; pandas gives 0 or an infinity."))
select("expr.remainder", dict(ints=i % j, floats=y % 0.75, negative=i % -7),
       lambda t: dict(floats=t.d.y % 0.75, negative=t.d.int % -7))
select("expr.negate", dict(ints=-i, floats=-x, money=-money), lambda t: dict(ints=-t.d.int, floats=-t.d.x))
case("expr.addPastType", lambda t: Error("I64") if t.n > 0 else t.main.select(big=col("big") * col("big")),
     "its integers wrap",
     ("both", "integers past their type", "An integer, Decimal or time past what its type holds is an error that names the row. Both libraries wrap integers: the wrong number, without a word."))
select("expr.decimal", dict(sum=money + rate, difference=money - rate, product=money.cast(pl.Decimal(38, 5)) * rate.cast(pl.Decimal(38, 5)), twice=money * 2),
       lambda t: dict(sum=t.d.money + t.d.rate, product=t.d.money * t.d.rate),
       ("Polars", "the scale of a Decimal product", "A Decimal product keeps every digit: its scale is the sum of both. Polars rounds to the larger of the two scales."))
select("expr.decimalDivide", dict(quotient=money.cast(pl.Decimal(38, 6)) / rate.cast(pl.Decimal(38, 6))), "its division of Decimals is Arrow's, of other digits",
       ("Polars", "the scale of a Decimal quotient", "A quotient of Decimals is rounded to the larger of their scales, and to 6 places at least; Polars has the larger of the two alone."))

select("expr.equal", dict(ints=i == j, floats=x == x, text=key == "b", flags=flag == flag2, cat=col("cat").cast(pl.String) == "red"),
       lambda t: dict(ints=t.d.int == t.d.small, text=t.d.key == "b", flags=t.d.flag == t.d.flag2))
select("expr.notEqual", dict(ints=i != j, floats=x != 0, text=key != "b"), lambda t: dict(ints=t.d.int != t.d.small, text=t.d.key != "b"))
select("expr.less", dict(ints=i < j, floats=x < y, text=key < "c", money=money < rate), lambda t: dict(ints=t.d.int < t.d.small, text=t.d.key < "c"))
select("expr.lessOrEqual", dict(ints=i <= j, floats=x <= y, mixed=i <= 2.5), lambda t: dict(ints=t.d.int <= t.d.small, mixed=t.d.int <= 2.5))
select("expr.greater", dict(ints=i > j, floats=x > y, text=text > "m"), lambda t: dict(ints=t.d.int > t.d.small, text=t.d.text > "m"))
select("expr.greaterOrEqual", dict(ints=i >= j, floats=x >= y, days=day >= day.min()), lambda t: dict(ints=t.d.int >= t.d.small))
select("expr.and", dict(flag=flag & flag2), lambda t: dict(flag=t.d.flag & t.d.flag2))
select("expr.or", dict(flag=flag | flag2), lambda t: dict(flag=t.d.flag | t.d.flag2))
select("expr.xor", dict(flag=flag ^ flag2), lambda t: dict(flag=t.d.flag ^ t.d.flag2))
select("expr.not", dict(flag=~flag), lambda t: dict(flag=~t.d.flag))
select("expr.isNull", dict(int=i.is_null(), x=x.is_null(), text=text.is_null(), items=col("items").is_null()),
       lambda t: dict(int=t.d.int.isna(), text=t.d.text.isna()), NAN)
select("expr.isNotNull", dict(int=i.is_not_null(), x=x.is_not_null()), lambda t: dict(int=t.d.int.notna()))
select("expr.isNaN", dict(x=x.is_nan(), f=f.is_nan()), "it has none apart from isna")
select("expr.when", dict(ints=pl.when(i > 0).then(i).otherwise(j),
                         chain=pl.when(flag).then(pl.lit("yes")).when(flag.is_null()).then(None).otherwise(pl.lit("no")),
                         mixed=pl.when(x > y).then(i).otherwise(y)),
       lambda t: dict(ints=t.d.int.where((t.d.int > 0).fillna(False), t.d.small)))
select("expr.literal", {"int": i, "seven": pl.lit(7, pl.Int64), "word": pl.lit("word")}, lambda t: {k: v for k, v in t.d.assign(seven=7, word="word").items() if k in ("int", "seven", "word")})
select("expr.null", {"int": i, "none": pl.lit(None, pl.Float64)}, lambda t: dict(int=t.d.int))
select("expr.struct", dict(made=pl.struct("int", "key")), "it has no structs")
select("expr.field", dict(a=col("pair").struct.field("a"), b=col("pair").struct.field("b")), "it has no structs")
select("expr.element", dict(first=col("items").list.get(0, null_on_oob=True), last=col("items").list.get(-1, null_on_oob=True), third=col("items").list.get(2, null_on_oob=True)), "it has no lists",
       ("Polars", "an element past a list's end", "`element(at:)` is null where the list is too short; `list.get` of Polars is an error unless told otherwise."))
select("expr.elementCount", dict(items=col("items").list.len()), "it has no lists")

case("frame.select", lambda t: t.main.select("text", "id"), lambda t: t.d[["text", "id"]])
case("frame.withColumns", lambda t: t.main.with_columns(int=i * 2, next=i + 1), lambda t: t.d.assign(next=t.d.int + 1, int=t.d.int * 2)[["id", "int", "next"]])
case("frame.filter", lambda t: t.main.filter((i > 3) & (y < 1)), lambda t: t.d[((t.d.int > 3) & (t.d.y < 1)).fillna(False)][["id", "int", "text"]])
case("frame.filterByMean", lambda t: t.main.filter(y > y.mean()), lambda t: t.d[t.d.y > t.d.y.mean()][["id"]])
case("frame.renamed", lambda t: t.main.rename({"int": "number", "key": "name"}), lambda t: t.d.rename(columns={"int": "number", "key": "name"})[["number", "name"]])
case("frame.sliced", lambda t: t.main.slice(2, 148), lambda t: t.d.iloc[2:150][["id", "text"]])
case("frame.head", lambda t: t.main.head(3), lambda t: t.d.head(3)[["id", "text"]])
case("frame.tail", lambda t: t.main.tail(3), lambda t: t.d.tail(3)[["id", "text"]])

# Casts.

select("cast.toInteger", dict(floats=y.cast(pl.Int64), flags=flag.cast(pl.Int32), ints=i.cast(pl.Int16), money=money.cast(pl.Float64).cast(pl.Int64)),
       lambda t: dict(flags=t.d.flag.astype("Int32"), ints=t.d.int.astype("Int16")),
       ("pandas", "casts that lose something", "A fraction is dropped toward zero for an integer, as in Polars; a nullable integer column of pandas takes no fraction."))
select("cast.toFloat", dict(ints=i.cast(pl.Float64), floats=y.cast(pl.Float32), flags=flag.cast(pl.Float64), money=money.cast(pl.Float64)),
       lambda t: dict(ints=t.d.int.astype("Float64"), floats=t.d.y.astype("float32"), flags=t.d.flag.astype("Float64")), tolerance=1e-6)
select("cast.toBool", dict(ints=i.cast(pl.Boolean), floats=y.cast(pl.Boolean)), lambda t: dict(ints=t.d.int.astype("boolean")))
select("cast.toDecimal", dict(ints=i.cast(pl.Decimal(10, 2)), money=money.cast(pl.Decimal(12, 1))), "it casts no Decimals of its own")
select("cast.toString", dict(ints=i.cast(pl.String), days=day.cast(pl.String), cat=col("cat").cast(pl.String), money=money.cast(pl.String)),
       lambda t: dict(ints=t.d.int.astype("string"), cat=t.d.cat.astype("string")))
select("cast.floatToString", dict(y=pl.when(y.abs() < 1e-4).then(y.map_elements(repr, return_dtype=pl.String)).otherwise(y.cast(pl.String))), lambda t: dict(y=t.d.y.astype("string")),
       ("Polars", "the text of a small float", "A float below 0.0001 is written with an exponent, `1e-05`, as by Sable and pandas; Polars writes `0.00001`."))
select("cast.boolToString", dict(flag=flag.cast(pl.String)), "it writes True and False, as Python does")
select("cast.textToInteger", dict(digits=col("digits").cast(pl.Int64, strict=False)), "its to_numeric takes the column whole or makes floats")
select("cast.textToFloat", dict(digits=col("digits").cast(pl.Float64, strict=False)), lambda t: dict(digits=pd.to_numeric(t.d.digits, errors="coerce")))
select("cast.textToDate", dict(day=day), lambda t: dict(day=t.d.day))
select("cast.orNull", dict(ints=i.cast(pl.UInt8, strict=False), floats=x.cast(pl.Int64, strict=False)), "it has no cast that makes nulls")
case("cast.failing", lambda t: Error("I8") if (t.main["int"] != 0).any() else t.main.select(int=(i * 1000).cast(pl.Int8)), "it wraps or throws by the dtype's kind")
select("cast.times", dict(day=at.cast(pl.Date), milliseconds=at.cast(pl.Datetime("ms")), midnight=day.cast(pl.Datetime("us")), took=took.cast(pl.Duration("ms")), days=day.cast(pl.Int32), count=at.cast(pl.Int64)),
       lambda t: dict(day=t.d["at"].dt.floor("D"), midnight=t.d.day))
select("cast.toCategorical", dict(key=key), lambda t: dict(key=t.d.key.astype("category").astype("string")))
select("cast.list", dict(items=col("items").cast(pl.List(pl.Float64))), "it has no lists")

# Sorting.

SORTS = {
    "ints": ("int", False, False), "descending": ("int", True, False), "nullsLast": ("int", False, True), "descendingNullsLast": ("int", True, True),
    "floats": ("x", False, False), "floatsDescending": ("x", True, False), "text": ("text", False, False), "categorical": ("cat", False, False),
    "bools": ("flag", True, False), "decimal": ("money", False, False), "times": ("at", True, True),
}


def add_sorts():
    for name, (by, descending, last) in SORTS.items():
        own = () if name != "categorical" else ((
            "pandas", "the order of a Categorical", "A Categorical is in the order of its texts, as in Polars; an ordered one of pandas goes by its categories."),)
        case("sort." + name,
             lambda t, by=by, descending=descending, last=last: t.main.sort(
                 col(by).cast(pl.String) if by == "cat" else col(by), descending=descending, nulls_last=last, maintain_order=True),
             (lambda t, by=by, descending=descending, last=last: t.d.sort_values(
                 by, ascending=not descending, na_position="last" if last else "first", kind="stable")[["id"]])
             if by not in ("x", "cat", "money") else "NaN, categories and Decimals have no order of this kind in it", *own)


add_sorts()
case("sort.several", lambda t: t.main.sort("key", "small", "y", descending=[False, True, False], nulls_last=[True, False, False], maintain_order=True),
     "it has one place for the nulls of all keys")
case("sort.byExpression", lambda t: t.main.sort(i * i, maintain_order=True), lambda t: t.d.assign(k=t.d.int * t.d.int).sort_values("k", kind="stable", na_position="first")[["id"]])
case("sort.head", lambda t: t.main.sort(i, descending=True, maintain_order=True).head(7), lambda t: t.d.sort_values("int", ascending=False, na_position="first", kind="stable")[["id"]].head(7))

# Aggregates, of groups and of the whole frame.

QUANTILE = ("Polars", "quantiles between two values", "A quantile between two values is on the line from one to the other, as in pandas and NumPy; Polars takes the nearer unless told `interpolation=\"linear\"`.")
NULLS_COUNTED = ("pandas", "`uniqueCount` and nulls", "Null is one of the values that `uniqueCount` counts, as in Polars; pandas leaves it out unless told `dropna=False`.")
FIRST = ("pandas", "`first` and `last` of a null", "They give the value in the first or last row, be it null, as in Polars; a group's `first` in pandas looks for one that is not null.")


def down(e, kind):
    """The mean of times, rounded down to their unit."""
    return (e.cast(pl.Int64).cast(pl.Int128).sum() // e.count()).cast(pl.Int64).cast(kind)


def linear(e, share):
    return e.quantile(share, interpolation="linear")


def correlated(a, b):
    return pl.when((col(a).is_not_null() & col(b).is_not_null()).sum() > 1).then(pl.corr(a, b))


def best(e, count, greatest=True):
    return e.drop_nulls().sort(descending=greatest).head(count)


EXTREMES = ("Polars", "the greatest and least values", "`greatest` and `least` give no more than there are, in their order; Polars's `top_k` and `bottom_k` fill up with nulls and leave the order open.")
# In a group these are lists already.
LISTS = ("list", "greatest", "least")

AGGREGATES = {
    "sum": (dict(int=i.sum(), x=x.sum(), y=y.sum(), f=f.sum(), flag=flag.cast(pl.Int64).sum(), money=money.sum(), took=took.sum(), tiny=col("tiny").cast(pl.Int64).sum(), uint=col("uint").cast(pl.UInt64).sum()),
            lambda g: dict(int=g["int"].sum(), y=g["y"].sum(), took=g["took"].sum(), uint=g["uint"].sum()), ()),
    "mean": ({"int": i.mean(), "y": y.mean(), "x": x.mean(), "f": f.mean(), "flag": flag.mean(), "took": down(took, pl.Duration("us")), "at": down(at, pl.Datetime("us"))},
             lambda g: dict(int=g["int"].mean(), y=g["y"].mean()), (
                 ("both", "the mean of times", "It is rounded down to the column's unit; Polars rounds a Datetime's to the nearest and a Duration's toward zero."),)),
    "decimalMean": (dict(money=money.sum().cast(pl.Decimal(38, 6)) / pl.when(money.count() > 0).then(money.count()).cast(pl.Decimal(38, 6))), "its mean of Decimals is Arrow's, of other digits",
                    (("Polars", "the mean of Decimals", "The mean of Decimals is a Decimal of 6 places at least; Polars makes it a float."),)),
    "min": (dict(int=i.min(), x=x.min(), y=y.min(), text=text.min(), flag=flag.min(), money=money.min(), at=at.min(), took=took.min(), day=day.min()),
            lambda g: dict(int=g["int"].min(), y=g["y"].min(), at=g["at"].min(), took=g["took"].min(), day=g["day"].min()), ()),
    "max": (dict(int=i.max(), x=x.max(), y=y.max(), text=text.max(), flag=flag.max(), money=money.max(), at=at.max(), took=took.max(), day=day.max()),
            lambda g: dict(int=g["int"].max(), y=g["y"].max(), at=g["at"].max(), took=g["took"].max(), day=g["day"].max()), ()),
    "count": (dict(int=i.count(), x=x.count(), text=text.count(), rowCount=pl.len()), lambda g: dict(int=g["int"].count(), text=g["text"].count()), ()),
    "uniqueCount": (dict(int=i.n_unique(), x=x.n_unique(), text=text.n_unique(), flag=flag.n_unique(), day=day.n_unique(), money=money.n_unique()),
                    lambda g: dict(int=g["int"].nunique(dropna=False), text=g["text"].nunique(dropna=False), day=g["day"].nunique(dropna=False)), (NULLS_COUNTED,)),
    "firstLast": (dict(first=i.first(), last=i.last(), text=text.first(), x=x.last()), "its first leaves nulls out", (FIRST,)),
    "quantile": (dict(median=linear(y, 0.5), tenth=linear(y, 0.1), ints=linear(i, 0.75), least=linear(y, 0), most=linear(y, 1)),
                 lambda g: dict(median=g["y"].median(), tenth=g["y"].quantile(0.1), least=g["y"].quantile(0), most=g["y"].quantile(1)), (QUANTILE,)),
    "variance": (dict(sample=y.var(), population=y.var(ddof=0), ints=i.var(), single=f.var()),
                 lambda g: dict(sample=g["y"].var(), population=g["y"].var(ddof=0), ints=g["int"].var()), ()),
    "standardDeviation": (dict(sample=y.std(), population=y.std(ddof=0)), lambda g: dict(sample=g["y"].std(), population=g["y"].std(ddof=0)), ()),
    "covariance": (dict(sample=pl.cov("y", "int"), population=pl.cov("y", "int", ddof=0)), "its groups give a matrix: the whole frame's is statistics.covariances", ()),
    "correlation": (dict(y=correlated("y", "int")), "its groups give a matrix: the whole frame's is statistics.correlations", (
        ("Polars", "the correlation of one pair", "It is null where there are fewer than two pairs, as the variance is; Polars has NaN."),)),
    "expression": (dict(inner=(i * 2 + 1).sum(), outer=i.sum() + i.max(), when=pl.when(i > 0).then(y).otherwise(0).sum()),
                   lambda g: dict(outer=g["int"].sum() + g["int"].max()), ()),
    "greatest": (dict(int=best(i, 3), y=best(y, 2), text=best(text, 1), day=best(day, 2), x=best(x, 3)), "its groups give a row for each value", (EXTREMES,)),
    "least": (dict(int=best(i, 3, False), y=best(y, 2, False), text=best(text, 1, False), day=best(day, 2, False), x=best(x, 3, False)), "its groups give a row for each value", (EXTREMES,)),
    "list": (dict(int=i), "it has no lists", ()),
}


def add_aggregates():
    for name, (polars, pandas, differs) in AGGREGATES.items():
        own = dict(tolerance=1e-5 if name in ("sum", "mean", "variance") else 1e-8)
        whole = {k: e.implode() if name in LISTS else e for k, e in polars.items()}
        case("group." + name, lambda t, p=polars: t.main.group_by("key", maintain_order=True).agg(**p),
             (lambda t, p=pandas: {k: v.reset_index(drop=True) for k, v in p(keyed(t.d)).items()}) if callable(pandas) else pandas, *differs, **own)
        case("whole." + name, lambda t, p=whole: t.main.select(**p),
             (lambda t, p=pandas: {k: pd.Series([v]) for k, v in p(t.d).items()}) if callable(pandas) else pandas, **own)


add_aggregates()


def group(name, keys, pandas_keys):
    def pandas(t):
        g = keyed(t.d, pandas_keys)
        return dict(y=g["y"].sum().reset_index(drop=True), rowCount=g.size().reset_index(drop=True))
    case(name, lambda t: t.main.group_by(keys, maintain_order=True).agg(y.sum(), pl.len().alias("rowCount")), pandas if pandas_keys else "it has no such keys")


group("group.byInt", ["small"], "small")
group("group.byFloat", ["x"], None)
group("group.byBool", ["flag"], "flag")
group("group.byCategorical", ["cat"], "cat")
group("group.byDate", ["day"], "day")
group("group.byDecimal", ["money"], None)
group("group.bySeveral", ["key", "flag", "small"], ["key", "flag", "small"])
group("group.byExpression", [(i % 5).alias("rest")], None)
group("group.byStruct", ["pair"], None)

# Joins.

LEFT = ["id", "small", "key", "x", "y", "day"]
PANDAS_NULL_KEYS = ("pandas", "null keys in a join", "A null key equals nothing, as in Polars and SQL, unless `matchesNulls`; to pandas nulls are equal.")


def renamed(frame, pairs):
    """pandas's _x and _y as the package names them."""
    return frame.rename(columns=pairs)


def add_joins():
    order = {"inner": "left", "left": "left_right", "right": "right_left", "full": "left", "semi": "left", "anti": "left"}
    for kind in ("inner", "left", "right", "full", "semi", "anti"):
        def one(t, kind=kind):
            more = dict(coalesce=True) if kind in ("full", "left", "right") else {}
            order = {"inner": "left_right", "full": "left_right", "left": "left_right", "right": "right_left"}.get(kind, "left")
            return t.main.select(LEFT).join(t.other, on="small", how=kind, maintain_order=order, **more)

        def two(t, kind=kind):
            more = dict(coalesce=True) if kind in ("full", "left", "right") else {}
            order = {"inner": "left_right", "full": "left_right", "left": "left_right", "right": "right_left"}.get(kind, "left")
            return t.main.select(LEFT).join(t.other, left_on=["small", "key"], right_on=["small", "name"], how=kind, maintain_order=order, **more)

        def pandas(t, kind=kind):
            # A null key of the left is made one that the right has not.
            left, right = t.d[LEFT[:5]], t.other_d
            left, right = (f.assign(k=f.small.astype("Float64").fillna(s).astype("float64")) for f, s in ((left, -1), (right, -2)))
            made = left.merge(right, on="k", how={"full": "outer"}.get(kind, kind), suffixes=("", "_right"))
            return made[["id", "y", "v", "name"]]

        full = (("Polars", "the keys of a full join", "A pair of key columns is one column, as in pandas; Polars has both for `.Full` unless told `coalesce=True`."),)
        case("join." + kind, one, pandas if kind not in ("semi", "anti") else "it has no such joins", *((PANDAS_NULL_KEYS,) if kind == "inner" else full if kind == "full" else ()), ordered=kind != "full")
        case("join." + kind + "ByTwo", two, "one key shows its order and nulls", ordered=kind != "full")


add_joins()
case("join.matchesNulls", lambda t: t.main.select(LEFT).join(t.other, left_on="key", right_on="name", how="left", nulls_equal=True, maintain_order="left_right"),
     lambda t: t.d[LEFT].merge(t.other_d, left_on="key", right_on="name", how="left", suffixes=("", "_right"))[["id", "v"]])
case("join.byFloat", lambda t: t.main.select(LEFT).join(t.other, left_on="x", right_on="w", maintain_order="left_right"), "to it NaN is a missing key")
case("join.cross", lambda t: t.main.select(LEFT).head(40).join(t.other, how="cross", maintain_order="left_right"), lambda t: t.d[LEFT].head(40).merge(t.other_d, how="cross", suffixes=("", "_right"))[["id", "v"]])


def asof(direction, keyed, tolerance):
    def polars(t):
        left = t.main.select(LEFT).with_row_index("n")
        known = left.filter(y.is_not_null()).sort("y", maintain_order=True)
        quotes = t.quotes.filter(col("at").is_not_null()).sort("at", maintain_order=True)
        # A null key of 'by' matches nothing here, so what Polars makes of one is left out.
        more = dict(by="key", tolerance=tolerance) if keyed else {}
        if direction == "nearest":
            made = nearest(known, quotes, keyed, tolerance)
        else:
            made = known.join_asof(quotes, left_on="y", right_on="at", strategy=direction, coalesce=False, check_sortedness=False, **more)
        values = made.select("n", "at", "price", *([] if keyed else [col("key_right")]))
        if keyed:
            nulls = left.filter(key.is_null())["n"]
            values = values.with_columns(pl.when(col("n").is_in(nulls.implode())).then(None).otherwise(col(c)).alias(c) for c in ("at", "price"))
        return left.join(values, on="n", how="left", maintain_order="left").drop("n").select(*LEFT, "at", *([] if keyed else ["key_right"]), "price")

    def pandas(t):
        left, quotes = t.d[["id", "key", "y"]].dropna(subset=["y"]), t.quotes_d.dropna(subset=["at"])
        if keyed:
            left, quotes = left.dropna(subset=["key"]), quotes.dropna(subset=["key"])
        made = pd.merge_asof(left.sort_values("y", kind="stable"), quotes.sort_values("at", kind="stable"), left_on="y", right_on="at", direction=direction,
                             suffixes=("", "_right"), **(dict(by="key", tolerance=tolerance) if keyed else {}))
        return t.d[["id"]].merge(made, on="id", how="left")[["id", "price"]]
    return polars, pandas


def nearest(known, quotes, keyed, tolerance):
    """By both strategies: the one of Polars takes the later of two as near."""
    more = dict(by="key", tolerance=tolerance) if keyed else {}
    back, ahead = (known.join_asof(quotes, left_on="y", right_on="at", strategy=s, coalesce=False, check_sortedness=False, **more) for s in ("backward", "forward"))
    both = back.join(ahead.select("n", "at", "price", *([] if keyed else ["key_right"])), on="n", suffix="_ahead", maintain_order="left")
    later = col("at").is_null() | (col("at_ahead") - y < y - col("at"))
    return both.with_columns(pl.when(later).then(col(c + "_ahead")).otherwise(col(c)).alias(c) for c in ("at", "price", *([] if keyed else ["key_right"])))


for direction in ("backward", "forward", "nearest"):
    differs = (("Polars", "two keys as near in `joinedAsOf`", "`.Nearest` takes the earlier of two keys that are as near, as in pandas; Polars takes the later."),) if direction == "nearest" else ()
    case("asof." + direction, *asof(direction, False, None), *differs,
         *((("both", "the order of `joinedAsOf`", "Neither frame need be sorted, and the rows keep the left's order; both libraries want sorted keys."),) if direction == "backward" else ()))
    case("asof." + direction + "ByKey", *asof(direction, True, 0.25))

# Reshaping.

PIVOT_NULL = ("Polars", "a pivot's empty cells", "Where a group has no row of a value the cell is null, a sum's and a count's too, as in a pivot table of pandas; Polars has 0 for those two.")


def pivoted(t):
    return t.main.group_by("small", "key", maintain_order=True).agg(y.sum()).pivot("key", index="small", values="y", maintain_order=True)


def pivoted_several(t):
    frame = t.main.with_columns(cat=col("cat").cast(pl.String))
    made = frame.group_by("key", "flag", "cat", maintain_order=True).agg(most=i.max(), first=i.first())
    wide = made.pivot("cat", index=["key", "flag"], values=["most", "first"], maintain_order=True)
    names = [n if n is not None else "null" for n in made["cat"].unique(maintain_order=True)]
    return wide.select("key", "flag", *(f"{v}_{n}" for v in ("most", "first") for n in names))


def pandas_pivot(t):
    d = t.d.assign(key=t.d.key.fillna("null"), small=t.d.small.astype("Float64").fillna(-1))
    made = d.pivot_table(index="small", columns="key", values="y", aggfunc="sum", sort=False, dropna=False)
    return made.reindex(index=d.small.unique(), columns=d.key.unique()).reset_index(drop=True)


case("reshape.pivoted", pivoted, pandas_pivot, PIVOT_NULL,
     ("pandas", "the order of a pivot's columns", "Columns are in the order their values first come in, as in Polars; pandas sorts them."))
case("reshape.pivotedSeveral", pivoted_several, "one value shows its cells")
case("reshape.unpivoted", lambda t: t.wide.unpivot(["may", "june", "july"], index="shop", variable_name="month", value_name="sales"),
     lambda t: t.wide_d.melt(id_vars="shop", value_vars=["may", "june", "july"], var_name="month", value_name="sales"))

SOME, OTHERS = ["id", "int", "y"], ["id", "int", "key"]
case("reshape.vertical", lambda t: pl.concat([t.main.select(SOME)] * 2), lambda t: pd.concat([t.d[SOME]] * 2),
     ("Polars", "the order of columns put under each other", "`.Vertical` finds columns by their names, as pandas does; Polars refuses frames whose columns are in another order."))
case("reshape.diagonal", lambda t: pl.concat([t.main.select(SOME), t.main.select(OTHERS)], how="diagonal"), lambda t: pd.concat([t.d[SOME], t.d[OTHERS]]))
case("reshape.horizontal", lambda t: pl.concat([t.main.select(SOME), t.main.select("key").head(5)], how="horizontal_extend"), lambda t: pd.concat([t.d[SOME], t.d[["key"]].head(5)], axis=1),
     ("Polars", "frames of unlike lengths beside each other", "`.Horizontal` has nulls after the rows of a shorter frame, as pandas does; Polars refuses it by that name, and has `horizontal_extend` for it."))
case("reshape.widened", lambda t: pl.concat([t.main.select(SOME), t.main.select("id", int=col("tiny"), y=f)], how="vertical_relaxed"),
     lambda t: pd.concat([t.d[SOME], t.d[["id"]].assign(int=t.d.tiny, y=t.d.f)]), tolerance=1e-6)
case("reshape.exploded", lambda t: t.main.select("id", "items").explode("items", empty_as_null=True), lambda t: t.d[["id", "items"]].explode("items"),
     ("Polars", "an empty list in `exploded`", "It makes a row with a null, as in pandas, so that no row of the frame is lost; Polars leaves the row out unless told `empty_as_null=True`."))
case("reshape.unnested", lambda t: t.main.select("id", "pair").unnest("pair"), "it has no structs")

# Windows.

ids = pl.int_range(pl.len())


def back(e, order=None):
    """An 'over' by key whose rows are taken from the last to the first."""
    return e.over("key", order_by="id", descending=True)


select("over.aggregates", dict(sum=i.sum().over("key"), mean=y.mean().over("key"), max=y.max().over("key"), first=text.first().over("key"), rows=pl.len().over("key")),
       lambda t: dict(sum=keyed(t.d)["int"].transform("sum"), mean=keyed(t.d)["y"].transform("mean"), max=keyed(t.d)["y"].transform("max"), rows=keyed(t.d)["id"].transform("size")))
select("over.share", dict(y=(y - y.mean()).over("key")), lambda t: dict(y=t.d.y - keyed(t.d)["y"].transform("mean")))
select("over.several", dict(int=i.sum().over("key", "flag")), lambda t: dict(int=keyed(t.d, ["key", "flag"])["int"].transform("sum")))
select("over.ordered", dict(before=back(i.shift()), first=back(i.first())), lambda t: dict(before=keyed(t.d)["int"].shift(-1)))


def rolling(name):
    def polars(e, size, least, center=False):
        name_, more = name, {}
        if name == "median":
            return e.rolling_median(size, min_samples=least, center=center)
        return getattr(e, {"variance": "rolling_var", "standardDeviation": "rolling_std"}.get(name, "rolling_" + name))(size, min_samples=least, center=center)

    def pandas(window):
        return getattr(window, {"variance": "var", "standardDeviation": "std"}.get(name, name))()

    def keyed_pandas(t):
        return t.d.assign(k=t.d.key.fillna("?")).groupby("k", sort=False)["y"].transform(lambda s: pandas(s.rolling(3, min_periods=2)))
    return (dict(whole=polars(y, 4, 4), some=polars(y, 4, 2), centred=polars(y, 5, 2, True), keyed=polars(y, 3, 2).over("key")),
            lambda t: dict(whole=pandas(t.d.y.rolling(4)), some=pandas(t.d.y.rolling(4, min_periods=2)), centred=pandas(t.d.y.rolling(5, min_periods=2, center=True)), keyed=keyed_pandas(t)))


def cumulative(name):
    """Polars has few of these and leaves a null where one is: windows as long as the frame are the same."""
    polars, _ = rolling(name)

    def whole(t):
        n = max(t.n, 2)
        e = {"median": lambda s: s.rolling_median(n, min_samples=2), "variance": lambda s: s.rolling_var(n, min_samples=2), "standardDeviation": lambda s: s.rolling_std(n, min_samples=2)}.get(
            name, lambda s: getattr(s, "rolling_" + name)(n, min_samples=2))
        return t.main.select(some=e(y), keyed=e(y).over("key"))

    def pandas(t):
        def run(s):
            return getattr(s.expanding(min_periods=2), {"variance": "var", "standardDeviation": "std"}.get(name, name))()
        return dict(some=run(t.d.y), keyed=t.d.assign(k=t.d.key.fillna("?")).groupby("k", sort=False)["y"].transform(run))
    return whole, pandas


for name in ("sum", "mean", "min", "max", "variance", "standardDeviation", "median"):
    select("rolling." + name, *rolling(name), tolerance=1e-7)
    case("cumulative." + name, *cumulative(name), tolerance=1e-7,
         *((("Polars", "a null in a running sum", "`cumulative` leaves a null out, so its row has the sum so far, as SQL has it and pandas with `expanding`; `cum_sum` of Polars has a null there."),) if name == "sum" else ()))

select("rolling.correlation", dict(correlation=pl.rolling_corr(y, col("id").cast(pl.Float64), window_size=20, min_samples=3), covariance=pl.rolling_cov(y, col("id").cast(pl.Float64), window_size=20, min_samples=3)),
       lambda t: dict(correlation=t.d.y.rolling(20, min_periods=3).corr(t.d.id.astype("float64")), covariance=t.d.y.rolling(20, min_periods=3).cov(t.d.id.astype("float64"))), tolerance=1e-6)
select("cumulative.count", dict(values=y.is_not_null().cast(pl.Int64).cum_sum(), rows=pl.int_range(1, pl.len() + 1), sum=i.fill_null(0).cum_sum()),
       lambda t: dict(values=t.d.y.notna().cumsum(), sum=t.d.int.fillna(0).cumsum()))
select("window.shifted", dict(one=i.shift(), back=i.shift(-3), text=text.shift(2), keyed=i.shift().over("key")),
       lambda t: dict(one=t.d.int.shift(), back=t.d.int.shift(-3), text=t.d.text.shift(2), keyed=keyed(t.d)["int"].shift()))
select("window.difference", dict(ints=i.diff(), floats=y.diff(3), keyed=y.diff().over("key"), times=at.diff()),
       lambda t: dict(ints=t.d.int.diff(), floats=t.d.y.diff(3), keyed=keyed(t.d)["y"].diff(), times=t.d["at"].diff()))
select("window.relativeChange", dict(one=y / y.shift() - 1, two=y / y.shift(2) - 1), lambda t: dict(one=t.d.y.pct_change(fill_method=None), two=t.d.y.pct_change(2, fill_method=None)),
       ("Polars", "`relativeChange` after a null", "It is null after a null, as in pandas; `pct_change` of Polars goes back to the last value there is."))
for name, (polars, pandas) in dict(average=("average", "average"), minimum=("min", "min"), maximum=("max", "max"), dense=("dense", "dense"), ordinal=("ordinal", "first")).items():
    select("ranked." + name, dict(ints=i.rank(polars), descending=i.rank(polars, descending=True), floats=y.rank(polars), text=text.rank(polars), keyed=i.rank(polars).over("key")),
           lambda t, m=pandas: dict(ints=t.d.int.rank(method=m), descending=t.d.int.rank(method=m, ascending=False), floats=t.d.y.rank(method=m), keyed=keyed(t.d)["int"].rank(method=m)))
select("ranked.nan", dict(x=x.rank("min")), "to it NaN is missing, and has no rank")

# Time.

PARTS = {
    "year": ("year", "year"), "quarter": ("quarter", "quarter"), "month": ("month", "month"), "week": ("week", None), "isoYear": ("iso_year", None),
    "day": ("day", "day"), "dayOfYear": ("ordinal_day", "dayofyear"), "weekday": ("weekday", None),
    "hour": ("hour", "hour"), "minute": ("minute", "minute"), "second": ("second", "second"), "millisecond": ("millisecond", None),
    "microsecond": ("microsecond", "microsecond"), "nanosecond": ("nanosecond", None),
}


def add_parts():
    for name, (polars, pandas) in PARTS.items():
        columns = ["day", "at", "there"] if name in list(PARTS)[:8] else ["at", "there"]

        def by_pandas(t, name=name, pandas=pandas, columns=columns):
            if pandas:
                return {c: getattr(t.d[c].dt, pandas) for c in columns}
            return {c: t.d[c].dt.isocalendar()[{"week": "week", "isoYear": "year", "weekday": "day"}[name]] for c in columns}
        differs = {
            "weekday": (("pandas", "the number of a weekday", "Monday is 1 and Sunday 7, as in ISO 8601 and Polars; in pandas's `dayofweek` Monday is 0."),),
            "nanosecond": (("pandas", "the nanosecond of a time", "It is that of the second, as in Polars; in pandas that of the microsecond, which has no millisecond at all."),),
        }.get(name, ())
        select("time." + name, {c: getattr(col(c).dt, polars)() for c in columns}, by_pandas if pandas or name in ("week", "isoYear", "weekday") else "its is of another unit", *differs)


add_parts()
STEPS = {"year": ("1y", None), "quarter": ("1q", None), "month": ("1mo", None), "fiveMonths": ("5mo", None), "week": ("1w", None), "day": ("1d", "D"),
         "hour": ("1h", "h"), "sixHours": ("6h", "6h"), "quarterHour": ("15m", "15min"), "second": ("1s", "s")}
for name, (polars, pandas) in STEPS.items():
    select("truncated." + name, dict(at=at.dt.truncate(polars), there=there.dt.truncate(polars)),
           (lambda t, p=pandas: dict(at=t.d["at"].dt.floor(p), **({} if p in ("6h", "D") else dict(there=t.d.there.dt.floor(p, ambiguous=t.folds))))) if pandas else "its floor has no calendar steps")
select("truncated.dates", dict(month=day.dt.truncate("1mo"), fortnight=day.dt.truncate("2w"), tenDays=day.dt.truncate("10d")), lambda t: dict(month=t.d.day.dt.to_period("M").dt.start_time))
select("time.withZone", dict(tokyo=there.dt.convert_time_zone("Asia/Tokyo"), hour=there.dt.convert_time_zone("Asia/Tokyo").dt.hour()),
       lambda t: dict(tokyo=t.d.there.dt.tz_convert("Asia/Tokyo"), hour=t.d.there.dt.tz_convert("Asia/Tokyo").dt.hour))
select("time.local", dict(local=there.dt.replace_time_zone(None)), lambda t: dict(local=t.d.there.dt.tz_localize(None)))


def zoned(e, which):
    """Polars has no way to move the hour that the clocks skip: an hour on, as Sable.Time has it for both."""
    zone = "Europe/Prague"
    plain = e.dt.replace_time_zone(zone, ambiguous=which, non_existent="null")
    after = (e + pl.duration(hours=1)).dt.replace_time_zone(zone, ambiguous=which, non_existent="null")
    before = (e - pl.duration(hours=1)).dt.replace_time_zone(zone, ambiguous=which, non_existent="null")
    return pl.coalesce(plain, after if which == "latest" else before)


select("time.zoned", dict(later=zoned(at, "latest"), earlier=zoned(at, "earliest"), utc=at.dt.replace_time_zone("UTC")), lambda t: dict(utc=t.d["at"].dt.tz_localize("UTC")))
select("time.arithmetic", dict(after=at + took, before=at - took, since=at - at.min(), twice=took * 2, sum=took + took),
       lambda t: dict(after=t.d["at"] + t.d.took, before=t.d["at"] - t.d.took, since=t.d["at"] - t.d["at"].min(), twice=t.d.took * 2, sum=t.d.took + t.d.took))
select("time.moved", dict(later=at + dt.timedelta(minutes=90), days=day + dt.timedelta(days=3), apart=day - day.min()),
       lambda t: dict(later=t.d["at"] + pd.Timedelta(minutes=90), days=t.d.day + pd.Timedelta(days=3), apart=t.d.day - t.d.day.min()))
select("time.compared", dict(late=at > at.mean(), last=day == day.max()), "a missing time is less and equal to nothing in it, not null")


def windows(name, every, period=None, offset=None, closed="left", pandas=None, time="at", by=None, label="left"):
    def polars(t):
        frame = t.main.filter(col(time).is_not_null()).sort(time, maintain_order=True)
        made = frame.group_by_dynamic(time, every=every, period=period, offset=offset, closed=closed, group_by=by, label=label).agg(y.sum(), pl.len().alias("rowCount"))
        if by:
            # In the order of the keys' first rows in the frame, not in the sorted one.
            first = t.main.select(by).unique(maintain_order=True).with_row_index("n")
            made = made.join(first, on=by, nulls_equal=True, maintain_order="left").sort("n", time).drop("n")
        return made

    def by_pandas(t):
        g = t.d.dropna(subset=[time]).set_index(time)["y"].resample(pandas, closed="left", label="left")
        made = pd.DataFrame(dict(y=g.sum(), rowCount=g.size()))
        return made[made.rowCount > 0].reset_index()[[time, "y", "rowCount"]]
    case("windows." + name, polars, by_pandas if pandas else "its resample has windows side by side only")


windows("days", "1d", pandas="D")
windows("months", "1mo", pandas="MS")
windows("weeks", "1w", pandas="W-MON")


def by_hand(step, every, period, has_end=False):
    """Windows that start every so many hours, with each row in all that it is in."""
    def polars(t):
        frame = t.main.filter(at.is_not_null()).select("at", "y", start=pl.concat_list(at.dt.truncate(step) - dt.timedelta(hours=every * k) for k in range(period // every + 1)))
        end = col("start") + dt.timedelta(hours=period)
        rows = frame.explode("start").filter(at <= end if has_end else at < end)
        return rows.sort("start", maintain_order=True).group_by("start", maintain_order=True).agg(y.sum(), pl.len().alias("rowCount")).rename({"start": "at"})
    return polars


case("windows.overlapping", by_hand("2d", 48, 120), "its resample has windows side by side only",
     ("Polars", "the first of windows that overlap", "Every window that has a row is there; Polars starts with the one that the first row's own step starts, and leaves out those before it."))
case("windows.apart", by_hand("1w", 168, 48), "its resample has windows side by side only",
     ("Polars", "steps of 7 days", "`.days(7)` is `.weeks(1)`, which starts on a Monday; `7d` of Polars is counted from 1970-01-01, a Thursday."))
windows("offset", "1d", offset="6h")
windows("endEdge", "6h", closed="right")
case("windows.bothEdges", by_hand("6h", 6, 6, has_end=True), "its resample has a row in one window only")
windows("zoned", "1d", time="there", pandas="D")
windows("byKey", "1w", by="key")


def every_day(t):
    at_ = t.main.filter(at.is_not_null())
    if at_.is_empty():
        return pl.DataFrame(schema={"at": pl.Datetime("us"), "end": pl.Datetime("us"), "y": pl.Float64, "rowCount": pl.Int64})
    days = at_.select(pl.datetime_range(at.min().dt.truncate("1d"), at.max().dt.truncate("1d"), "1d").alias("at"))
    made = at_.group_by(at.dt.truncate("1d")).agg(y.sum(), pl.len().alias("rowCount"))
    return days.join(made, on="at", how="left", maintain_order="left").select("at", end=at + dt.timedelta(days=1), y=y.fill_null(0.0), rowCount=col("rowCount").fill_null(0))


case("windows.empty", every_day, lambda t: t.d.dropna(subset=["at"]).set_index("at")["y"].resample("D").agg(["sum", "size"]).set_axis(["y", "rowCount"], axis=1).reset_index(),
     ("pandas", "windows without rows", "They are left out, as in Polars, unless `includesEmpty`; `resample` of pandas has them."))

# Text.

PLAIN = ("both", "patterns are texts", "A text is searched for as it is, and only a `Regex` is one; Polars and pandas read any text as a regex unless told otherwise.")
WORD, TWO, NAMED = r"[a-z]+[0-9]+", r"([a-zA-Z]+)([0-9]+)", r"(?<letters>[a-zA-Z]+)(?<digits>[0-9]+)"
s = text.str
select("text.contains", dict(plain=s.contains("a", literal=True), dot=s.contains(".", literal=True), regex=s.contains(WORD), cat=col("cat").cast(pl.String).str.contains("r", literal=True)),
       lambda t: dict(plain=t.d.text.str.contains("a", regex=False), dot=t.d.text.str.contains(".", regex=False), regex=t.d.text.str.contains(WORD)), PLAIN)
select("text.hasPrefix", dict(one=s.starts_with("a"), space=s.starts_with(" ")), lambda t: dict(one=t.d.text.str.startswith("a"), space=t.d.text.str.startswith(" ")))
select("text.hasSuffix", dict(one=s.ends_with("e"), digit=s.ends_with("1")), lambda t: dict(one=t.d.text.str.endswith("e"), digit=t.d.text.str.endswith("1")))
select("text.matchCount", dict(plain=s.count_matches("a", literal=True), regex=s.count_matches("[0-9]")), lambda t: dict(plain=t.d.text.str.count("a"), regex=t.d.text.str.count("[0-9]")))
select("text.firstMatch", dict(whole=s.extract(WORD, 0), group=s.extract(TWO, 2)), lambda t: dict(whole=t.d.text.str.extract("(" + WORD + ")")[0], group=t.d.text.str.extract(TWO)[1]))
select("text.matches", dict(text=s.extract_all(TWO)), "its findall gives the groups, in objects of Python")
select("text.captures", dict(text=pl.when(s.contains(NAMED)).then(s.extract_groups(NAMED))), lambda t: {},
       ("Polars", "groups of a regex that does not match", "`captures` is null where the regex does not match; `extract_groups` of Polars is a Struct of nulls."))
select("text.replacing", dict(all=s.replace_all("a", "<>", literal=True), first=s.replace("a", "<>", literal=True), regex=s.replace_all(TWO, "${2}${1}"), plain=s.replace_all(".", "$1", literal=True)),
       lambda t: dict(all=t.d.text.str.replace("a", "<>", regex=False), first=t.d.text.str.replace("a", "<>", n=1, regex=False), regex=t.d.text.str.replace(TWO, r"\2\1", regex=True)))
select("text.split", dict(text=s.split(" ")), lambda t: dict(text=t.d.text.str.split(" ", regex=False)))
select("text.trimmed", dict(both=s.strip_chars(), start=s.strip_chars_start(), end=s.strip_chars_end()), lambda t: dict(both=t.d.text.str.strip(), start=t.d.text.str.lstrip(), end=t.d.text.str.rstrip()))
select("text.trimmedSet", dict(both=s.strip_chars("ae "), start=s.strip_chars_start("ae "), end=s.strip_chars_end("ae1")), lambda t: dict(both=t.d.text.str.strip("ae "), start=t.d.text.str.lstrip("ae "), end=t.d.text.str.rstrip("ae1")))
select("text.trimmingPrefix", dict(prefix=s.strip_prefix("a"), suffix=s.strip_suffix("1")), lambda t: dict(prefix=t.d.text.str.removeprefix("a"), suffix=t.d.text.str.removesuffix("1")))
select("text.uppercased", dict(text=s.to_uppercase()), lambda t: dict(text=t.d.text.str.upper()),
       ("pandas", "letters that become several", "Case changes as Unicode has it, as in Polars: `ﬁ` becomes `FI`, and a final `Σ` `ς`. So it is in pandas with its texts of Python, and not with those of Arrow."))
select("text.lowercased", dict(text=s.to_lowercase()), lambda t: dict(text=t.d.text.str.lower()))
case("text.titlecased", lambda t: t.main.select(text=text.map_elements(words_titled, return_dtype=pl.String)), "its title breaks words as Python does",
     ("both", "what a word is in `titlecased`", "Words are Unicode's (UAX 29): `it's` and `a.b` are one each. Polars and Python start a word after anything that is no letter."))
select("text.caseFolded", dict(text=text.map_elements(str.casefold, return_dtype=pl.String)), lambda t: dict(text=t.d.text.str.casefold()))
select("text.normalized", {k: s.normalize(k.upper()) for k in ("nfc", "nfd", "nfkc", "nfkd")}, lambda t: {k: t.d.text.str.normalize(k.upper()) for k in ("nfc", "nfd", "nfkc", "nfkd")})
select("text.length", dict(bytes=s.len_bytes(), scalars=s.len_chars()), lambda t: dict(scalars=t.d.text.str.len()))
select("text.concatenated", dict(joined=key + "-" + text), lambda t: dict(joined=t.d.key + "-" + t.d.text))


def words_titled(value):
    """Python's own words, but that an apostrophe between letters ends none and a digit is of its word."""
    words, inside = [], False
    for at_, c in enumerate(value):
        letter = c.isalnum() or c == "\u0301"
        joins = inside and c in "'\u2019." and at_ + 1 < len(value) and value[at_ + 1].isalpha()
        words.append([c]) if not inside else words[-1].append(c)
        inside = letter or joins

    def titled(word):
        first = next((at_ for at_, c in enumerate(word) if c.isalpha()), None)
        return word if first is None else word[:first] + word[first].title() + word.lower()[first + len(word[first].lower()):]
    return "".join(titled("".join(w)) for w in words)


# Nulls and duplicates.

select("clean.filled", dict(value=i.fill_null(0), column=i.fill_null(j), mean=y.fill_null(y.mean()), text=text.fill_null("?")),
       lambda t: dict(value=t.d.int.fillna(0), column=t.d.int.fillna(t.d.small), mean=t.d.y.fillna(t.d.y.mean()), text=t.d.text.fillna("?")))
select("clean.filledForward", dict(all=i.forward_fill(), one=i.forward_fill(1), text=text.forward_fill(), keyed=i.forward_fill().over("key")),
       lambda t: dict(all=t.d.int.ffill(), one=t.d.int.ffill(limit=1), text=t.d.text.ffill(), keyed=keyed(t.d)["int"].ffill()))
select("clean.filledBackward", dict(all=i.backward_fill(), one=i.backward_fill(1), keyed=i.backward_fill().over("key")),
       lambda t: dict(all=t.d.int.bfill(), one=t.d.int.bfill(limit=1), keyed=keyed(t.d)["int"].bfill()))
select("clean.interpolated", dict(ints=i.interpolate(), floats=y.interpolate()), lambda t: dict(floats=t.d.y.interpolate(limit_area="inside")),
       ("pandas", "nulls after the last value", "`interpolated` leaves those before the first and after the last value, as Polars does; pandas fills those after it unless told `limit_area=\"inside\"`."))
select("clean.isDuplicated", dict(first=~i.is_first_distinct(), last=~i.is_last_distinct(), none=i.is_duplicated(), floats=x.is_duplicated()),
       lambda t: dict(first=t.d.int.duplicated(), last=t.d.int.duplicated(keep="last"), none=t.d.int.duplicated(keep=False)))
case("clean.droppingNulls", lambda t: t.main.drop_nulls(), "to it NaN is missing too")
case("clean.droppingNullsIn", lambda t: t.main.drop_nulls(["int", "y"]), lambda t: t.d.dropna(subset=["int", "y"])[["id"]])
for name, (polars, pandas) in dict(first=("first", "first"), last=("last", "last"), none=("none", False)).items():
    case("clean.unique." + name, lambda t, k=polars: t.main.unique(["key", "small"], keep=k, maintain_order=True), lambda t, k=pandas: t.d.drop_duplicates(["key", "small"], keep=k)[["id"]])
case("clean.uniqueRows", lambda t: t.main.select("key", "flag").unique(maintain_order=True), lambda t: t.d[["key", "flag"]].drop_duplicates())


def counts(t, keys, name):
    return t.main.group_by(keys, maintain_order=True).agg(pl.len().alias(name)).sort(name, descending=True, maintain_order=True)


case("clean.valueCounts", lambda t: counts(t, ["key"], "count"), lambda t: t.d.key.value_counts(dropna=False).reset_index()[["count"]],
     ("pandas", "nulls in `valueCounts`", "Null is counted as any value, as in Polars; pandas leaves it out unless told `dropna=False`."))
case("clean.valueCountsOfTwo", lambda t: counts(t, ["key", "flag"], "n"), lambda t: t.d[["key", "flag"]].value_counts(dropna=False).reset_index(name="n")[["n"]])

# Statistics.


def described(t):
    rows = []
    for name in ("int", "y"):
        c = t.main[name].cast(pl.Float64)
        rows.append([c.count(), c.null_count(), c.mean(), c.std(), c.min(), *(c.quantile(q, interpolation="linear") for q in (0.25, 0.5, 0.75)), c.max()])
    names = ["count", "nullCount", "mean", "standardDeviation", "min", "25%", "50%", "75%", "max"]
    return pl.DataFrame({"statistic": names, "int": [None if v is None else float(v) for v in rows[0]], "y": [None if v is None else float(v) for v in rows[1]]}, schema={"statistic": pl.String, "int": pl.Float64, "y": pl.Float64})


def described_others(t):
    k, d = t.main["key"], t.main["day"]
    middle = d.cast(pl.Datetime("ms")).mean()
    n = [None] * 3
    return pl.DataFrame({
        "statistic": ["count", "nullCount", "mean", "standardDeviation", "min", "25%", "50%", "75%", "max"],
        "key": [str(k.count()), str(k.null_count()), None, None, k.min(), *n, k.max()],
        "day": [str(d.count()), str(d.null_count()), None if middle is None else middle.isoformat(timespec="milliseconds").rstrip("0").removesuffix("."), None, *(None if v is None else str(v) for v in (d.min(), *n, d.max()))],
    }, schema={"statistic": pl.String, "key": pl.String, "day": pl.String})


case("statistics.described", described, lambda t: t.d[["int", "y"]].astype("float64").describe().reindex(["count", "none", "mean", "std", "min", "25%", "50%", "75%", "max"]).assign(
    int=lambda d: d.int.where(d.index != "none", t.d.int.isna().sum()), y=lambda d: d.y.where(d.index != "none", t.d.y.isna().sum())))
case("statistics.describedOthers", described_others, "its summary of texts has other rows")
NUMBERS = ["int", "y", "id"]


def matrix(t, of):
    frame = t.main.select(NUMBERS).cast(pl.Float64)
    return pl.DataFrame({"column": NUMBERS, **{b: [frame.select(of(a, b)).item() for a in NUMBERS] for b in NUMBERS}}, schema={"column": pl.String, **{b: pl.Float64 for b in NUMBERS}})


case("statistics.correlations", lambda t: matrix(t, correlated), lambda t: t.d[NUMBERS].astype("float64").corr(), tolerance=1e-8)
case("statistics.covariances", lambda t: matrix(t, pl.cov), lambda t: t.d[NUMBERS].astype("float64").cov(), tolerance=1e-8)


def histogram(bins, span):
    def polars(t):
        values = t.main["y"].drop_nulls().drop_nans().to_numpy()
        values = values[np.isfinite(values)]
        counts, edges = np.histogram(values, bins=bins, range=span)
        return pl.DataFrame({"start": edges[:-1], "end": edges[1:], "count": counts.astype("int64")})
    return polars


BINS = ("both", "the edges of a histogram's bins", "`histogram` is NumPy's, which the case is compared with: a bin has its start and not its end, but the last has both. `hist` of Polars and `cut` of pandas have the end and not the start.")
case("statistics.histogram", histogram(8, None), "NumPy's is what it is compared with", BINS)
case("statistics.histogramOverRange", histogram(5, (-1, 1)), "NumPy's is what it is compared with")
