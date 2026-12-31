import os
from typing import List, Tuple
from collections import Counter
import rygex_ext as regex
from rygex.utils import getting_slice
from .formatting import gen_keys

def _chunk_worker(pattern: list[str], filename: str, start: int, end: int) -> dict[str, int]:
    """Return match counts for the half-open byte range ``[start, end)``."""
    c = Counter()

    split_int = getting_slice(pattern)
    c.update(gen_keys(regex.from_file_range, pattern[0], filename, split_int, start, end))

    return dict(c)


def start_worker(args):
    """Unpack a ``(pattern, filename, start, end)`` tuple and count it."""
    return _chunk_worker(*args)


def make_byte_ranges(filename: str, n_workers: int) -> List[tuple[int,int]]:
    """Return one half-open byte range per worker for a positive *n_workers*.

    Each internal boundary is moved forward to just after the next
    newline (or EOF), so the ranges cover the file without overlap.
    Workers can receive empty ranges when several boundaries fall on
    the same line.
    """
    total = os.path.getsize(filename)
    base, rem = divmod(total, n_workers)

    # 1) Build nominal bounds [0, b1, b2, ..., b_N=total]
    nominal_bounds = [0]
    for i in range(n_workers):
        size = base + (1 if i < rem else 0)
        nominal_bounds.append(nominal_bounds[-1] + size)
    # Now nominal_bounds = [0, b1, b2, ..., b_N]; b₀=0, b_N=total

    # 2) Align every internal bound forward to the next newline
    aligned_bounds = [0] * (n_workers + 1)
    aligned_bounds[0] = 0
    aligned_bounds[-1] = total

    with open(filename, "rb") as f:
        for k in range(1, n_workers):
            start = nominal_bounds[k]
            if start >= total:
                aligned_bounds[k] = total
                continue

            f.seek(start)
            offset = 0
            while True:
                chunk = f.read(8192)
                if not chunk:
                    # EOF reached before any newline
                    aligned_bounds[k] = total
                    break

                idx = chunk.find(b"\n")
                if idx != -1:
                    # Found a newline at byte (start + offset + idx)
                    aligned_bounds[k] = start + offset + idx + 1
                    break

                offset += len(chunk)
                # Loop again until next newline or EOF

    # 3) Build the final (start, end) pairs
    ranges: List[Tuple[int,int]] = []
    for i in range(n_workers):
        s = aligned_bounds[i]
        e = aligned_bounds[i+1]
        if s < e:
            ranges.append((s, e))
        else:
            # If s >= e, that means this worker has nothing to do
            ranges.append((s, s))

    return ranges


def parallel_bytewise_count(pattern: list[str], filename: str, n_workers: int = 1) -> Counter:
    """Count selected regex matches across a UTF-8 file using worker processes.

    *pattern* is ``[regex, "index list"]``, e.g. ``["(a)(b)", "2 1"]``;
    index 0 denotes the full match. Returns a :class:`Counter` keyed
    by the selected values joined in the given order. Each worker
    searches its range independently, so matches cannot span range
    boundaries.
    """
    specs = []
    for (start, end) in make_byte_ranges(filename, n_workers):
        specs.append((pattern, filename, start, end))
    final = Counter()
    # ProcessPoolExecutor: the Rust calls hold the GIL, so threads
    # would serialise on it for this CPU-bound work.
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=n_workers) as exe:
        for partial_dict in exe.map(start_worker, specs):
            final.update(partial_dict)

    return final