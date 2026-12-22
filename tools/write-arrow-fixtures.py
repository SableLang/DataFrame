#!/usr/bin/env python3
"""Writes the Arrow files and streams that tests/Arrow reads, and what is in them.

    python3 tools/write-arrow-fixtures.py

The files are in tests/data/arrow, as pyarrow writes them: pip install pyarrow. It
writes a line for each to expected.txt: its name, its rows, its columns, and the
CRC-32 of all its values as text, as pyarrow has them. The tests make the same text.
"""
import datetime as dt
import decimal
import os
import random
import struct
import zlib

import pyarrow as pa
import pyarrow.feather as feather

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tests", "data", "arrow")
ROWS = 300


def maybe(values, share=0.1):
    return [None if random.random() < share else v for v in values]


def whole(bits, n):
    return [random.randrange(-2 ** (bits - 1), 2 ** (bits - 1)) for _ in range(n)]


def natural(bits, n):
    return [random.randrange(2 ** bits) for _ in range(n)]


def decimals(digits, n):
    context = decimal.Context(prec=60)
    return [decimal.Decimal(random.randrange(-10 ** digits + 1, 10 ** digits)).scaleb(-2, context) for _ in range(n)]


def words(n, longest=9):
    return ["".join(random.choices("abé漢 ", k=random.randrange(longest))) for _ in range(n)]


def simple(n):
    """Every type that has nothing in it."""
    raw = lambda values, t: pa.Array.from_buffers(t, n, [None, pa.py_buffer(values)])
    numbers = range(n)
    return pa.table({
        "id": pa.array(numbers, pa.int64()),
        "nothing": pa.nulls(n),
        "flag": pa.array(maybe([random.random() < 0.5 for _ in numbers]), pa.bool_()),
        **{f"i{b}": pa.array(maybe(whole(b, n)), getattr(pa, f"int{b}")()) for b in (8, 16, 32, 64)},
        **{f"u{b}": pa.array(maybe(natural(b, n)), getattr(pa, f"uint{b}")()) for b in (8, 16, 32, 64)},
        "f16": pa.array(maybe([random.randrange(-99, 99) / 8 for _ in numbers]), pa.float16()),
        "f32": pa.array(maybe([random.gauss(0, 9) for _ in numbers]), pa.float32()),
        "f64": pa.array(maybe([random.gauss(0, 9) for _ in numbers]), pa.float64()),
        "text": pa.array(maybe(words(n)), pa.string()),
        "largeText": pa.array(maybe(words(n)), pa.large_string()),
        "textView": pa.array(maybe(words(n, 30)), pa.string_view()),
        "bytes": pa.array(maybe([random.randbytes(random.randrange(5)) for _ in numbers]), pa.binary()),
        "largeBytes": pa.array(maybe([random.randbytes(random.randrange(5)) for _ in numbers]), pa.large_binary()),
        "bytesView": pa.array(maybe([random.randbytes(random.randrange(40)) for _ in numbers]), pa.binary_view()),
        "fixed": pa.array(maybe([random.randbytes(5) for _ in numbers]), pa.binary(5)),
        "d32": pa.array(maybe(decimals(5, n)), pa.decimal32(5, 2)),
        "d64": pa.array(maybe(decimals(15, n)), pa.decimal64(15, 2)),
        "d128": pa.array(maybe(decimals(38, n)), pa.decimal128(38, 2)),
        "d256": pa.array(maybe(decimals(38, n)), pa.decimal256(38, 2)),
        "date": pa.array(maybe([i * 37 - 5000 for i in numbers]), pa.date32()),
        "date64": pa.array(maybe([(i * 37 - 5000) * 86_400_000 for i in numbers]), pa.date64()),
        **{f"clock{u}": pa.array(maybe([i * 123 for i in numbers]), t) for u, t in [("s", pa.time32("s")), ("ms", pa.time32("ms")), ("us", pa.time64("us")), ("ns", pa.time64("ns"))]},
        **{f"at{u}": pa.array(maybe([i * 10 ** 9 - 5 for i in numbers]), pa.timestamp(u)) for u in ("s", "ms", "us", "ns")},
        "zoned": pa.array(maybe([i * 10 ** 9 - 5 for i in numbers]), pa.timestamp("ms", "Europe/Berlin")),
        **{f"for{u}": pa.array(maybe([i * 10 ** 9 - 5 for i in numbers]), pa.duration(u)) for u in ("s", "ms", "us", "ns")},
        "months": pa.array(maybe([pa.MonthDayNano([i, -i, i * 10 ** 9]) for i in numbers]), pa.month_day_nano_interval()),
        "whole": pa.array(numbers, pa.int16()),
        "allNull": pa.array([None] * n, pa.string()),
    })


