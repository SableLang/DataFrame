# DataFrame

Tabular data analysis for [Sable](https://github.com/Rikarin/Sable): what
pandas and Polars are to Python, and `Microsoft.Data.Analysis` is to .NET. It
is built as Polars is: columnar memory in Apache Arrow's layout, an expression
API, and a lazy query engine that runs in parallel. It depends on nothing but
the Sable toolchain and its standard library.

## Status

Columns are in: typed, nullable values in Arrow's memory layout, in one or more
chunks, with builders and slices that share storage. So are frames: a
`DataFrame` of named `Series`, with its `Schema`, printed as a table, and made
of rows of a `Serializable` struct and read back as them. Numeric columns share
their memory with `Tensor`. Expressions are in: select, filter, columns added
or replaced, rename and cast; and so are sorting, joins, group-by with its
aggregates, pivot, unpivot, concat, explode, window functions, the parts, zones
and windows of time, text, what cleans data of nulls and duplicates, and
statistics. Columns may hold Lists and Structs, one in the other too. All of it
runs lazily as well: a `LazyFrame` makes the whole query one with less work
before it runs, and runs it in parallel, some rows at a time. CSV, JSON, JSON
Lines, Parquet, Arrow and xlsx are read and written. CSV, Parquet and Arrow are read
lazily too, where a file may be larger than memory. The rows of a database's query make
a frame as well. Every operation's results are checked against
[Polars's and pandas's](docs/conformance.md), and time and memory are
[measured next to theirs](benchmarks/README.md).
[#1](https://github.com/SableLang/DataFrame/issues/1) tracks the work.

| Part | Issues |
|---|---|
| Foundation: Arrow columns, `DataFrame`, `Series` and `Schema`, sharing with `Tensor`, printing, typed rows | #2 to #7 |
| Operations: expressions, sort, group-by, joins, reshape, windows, time, text, nulls, statistics, nested types | #8 to #18 |
| Lazy engine: `LazyFrame`, the optimizer, parallel and streaming execution | #19, #20 |
| Reading and writing: CSV, JSON, Parquet, Arrow IPC, xlsx, SQL results | #21 to #27 |
| Quality: results checked against Polars and pandas, benchmarks | #28, #29 |

Plotting, distributed execution, a SQL front end over frames and GPU execution
are out of scope at first.

## Frames

```sable
import DataFrame

let people = try! DataFrame([
    Series("name", ["ann", "bob", "cyd"]),
    Series("age", [31, none, 27]),
])
assert(people.rowCount == 3 && people.schema.names == ["name", "age"])
assert(try! people.column("age").nullCount == 1)
assert(people.tail(1).row(at: 0).value(in: "name", as: String.self) == "cyd")
```

A frame's columns are of one length and no name is there twice; `DataFrame`
throws a `FrameError` otherwise. `sliced`, `head` and `tail` share the frame's
memory. `Schema.differences(from:)` says how a frame's columns are not the ones
expected.

`people.print()` writes the frame as wide as the terminal is, and `"\(people)"` is
the same table at most 80 columns wide:

```text
3 rows × 2 columns
┌────────┬──────┐
│ name   │  age │
│ String │  I64 │
╞════════╪══════╡
│ ann    │   31 │
│ bob    │ null │
│ cyd    │   27 │
└────────┴──────┘
```

A `TableFormat` says how many rows, and how wide the table and its texts may be.

## Typed rows

```sable
import DataFrame
import Sable.Math
import Sable.Serialize

@derive(Serializable)
struct Trade {
    var symbol: String
    var price: Decimal
    var quantity: Int?
}

let trades = [Trade { symbol: "ABC", price: Decimal(1999, scale: 2), quantity: none }]
let frame = try! DataFrame(rows: trades, types: ["price": .Decimal(precision: 10, scale: 2)])
assert(try! frame.rows(as: Trade.self)[0].price == trades[0].price)
```

A field makes a column, an optional one with nulls; `types` asks for another
type than the field's own, here a `Decimal` of less precision than the 38
digits a `Decimal` field makes by itself. A frame that does not
match the type gives an error that names the column, before any row is read.
Frames themselves have no row type: #7 says why. A key path of the row type names
a single column that the compiler checks: `try col(\Trade.price) > 5` does not
compile where the struct has no `price`, or one that is no number. A field that is
written under another name is found under that.

## Expressions

```sable
import DataFrame

let items = try! DataFrame([
    Series("name", ["pen", "ink", "pad"]),
    Series("price", [1.5, 12, none]),
    Series("count", [10, 2, 4]),
])
let total = (col("price") * col("count")).renamed("total")
let size = when(col("count") >= 10, then: "many", otherwise: "few").renamed("size")
let known = try! items.filter(col("price").isNotNull).withColumns([total, size])
assert(known.schema.names == ["name", "price", "count", "total", "size"])
assert(try! known.column("total").toArray(of: F64.self) == [15, 24])
```

An expression is only a description; `select`, `filter` and `withColumns` run
it. Its types are checked before a row is read, and an error names the
expression and the types: `col("name") * 2: there is no such operation on String
and I64`. A null in is a null out, but for `isNull`, `&`, `|` and `when`.

Results are Polars's, except where it would lose something without a word. An
integer past its type is an error that names the row and does not wrap, a
Decimal product keeps every digit, and a Date moves only by whole days. `Expr`
documents each type rule.

```sable
import DataFrame

let people = try! DataFrame([Series("name", ["ann", "bob", "cyd"]), Series("age", [31, none, 31])])
let oldest = try! people.sorted(by: [col("age").descending(nulls: .Last), col("name").descending()])
assert(try! oldest.column("name").toArray(of: String.self) == ["cyd", "ann", "bob"])
```

`sorted` is stable. Nulls come first unless a key says otherwise, whichever way
it goes, as in Polars.

## Groups

```sable
import DataFrame

let sales = try! DataFrame([Series("shop", ["a", "b", "a"]), Series("price", [2, 5, 4])])
let price = col("price")
let shops = try! sales.grouped(by: [col("shop")]).aggregated([
    Expr.rowCount,
    price.sum().renamed("total"),
    price.mean().renamed("mean"),
])
assert(shops.schema.names == ["shop", "rowCount", "total", "mean"])

let above = try! sales.filter(price > price.mean())
assert(above.rowCount == 2)
```

The aggregates are `sum`, `mean`, `min`, `max`, `count`, `uniqueCount`, `first`,
`last`, `quantile`, `greatest`, `least`, `variance` and `standardDeviation`, and
`Expr.rowCount`.
Outside of a group they are over the whole frame. They leave nulls out, but
`first`, `last` and `uniqueCount` do not, as in Polars; a null key is a group
of its own. Groups are in the order their first rows were in.

## Joins

```sable
import DataFrame

let people = try! DataFrame([Series("name", ["ann", "bob", "cyd"]), Series("team", [2, 1, 9])])
let teams = try! DataFrame([Series("id", [1, 2]), Series("colour", ["red", "blue"])])
let all = try! people.joined(with: teams, on: [col("team")], rightOn: [col("id")], kind: .Left)
assert(all.columns[2].toArray(of: String.self) == ["blue", "red", none])

let trades = try! DataFrame([Series("at", [3, 10]), Series("size", [5, 7])])
let quotes = try! DataFrame([Series("at", [2, 5, 9]), Series("price", [20, 50, 90])])
let priced = try! trades.joinedAsOf(with: quotes, on: col("at"))
assert(priced.columns[2].toArray(of: Int.self) == [20, 90])
```

The kinds are `.Inner`, `.Left`, `.Right`, `.Full`, `.Semi` and `.Anti`, with
`crossJoined` for every pair of rows. A null key equals nothing, as in Polars,
unless `matchesNulls`; rows keep the order of the left. `joinedAsOf` takes the
row of the nearest key before, after or on either side, and needs neither frame
sorted.

## Reshaping

```sable
import DataFrame

let long = try! DataFrame([
    Series("shop", ["a", "a", "b"]),
    Series("month", ["may", "june", "may"]),
    Series("sales", [1, 2, 3]),
])
let wide = try! long.grouped(by: [col("shop")]).pivoted(by: col("month"), [col("sales").sum()])
assert(wide.schema.names == ["shop", "may", "june"])

let back = try! wide.unpivoted(keeping: [col("shop")], names: "month", values: "sales")
assert(back.rowCount == 4 && back.columns[2].nullCount == 1)

let twice = try! DataFrame.concatenated([long, long])
assert(twice.rowCount == 6)
```

`concatenated` puts rows under rows (`.Vertical`), with nulls for the columns a
frame lacks (`.Diagonal`), or columns beside columns (`.Horizontal`). Types must
be the same unless `widensTypes`.

## Windows

```sable
import DataFrame

let sales = try! DataFrame([
    Series("shop", ["a", "b", "a", "a"]),
    Series("day", [1, 1, 2, 3]),
    Series("price", [4, 5, 6, 2]),
])
let (price, shop) = (col("price"), [col("shop")])
let made = try! sales.withColumns([
    price.sum().over(shop).renamed("total"),
    price.sum().cumulative().over(shop, orderedBy: [col("day").ascending()]).renamed("soFar"),
    price.mean().rolling(2).over(shop).renamed("mean"),
    price.difference().over(shop).renamed("change"),
    price.ranked(.Minimum, isDescending: true).over(shop).renamed("place"),
])
assert(made.columns[4].toArray(of: Int.self) == [4, 5, 10, 12])
assert(made.columns[7].toArray(of: Int.self) == [2, 1, 1, 3])
```

`over` works any expression out within the rows of equal keys. `rolling` and
`cumulative` make every aggregate one of the rows about each row, and
`shifted`, `difference`, `relativeChange` and `ranked` go by a row's place among
the others.

## Time

```sable skip(if: TimeZone.identifiers().isEmpty, "there is no time zone database")
import DataFrame
import Sable.Time

// Every hour of the three days about a change of the clocks in Prague.
let first = UtcDateTime.of(year: 2026, month: 3, day: 27, hour: 23, minute: 0, second: 0)!
let frame = try! DataFrame([Series("at", (0..<71).map { first.adding(Duration.hours($0)) })])
let there = try! frame.select([col("at").withZone("Europe/Prague")])

let days = try! there.grouped(inWindowsOf: col("at"), every: .days(1)).aggregated([Expr.rowCount])
assert(days.columns[1].toArray(of: Int.self) == [24, 23, 24])
let nights = try! there.filter(col("at").part(.Hour) < 6)
assert(nights.rowCount == 17)
```

`part` takes the year, the ISO week, the hour and others out of a Date or a
Datetime, and `truncated` cuts it to a step of time. `withZone` shows moments on
another zone's clocks, `local` drops the zone, and `zoned` gives one to times
without. `grouped(inWindowsOf:every:)` resamples: in windows side by side,
overlapping or apart, of each key by itself.

## Text

```sable
import DataFrame
import Sable.Globalization
import Sable.Text

let people = try! DataFrame([Series("name", ["  Zoë Ärlig", "ann lee", none]), Series("mail", ["zoe@a.org", "ann@b.com", "x"])])
let host = try! Regex(#"@(.+)$"#)
let made = try! people.select([
    col("name").trimmed().titlecased(),
    col("mail").firstMatch(of: host, group: 1).renamed("host"),
    col("name").trimmed().length(in: .Graphemes).renamed("length"),
])
assert(made.columns[0].toArray(of: String.self) == ["Zoë Ärlig", "Ann Lee", none])
assert(made.columns[1].toArray(of: String.self) == ["a.org", "b.com", none])
assert(made.columns[2].toArray(of: Int.self) == [9, 7, none])

// As a language orders names, and whatever their case and accents.
let swedish = Collator(Locale.of("sv")!, strength: .Primary)
assert(try! people.filter(col("name").contains(swedish.pattern("ZOE"))).rowCount == 1)
let sorted = try! made.sorted(by: [col("name").collationKey(swedish).ascending()])
```

Expressions have String's own methods, for String and Categorical columns: to
search, take out, replace, split, trim, change case and normalize. A pattern is
a text, a character, a `CharSet`, a `Regex` or a `Collator`'s; only a `Regex` is
read as one. `length` says what it counts: bytes, scalars or graphemes.

## Nulls and duplicates

```sable
import DataFrame

let readings = try! DataFrame([
    Series("sensor", ["a", "a", "a", "b", "b", "b"]),
    Series("hour", [1, 2, 3, 1, 1, 2]),
    Series("heat", [10, none, 14, none, none, 8]),
])
let (heat, sensor) = (col("heat"), [col("sensor")])
let made = try! readings.unique(by: [col("sensor"), col("hour")]).select([
    heat.interpolated().over(sensor).renamed("line"),
    heat.filledForward().over(sensor).renamed("last"),
    heat.filled(with: heat.mean().over(sensor)).renamed("mean"),
])
assert(made.columns[0].toArray(of: F64.self) == [10, 12, 14, none, 8])
assert(made.columns[1].toArray(of: Int.self) == [10, 10, 14, none, 8])
assert(made.columns[2].toArray(of: F64.self) == [10, 12, 14, 8, 8])
assert(try! readings.droppingNulls(in: [heat]).rowCount == 3)
assert(try! readings.valueCounts(of: sensor).columns[1].toArray(of: Int.self) == [3, 3])
```

NaN is a value, not a null: nothing fills or drops it unless it is made null
first, by `when(heat.isNaN, then: Expr.null, otherwise: heat)`. Null is equal to
null where duplicates are looked for and values counted.

## Statistics

```sable
import DataFrame

let homes = try! DataFrame([
    Series("town", ["x", "y", "x", "y", "x"]),
    Series("size", [50, 80, 60, none, 100]),
    Series("price", [100, 170, 120, 90, 200]),
])
print(try! homes.described())

let related = try! homes.correlations()
assert(related.schema.names == ["column", "size", "price"])
assert(related.columns[2].value(at: 0, as: F64.self)! > 0.99)

let towns = try! homes.grouped(by: [col("town")]).aggregated([col("size").covariance(with: col("price"))])
assert(towns.columns[1].isNull(at: 1))

let bins = try! homes.histogram(of: col("price"), bins: 2)
assert(bins.columns[2].toArray(of: Int.self) == [3, 2])
```

`covariance` and `correlation` are aggregates as `mean` is, so they go with
groups, `over` and `rolling`. Rows where either number is null are left out.

## Lazy queries

```sable
import DataFrame

let sales = try! DataFrame([
    Series("shop", ["a", "b", "a", "c"]),
    Series("price", [2, 5, 4, 1]),
    Series("note", ["", "late", "", ""]),
])
let query = sales.lazy()
    .withColumns([(col("price") * 2).renamed("double")])
    .filter(col("price") > 1)
    .grouped(by: [col("shop")])
    .aggregated([col("double").sum()])
assert(try! query.collect().columns[1].toArray(of: Int.self) == [12, 10])
print(try! query.explain())
```

prints the steps that `collect` runs, the last first:

```
grouped(by: [col("shop")]).aggregated([col("double").sum()])
  withColumns([(col("price") * 2).renamed("double")])
    scan 4 rows, 2 of 3 columns: shop, price, where col("price") > 1
```

A `LazyFrame` has the operations of `DataFrame`, which add a step each and throw
nothing until `collect`. Conditions and columns are pushed down to the scans,
what needs no column is folded, what is there twice is worked out once, and a
join that can only take rows away goes before one that may add some. The result
is that of the eager operations, its rows in the same order. Only errors may
differ: a value that nothing needs does not fail a query.

`collect` runs on every core, each thread taking some rows at a time through the
steps. So a file can be larger than memory, and `QueryOptions` can say how much of
it a query may hold:

```sable
import DataFrame
import Sable.IO

try! File.write("shops.csv", "shop,price\na,2\nb,5\na,4\n")
var options = QueryOptions()
options.memoryLimit = 256 << 20
let totals = try! LazyFrame.scanCsv("shops.csv")
    .grouped(by: [col("shop")])
    .aggregated([col("price").sum()])
    .collect(options)
assert(totals.columns[1].toArray(of: Int.self) == [6, 5])
```

The result is the same for any number of threads or rows at a time, to the last
digit of a float sum. What must be held, such as the rows of a sort, one side of a
join, or the result, has to fit: a query that needs more than its limit throws
`FrameError.MemoryLimitExceeded`, as nothing is written to disk yet. The limit is
on the query's columns; the process needs some more.

## CSV

```sable
import DataFrame
import Sable.IO

try! File.write("sales.csv", "shop,price,note\na,2,\nb,5,\"late, again\"\na,4,\"\"\n")
let sales = try! DataFrame.readCsv("sales.csv")
assert(sales.columns[1].toArray(of: Int.self) == [2, 5, 4])
assert(sales.columns[2].toArray(of: String.self) == [none, "late, again", ""])

let dear = try! LazyFrame.scanCsv("sales.csv").filter(col("price") > 2).select([col("shop")])
print(try! dear.explain())

var options = CsvOptions()
options.types = ["price": .Decimal(precision: 9, scale: 2)]
options.nullTexts = ["NA"]
try! DataFrame.readCsv("sales.csv", options).writeCsv(to: "copy.csv")
```

Types are inferred from the first rows, or given for some columns or, as a
`Schema`, for all. `scanCsv` makes only the columns that the query uses, and
keeps only the rows that its conditions leave:

```
scan csv "sales.csv", 1 of 3 columns: shop, where col("price") > 2
```

An empty field is a null and a quoted empty one a text, read and written so. The
text is divided between threads where records end, and the frame is the same
however many there are.

## JSON

```sable
import DataFrame

let text = #"""
    {"id": 18446744073709551615, "price": 0.10, "tags": ["new", null]}
    {"id": 7, "price": 12, "tags": [], "size": {"w": 2, "h": 3.5}}
    """#
var options = JsonOptions()
options.types = ["price": .Decimal(precision: 9, scale: 2)]
let frame = try! DataFrame.parseJsonLines(text, options)
assert(frame.schema.type(of: "id") == .U64 && frame.schema.type(of: "tags") == .List(.String))
print(try! frame.toJsonLines())
```

```
{"id":18446744073709551615,"price":0.10,"tags":["new",null],"size":null}
{"id":7,"price":12.00,"tags":[],"size":{"w":2,"h":3.5}}
```

`readJson` and `writeJson` are for an array of objects, and `readJsonLines` and
`writeJsonLines` for an object on each line, which several threads read. Integers
and Decimals go by their digits, never through a float. Read with its schema, a
frame that was written is the same again, NaN and the infinities too, which are
texts as JSON has no numbers for them; Polars and pandas write nulls.

## Parquet

```sable
import DataFrame

fn report() throws(FrameError) {
    let sales = try DataFrame.readParquet("sales.parquet")
    sales.print()

    let dear = try LazyFrame.scanParquet("sales.parquet").filter(col("price") > 100).select([col("shop")])
    let found = try dear.collect()
    try found.writeParquet(to: "dear.parquet")
}
```

`scanParquet` reads only the columns that the query uses, and only the row groups
where its conditions may hold, by the least and greatest values that the file has of
each column. Row groups are divided further where their pages end, so that several
threads read one, and a file need not fit in memory.

Every encoding and codec of the format is read but LZO, and so are nested columns:
Lists and Structs as such, a Map as a List of Structs of its key and value. What has
no DataType is the nearest to it: a time of day is a Duration since midnight, and
UUIDs, intervals and shapes are Binary, as are texts that the file does not say are
text. Spark's old INT96 timestamps are Datetimes of nanoseconds, or of
`ParquetOptions.int96Unit`. Where this differs from pyarrow: a page with a checksum
that is wrong is an error, without being asked to look; and an INT96 that
nanoseconds do not reach is one too, where pyarrow has another moment for it. Files
that are encrypted are not read, nor are Decimals of more than 38 digits.

`writeParquet` and `toParquet` write every type, Lists and Structs too, and several
threads do it. `ParquetWriteOptions` has the codec, Zstd unless another is asked for, how
many rows a row group has, how the values of a column are encoded, and whether pages
have checksums. Each row group has the least and greatest values of its columns and how
many nulls they have, so that a reader can leave it out. What Parquet has no type for,
as Duration, Categorical, a zone that is not UTC, and seconds, is written as the nearest
one, with the schema of Arrow beside it, as pyarrow does it: so it is read here as it
was written, and by pyarrow too, but for seconds, which are milliseconds there.

## Arrow

```sable
import DataFrame
import Sable.IO

let sales = try! DataFrame([Series("shop", ["a", "b", "a"]), Series("price", [2, 5, 4])])
try! sales.writeArrow(to: "sales.arrow")
let dear = try! LazyFrame.scanArrow("sales.arrow").filter(col("price") > 2).select([col("shop")])
assert(try! dear.collect().columns[0].toArray(of: String.self) == ["b", "a"])

var options = ArrowWriteOptions()
options.format = .Stream
options.compression = .Zstd
let bytes = try! sales.toArrow(options)
assert(try! DataFrame.parseArrow(bytes: bytes).schema == sales.schema)
```

`readArrow` reads Arrow's IPC files, which Feather's second version is, and streams:
which of them it is, it finds itself. Every type is written, and read again as it was.
Values lie in such a file as they do in memory, so that reading is little more than
copying them, and other programs can use them where they are.

Every type of Arrow's is read but Unions: texts and Lists by views, values in
dictionaries and run-end encoded ones too. What has no DataType is the nearest to it, as
with Parquet. Texts in a dictionary are Categorical, whatever order they are said to
have, and other values in one are as if they were not. A column of nothing but nulls is
I32. Files with the greatest byte first and the first version of Feather are not read,
nor are Decimals of more than 38 digits. What is written has texts, bytes and Lists with
offsets of 64 bits, which pyarrow calls the large ones.

## Excel

```sable
import DataFrame
import Sable.IO
import Sable.Time

let sales = try! DataFrame([
    Series("shop", ["a", "b"]),
    Series("price", [1.5, 4]),
    Series("day", [Date.of(year: 2026, month: 12, day: 17), none]),
])
try! sales.writeXlsx(to: "sales.xlsx")
assert(try! DataFrame.xlsxSheetNames("sales.xlsx") == ["Sheet1"])

var options = XlsxOptions()
options.sheet = .Named("Sheet1")
options.types = ["price": .Decimal(precision: 10, scale: 2)]
let read = try! DataFrame.readXlsx("sales.xlsx", options)
assert(read.schema.type(of: "day") == .Date)
try! File.remove("sales.xlsx")
```

`readXlsx` reads a sheet of a workbook, by its name or its place, as a frame: the part of it
that has anything in it, with the names in the first such row. `skippedRows` passes over
a title. A column's type is what all of its cells are, not the first of them. Numbers
are I64, or F64 where any has a fraction. Which numbers are times only their format
says: those shown as days are Dates, with a time Datetimes, and as a time alone
Durations. Both ways that Excel counts days, from 1900 and from 1904, are known. An error
is a null, and a formula the value it had when the file was saved.

It differs from others so: a column of several kinds is String, where Polars looks at
some rows only unless it is told otherwise; a time alone is a Duration also where it is a
day or more, which Polars and openpyxl take for a moment in 1900 or after, as `types` may
too; and columns without a name are `column_2` and so on, by their places.

`writeXlsx` writes one sheet, its header in bold and its times in formats that show them.
What a sheet would change without a word is an error: integers and Decimals past 2^53,
days before 1900, and texts that are too long. Old `.xls` files, `.xlsb` and those with a
password are not read, and there is no lazy scan: a sheet can only be read whole.

## SQL

```sable
import DataFrame
import Sable.Data

let driver = TestDriver()
driver.on("SELECT id, name FROM parts WHERE id > $1", columns: ["id", "name"], rows: [[.Int(7), .Text("bolt")], [.Int(8), .Null]])

let connection = try! await Connection.open(driver, ConnectionString())
let rows = try! await connection.query("SELECT id, name FROM parts WHERE id > $1", [.Int(6)])
let parts = try! await DataFrame.readSql(rows)
assert(parts.schema == (try! Schema([Field("id", .I64), Field("name", .String)])))
```

`readSql` makes a frame of a query's rows, by any driver of `Sable.Data`'s, whether a
connection, a transaction or a prepared statement ran it. `TestDriver` is Sable's own, in
memory. The types are what the database calls them, where that is certain and every value
is the same in it: an `int4` is I32, a `numeric(10, 2)` a Decimal of 10 digits. Else they
are what holds the values: so in SQLite, where a column may have anything in it, nothing is
lost or refused. `SqlOptions.types` says otherwise. With a `SqlOptions.rowLimit` a result
is read some rows at a time, and may be larger than memory.

`Sable.Data` has a `Column` and a `Row` too. Where both are imported, its own are
`Sable.Data.Column` and `Sable.Data.Row`. Frames are not written to databases.

## Lists and Structs

```sable
import DataFrame

let posts = try! DataFrame([Series("id", [1, 2, 3]), Series("tags", ["a,b", none, "b"])])
let split = try! posts.withColumns([col("tags").split(by: ",")])
assert(split.columns[1].type == .List(.String))
assert(split.columns[1].value(at: 0, as: Column.self)!.toArray(of: String.self) == ["a", "b"])

let tags = try! split.exploded(["tags"])
let byTag = try! tags.grouped(by: [col("tags")]).aggregated([col("id").list()])
assert(try! byTag.select([col("id").elementCount()]).columns[0].toArray(of: Int.self) == [1, 2, 1])

let pairs = try! posts.select([structOf([col("id"), col("tags")]).renamed("post")])
assert(try! pairs.select([col("post").field("id")]).columns[0].toArray(of: Int.self) == [1, 2, 3])
```

A List's value is read and written as a `Column`, and a Struct's as a `Row`.
They group, join, compare with `==` and cast as other values do, but have no
order to sort by. Typed rows do not read or write them yet.

## Columns

```sable
import DataFrame

let ages = Column([31, none, 27])
assert(ages.nullCount == 1 && ages.value(at: 2, as: Int.self) == 27)

let sizes = Column(["S", "L", "S"], type: .Categorical)
assert(sizes.chunks[0].values(as: I32.self) == [0, 1, 0])
```

A `Column` is a `DataType` and its `ColumnChunk`s, each one Arrow array whose
`buffers` are the format's, ready for Arrow IPC. `ColumnBuilder` makes one
value by value.

## Tensors

```sable
import DataFrame
import Sable.Math.Tensors

let prices = Column([1.5, 2, 4])
let view = try! prices.tensorView(of: F64.self)
let doubled = Column(sharing: view * 2.0)
assert(doubled.toArray(of: F64.self) == [3, 4, 8])
```

Neither direction copies. A tensor is one run of numbers, so a column with
nulls or of several chunks has no tensor view: asking for one throws a
`ColumnError`, and `rechunked` makes several chunks one. `view.toDLPack()` hands
the memory on to NumPy, PyTorch and others, and `Tensor.fromDLPack` takes theirs.

## Building

The toolchain version is pinned in `sable-toolchain`.

```bash
sable check --deny-warnings
```

```bash
sable test
```

```bash
sable test --doc
```

```bash
sable fmt --check
```

[CONTRIBUTING.md](CONTRIBUTING.md) has the layout and the other commands, and
[AGENTS.md](AGENTS.md) the rules to hold to while changing things.

## License

[Apache-2.0](LICENSE)
