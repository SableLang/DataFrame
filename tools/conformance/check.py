#!/usr/bin/env python3
"""Compares the results of this package with those of Polars and pandas (#28).

    python3 -m venv target/conformance && target/conformance/bin/pip install -r tools/conformance/requirements.txt
    target/conformance/bin/python tools/conformance/check.py

Makes frames of random values with nulls, NaN, infinities, repeated keys and texts of
many kinds, has the Sable program beside this work out every case on them (both at
once and as lazy queries), and compares each with what cases.py makes with the
libraries: names, kinds of types, values and the order of rows with Polars; values
with pandas. Fails for a result that differs, for a case only one side has, and for a
public operation of the package that no case uses.

    --seed N          frames of other values
    --rows N,N,...    of these lengths
    --only TEXT       the cases with the text in their names
    --differences     prints docs/conformance.md instead: where the libraries and the
                      package differ; --check-differences compares it with the file
"""
import argparse
import datetime as dt
import decimal
import math
import pathlib
import random
import re
import shutil
import subprocess
import sys
import warnings

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "target" / "conformance-data"
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import polars as pl  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.ipc  # noqa: E402

import cases  # noqa: E402

WORDS = ["apple", "Äpfel", "it's", "straße", "id12", "abc123 def4", "a.b.c", "  lead", "trail  ", "", "été", "ﬁne", "ΟΔΟΣ", "naïve café",
         "x1", "banana", "ALL CAPS", "日本語 text", "a a a", "ae", "emoji 😀 ok", "tab\tnew", " wide ", "1", "ab1", "Zebra-crossing", "o'clock"]
KEYS, COLOURS = ["a", "b", "c", "d", "e"], ["red", "green", "blue", "amber"]
DIGITS = ["12", "-3", "4.5", "x", "", "1e3", "007", "+8", "99999999999999999999", "-0.25"]


def frames(seed, n):
    """The frames that the cases are of."""
    r = random.Random(seed)

    def column(make, type_, nulls=0.12, count=n):
        return pa.array([None if r.random() < nulls else make() for _ in range(count)], type_)

    def some_float():
        roll = r.random()
        return math.nan if roll < 0.04 else r.choice([math.inf, -math.inf]) if roll < 0.06 else r.choice([0.0, -0.0]) if roll < 0.1 else float(r.randint(-3, 3)) if roll < 0.4 else r.gauss(0, 10)

    def money(digits, scale):
        return lambda: decimal.Decimal(r.randint(-10 ** digits, 10 ** digits)).scaleb(-scale)

    # Two years about changes of the clocks, some times on them, some the same.
    start = dt.datetime(2024, 12, 20)
    near = [dt.datetime(2025, 3, 30, 2, 30), dt.datetime(2025, 10, 26, 2, 15), dt.datetime(2025, 1, 1), dt.datetime(2025, 3, 30), dt.datetime(2025, 10, 26, 6)]

    def moment():
        return r.choice(near) if r.random() < 0.15 else start + dt.timedelta(microseconds=r.randrange(400 * 86400 * 10 ** 6))

    zone = "Europe/Prague"
    epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    main = pa.table({
        "id": pa.array(range(n), pa.int64()),
        "int": column(lambda: r.randint(-50, 50), pa.int64()),
        "small": column(lambda: r.randint(0, 12), pa.int64()),
        "tiny": column(lambda: r.randint(-20, 20), pa.int8()),
        "uint": column(lambda: r.randint(0, 2 ** 32 - 1), pa.uint32()),
        "big": column(lambda: r.randint(2 ** 40, 2 ** 60), pa.int64(), 0),
        "x": column(some_float, pa.float64()),
        "y": column(lambda: r.gauss(0, 2), pa.float64()),
        "f": column(lambda: r.choice([math.nan, 1.5]) if r.random() < 0.01 else r.gauss(0, 3), pa.float32()),
        "flag": column(lambda: r.random() < 0.5, pa.bool_()),
        "flag2": column(lambda: r.random() < 0.5, pa.bool_()),
        "key": column(lambda: r.choice(KEYS), pa.string()),
        "cat": column(lambda: r.choice(COLOURS), pa.string()).dictionary_encode(),
        "text": column(lambda: r.choice(WORDS) + (r.choice(WORDS) if r.random() < 0.3 else ""), pa.string()),
        "digits": column(lambda: r.choice(DIGITS), pa.string()),
        "day": column(lambda: dt.date(2023, 12, 25) + dt.timedelta(days=r.randrange(800)), pa.date32()),
        "at": column(moment, pa.timestamp("us")),
        "there": column(lambda: int((moment().replace(tzinfo=dt.timezone.utc) - epoch) / dt.timedelta(microseconds=1)), pa.timestamp("us", zone)),
        "took": column(lambda: dt.timedelta(microseconds=r.randint(-10 ** 11, 10 ** 11)), pa.duration("us")),
        "money": column(money(7, 2), pa.decimal128(12, 2)),
        "rate": column(lambda: money(5, 3)() or decimal.Decimal(1), pa.decimal128(6, 3)),
        "items": column(lambda: [None if r.random() < 0.1 else r.randint(0, 9) for _ in range(r.randint(0, 4))], pa.list_(pa.int64())),
        "pair": column(lambda: {"a": r.randint(0, 2), "b": r.choice(["p", "q", None])}, pa.struct([("a", pa.int64()), ("b", pa.string())])),
    })
    few = min(n, 30)
    other = pa.table({
        "small": column(lambda: r.randint(5, 18), pa.int64(), count=few),
        "name": column(lambda: r.choice(KEYS), pa.string(), count=few),
        "w": column(some_float, pa.float64(), count=few),
        "v": pa.array(range(few), pa.int64()),
        "key": column(lambda: r.choice(KEYS), pa.string(), count=few),
    })
    some = min(n, 200)
    quotes = pa.table({
        "at": column(lambda: r.gauss(0, 2), pa.float64(), 0.05, some),
        "key": column(lambda: r.choice(KEYS), pa.string(), 0.05, some),
        "price": pa.array(range(some), pa.int64()),
    })
    wide = pa.table({"shop": column(lambda: r.choice(KEYS), pa.string()), **{m: column(lambda: r.randint(0, 99), pa.int64()) for m in ("may", "june", "july")}})
    return {"main": main, "other": other, "quotes": quotes, "wide": wide}