def nested(n):
    item = pa.struct([("x", pa.int32()), ("tags", pa.list_(pa.string()))])
    numbers = range(n)
    short = lambda: maybe(range(random.randrange(4)), 0.2)
    ends, values, at = [], [], 0
    while at < n:
        at = min(at + random.randrange(1, 9), n)
        ends.append(at)
        values.append(None if random.random() < 0.2 else random.randrange(99))
    # Lists in no order, some of them the same.
    places = [random.randrange(90) for _ in numbers]
    sizes = [random.randrange(10) for _ in numbers]
    mask = pa.array([random.random() < 0.1 for _ in numbers])
    pool = pa.array(maybe(range(100)), pa.int32())
    return pa.table({
        "id": pa.array(numbers, pa.int64()),
        "list": pa.array(maybe([short() for _ in numbers]), pa.list_(pa.int32())),
        "largeList": pa.array(maybe([maybe(words(random.randrange(4))) for _ in numbers]), pa.large_list(pa.string())),
        "pair": pa.array(maybe([[i, None if i % 5 == 0 else -i] for i in numbers]), pa.list_(pa.int64(), 2)),
        "view": pa.ListViewArray.from_arrays(pa.array(places, pa.int32()), pa.array(sizes, pa.int32()), pool, mask=mask),
        "largeView": pa.array(maybe([short() for _ in numbers]), pa.large_list_view(pa.int32())),
        "deep": pa.array(maybe([maybe([list("xyz"[:random.randrange(4)]) for _ in range(random.randrange(3))]) for _ in numbers]), pa.list_(pa.list_(pa.string()))),
        "items": pa.array(maybe([[{"x": i, "tags": ["t", None][:random.randrange(3)]} for i in maybe(range(random.randrange(3)))] for _ in numbers]), pa.list_(item)),
        "struct": pa.array(maybe([{"x": i, "tags": None if i % 3 else ["s"] * (i % 4)} for i in numbers]), item),
        "viewed": pa.array(maybe([{"a": w, "b": b"long enough to be elsewhere" if i % 2 else b""} for i, w in enumerate(words(n, 20))]), pa.struct([("a", pa.string_view()), ("b", pa.binary_view())])),
        "map": pa.array(maybe([[(f"k{i}", i if i % 2 else None) for i in range(random.randrange(3))] for _ in numbers]), pa.map_(pa.string(), pa.int32())),
        "runs": pa.RunEndEncodedArray.from_arrays(pa.array(ends, pa.int32()), pa.array(values, pa.int64())),
        "textRuns": pa.RunEndEncodedArray.from_arrays(pa.array(ends, pa.int16()), pa.array(["é" if v is None else str(v) for v in values], pa.string())),
        "last": pa.array(numbers, pa.int8() if n < 128 else pa.int32()),
    })


