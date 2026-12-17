# Working on DataFrame: notes for coding agents

DataFrame is tabular data analysis for Sable, built as Polars is: columns in
Arrow's memory layout, an expression API, and a lazy, parallel query engine.
[README.md](README.md) has the parts and their issues;
[CONTRIBUTING.md](CONTRIBUTING.md) has the layout and the commands; this file
is what to hold to while changing things.

## Ground rules

- **Nothing but the toolchain.** No packages, no C, no bindings. Where
  something is missing, it is written here or in Sable's standard library,
  never pulled in.
- **Use what Sable has.** `Tensor` and DLPack, `SIMD<T,N>`, `Statistics`,
  `Decimal`, `parallel`, the CSV and JSON readers, the Parquet page codecs,
  zip and XML, Regex and Collator, and Sable.Time are used, not copied (#1
  has the list).
- **A bug found in Sable is reported there,** in Rikarin/Sable, once it is
  reduced to a small program and no issue has it already.
- **A gap in Sable is fixed in Sable.** Where the fix is too big for the
  change at hand, a workaround may stay only with an issue here that shows
  the gap, links the Sable issue, and names every place the workaround is
  used (file, line, what to undo), so it can be taken out when the gap
  closes. Label it `blocked: sable`.
- **Polars and pandas are the reference for results** (#28), and Polars for
  time and memory (#29). Where the two disagree, or this package differs on
  purpose, the choice is documented. Every operation has a case in
  `tools/conformance`, whose notes `docs/conformance.md` is written from; the
  tables of `benchmarks/README.md` are written by `benchmarks/run.py`.
- **Buffers match Arrow's columnar format specification** (#3), so that they
  are written to Arrow IPC without conversion.
- **Breaking changes are fine:** there are no users. No deprecation shims.
- **One spelling for each thing.** Before adding API, look for what exists;
  extend it rather than add a rival.
- **One public type per file, named after it.** A private type that exists
  only to serve the public one in the same file may stay with it; the moment
  it is used elsewhere it gets its own file.
  `python3 -I tools/check-type-files.py`, run by CI, fails when one is named
  from another file.
- **Files are in folders by what they are for:** `src/Columns/`, `src/Time/`.
  Such a folder is no module: its files say `module DataFrame`, and it has no
  index file. [CONTRIBUTING.md](CONTRIBUTING.md) says what is where. A type's
  tests are in the folder of the same name in `tests/`.
- **Each module has an index file,** `src/<Module>/<Module>.sb` (`src/lib.sb`
  for `DataFrame` itself), holding the module's own comment and declaring
  nothing at all.
- **Every module is core or an extension,** listed in `package.sb`. A core
  module never imports an extension one, even through another (S3239).

## Building and testing

```bash
sable check --deny-warnings
sable test --affected origin/master
sable test --doc --affected origin/master
sable fmt --check
```

- Run from the repository root: tests find their data from there.
- **Run only the tests your change reaches, never the whole suite.** A pull
  request's CI runs the same selection, and master's CI runs everything after
  the merge. While developing, a filter (`sable test <TestClass>`) is enough.
- A change to `package.sb`, `sable.lock` or `sable-toolchain` selects every
  test.
- A changed file `--affected` lists as unmapped (a data file, a script)
  reaches no test: declare it in `package.sb`'s `tests: TestSelection`, or run
  the tests that read it by name.
- The toolchain is pinned in `sable-toolchain`, and the action's version in
  `.github/workflows/ci.yml` goes with it. Raising it is a change of its own,
  with the reason in the commit message.

## Tests

- `expect`, `require`, `expectThrows`, cases with `@test(arguments:)`,
  fixtures, `forAll`. One test file per type, named `<Type>Tests.sb` in
  the type's folder in `tests/`, its module `<Type>Tests`. What an extension file adds may have one
  of its own, named after it: `DataFrame+Rows.sb`, `DataFrameRowsTests.sb`.
- **No test may depend on the clock, the network or scheduling.** A time or
  memory target is a benchmark, never a test assertion.
- What a runner may lack is a `skip(if:)` with the reason, not a silent pass.
- Each type has tests and doc comments with ```sable examples. CI fails when
  the package's coverage is below 85% of lines or 70% of branches.

## Language habits

- `_ = expr` discards a value; `let _ = expr` is a lint warning.
- An `if let`/`while let` binding ends with the statement or the loop turn.
- A computed property is `var x: T => expr`, or `var x: T { get { ... } }`.
- The type `DataFrame` hides the module of the same name: where both are
  in scope, `DataFrame.Series` looks in the type and is an error. Write
  `Series`.
- In a property's accessors `field` is the property's stored value: name a loop
  over a schema's fields something else there.
- `switch` takes no union whose cases have payloads: `match`, with
  `case .A(let x) => { ... }` where an arm is several statements.
- An operator takes no type parameters (Rikarin/Sable#1083): a side that may be
  of several types is an `any P` (#36).
- A local function's parameters lose `@autoclosure`, `@escaping` and
  `@Sendable` in Sable 0.17.0 (Rikarin/Sable#1077): declare a function that
  needs one at file level (#30).

## Commits and issues

- No `Co-Authored-By` lines in commit messages.
- `Fixes #N` only when every "Done when" item of the issue is truly met;
  otherwise `Part of #N`.
- A report or issue says what was not run or not verified, plainly.
