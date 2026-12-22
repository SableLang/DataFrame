#!/usr/bin/env python3
"""Runs the benchmarks (#29) and writes their tables to benchmarks/README.md.

    python benchmarks/prepare.py --data DIRECTORY
    python benchmarks/run.py --data DIRECTORY [--suites groupby-1e7,tpch] [--only 1,3]

Each query is run by each library in a process of its own, some times in a row, and
again in a later round. The best time counts: what else the machine does only adds.
The memory is the most that the process had resident, the files that it maps among
it. What the libraries make must agree: the rows and the sums of every column of
numbers for db-benchmark; every value, against the answers that polars-benchmark
has, for TPC-H.

Each result is kept in benchmarks/results.json as it comes; --tables writes the
tables of those there are without running anything.
"""
import argparse
import json
import math
import os
import pathlib
import platform
import subprocess
import sys
import tempfile
import threading
import time

import polars as pl

HERE = pathlib.Path(__file__).resolve().parent
RESULTS = HERE / "results.json"
NAMES = {"sable": "DataFrame", "polars": "Polars", "pandas": "pandas", "dotnet": "Microsoft.Data.Analysis"}
SUITES = {
    "groupby-1e7": ("db-benchmark, group-by, 10⁷ rows", range(1, 11)),
    "join-1e7": ("db-benchmark, join, 10⁷ rows", range(1, 6)),
    "groupby-1e8": ("db-benchmark, group-by, 10⁸ rows", range(1, 11)),
    "join-1e8": ("db-benchmark, join, 10⁸ rows", range(1, 6)),
    "tpch": ("TPC-H, scale factor 1", range(1, 23)),
    "wide": ("4000 columns of 100 rows", range(1, 3)),
}
# What Microsoft.Data.Analysis has the operations for, without an engine of queries.
DOTNET = {"groupby-1e7": {1, 3, 4, 5, 7}, "groupby-1e8": {1, 3, 4, 5, 7}, "join-1e7": set(range(1, 6)), "join-1e8": set(range(1, 6)), "tpch": set(), "wide": set()}


def build(libraries):
    if "sable" in libraries:
        subprocess.run(["sable", "build", "--release"], cwd=HERE / "sable", check=True, stdout=subprocess.DEVNULL)
    if "dotnet" in libraries:
        subprocess.run(["dotnet", "build", "-c", "Release", "-v", "quiet", "--nologo"], cwd=HERE / "dotnet", check=True, stdout=subprocess.DEVNULL)


def command(library):
    if library == "sable":
        return [HERE / "sable/target/release/benchmarks"]
    if library == "dotnet":
        return ["dotnet", HERE / "dotnet/bin/Release/net11.0/benchmarks.dll"]
    return [sys.executable, HERE / "one.py", library]


def resident(process):
    made = subprocess.run(["ps", "-o", "rss=", "-p", str(process)], capture_output=True, text=True).stdout.strip()
    return int(made) * 1024 if made else 0


def measure(library, options, suite, query):
    """The seconds of each run and the peak of memory, or why there are none; and what
    the query made."""
    with tempfile.TemporaryDirectory() as folder:
        target = pathlib.Path(folder) / "result.arrow"
        words = [*command(library), options.data, suite, str(query), str(options.runs), *([target] if suite == "tpch" else [])]
        with open(pathlib.Path(folder) / "out", "w+") as out, open(pathlib.Path(folder) / "err", "w+") as err:
            started = time.monotonic()
            process = subprocess.Popen([str(w) for w in words], stdout=out, stderr=err)
            stopped = []

            def watch():
                while process.returncode is None and not stopped:
                    if time.monotonic() - started > options.seconds:
                        stopped.append("time")
                    elif resident(process.pid) > options.memory * 1e9:
                        stopped.append("memory")
                    time.sleep(0.5)
                if stopped and process.returncode is None:
                    process.kill()

            watcher = threading.Thread(target=watch, daemon=True)
            watcher.start()
            _, status, usage = os.wait4(process.pid, 0)
            process.returncode = os.waitstatus_to_exitcode(status)
            watcher.join()
            out.seek(0)
            err.seek(0)
            lines, wrong = out.read().splitlines(), err.read()
        if stopped:
            return {"failed": f"out of {stopped[0]}"}, None
        if process.returncode != 0:
            print(wrong[-1500:], file=sys.stderr)
            return {"failed": "error"}, None
        seconds = [float(line.split()[1]) for line in lines if line.startswith("seconds ")]
        peak = usage.ru_maxrss * (1 if platform.system() == "Darwin" else 1024)
        if suite == "tpch":
            made = pl.read_ipc(target.read_bytes())
        else:
            made = (int(next(line for line in lines if line.startswith("rows ")).split()[1]),
                    [float(line.split()[-1]) for line in lines if line.startswith("sum ")])
        return {"seconds": seconds, "bytes": peak}, made


