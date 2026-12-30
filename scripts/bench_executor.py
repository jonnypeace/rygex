#!/usr/bin/env python3
"""Benchmark ThreadPoolExecutor vs ProcessPoolExecutor for multi_cpu's
mmap worker path, on a synthetic file (no ufw.test1 required).

Usage:  python scripts/bench_executor.py [--size MB] [--workers 1,2,4,8]
"""
import argparse
import math
import os
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from functools import partial

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rygex.args import PythonArgs
from rygex.python_regex import _compute_byte_ranges, _init_worker, _rygex_worker_range


def make_file(path, size_mb):
    line = "the quick brown fox 12345 jumps over the lazy dog 67890\n"
    with open(path, "w") as f:
        while os.path.getsize(path) < size_mb * 1024 * 1024:
            f.write(line * 100)


def run(executor_cls, path, n_workers, args):
    file_size = os.path.getsize(path)
    chunk_size_bytes = math.ceil(file_size / (n_workers * 20))
    ranges = _compute_byte_ranges(path, chunk_size_bytes)
    worker_fn = partial(_rygex_worker_range, args)
    kwargs = {"initializer": _init_worker, "initargs": (path,)}
    total = 0
    t0 = time.perf_counter()
    with executor_cls(max_workers=n_workers, **kwargs) as executor:
        futures = [executor.submit(worker_fn, t) for t in ranges]
        for fut in as_completed(futures):
            total += len(fut.result())
    return time.perf_counter() - t0, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=20, help="file size in MB")
    ap.add_argument("--workers", default="1,2,4,8")
    args = ap.parse_args()
    print(f"GIL enabled: {getattr(sys, '_is_gil_enabled', lambda: True)()}", file=sys.stderr)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        path = f.name
    make_file(path, args.size)
    print(f"file: {path} ({os.path.getsize(path) / 1e6:.1f} MB)")
    pa = PythonArgs(pyreg=["(\\w+) (\\d+)"], insensitive=False)
    for n in (int(w) for w in args.workers.split(",")):
        for cls in (ThreadPoolExecutor, ProcessPoolExecutor):
            secs, total = run(cls, path, n, pa)
            print(f"n={n:<2} {cls.__name__:22} {secs:6.3f}s  results={total}")
    os.unlink(path)


if __name__ == "__main__":
    main()
