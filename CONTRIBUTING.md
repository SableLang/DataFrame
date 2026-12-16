# Contributing to DataFrame

## The layout

| Where | What |
|---|---|
| `package.sb` | the manifest: the modules and their tiers |
| `sable-toolchain` | the toolchain version this repository is built with |
| `src/lib.sb` | the `DataFrame` module's index: its comment, and no declarations |
| `src/<Folder>/<Type>.sb` | one file per type, named after it |
| `tests/<Folder>/<Type>Tests.sb` | one per type, its module `<Type>Tests` |
| `tools/` | the checks CI runs that the toolchain does not have, and what fetches or writes the files that tests read |
| `tests/data/` | files that tests read; each is in `package.sb`'s `tests: TestSelection` |

**One public type per file, named after it**, and nothing else in it: see
[AGENTS.md](AGENTS.md).

The folders are the same in `src/` and `tests/`, and only group files: all are of
the module `DataFrame`.

| Folder | What |
|---|---|
| `Types` | `DataType` and its units, `Field`, `Schema` |
| `Columns` | `Column`, its chunks and builders, the types of elements, casts |
| `Frames` | `DataFrame`, `Series`, `FrameError`, sorting, and frames put together or turned |
| `Rows` | frames made of and read as typed rows |
| `Printing` | frames as tables |
| `Expressions` | `Expr`, what it is bound to, and the loops that work it out |
| `Grouping` | `GroupedFrame`, the aggregates, pivot |
| `Joins` | joins by equal keys and by the nearest |
| `Windows` | partitions, rolling and cumulative windows, rank |
| `Statistics` | summaries of frames, correlation, covariance, histograms |
| `Lazy` | `LazyFrame`, its plan, the optimizer's passes, `explain` |
| `Execution` | how a plan is run: morsels of rows, pipelines of steps, partial aggregates, the limit on memory |
| `Csv` | CSV read, scanned and written, its types inferred |
| `Json` | JSON and JSON Lines read and written, their columns and types inferred |
| `Parquet` | Parquet read, scanned and written: its metadata, pages and encodings, and the row groups left out |
| `Arrow` | Arrow's files and streams read, scanned and written, its schemas also where its libraries keep them in files of other formats, and what is needed of FlatBuffers for them |
| `Xlsx` | sheets of Excel's workbooks read and written: their parts, cells, texts, and the formats that make a number a time |
| `Sql` | the rows of a database's query as frames: types by the database's names for them and by the values |
| `Files` | what the formats share: where bytes come from, and how a frame is written a part at a time |
| `Cleaning` | nulls filled and dropped, duplicates, value counts |
| `Text` | searches, changes and measures of text |
| `Time` | parts of dates and times, zones, windows of time |

## The commands

```bash
sable check --deny-warnings
```

```bash
sable test --affected origin/master
```

```bash
sable test --doc --affected origin/master
```

```bash
sable fmt
```

```bash
python3 -I tools/check-type-files.py
```

The tests of Parquet read Apache's own files too, and skip where they have not been
fetched:

```bash
python3 -I tools/fetch-parquet-testing.py
```

`--affected origin/master` runs only the tests a change since master can reach
(`--list` says which and why). A pull request's CI runs the same, and master's
CI runs every test.

Coverage is measured over every test, and CI fails below 85% of lines or 70%
of branches:

```bash
sable test --coverage
```

```bash
python3 -I tools/check-coverage.py
```

## Adding a module

Everything is in the one module `DataFrame` until a part earns its own.

1. Make `src/<Name>/` with an index file `src/<Name>/<Name>.sb` holding the
   comment of the module `DataFrame.<Name>` and no declarations.
2. Give each type its own file beside it, named after the type.
3. Add the module to `modules:` in `package.sb` with its tier, `.core` or
   `.extension`. A core module may not import an extension one.

`tests/PackageLayoutTests.sb` checks the listing and the index files. A folder
whose files are of the module `DataFrame` is none of this: just make it.

## Before opening a pull request

- The commands above pass.
- Anything not run or not verified is said plainly in the description.