def close(a, b, tolerance):
    return a == b or math.isclose(a, b, rel_tol=tolerance, abs_tol=tolerance)


def difference(suite, query, made, known, options):
    if suite == "tpch":
        return unlike(made, pl.read_parquet(options.data / f"sources/polars-benchmark/data/answers/q{query}.parquet"))
    if made[0] != known[0]:
        return f"{made[0]} rows for {known[0]}"
    # A column that only one has, such as the key of the right side, is a copy of
    # another. Sums of 32-bit floats are of few digits.
    for one, other in ((made[1], known[1]), (known[1], made[1])):
        for value in one:
            if not any(close(value, b, 1e-5) for b in other):
                if one is known[1] or len(one) == len(other):
                    return f"a sum of {value}, not among {other}"
    return None


def unlike(made, answer):
    """How a result is not the answer, whose decimals are rounded to 2 places or not."""
    if made.shape != answer.shape:
        return f"{made.shape} for {answer.shape}"
    for a, b in zip(made, answer):
        if b.dtype.is_temporal():
            a, b = a.cast(pl.Date), b.cast(pl.Date)
        for row, (x, y) in enumerate(zip(a.to_list(), b.to_list())):
            if isinstance(y, (int, float)) or hasattr(y, "as_tuple"):
                if not close(float(x), float(y), 1e-6) and abs(float(x) - float(y)) > 0.00501:
                    return f"{a.name} of row {row}: {x} for {y}"
            elif str(x).strip() != str(y).strip():
                return f"{a.name} of row {row}: {x!r} for {y!r}"
    return None


