#!/usr/bin/env python3
"""Fetches Apache's files for testing readers of Parquet into target/parquet-testing.

    python3 -I tools/fetch-parquet-testing.py

tests/Parquet/ParquetTestingTests.sb reads them, and skips where they are not there.
They are those of one commit, so that what is expected of each can be listed in
tests/data/parquet/parquet-testing.txt: raise it there and here together.
"""
import io
import os
import shutil
import sys
import tarfile
import urllib.request

COMMIT = "dd09f3582a7aa86ad6cc6d8445972c845b7b9698"
URL = f"https://codeload.github.com/apache/parquet-testing/tar.gz/{COMMIT}"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "target", "parquet-testing")
MARK = os.path.join(OUT, "commit.txt")


def main() -> int:
    if os.path.exists(MARK) and open(MARK).read() == COMMIT:
        print(f"target/parquet-testing is at {COMMIT}")
        return 0

    with urllib.request.urlopen(URL, timeout=60) as answer:
        archive = answer.read()

    shutil.rmtree(OUT, ignore_errors=True)
    count = 0
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            # parquet-testing-<commit>/data/..., only the files that are read.
            parts = member.name.split("/")[1:]
            if not member.isfile() or not parts or parts[0] not in ("data", "bad_data"):
                continue
            if not member.name.endswith(".parquet") or ".." in parts:
                continue
            path = os.path.join(OUT, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as out:
                shutil.copyfileobj(tar.extractfile(member), out)
            count += 1

    with open(MARK, "w") as out:
        out.write(COMMIT)
    print(f"{count} files in target/parquet-testing, at {COMMIT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
