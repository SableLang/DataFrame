# Benchmarks

Time and memory next to Polars, pandas and Microsoft.Data.Analysis on one machine
(#29). The target is Polars's time and memory. Each query is run by each library in a
process of its own, several times in a row; the best time counts, and the least of
the peaks of memory, the files that a process maps among it. The results of all of
them are compared with each other, and those of TPC-H with its published answers.

- **db-benchmark**: the [group-by and join queries](https://github.com/duckdblabs/db-benchmark)
  that H2O.ai made and DuckDB Labs keep, on data made by its R scripts. DataFrame and Polars
  scan the same Arrow file, in which the texts are Categoricals; pandas has it in
  memory before the time begins, and so has Microsoft.Data.Analysis.
- **TPC-H**: queries 1 to 22 at scale factor 1, as
  [polars-benchmark](https://github.com/pola-rs/polars-benchmark) writes them. Every library reads the
  same Parquet files, and the time has that in it.
- **Wide**: two queries over 4000 columns of 100 rows, whose time is that of planning
  them.

Polars runs its streaming engine, as db-benchmark has it. Microsoft.Data.Analysis
groups by one column, and has no median, deviation, correlation or places within a
group, so it has a part of db-benchmark's queries; with no engine of queries and no
reader of Parquet it has none of TPC-H's. "Out of memory" and "out of time" are past
the limits that `run.py` has for a process.

## Running them

They need Python 3.11 or later, R with data.table for db-benchmark's data, the .NET
SDK for Microsoft.Data.Analysis (leave it out with `--libraries sable,polars,pandas`),
and about 60 GB of disk for the data of 10⁸ rows (`--rows 1e7` makes the smaller alone).

```bash
python3 -m venv target/benchmarks
```

```bash
target/benchmarks/bin/pip install -r benchmarks/requirements.txt
```

```bash
target/benchmarks/bin/python benchmarks/prepare.py --data target/benchmark-data
```

```bash
target/benchmarks/bin/python benchmarks/run.py --data target/benchmark-data
```

`run.py` writes the tables below, from `results.json`, which has every run.

## Results

The tables of 10⁸ rows are from an earlier run, of 2026-12-17 with sable 0.17.0, before the
work on #42 to #47; the line below is about the others.

Of 10⁷ rows, the joins and group-by 1, 3 and 8 take less than Polars's time, and 7 and 10
about as long. Polars's memory is met by all but group-by 10, join 5 and TPC-H 9 and 18.
Where they are not, an issue has the cause:

| Queries | Issue |
|---|---|
| group-by 2, 4 to 6 and 9: many small steps for each group | [#42](https://github.com/SableLang/DataFrame/issues/42) |
| group-by 10: the memory of as many groups as rows | [#44](https://github.com/SableLang/DataFrame/issues/44) |
| join 5, TPC-H 3 to 5, 7 to 10, 18, 20 and 21: joins, and the memory of the first | [#45](https://github.com/SableLang/DataFrame/issues/45) |
| TPC-H 1, 6, 12, 13, 19 and 22: scans, filters and texts | [#47](https://github.com/SableLang/DataFrame/issues/47) |

<!-- results -->

Measured on 2026-12-22: Apple M1 Max, 10 cores, 64 GB, macOS 27.3.1; sable 0.24.0 (61ee5943892d), Polars 2.2.0, pandas 3.1.2 with NumPy 2.5.5 and Python 3.13.9, .NET SDK 11.0.101 with Microsoft.Data.Analysis 0.24.0. The machine was in other use too: its load was 247.6 at the start.

### db-benchmark, group-by, 10⁷ rows: seconds

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 0.016 | 0.023 | 0.098 | 0.265 | 0.7× |
| 2 | 0.054 | 0.035 | 0.250 | – | 1.5× |
| 3 | 0.091 | 0.106 | 0.168 | 3.997 | 0.9× |
| 4 | 0.052 | 0.035 | 0.120 | 0.359 | 1.5× |
| 5 | 0.076 | 0.063 | 0.190 | 0.987 | 1.2× |
| 6 | 0.110 | 0.094 | 0.329 | – | 1.2× |
| 7 | 0.111 | 0.111 | 0.142 | 3.219 | 1.0× |
| 8 | 0.102 | 0.243 | 1.866 | – | 0.4× |
| 9 | 0.061 | 0.041 | 1.383 | – | 1.5× |
| 10 | 0.252 | 0.244 | 1.980 | – | 1.0× |

### db-benchmark, group-by, 10⁷ rows: peak memory, MB

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 146 | 570 | 1,313 | 2,693 | 0.3× |
| 2 | 300 | 676 | 1,509 | – | 0.4× |
| 3 | 688 | 799 | 1,347 | 2,928 | 0.9× |
| 4 | 429 | 635 | 1,304 | 2,628 | 0.7× |
| 5 | 735 | 834 | 1,304 | 2,746 | 0.9× |
| 6 | 795 | 970 | 1,578 | – | 0.8× |
| 7 | 605 | 752 | 1,271 | 2,962 | 0.8× |
| 8 | 625 | 803 | 1,884 | – | 0.8× |
| 9 | 554 | 727 | 1,790 | – | 0.8× |
| 10 | 2,069 | 1,366 | 2,902 | – | 1.5× |

### db-benchmark, join, 10⁷ rows: seconds

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 0.186 | 0.285 | 0.146 | 1.933 | 0.7× |
| 2 | 0.221 | 0.324 | 0.178 | 2.134 | 0.7× |
| 3 | 0.218 | 0.307 | 0.121 | 2.351 | 0.7× |
| 4 | 0.209 | 0.288 | 2.004 | 3.081 | 0.7× |
| 5 | 0.803 | 0.952 | 0.956 | 10.708 | 0.8× |

### db-benchmark, join, 10⁷ rows: peak memory, MB

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 1,623 | 2,298 | 4,364 | 3,497 | 0.7× |
| 2 | 1,697 | 2,395 | 4,364 | 3,678 | 0.7× |
| 3 | 1,729 | 2,523 | 4,366 | 3,781 | 0.7× |
| 4 | 1,710 | 2,402 | 4,643 | 3,678 | 0.7× |
| 5 | 3,717 | 3,327 | 7,070 | 7,022 | 1.1× |

### db-benchmark, group-by, 10⁸ rows: seconds

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 0.211 | 0.168 | 0.899 | 2.616 | 1.3× |
| 2 | 0.504 | 0.241 | 2.212 | – | 2.1× |
| 3 | 4.602 | 2.221 | 2.856 | 50.429 | 2.1× |
| 4 | 1.243 | 0.182 | 1.116 | 3.816 | 6.8× |
| 5 | 5.775 | 0.656 | 4.090 | 16.038 | 8.8× |
| 6 | 5.324 | 0.861 | 3.401 | – | 6.2× |
| 7 | 4.235 | 2.253 | 2.669 | 50.502 | 1.9× |
| 8 | 34.886 | 2.639 | 22.115 | – | 13.2× |
| 9 | 1.558 | 0.308 | 6.501 | – | 5.0× |
| 10 | 11.844 | 3.313 | 46.837 | – | 3.6× |

### db-benchmark, group-by, 10⁸ rows: peak memory, MB

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 889 | 4,213 | 10,275 | 23,777 | 0.2× |
| 2 | 1,359 | 4,329 | 10,654 | – | 0.3× |
| 3 | 3,441 | 6,144 | 10,275 | 24,764 | 0.6× |
| 4 | 2,115 | 4,338 | 10,237 | 20,390 | 0.5× |
| 5 | 3,986 | 6,688 | 10,267 | 19,953 | 0.6× |
| 6 | 7,259 | 7,334 | 11,617 | – | 1.0× |
| 7 | 3,397 | 5,638 | 10,239 | 22,022 | 0.6× |
| 8 | 13,173 | 6,459 | 14,494 | – | 2.0× |
| 9 | 1,834 | 4,410 | 13,746 | – | 0.4× |
| 10 | 26,360 | 13,591 | 25,607 | – | 1.9× |

### db-benchmark, join, 10⁸ rows: seconds

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 4.028 | 4.751 | out of memory | out of memory | 0.8× |
| 2 | 4.021 | 4.068 | out of memory | out of memory | 1.0× |
| 3 | 3.972 | 4.221 | out of memory | out of memory | 0.9× |
| 4 | 4.297 | 4.973 | out of memory | out of memory | 0.9× |
| 5 | 13.708 | 13.319 | out of memory | out of memory | 1.0× |

### db-benchmark, join, 10⁸ rows: peak memory, MB

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 14,476 | 20,237 | out of memory | out of memory | 0.7× |
| 2 | 15,394 | 21,128 | out of memory | out of memory | 0.7× |
| 3 | 15,852 | 21,579 | out of memory | out of memory | 0.7× |
| 4 | 15,729 | 20,459 | out of memory | out of memory | 0.8× |
| 5 | 29,424 | 29,416 | out of memory | out of memory | 1.0× |

### TPC-H, scale factor 1: seconds

| Query | DataFrame | Polars | pandas | to Polars |
|---|---:|---:|---:|---:|
| 1 | 0.183 | 0.064 | 1.388 | 2.9× |
| 2 | 0.012 | 0.011 | 0.233 | 1.1× |
| 3 | 0.079 | 0.044 | 1.136 | 1.8× |
| 4 | 0.050 | 0.032 | 0.742 | 1.6× |
| 5 | 0.073 | 0.057 | 3.777 | 1.3× |
| 6 | 0.034 | 0.030 | 0.345 | 1.1× |
| 7 | 0.082 | 0.055 | 1.079 | 1.5× |
| 8 | 0.095 | 0.058 | 6.073 | 1.6× |
| 9 | 0.121 | 0.065 | 5.534 | 1.9× |
| 10 | 0.128 | 0.069 | 3.344 | 1.9× |
| 11 | 0.019 | 0.016 | 0.169 | 1.2× |
| 12 | 0.047 | 0.029 | 0.988 | 1.6× |
| 13 | 0.101 | 0.058 | 0.953 | 1.7× |
| 14 | 0.043 | 0.046 | 1.347 | 0.9× |
| 15 | 0.035 | 0.036 | 0.258 | 1.0× |
| 16 | 0.037 | 0.044 | 0.355 | 0.8× |
| 17 | 0.041 | 0.043 | 0.366 | 1.0× |
| 18 | 0.141 | 0.063 | 0.590 | 2.2× |
| 19 | 0.085 | 0.052 | 2.747 | 1.6× |
| 20 | 0.083 | 0.046 | 0.567 | 1.8× |
| 21 | 0.131 | 0.077 | 1.522 | 1.7× |
| 22 | 0.026 | 0.018 | 0.092 | 1.4× |

### TPC-H, scale factor 1: peak memory, MB

| Query | DataFrame | Polars | pandas | to Polars |
|---|---:|---:|---:|---:|
| 1 | 452 | 467 | 3,838 | 1.0× |
| 2 | 60 | 205 | 1,351 | 0.3× |
| 3 | 193 | 290 | 3,686 | 0.7× |
| 4 | 103 | 306 | 3,966 | 0.3× |
| 5 | 222 | 301 | 9,726 | 0.7× |
| 6 | 101 | 252 | 2,347 | 0.4× |
| 7 | 195 | 308 | 3,110 | 0.6× |
| 8 | 312 | 334 | 11,456 | 0.9× |
| 9 | 499 | 392 | 11,275 | 1.3× |
| 10 | 218 | 394 | 8,437 | 0.6× |
| 11 | 72 | 247 | 1,044 | 0.3× |
| 12 | 117 | 249 | 4,242 | 0.5× |
| 13 | 312 | 409 | 1,778 | 0.8× |
| 14 | 147 | 288 | 3,977 | 0.5× |
| 15 | 147 | 276 | 2,284 | 0.5× |
| 16 | 70 | 211 | 1,305 | 0.3× |
| 17 | 168 | 263 | 2,389 | 0.6× |
| 18 | 505 | 390 | 2,998 | 1.3× |
| 19 | 184 | 285 | 5,304 | 0.6× |
| 20 | 294 | 334 | 2,831 | 0.9× |
| 21 | 391 | 497 | 4,397 | 0.8× |
| 22 | 57 | 183 | 876 | 0.3× |

### 4000 columns of 100 rows: seconds

| Query | DataFrame | Polars | pandas | to Polars |
|---|---:|---:|---:|---:|
| 1 | 0.034 | 0.032 | 0.001 | 1.1× |
| 2 | 0.017 | 0.025 | 0.137 | 0.7× |

### 4000 columns of 100 rows: peak memory, MB

| Query | DataFrame | Polars | pandas | to Polars |
|---|---:|---:|---:|---:|
| 1 | 49 | 176 | 125 | 0.3× |
| 2 | 47 | 177 | 142 | 0.3× |

<!-- end of results -->