def machine():
    """What the results were measured on."""
    def ask(*words):
        try:
            return subprocess.run(words, capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return ""
    import numpy
    import pandas
    if platform.system() == "Darwin":
        processor, memory, system = ask("sysctl", "-n", "machdep.cpu.brand_string"), int(ask("sysctl", "-n", "hw.memsize")), f"macOS {platform.mac_ver()[0]}"
    else:
        processor = next((line.split(":")[1].strip() for line in open("/proc/cpuinfo") if line.startswith("model name")), platform.machine())
        memory, system = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"), platform.platform()
    return {
        "processor": processor, "cores": os.cpu_count(), "memory": memory, "system": system,
        "date": time.strftime("%Y-%m-%d"), "load": round(os.getloadavg()[0], 1),
        "sable": ask("sable", "--version").split("\n")[0], "polars": pl.__version__, "pandas": pandas.__version__,
        "numpy": numpy.__version__, "python": platform.python_version(), "dotnet": ask("dotnet", "--version"),
    }


def load():
    return json.loads(RESULTS.read_text()) if RESULTS.exists() else {"machine": {}, "results": {}}


def store(all_):
    RESULTS.write_text(json.dumps(all_, indent=1, sort_keys=True) + "\n")


def added(before, new):
    """The best of both: of the time, and of the peak, as each has the same to do."""
    if before is None or "failed" in before or "failed" in new:
        return new if before is None or "failed" not in new else before
    return {"seconds": before["seconds"] + new["seconds"], "bytes": min(before["bytes"], new["bytes"])}


def run(options):
    libraries = options.libraries.split(",")
    build(libraries)
    all_ = load()
    all_["machine"] = machine()
    wrong = 0
    fresh = set()
    for round_ in range(options.rounds):
        for suite in options.suites.split(","):
            for query in SUITES[suite][1]:
                if options.only and str(query) not in options.only.split(","):
                    continue
                known = None
                # Polars first: the others are compared with it.
                for library in sorted(libraries, key=lambda l: l != "polars"):
                    if library == "dotnet" and query not in DOTNET[suite]:
                        continue
                    key = f"{suite}/{query}/{library}"
                    before = all_["results"].get(key) if key in fresh else None
                    if before is not None and "failed" in before:
                        continue
                    fresh.add(key)
                    result, made = measure(library, options, suite, query)
                    if library == "polars":
                        known = made
                    if made is not None and (known is not None or suite == "tpch"):
                        if why := difference(suite, query, made, known, options):
                            wrong += 1
                            print(f"DIFFERENT {key}: {why}", flush=True)
                            result = {"failed": "different"}
                    all_["results"][key] = added(before, result)
                    store(all_)
                    print(key, result.get("failed") or f"{min(result['seconds']):.3f} s {result['bytes'] / 1e6:.0f} MB", flush=True)
    return wrong


def cell(result, kind):
    if result is None:
        return "–"
    if "failed" in result:
        return result["failed"]
    return f"{min(result['seconds']):.3f}" if kind == "seconds" else f"{result['bytes'] / 1e6:,.0f}"


def ratio(ours, theirs, kind):
    if not ours or not theirs or "failed" in ours or "failed" in theirs:
        return "–"
    a, b = (min(r["seconds"]) if kind == "seconds" else r["bytes"] for r in (ours, theirs))
    return f"{a / b:.1f}×"


def tables(all_):
    lines = []
    for suite, (title, queries) in SUITES.items():
        results = all_["results"]
        if not any(key.startswith(suite + "/") for key in results):
            continue
        libraries = [l for l in NAMES if any(f"{suite}/{q}/{l}" in results for q in queries)]
        for kind, unit in (("seconds", "seconds"), ("bytes", "peak memory, MB")):
            lines += [f"### {title}: {unit}", ""]
            lines.append("| Query | " + " | ".join(NAMES[l] for l in libraries) + " | to Polars |")
            lines.append("|---" + "|---:" * (len(libraries) + 1) + "|")
            for query in queries:
                own = {l: results.get(f"{suite}/{query}/{l}") for l in libraries}
                lines.append(f"| {query} | " + " | ".join(cell(own[l], kind) for l in libraries) + f" | {ratio(own.get('sable'), own.get('polars'), kind)} |")
            lines.append("")
    m = all_["machine"]
    about = (f"Measured on {m['date']}: {m['processor']}, {m['cores']} cores, {m['memory'] / 2**30:.0f} GB, {m['system']}; "
             f"{m['sable']}, Polars {m['polars']}, pandas {m['pandas']} with NumPy {m['numpy']} and Python {m['python']}, "
             f".NET SDK {m['dotnet']} with Microsoft.Data.Analysis 0.24.0. The machine was in other use too: its load was {m['load']} at the start.")
    page = HERE / "README.md"
    before, _, rest = page.read_text().partition("<!-- results -->")
    _, _, after = rest.partition("<!-- end of results -->")
    page.write_text(f"{before}<!-- results -->\n\n{about}\n\n" + "\n".join(lines) + f"\n<!-- end of results -->{after}")


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument("--data", type=lambda p: pathlib.Path(p).resolve())
    ask.add_argument("--suites", default=",".join(SUITES))
    ask.add_argument("--libraries", default=",".join(NAMES))
    ask.add_argument("--only", help="the queries, by number")
    ask.add_argument("--runs", type=int, default=3)
    ask.add_argument("--rounds", type=int, default=2)
    ask.add_argument("--seconds", type=float, default=600, help="the most that a process may take")
    ask.add_argument("--memory", type=float, default=40, help="the most GB that a process may have")
    ask.add_argument("--tables", action="store_true", help="only write the tables")
    options = ask.parse_args()
    wrong = 0
    if not options.tables:
        if options.data is None:
            ask.error("--data is needed")
        wrong = run(options)
    tables(load())
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
