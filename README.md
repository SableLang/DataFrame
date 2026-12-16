# DataFrame

Tabular data analysis for [Sable](https://github.com/Rikarin/Sable): what
pandas and Polars are to Python, and `Microsoft.Data.Analysis` is to .NET. It
is built as Polars is: columnar memory in Apache Arrow's layout, an expression
API, and a lazy query engine that runs in parallel. It depends on nothing but
the Sable toolchain and its standard library.

## Status

A skeleton: the package builds and is tested, and has no API yet.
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
