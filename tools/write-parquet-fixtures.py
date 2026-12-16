#!/usr/bin/env python3
"""Writes the Parquet files that tests/Parquet reads, and what is in them.

    python3 tools/write-parquet-fixtures.py [pyarrow|duckdb|spark|old|expected]...

The files are in tests/data/parquet, as pyarrow, DuckDB and Spark write them, each
of which the script needs only to write its own: pip install pyarrow duckdb pyspark,
with a Java for the last. 'expected' needs pyarrow: it reads the files there, and
with them those of Apache's parquet-testing that tools/fetch-parquet-testing.py has
fetched, and writes a line for each to expected.txt or parquet-testing.txt: its name,
its rows, its columns, and the CRC-32 of all its values as text. The tests make the
same text. What pyarrow does not read keeps the line that is there, as
does one that says after a '#' why it is another: '!' and a part of the error that is
expected, or the values by what is written of the file.
"""
import glob, os, shutil, struct, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tests", "data", "parquet")
APACHE = os.path.join(ROOT, "target", "parquet-testing")
ROWS = 300


def pyarrow():
    import datetime as dt
    import decimal, random
    import pyarrow as pa, pyarrow.parquet as pq
    random.seed(23)
    n = ROWS
    def maybe(values, share=0.1):
        return [None if random.random() < share else v for v in values]
    whole = lambda bits: [random.randrange(-2 ** (bits - 1), 2 ** (bits - 1)) for _ in range(n)]
    natural = lambda bits: [random.randrange(2 ** bits) for _ in range(n)]
    number = lambda digits: [decimal.Decimal(random.randrange(-10 ** digits + 1, 10 ** digits)).scaleb(-2, decimal.Context(prec=60)) for _ in range(n)]
    item = pa.struct([("x", pa.int32()), ("tags", pa.list_(pa.string()))])
    table = pa.table({
        "id": pa.array(range(n), pa.int64()),
        "flag": pa.array(maybe([random.random() < 0.5 for _ in range(n)]), pa.bool_()),
        "runs": pa.array([i // 50 % 2 == 0 for i in range(n)], pa.bool_()),
        **{f"i{b}": pa.array(maybe(whole(b)), getattr(pa, f"int{b}")()) for b in (8, 16, 32, 64)},
        **{f"u{b}": pa.array(maybe(natural(b)), getattr(pa, f"uint{b}")()) for b in (8, 16, 32, 64)},
        "f16": pa.array(maybe([random.randrange(-99, 99) / 8 for _ in range(n)]), pa.float16()),
        "f32": pa.array(maybe([random.gauss(0, 9) for _ in range(n)]), pa.float32()),
        "f64": pa.array(maybe([random.gauss(0, 9) for _ in range(n)]), pa.float64()),
        "text": pa.array(maybe(["".join(random.choices("abé漢 ", k=random.randrange(9))) for _ in range(n)]), pa.string()),
        "shop": pa.array([f"shop {i % 7}" for i in range(n)], pa.string()),
        "bytes": pa.array(maybe([random.randbytes(random.randrange(5)) for _ in range(n)]), pa.binary()),
        "fixed": pa.array(maybe([random.randbytes(5) for _ in range(n)]), pa.binary(5)),
        "d5": pa.array(maybe(number(5)), pa.decimal128(5, 2)),
        "d20": pa.array(maybe(number(20)), pa.decimal128(20, 2)),
        "date": pa.array(maybe([i * 37 - 5000 for i in range(n)]), pa.date32()),
        "clock": pa.array(maybe([i * 1234 for i in range(n)]), pa.time32("ms")),
        "clock64": pa.array(maybe([i * 123456 for i in range(n)]), pa.time64("us")),
        "at": pa.array(maybe([i * 10 ** 9 - 5 for i in range(n)]), pa.timestamp("ms", "Europe/Berlin")),
        "nanos": pa.array(maybe([i * 10 ** 15 - 5 for i in range(n)]), pa.timestamp("ns")),
        "nothing": pa.nulls(n),
        "list": pa.array(maybe([maybe(range(random.randrange(4)), 0.2) for _ in range(n)]), pa.list_(pa.int32())),
        "deep": pa.array(maybe([maybe([list("xyz"[:random.randrange(4)]) for _ in range(random.randrange(3))]) for _ in range(n)]), pa.list_(pa.list_(pa.string()))),
        "items": pa.array(maybe([[{"x": i, "tags": ["t", None][:random.randrange(3)]} for i in maybe(range(random.randrange(3)))] for _ in range(n)]), pa.list_(item)),
        "struct": pa.array(maybe([{"x": i, "tags": None if i % 3 else ["s"] * (i % 4)} for i in range(n)]), item),
        "map": pa.array(maybe([[(f"k{i}", i if i % 2 else None) for i in range(random.randrange(3))] for _ in range(n)]), pa.map_(pa.string(), pa.int32())),
    })
    write = lambda name, t, **options: pq.write_table(t, os.path.join(OUT, name + ".parquet"), **options)
    write("pyarrow-plain", table, use_dictionary=False, compression="none", data_page_size=200, write_batch_size=20, row_group_size=128, write_page_checksum=True)
    write("pyarrow-dictionary", table, compression="brotli", dictionary_pagesize_limit=300, data_page_size=200, write_batch_size=20, row_group_size=200, data_page_version="2.0")
    names = [f.name for f in table.schema if not pa.types.is_nested(f.type)]
    table = table.select(names)
    def encoding(t):
        if pa.types.is_boolean(t): return "RLE"
        if pa.types.is_string(t): return "DELTA_BYTE_ARRAY"
        if pa.types.is_binary(t): return "DELTA_LENGTH_BYTE_ARRAY"
        if pa.types.is_decimal(t): return "BYTE_STREAM_SPLIT"
        if pa.types.is_fixed_size_binary(t): return "DELTA_BYTE_ARRAY"
        return "BYTE_STREAM_SPLIT" if pa.types.is_floating(t) else "DELTA_BINARY_PACKED"
    encodings = {f.name: encoding(f.type) for f in table.schema if not pa.types.is_null(f.type)}
    for version, codec in [("1.0", "lz4"), ("2.0", "zstd")]:
        write(f"pyarrow-delta-v{version[0]}", table, use_dictionary=False, column_encoding=encodings, compression=codec, data_page_size=300, write_batch_size=32, data_page_version=version)


def duckdb():
    import duckdb
    c = duckdb.connect()
    c.execute("SET threads=1")
    q = f"""select i::bigint id, (i%7=0) flag, case when i%5=0 then null else (i%100)::tinyint end tiny, (i*3)::usmallint us, (i*1000003)::ubigint ub,
     i/8.0::double dbl, (i%9)::float flt, 'shop '||(i%13) shop, case when i%11=0 then null else 'note é '||i end note,
     (i*12345-50000)::decimal(18,4) price, (i*1000000007::hugeint*1000000007)::decimal(38,6) big, (i-100)::decimal(4,1) small, date '1969-12-01'+i::int as d,
     timestamp '2026-03-29 01:59:59.123456'+to_minutes(i) ts, (timestamptz '2026-03-29 01:59:59+00'+to_hours(i)) tz, time '10:11:12.5' tm,
     ('\\x00\\xFF'::blob) bin, [i, null, i+1] list, case when i%3=0 then null when i%3=1 then [] else [[i,2],null,[]] end nested, {{'a': i, 'b': case when i%2=0 then 'x' end}} st, map([ 'k'||i, 'z'],[i,null]) mp
     from range({ROWS}) t(i)"""
    for n,o in [('duckdb',"codec snappy, row_group_size 2048"),('duckdb-v2',"codec zstd, parquet_version v2, row_group_size 2048")]:
        c.execute(f"copy ({q}) to '{OUT}/{n}.parquet' (format parquet, {o})")


def spark():
    from pyspark.sql import SparkSession
    s = SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC").config("spark.ui.enabled", "false").getOrCreate()
    temporary = os.path.join(ROOT, 'target', 'spark-fixture')
    d=s.sql("""select id, id%7=0 flag, if(id%5=0,null,cast(id%100 as tinyint)) tiny, cast(id*3 as smallint) sm, cast(id as int) i, id/8.0D dbl, cast(id%9 as float) flt,
     concat('shop ',id%13) shop, if(id%11=0,null,concat('note é ',id)) note, cast(id*12345-50000 as decimal(18,4)) price, cast(id as decimal(38,6)) big, cast(id-100 as decimal(4,1)) small,
     date_add(date'1969-12-01',cast(id as int)) d, timestamp'2026-03-29 01:59:59.123456'+make_interval(0,0,0,0,cast(id as int)) ts, cast(timestamp_ntz'2026-03-29 01:59:59.5' as timestamp_ntz) nt,
     cast(concat('b',id) as binary) bin, array(id,null,id+1) list, if(id%3=0,null,if(id%3=1,array(),array(array(id,2),null,array()))) nested,
     named_struct('a',id,'b',if(id%2=0,'x',null)) st, map(concat('k',id),id,'z',null) mp from range(300)""")
    for n,o in [('spark',{'compression':'snappy'}),('spark-v2',{'compression':'zstd','parquet.writer.version':'v2'}),('spark-int96',{'compression':'gzip','legacy':1})]:
        s.conf.set('spark.sql.parquet.outputTimestampType','INT96' if 'legacy' in o else 'TIMESTAMP_MICROS')
        s.conf.set('spark.sql.parquet.writeLegacyFormat','true' if 'legacy' in o else 'false')
        w=d.coalesce(1).write.mode('overwrite')
        for k,v in o.items():
            if k!='legacy': w=w.option(k,v)
        w.parquet(temporary); shutil.copy(glob.glob(temporary + '/*.parquet')[0],f'{OUT}/{n}.parquet'); shutil.rmtree(temporary)
    s.stop()


def old():
    """A file as the first writers made them, whose levels are packed with the first bit
    of a byte the greatest, put together here as no writer does so any more."""
    def varint(n):
        out = b""
        while n >= 128:
            out, n = out + bytes([n & 127 | 128]), n >> 7
        return out + bytes([n])
    # Thrift's compact protocol: an int is an I32, a tuple of (I64,) one, a str or bytes
    # a text, a list one, and a dict a struct by its fields' numbers.
    def kind(v):
        return {int: 5, tuple: 6, str: 8, bytes: 8, list: 9, dict: 12}[type(v)]
    def thrift(v):
        if isinstance(v, int): return varint(v * 2 if v >= 0 else -v * 2 - 1)
        if isinstance(v, tuple): return thrift(v[0])
        if isinstance(v, str): v = v.encode()
        if isinstance(v, bytes): return varint(len(v)) + v
        if isinstance(v, list): return bytes([len(v) << 4 | kind(v[0])]) + b"".join(map(thrift, v))
        out, last = b"", 0
        for field, value in v.items():
            out, last = out + bytes([(field - last) << 4 | kind(value)]) + thrift(value), field
        return out + b"\0"
    def packed(levels, width):
        bits = "".join(format(level, f"0{width}b") for level in levels)
        bits += "0" * (-len(bits) % 8)
        return bytes(int(bits[i:i + 8], 2) for i in range(0, len(bits), 8))

    # An optional List of optional I32s, of every sort of row.
    rows = [[1, None, 3], None, [], [4], [None], [5, 6], None, [7]] * 5
    repetitions, definitions, values = [], [], []
    for row in rows:
        for at, value in enumerate(row or [None]):
            repetitions.append(1 if at else 0)
            definitions.append(0 if row is None else 1 if not row else 2 if value is None else 3)
            values += [] if value is None else [value]
    page = packed(repetitions, 1) + packed(definitions, 2) + struct.pack(f"<{len(values)}i", *values)
    count = len(definitions)
    body = thrift({1: 0, 2: len(page), 3: len(page), 5: {1: count, 2: 0, 3: 4, 4: 4}}) + page
    column = {1: 1, 2: [0, 4], 3: ["a", "list", "element"], 4: 0, 5: (count,), 6: (len(body),), 7: (len(body),), 9: (4,)}
    schema = [{4: "schema", 5: 1}, {3: 1, 4: "a", 5: 1, 6: 3}, {3: 2, 4: "list", 5: 1}, {1: 1, 3: 1, 4: "element"}]
    foot = thrift({1: 1, 2: schema, 3: (len(rows),), 4: [{1: [{2: (4,), 3: column}], 2: (len(body),), 3: (len(rows),)}]})
    with open(os.path.join(OUT, "old-levels.parquet"), "wb") as out:
        out.write(b"PAR1" + body + foot + struct.pack("<I", len(foot)) + b"PAR1")


# As tests/Parquet has the values: numbers as they are stored, floats by their bits.
def conv(t):
    import pyarrow as pa
    T=pa.types
    if T.is_dictionary(t): return lambda a: texts(a.dictionary_decode())
    if T.is_boolean(t): return lambda a:[None if v is None else str(int(v)) for v in a.to_pylist()]
    if T.is_integer(t): return lambda a:[None if v is None else str(v) for v in a.to_pylist()]
    if T.is_float16(t): return lambda a:[None if v is None else str(struct.unpack('<I',struct.pack('<f',float(v)))[0]) for v in a.to_pylist()]
    if T.is_float32(t): return lambda a:[None if v is None else str(v) for v in a.view(pa.uint32()).to_pylist()]
    if T.is_float64(t): return lambda a:[None if v is None else str(v) for v in a.view(pa.uint64()).to_pylist()]
    if T.is_timestamp(t) or T.is_time64(t) or T.is_duration(t): return lambda a:[None if v is None else str(v) for v in a.view(pa.int64()).to_pylist()]
    if T.is_date32(t) or T.is_time32(t): return lambda a:[None if v is None else str(v) for v in a.view(pa.int32()).to_pylist()]
    if T.is_decimal(t): return lambda a:[None if v is None else str(int(v.scaleb(t.scale))) for v in a.to_pylist()]
    if T.is_binary(t) or T.is_large_binary(t) or T.is_fixed_size_binary(t): return lambda a:[None if v is None else v.hex() for v in a.to_pylist()]
    if T.is_string(t) or T.is_large_string(t): return lambda a:[None if v is None else v.encode().hex() for v in a.to_pylist()]
    if T.is_null(t): return lambda a:[None]*len(a)
    raise Exception(str(t))
def texts(a):
    import pyarrow as pa
    if isinstance(a,pa.ExtensionArray): a=a.storage
    t=a.type;T=pa.types
    if T.is_map(t):
        k,i=texts(a.keys),texts(a.items);o=a.offsets.to_pylist();n=a.is_null().to_pylist()
        return [None if n[r] else '['+','.join('{'+n_(k[j])+','+n_(i[j])+'}' for j in range(o[r]-o[0],o[r+1]-o[0]))+']' for r in range(len(a))]
    if T.is_list(t) or T.is_large_list(t):
        v=texts(a.values);o=a.offsets.to_pylist();n=a.is_null().to_pylist()
        return [None if n[r] else '['+','.join(n_(x) for x in v[o[r]:o[r+1]])+']' for r in range(len(a))]
    if T.is_struct(t):
        f=[texts(a.field(i)) for i in range(t.num_fields)];n=a.is_null().to_pylist()
        return [None if n[r] else '{'+','.join(n_(x[r]) for x in f)+'}' for r in range(len(a))]
    return conv(t)(a)
def n_(x): return '-' if x is None else x
def lines(path):
    import pyarrow.parquet as pq
    t=pq.ParquetFile(path, coerce_int96_timestamp_unit='us').read(); out=[]
    for i,name in enumerate(t.column_names):
        for c in t.column(i).chunks: out+= [f"{i}:{n_(x)}" for x in texts(c)]
    return t.num_rows,t.num_columns,out


def expected():
    for directory, name in [(OUT, "expected.txt"), (APACHE, "parquet-testing.txt")]:
        path = os.path.join(OUT, name)
        kept = {}
        if os.path.exists(path):
            kept = {line.split(" ", 1)[0]: line for line in open(path, encoding="utf-8").read().splitlines()}
        for file in sorted(glob.glob(directory + "/**/*.parquet", recursive=True)):
            key = os.path.relpath(file, directory).replace(os.sep, "/")
            try:
                rows, columns, values = lines(file)
                kept.setdefault(key, "")
                if "#" not in kept[key]:
                    kept[key] = f"{key} {rows} {columns} {zlib.crc32(chr(10).join(values).encode()):08x}"
            except Exception as error:
                if key not in kept:
                    print(key, "is not read:", str(error).splitlines()[0])
        with open(path, "w", encoding="utf-8", newline="\n") as out:
            out.write("".join(line + "\n" for _, line in sorted(kept.items())))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or ["pyarrow", "duckdb", "spark", "old", "expected"]:
        {"pyarrow": pyarrow, "duckdb": duckdb, "spark": spark, "old": old, "expected": expected}[name]()
