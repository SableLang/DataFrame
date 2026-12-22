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

Polars's memory is met by most queries, and its time by the joins of 10⁸ rows. Where
they are not, an issue has the cause:

| Queries | Issue |
|---|---|
| group-by 1 to 7 and 9, TPC-H 1 in part: aggregates added up on one thread | [#42](https://github.com/SableLang/DataFrame/issues/42) |
| group-by 8: the greatest values of each group | [#43](https://github.com/SableLang/DataFrame/issues/43) |
| group-by 10: as many groups as rows | [#44](https://github.com/SableLang/DataFrame/issues/44) |
| join 5, TPC-H 3 to 5, 7 to 10, 17, 18, 20 and 21: the table of a join | [#45](https://github.com/SableLang/DataFrame/issues/45) |
| joins 1 to 4 of 10⁷ rows: large dictionaries | [#46](https://github.com/SableLang/DataFrame/issues/46) |
| TPC-H 1, 2, 6, 11 to 16, 19 and 22: scans, filters and texts | [#47](https://github.com/SableLang/DataFrame/issues/47) |

<!-- results -->

Measured on 2026-12-17: Apple M1 Max, 10 cores, 64 GB, macOS 27.2.1; sable 0.17.0 (36bb9846202e), Polars 2.2.0, pandas 3.1.2 with NumPy 2.5.5 and Python 3.13.9, .NET SDK 11.0.100 with Microsoft.Data.Analysis 0.24.0. The machine was in other use too: its load was 7.9 at the start.

### db-benchmark, group-by, 10⁷ rows: seconds

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 0.023 | 0.020 | 0.088 | 0.224 | 1.2× |
| 2 | 0.052 | 0.037 | 0.215 | – | 1.4× |
| 3 | 0.190 | 0.095 | 0.152 | 2.558 | 2.0× |
| 4 | 0.128 | 0.023 | 0.110 | 0.331 | 5.4× |
| 5 | 0.213 | 0.053 | 0.168 | 0.905 | 4.0× |
| 6 | 0.412 | 0.090 | 0.307 | – | 4.6× |
| 7 | 0.168 | 0.105 | 0.132 | 2.477 | 1.6× |
| 8 | 2.983 | 0.221 | 1.699 | – | 13.5× |
| 9 | 0.160 | 0.038 | 1.248 | – | 4.3× |
| 10 | 0.977 | 0.240 | 1.638 | – | 4.1× |

### db-benchmark, group-by, 10⁷ rows: peak memory, MB

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 129 | 562 | 1,309 | 2,688 | 0.2× |
| 2 | 228 | 674 | 1,502 | – | 0.3× |
| 3 | 480 | 794 | 1,346 | 2,955 | 0.6× |
| 4 | 274 | 610 | 1,208 | 2,688 | 0.4× |
| 5 | 576 | 828 | 1,307 | 2,742 | 0.7× |
| 6 | 966 | 995 | 1,573 | – | 1.0× |
| 7 | 753 | 739 | 1,132 | 2,957 | 1.0× |
| 8 | 2,457 | 801 | 1,872 | – | 3.1× |
| 9 | 310 | 725 | 1,785 | – | 0.4× |
| 10 | 3,441 | 1,370 | 2,841 | – | 2.5× |

### db-benchmark, join, 10⁷ rows: seconds

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 0.363 | 0.288 | 0.130 | 1.693 | 1.3× |
| 2 | 0.360 | 0.293 | 0.149 | 1.900 | 1.2× |
| 3 | 0.376 | 0.305 | 0.109 | 2.067 | 1.2× |
| 4 | 0.365 | 0.265 | 1.713 | 2.750 | 1.4× |
| 5 | 1.253 | 0.646 | 0.739 | 9.038 | 1.9× |

### db-benchmark, join, 10⁷ rows: peak memory, MB

| Query | DataFrame | Polars | pandas | Microsoft.Data.Analysis | to Polars |
|---|---:|---:|---:|---:|---:|
| 1 | 1,759 | 2,308 | 4,251 | 3,523 | 0.8× |
| 2 | 1,748 | 2,396 | 4,408 | 3,616 | 0.7× |
| 3 | 1,762 | 2,490 | 4,374 | 3,774 | 0.7× |
| 4 | 1,702 | 2,391 | 4,644 | 3,677 | 0.7× |
| 5 | 3,508 | 3,356 | 7,116 | 7,017 | 1.0× |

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
| 1 | 0.194 | 0.052 | 1.151 | 3.7× |
| 2 | 0.029 | 0.008 | 0.202 | 3.5× |
| 3 | 0.145 | 0.034 | 0.887 | 4.2× |
| 4 | 0.112 | 0.017 | 0.569 | 6.4× |
| 5 | 0.187 | 0.034 | 2.800 | 5.5× |
| 6 | 0.039 | 0.023 | 0.247 | 1.7× |
| 7 | 0.142 | 0.040 | 0.831 | 3.6× |
| 8 | 0.190 | 0.041 | 4.959 | 4.6× |
| 9 | 0.429 | 0.053 | 4.450 | 8.0× |
| 10 | 0.206 | 0.054 | 2.606 | 3.8× |
| 11 | 0.011 | 0.010 | 0.124 | 1.2× |
| 12 | 0.104 | 0.018 | 0.872 | 5.6× |
| 13 | 0.099 | 0.038 | 0.651 | 2.6× |
| 14 | 0.048 | 0.030 | 0.899 | 1.6× |
| 15 | 0.045 | 0.024 | 0.209 | 1.9× |
| 16 | 0.060 | 0.010 | 0.227 | 6.1× |
| 17 | 0.104 | 0.024 | 0.249 | 4.4× |
| 18 | 0.199 | 0.043 | 0.512 | 4.6× |
| 19 | 0.131 | 0.039 | 2.048 | 3.4× |
| 20 | 0.137 | 0.035 | 0.442 | 4.0× |
| 21 | 0.175 | 0.053 | 1.250 | 3.3× |
| 22 | 0.047 | 0.014 | 0.074 | 3.4× |

### TPC-H, scale factor 1: peak memory, MB

| Query | DataFrame | Polars | pandas | to Polars |
|---|---:|---:|---:|---:|
| 1 | 304 | 407 | 3,839 | 0.7× |
| 2 | 142 | 190 | 1,333 | 0.7× |
| 3 | 633 | 273 | 3,680 | 2.3× |
| 4 | 364 | 268 | 3,990 | 1.4× |
| 5 | 1,150 | 278 | 9,526 | 4.1× |
| 6 | 106 | 253 | 2,352 | 0.4× |
| 7 | 649 | 305 | 3,126 | 2.1× |
| 8 | 1,340 | 315 | 11,188 | 4.2× |
| 9 | 1,885 | 360 | 11,183 | 5.2× |
| 10 | 383 | 368 | 8,446 | 1.0× |
| 11 | 79 | 226 | 1,073 | 0.3× |
| 12 | 122 | 233 | 4,253 | 0.5× |
| 13 | 310 | 388 | 1,772 | 0.8× |
| 14 | 145 | 268 | 3,904 | 0.5× |
| 15 | 131 | 261 | 2,260 | 0.5× |
| 16 | 116 | 193 | 1,290 | 0.6× |
| 17 | 830 | 240 | 2,444 | 3.5× |
| 18 | 1,026 | 378 | 2,963 | 2.7× |
| 19 | 185 | 271 | 5,063 | 0.7× |
| 20 | 348 | 321 | 2,812 | 1.1× |
| 21 | 387 | 513 | 4,390 | 0.8× |
| 22 | 133 | 176 | 879 | 0.8× |

<!-- end of results -->