def coded(n):
    """Dictionaries of every sort, some within others."""
    codes = lambda size, t: pa.array(maybe([random.randrange(size) for _ in range(n)]), t)
    texts = pa.array(["a", "é", "", "long enough to be elsewhere"])
    inner = pa.DictionaryArray.from_arrays(pa.array([0, 1, None, 1, 2], pa.int8()), pa.array(["x", "y", "z"]))
    lists = pa.ListArray.from_arrays(pa.array([0, 2, 2, 5], pa.int32()), inner)
    columns = {f"{name}": pa.DictionaryArray.from_arrays(codes(4, t), texts) for name, t in [
        ("i8", pa.int8()), ("i16", pa.int16()), ("i32", pa.int32()), ("i64", pa.int64()),
        ("u8", pa.uint8()), ("u16", pa.uint16()), ("u32", pa.uint32()), ("u64", pa.uint64())]}
    columns |= {
        "ordered": pa.DictionaryArray.from_arrays(codes(3, pa.int8()), pa.array(["S", "M", "L"]), ordered=True),
        "withNull": pa.DictionaryArray.from_arrays(codes(3, pa.int8()), pa.array(["S", None, "L"])),
        "views": pa.DictionaryArray.from_arrays(codes(4, pa.int32()), texts.cast(pa.string_view())),
        "large": pa.DictionaryArray.from_arrays(codes(4, pa.int32()), texts.cast(pa.large_string())),
        "numbers": pa.DictionaryArray.from_arrays(codes(3, pa.int8()), pa.array([7, None, 9], pa.int64())),
        "moments": pa.DictionaryArray.from_arrays(codes(3, pa.int8()), pa.array([7, 8, 9], pa.timestamp("s"))),
        "lists": pa.DictionaryArray.from_arrays(codes(3, pa.int8()), lists),
        "inList": pa.ListArray.from_arrays(pa.array([i * 2 for i in range(n // 2 + 1)] + [n // 2 * 2] * (n - n // 2), pa.int32()), pa.DictionaryArray.from_arrays(codes(4, pa.int8()), texts)),
    }
    return pa.table(columns)


# As tests/Arrow has the values: numbers as they are stored, floats by their bits.
def texts(a):
    T, t = pa.types, a.type
    null = lambda v, f: "-" if v is None else f(v)
    if isinstance(a, pa.ExtensionArray):
        return texts(a.storage)
    if T.is_null(t):
        return ["-"] * len(a)
    if T.is_dictionary(t):
        values, codes = texts(a.dictionary), a.indices.to_pylist()
        return [null(c, lambda c: values[c]) for c in codes]
    if T.is_run_end_encoded(t):
        values, made = texts(a.values), []
        for end, value in zip(a.run_ends.to_pylist(), values):
            made += [value] * (min(end - a.offset, len(a)) - len(made))
        return made
    if T.is_map(t):
        return [null(v, lambda v: v) for v in lists(a, ["{" + k + "," + i + "}" for k, i in zip(texts(a.keys), texts(a.items))], a.offsets.to_pylist())]
    if T.is_list(t) or T.is_large_list(t):
        return lists(a, texts(a.values), a.offsets.to_pylist())
    if T.is_list_view(t) or T.is_large_list_view(t):
        values = texts(a.values)
        return ["-" if n else "[" + ",".join(values[o:o + s]) + "]" for n, o, s in zip(a.is_null().to_pylist(), a.offsets.to_pylist(), a.sizes.to_pylist())]
    if T.is_fixed_size_list(t):
        values, size = texts(a.values), t.list_size
        return ["-" if n else "[" + ",".join(values[(a.offset + r) * size:(a.offset + r + 1) * size]) + "]" for r, n in enumerate(a.is_null().to_pylist())]
    if T.is_struct(t):
        fields = [texts(a.field(i)) for i in range(t.num_fields)]
        return ["-" if n else "{" + ",".join(f[r] for f in fields) + "}" for r, n in enumerate(a.is_null().to_pylist())]
    if T.is_boolean(t):
        return [null(v, lambda v: str(int(v))) for v in a.to_pylist()]
    if T.is_float16(t):
        return [null(v, lambda v: str(struct.unpack("<I", struct.pack("<f", float(v)))[0])) for v in a.to_pylist()]
    if T.is_float32(t) or T.is_float64(t):
        return texts(a.view(pa.uint32() if T.is_float32(t) else pa.uint64()))
    if T.is_date64(t):
        return [null(v, lambda v: str(v // 86_400_000)) for v in a.view(pa.int64()).to_pylist()]
    if T.is_date32(t) or T.is_time32(t):
        return texts(a.view(pa.int32()))
    if T.is_timestamp(t) or T.is_time64(t) or T.is_duration(t):
        return texts(a.view(pa.int64()))
    if T.is_decimal(t):
        return [null(v, lambda v: str(int(v.scaleb(t.scale, decimal.Context(prec=80))))) for v in a.to_pylist()]
    if T.is_interval(t):
        return [null(v, lambda v: struct.pack("<iiq", *v).hex()) for v in a.to_pylist()]
    if T.is_integer(t):
        return [null(v, str) for v in a.to_pylist()]
    return [null(v, lambda v: (v if isinstance(v, bytes) else v.encode()).hex()) for v in a.to_pylist()]


def lists(a, values, offsets):
    # 'values' are all of the child's, whatever the slice is.
    return ["-" if n else "[" + ",".join(values[offsets[r]:offsets[r + 1]]) + "]" for r, n in enumerate(a.is_null().to_pylist())]


def read(path):
    with open(path, "rb") as file:
        isFile = file.read(6) == b"ARROW1"
        file.seek(0)
        return (pa.ipc.open_file if isFile else pa.ipc.open_stream)(file).read_all()


def lines(table):
    return [f"{i}:{v}" for i, column in enumerate(table.columns) for chunk in column.chunks for v in texts(chunk)]


def summary(path):
    table = read(path)
    return f"{table.num_rows} {table.num_columns} {zlib.crc32(chr(10).join(lines(table)).encode()):08x}"


def write(name, batches, schema, isFile=True, **options):
    path = os.path.join(OUT, name)
    with (pa.ipc.new_file if isFile else pa.ipc.new_stream)(path, schema, options=pa.ipc.IpcWriteOptions(**options)) as writer:
        for batch in batches:
            writer.write(batch)


def main():
    random.seed(25)
    os.makedirs(OUT, exist_ok=True)
    tables = {"simple": simple(ROWS), "nested": nested(ROWS), "coded": coded(ROWS)}
    for name, table in tables.items():
        write(f"{name}.arrow", table.to_batches(), table.schema)
        write(f"{name}-batches.arrow", table.to_batches(128), table.schema)
        write(f"{name}.arrows", table.to_batches(128), table.schema, isFile=False)
        for codec in ("lz4", "zstd"):
            write(f"{name}-{codec}.arrow", table.to_batches(200), table.schema, compression=codec)
    # As the versions before 1.0 wrote them.
    old = tables["simple"].select(["id", "flag", "text", "f64"])
    for isFile, name in [(True, "old.arrow"), (False, "old.arrows")]:
        write(name, old.to_batches(), old.schema, isFile, metadata_version=pa.ipc.MetadataVersion.V4, use_legacy_format=True)
    feather.write_feather(old, os.path.join(OUT, "feather.feather"), compression="lz4", chunksize=100)

    # Dictionaries that others replace, and that more is added to.
    def batch(values, codes):
        inner = pa.DictionaryArray.from_arrays(pa.array(codes, pa.int8()), pa.array(values))
        return pa.record_batch({"c": inner, "n": pa.array(range(len(codes)), pa.int64())})
    grown = [batch(["a"], [0, 0]), batch(["a", "b"], [1, None, 0]), batch(["a", "b", "c"], [2, 1])]
    other = [batch(["a", "b"], [1, 0]), batch(["b", "a"], [1, 0]), batch(["b", "a"], [0, 0])]
    write("deltas.arrows", grown, grown[0].schema, isFile=False, emit_dictionary_deltas=True)
    write("deltas.arrow", grown, grown[0].schema, emit_dictionary_deltas=True)
    write("replaced.arrows", other, other[0].schema, isFile=False)
    empty = tables["coded"].slice(0, 0)
    write("empty.arrow", [], empty.schema)
    write("empty.arrows", empty.to_batches(), empty.schema, isFile=False)
    union = pa.table({"u": pa.UnionArray.from_sparse(pa.array([0, 1], pa.int8()), [pa.array([1, 2]), pa.array(["a", "b"])])})
    write("union.arrow", union.to_batches(), union.schema)

    # Views of lists that are out of order; the starts of the last two, which have no values, are
    # numbers that a test finds and changes.
    starts, sizes = [2, 1, 4611686018427387905, 4611686018427387906], [1, 1, 1, 0]
    buffers = [pa.py_buffer(bytes([0b1011])), pa.py_buffer(struct.pack("<4q", *starts)), pa.py_buffer(struct.pack("<4q", *sizes))]
    views = pa.record_batch([pa.Array.from_buffers(pa.large_list_view(pa.int64()), 4, buffers, children=[pa.array([1, 2, 3])])], ["l"])
    write("list-views.arrows", [views], views.schema, isFile=False)
    # Dictionaries with a text twice, one of them with a null too.
    twice = {name: pa.DictionaryArray.from_arrays(pa.array([0, 1, 2, None, 3, 1], pa.int8()), pa.array(texts)) for name, texts in
             {"c": ["b", "a", "b", "a"], "d": ["b", None, "b", "a"]}.items()}
    repeats = pa.record_batch({**twice, "n": pa.array(range(6), pa.int64())})
    write("repeats.arrows", [repeats], repeats.schema, isFile=False)
    # Rows without a column, how many of which only the batch says.
    bare = pa.RecordBatch.from_struct_array(pa.array([{}] * 1031, pa.struct([])))
    write("no-columns.arrows", [bare], bare.schema, isFile=False)

    with open(os.path.join(OUT, "expected.txt"), "w", encoding="utf-8", newline="\n") as out:
        for name in sorted(os.listdir(OUT)):
            if name == "union.arrow":
                out.write(f"{name} ! column \"u\": it is a Union, which is not read\n")
            elif name != "expected.txt":
                out.write(f"{name} {summary(os.path.join(OUT, name))}\n")


if __name__ == "__main__":
    main()