def to_pandas(table):
    """With the types of pandas that have nulls apart, but for floats, whose NaN they are."""
    out = {}
    for name, values in zip(table.column_names, table.columns):
        kind = values.type
        if pa.types.is_integer(kind):
            out[name] = values.to_pandas(types_mapper={kind: {pa.int8(): pd.Int8Dtype(), pa.uint32(): pd.UInt32Dtype()}.get(kind, pd.Int64Dtype())}.get)
        elif pa.types.is_boolean(kind):
            out[name] = values.to_pandas(types_mapper={kind: pd.BooleanDtype()}.get)
        elif pa.types.is_string(kind):
            out[name] = values.to_pandas(types_mapper={kind: pd.StringDtype("python", na_value=pd.NA)}.get)
        elif pa.types.is_date(kind):
            out[name] = values.cast(pa.timestamp("us")).to_pandas()
        elif pa.types.is_decimal(kind):
            out[name] = values.to_pandas(types_mapper={kind: pd.ArrowDtype(kind)}.get)
        else:
            out[name] = values.to_pandas()
    return pd.DataFrame(out)


class Tables:
    def __init__(self, seed, n):
        self.n, self.arrow = n, frames(seed, n)
        self.main, self.other, self.quotes, self.wide = (pl.from_arrow(self.arrow[k]) for k in ("main", "other", "quotes", "wide"))
        self.d, self.other_d, self.quotes_d, self.wide_d = (to_pandas(self.arrow[k]) for k in ("main", "other", "quotes", "wide"))
        # Which times of 'there' are the first of an hour that the clocks show twice.
        self.folds = np.array([v is not None and v.fold == 0 for v in self.arrow["main"]["there"].to_pylist()], dtype=bool)

    def write(self, folder):
        shutil.rmtree(folder, ignore_errors=True)
        (folder / "out").mkdir(parents=True)
        for name, table in self.arrow.items():
            with pa.ipc.new_file(folder / f"{name}.arrow", table.schema) as out:
                out.write_table(table)


UNITS = {"s": 10 ** 9, "ms": 10 ** 6, "us": 1000, "ns": 1}


