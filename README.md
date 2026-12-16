# DataFrame

Tabular data analysis for [Sable](https://github.com/Rikarin/Sable): what
pandas and Polars are to Python, and `Microsoft.Data.Analysis` is to .NET. It
is built as Polars is: columnar memory in Apache Arrow's layout, an expression
API, and a lazy query engine that runs in parallel. It depends on nothing but
the Sable toolchain and its standard library.

## Status

Columns are in: typed, nullable values in Arrow's memory layout, in one or more
chunks, with builders and slices that share storage. So are frames: a
`DataFrame` of named `Series`, with its `Schema`, printed as a table. Numeric
columns share their memory with `Tensor`. Expressions and everything after them
are not there yet.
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