def plain(values):
    """An Arrow column as a kind of type and a list of Python's values; times are counts of nanoseconds."""
    if isinstance(values, pa.ChunkedArray):
        values = values.combine_chunks()
    if isinstance(values, pa.ChunkedArray):
        values = pa.concat_arrays(values.chunks) if values.num_chunks else pa.array([], values.type)
    kind = values.type
    if pa.types.is_dictionary(kind):
        return plain(values.dictionary_decode())
    if pa.types.is_boolean(kind):
        return "bool", values.to_pylist()
    if pa.types.is_integer(kind):
        return "int", values.to_pylist()
    if pa.types.is_floating(kind):
        return "float", values.to_pylist()
    if pa.types.is_decimal(kind):
        return "decimal", values.to_pylist()
    if pa.types.is_date32(kind):
        return "date", [None if v is None else v * 86400 * 10 ** 9 for v in values.cast(pa.int32()).to_pylist()]
    if pa.types.is_timestamp(kind) or pa.types.is_duration(kind):
        name = "duration" if pa.types.is_duration(kind) else f"datetime in {kind.tz}" if kind.tz else "datetime"
        return name, [None if v is None else v * UNITS[kind.unit] for v in values.cast(pa.int64()).to_pylist()]
    if pa.types.is_list(kind) or pa.types.is_large_list(kind):
        inner = plain(values.flatten())
        lengths, at, out = values.value_lengths().to_pylist(), 0, []
        for length in lengths:
            out.append(None if length is None else inner[1][at:at + length])
            at += length or 0
        return f"list of {inner[0]}", out
    if pa.types.is_struct(kind):
        names = [field.name for field in kind]
        inner = [plain(values.field(k)) for k in range(len(names))]
        return "struct of " + ", ".join(f"{n} {k[0]}" for n, k in zip(names, inner)), [
            row if row is None else tuple(k[1][at] for k in inner) for at, row in enumerate(values.to_pylist())]
    if pa.types.is_null(kind):
        return "null", values.to_pylist()
    return "text", values.cast(pa.string()).to_pylist()


def same(a, b, tolerance, nan_is_null=False):
    if nan_is_null:
        a, b = (None if isinstance(v, float) and math.isnan(v) else v for v in (a, b))
    if a is None or b is None:
        return a is b
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(same(p, q, tolerance, nan_is_null) for p, q in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        a, b = float(a), float(b)
        return a == b or (math.isnan(a) and math.isnan(b)) or math.isclose(a, b, rel_tol=tolerance, abs_tol=tolerance)
    return a == b


def rank(row):
    """To put rows in one order that a rounding does not change."""
    return repr([None if v is None else f"{float(v):.6g}" if isinstance(v, (int, float, decimal.Decimal)) else v for v in row])


def compare(case, ours, theirs, with_pandas=False):
    """What is different first, or nothing."""
    names = list(theirs)
    if not with_pandas and list(ours) != names:
        return f"columns {list(ours)} and not {names}"
    if [n for n in names if n not in ours]:
        return f"columns {list(ours)} lack one of {names}"
    for name in names:
        (kind, values), (their_kind, expected) = ours[name], theirs[name]
        if not with_pandas and kind != their_kind:
            return f"'{name}' is {kind} and not {their_kind}"
        if len(values) != len(expected):
            return f"{len(values)} rows and not {len(expected)}"
    mine, expected = [list(zip(*(side[n][1] for n in names))) for side in (ours, theirs)]
    if not case.ordered:
        mine, expected = sorted(mine, key=rank), sorted(expected, key=rank)
    for at, (a, b) in enumerate(zip(mine, expected)):
        for name, v, w in zip(names, a, b):
            if not same(v, w, case.tolerance, with_pandas):
                return f"'{name}' in row {at} is {v!r} and not {w!r}"
    return None


def of_pandas(made):
    out = {}
    for name, values in made.items():
        series = pd.Series(values).reset_index(drop=True)
        if isinstance(series.dtype, pd.DatetimeTZDtype):
            series = series.dt.tz_convert("UTC")
        out[name] = plain(pa.Array.from_pandas(series))
    return out


def check(tables, folder, only):
    failures, done = [], 0
    written = {p.name.rsplit(".", 1)[0] for p in (folder / "out").iterdir()}
    known = set(cases.CASES)
    for name in sorted({w.removesuffix("@lazy") for w in written} ^ known):
        failures.append(f"{name}: a case that only {'cases.py' if name in known else 'the Sable program'} has")
    for name, case in cases.CASES.items():
        if only not in name:
            continue
        try:
            expected = case.polars(tables)
        except Exception as error:
            failures.append(f"{name}: Polars threw {type(error).__name__}: {error}")
            continue
        theirs = {n: plain(c) for n, c in zip(expected.columns, expected.to_arrow().columns)} if isinstance(expected, pl.DataFrame) else None
        by_pandas = None
        if callable(case.pandas) and tables.n:
            try:
                by_pandas = of_pandas(case.pandas(tables))
            except Exception as error:
                failures.append(f"{name}: pandas threw {type(error).__name__}: {error}")
        for run in (name, name + "@lazy"):
            if run not in written:
                continue
            done += 1
            error = folder / "out" / f"{run}.error"
            if theirs is None or error.exists():
                text = error.read_text() if error.exists() else None
                if theirs is not None:
                    failures.append(f"{run}: threw {text}")
                elif text is None or expected.text not in text:
                    failures.append(f"{run}: {text or 'threw nothing'}, and not an error with '{expected.text}'")
                continue
            with pa.ipc.open_file(folder / "out" / f"{run}.arrow") as file:
                table = file.read_all()
            ours = {n: plain(c) for n, c in zip(table.column_names, table.columns)}
            for library, result in (("Polars", theirs), ("pandas", by_pandas)):
                different = result is not None and compare(case, ours, result, library == "pandas")
                if different:
                    failures.append(f"{run}, {library}: {different}")
    return failures, done


# Public functions that are no operation on a frame's values, or have tools of their own, and
# collationKey, which neither library has.
OTHERS = re.compile(r"^(read|parse|scan|write|to[A-Z]|format$|print$|field$|collect$|explain$|schema$|lazy$|withRows|hash$|description$|differences$|xlsxSheetNames$|"
                    r"column$|table$|collationKey$|row$|value$|isNull$|chunk|index|append|finish|next$|make|element$)")


def uncovered():
    """Operations of the package that the Sable program does not name."""
    program = "\n".join(p.read_text(encoding="utf-8") for p in sorted((HERE / "src").glob("*Cases.sb")))
    missing = []
    for path in sorted((ROOT / "src").rglob("*.sb")):
        if not re.match(r"(Expr|DataFrame|GroupedFrame|LazyFrame|LazyGroupedFrame)(\+\w+)?\.sb$", path.name):
            continue
        for match in re.finditer(r"^    public (?:static )?(?:fn (\w+)|var (\w+)|(?:prefix )?operator (\S+))", path.read_text(encoding="utf-8"), re.M):
            name = next(g for g in match.groups() if g)
            if OTHERS.match(name) or name in ("columnCount", "rowCount", "rows", "groupCount", "columns"):
                continue
            used = re.search(rf"(?<=[ (\[]){re.escape(name)}(?=[ a-z])", program) if match.group(3) else re.search(rf"\.{name}\b", program)
            if not used:
                missing.append(f"{path.relative_to(ROOT)}: '{name}' is in no case")
    return missing


def differences():
    lines = [
        "# Results beside those of Polars and pandas",
        "",
        "Results are those of Polars and pandas on the same input, but for what is below. `tools/conformance/check.py`",
        f"compares {len(cases.CASES)} cases with both on random frames, of every operation of expressions, frames, groups, joins,",
        "windows, time and text, each at once and as a lazy query. It was made with",
        f"Polars {pl.__version__} and pandas {pd.__version__}. Integers may be of another width: counts are I64.",
        "",
        "This file is written by `check.py --differences`, from the notes beside the cases: change it there.",
        "",
    ]
    for who, title in (("both", "Unlike both"), ("Polars", "Unlike Polars, as pandas where it has it"), ("pandas", "Unlike pandas, as Polars")):
        lines += [f"## {title}", "", "| What | How it is |", "|---|---|"]
        seen = set()
        for case in cases.CASES.values():
            for library, what, how in case.differs:
                if library == who and what not in seen:
                    seen.add(what)
                    lines.append(f"| {what} | {how.replace('|', chr(92) + '|')} |")
        lines.append("")
    return "\n".join(lines)


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--seed", type=int, default=28)
    ask.add_argument("--rows", default="0,1,2,40,1000,5000")
    ask.add_argument("--only", default="")
    ask.add_argument("--differences", action="store_true")
    ask.add_argument("--check-differences", action="store_true")
    options = ask.parse_args()
    if options.differences:
        print(differences(), end="")
        return 0
    failures = uncovered()
    if options.check_differences and (ROOT / "docs" / "conformance.md").read_text(encoding="utf-8") != differences():
        failures.append("docs/conformance.md is not what 'check.py --differences' prints")

    warnings.simplefilter("ignore")
    subprocess.run(["sable", "build", "--release"], cwd=HERE, check=True)
    folders, done = [], 0
    for at, n in enumerate(map(int, options.rows.split(","))):
        folder = OUT / f"{n}"
        tables = Tables(options.seed + at, n)
        tables.write(folder)
        folders.append((n, tables, folder))
    suffix = ".exe" if sys.platform == "win32" else ""
    subprocess.run([str(HERE / "target" / "release" / f"conformance{suffix}"), *(str(f) for _, _, f in folders)], check=True)
    for n, tables, folder in folders:
        found, count = check(tables, folder, options.only)
        failures += [f"{n} rows, {f}" for f in found]
        done += count
    for failure in failures:
        print(failure)
    print(f"{done} results of {len(cases.CASES)} cases compared, {len(failures)} of them not as expected")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
