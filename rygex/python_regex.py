import gc
import math
import mmap
import os
import sys
from collections.abc import Callable, Generator, Iterable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Literal, Protocol, TypedDict

import rygex_ext as rx
from rygex.args import PythonArgs
from rygex.utils import getting_slice, print_err


class _FindallPattern(Protocol):
    """Any compiled pattern with a ``findall`` method (``re`` or ``rx``)."""

    @property
    def pattern(self) -> str: ...

    def findall(self, string: str, *args: Any, **kwargs: Any) -> list[Any]: ...


def grouped_iter(file_data: Iterable[str], test_reg: _FindallPattern, int_list: list):
    """Return one space-joined selection per matching input line.

    With multiple capture groups, select from the first match on each
    line; with zero or one group, select from all matches. Positions
    in *int_list* are one-based; ``0`` selects all values. Order is
    preserved.

    >>> grouped_iter(["x=12 y=34", "skip"], rx.compile(r"([a-z])=([0-9]+)"), [2])
    ['12']
    """
    temp_list: list = []
    for line in file_data:
        reg_match = test_reg.findall(line)
        if not reg_match:
            continue
        if isinstance(reg_match[0], tuple):
            reg_match = reg_match[0]

        if 0 in int_list:
            temp_list.append(" ".join(reg_match))
        else:
            temp_list.append(
                " ".join([found for num, found in enumerate(reg_match, 1) if num in int_list])
            )

    return temp_list


def rygex_search(args: PythonArgs, func_search: Iterable[str] | None = None) -> list:
    """Apply ``--pyreg`` to the supplied text lines.

    A pattern alone returns each matching line once; with a second
    argument, select values via :func:`grouped_iter` using
    space-separated one-based positions. Case sensitivity follows
    ``args.insensitive``.
    """
    parsed = rygex_parser(args)
    func_search = func_search or ()
    match parsed.pygen_length:
        case 1:  # defaults to printing full line if regular expression matches
            for line in func_search:
                reg_match = parsed.test_reg.findall(line)
                if reg_match:
                    parsed.pyreg_last_list.append(line)
        case 2:
            parsed.pyreg_last_list = grouped_iter(
                file_data=func_search, test_reg=parsed.test_reg, int_list=parsed.split_int
            )

    return parsed.pyreg_last_list


def mmap_reader(
    file_path: str,
    regex_pattern: str,
    criteria: Literal["line", "match"],
    insensitive: bool = False,
) -> Generator[tuple[bytes], Any, Any]:  # single threaded
    """Yield one tuple per match in a non-empty memory-mapped file.

    The pattern is compiled on the Rust side as bytes and matched
    against the mmap in place, without decoding the file. With
    ``'line'``, each tuple holds the enclosing line (without its
    trailing LF), so a line may repeat. With ``'match'``, yield the
    capture groups as bytes, ``None`` for unmatched groups; a
    pattern without groups yields empty tuples.
    """

    with (
        open(file_path, "rb", buffering=0) as file,
        mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mm,
    ):
        # Compile the regex on the Rust side (regex::bytes::Regex). The
        # mmap is borrowed in place via the buffer protocol -- no UTF-8
        # decode, no copy of the file into a Python str.
        pattern = (
            rx.compile_bytes(regex_pattern.encode("utf-8"), rx.IGNORECASE)
            if insensitive
            else rx.compile_bytes(regex_pattern.encode("utf-8"))
        )
        # Search using the pattern, yielding match objects.
        match criteria:
            case "line":
                for match in pattern.finditer(mm):
                    start = max(0, mm.rfind(b"\n", 0, match.start()) + 1)
                    end = mm.find(b"\n", match.end())
                    if end == -1:
                        end = len(mm)  # Handle case where the match is in the last line
                    # Append the whole line encoded as a tuple to match generator return type.
                    yield (mm[start:end],)
            case "match":
                for match in pattern.finditer(mm):
                    yield match.groups()  # type: ignore  match.groups is tuple[bytes | None, ...] per the stub

            case _:
                print_err("Internal error with criteria matching")


@dataclass
class ParserPyReg:
    """Compiled state for one ``--pyreg`` search."""

    test_reg: _FindallPattern
    pygen_length: int
    group_num: int
    split_int: list[int]
    pyreg_last_list: list


def rygex_parser(args: PythonArgs):
    """Compile ``args.pyreg`` with :func:`rygex_ext.compile`.

    Honours ``args.insensitive`` and parses the optional
    space-separated positions. Prints ``No regex found`` and exits
    with status 1 when ``args.pyreg`` is empty. Invalid patterns
    raise the Rust ``ValueError``; invalid positions raise
    :class:`ValueError`.
    """

    if args.pyreg:
        test_reg: rx.PyPattern = (
            rx.compile(args.pyreg[0], rx.IGNORECASE)
            if args.insensitive
            else rx.compile(args.pyreg[0])
        )
    else:
        print("No regex found")
        sys.exit(1)
    # Splitting the arg for capture groups into a list
    split_int = getting_slice(args.pyreg)

    return ParserPyReg(
        test_reg=test_reg,
        split_int=split_int,
        pygen_length=len(args.pyreg),
        group_num=test_reg.groups,
        pyreg_last_list=[],
    )


class ReaderArgs(TypedDict):
    """Keyword arguments for :func:`mmap_reader` in capture-group mode."""

    file_path: str
    regex_pattern: str
    criteria: Literal["line", "match"]
    insensitive: bool


def reader_args_parser(file_path, args: PythonArgs):
    """Build :func:`mmap_reader` arguments in capture-group mode."""
    assert args.pyreg is not None  # rygex_parser exits first when pyreg is empty
    return ReaderArgs(
        file_path=file_path,
        regex_pattern=args.pyreg[0],
        criteria="match",
        insensitive=args.insensitive,
    )


def rygex_mmap(args: PythonArgs, file_path):  # single threaded
    """Return one UTF-8 string per match in a non-empty memory-mapped file.

    A pattern alone returns whole lines. With a second ``--pyreg``
    argument, join the selected one-based capture groups in pattern
    order, skipping unmatched groups; ``0`` selects all groups.
    Invalid UTF-8 in selected bytes raises :class:`UnicodeDecodeError`.
    """
    parsed = rygex_parser(args)
    reader_args: ReaderArgs = reader_args_parser(file_path, args)

    if parsed.pygen_length == 1:
        reader_args["criteria"] = "line"

    if 0 not in parsed.split_int and parsed.pygen_length > 1:
        for line in mmap_reader(**reader_args):
            parsed.pyreg_last_list.append(
                " ".join(
                    [
                        found.decode()
                        for num, found in enumerate(line, 1)
                        if num in parsed.split_int and isinstance(found, bytes)
                    ]
                )
            )
    else:
        for line in mmap_reader(**reader_args):
            parsed.pyreg_last_list.append(
                " ".join(found.decode() for found in line if isinstance(found, bytes))
            )

    return parsed.pyreg_last_list


# ——— Globals for worker processes ——————————————
_mm: mmap.mmap


def _init_worker(mmap_path: str):
    """Worker initializer: open & mmap the file once, disable GC."""
    global _mm
    with open(mmap_path, "rb") as f:
        _mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    gc.disable()


def _rygex_worker_dispatch(args: Any, task: Any) -> list[Any]:
    """Dispatch a task to the mmap-range or line-batch worker."""
    if isinstance(task, tuple):
        return _rygex_worker_range(args, task)
    return _rygex_worker_lines(args, task)


def _rygex_worker_lines(args: Any, lines: list[str]) -> list[Any]:
    """Return the ``--pyreg`` results for a batch of decoded lines."""
    return rygex_search(args=args, func_search=lines)


def _rygex_worker_range(args: Any, byte_range: tuple[int, int]) -> list[Any]:
    """Search lines in a half-open byte range, ignoring invalid UTF-8."""
    start, end = byte_range
    chunk = _mm[start:end]
    lines = [ln.decode("utf8", "ignore") for ln in chunk.splitlines()]
    return rygex_search(args=args, func_search=lines)


def _compute_byte_ranges(file_path: str, chunk_size_bytes: int) -> list[tuple[int, int]]:
    """Split a non-empty file into half-open byte ranges ending at LF or EOF.

    Each range extends from its target size through the next newline
    so a worker can search complete lines.
    """
    size = os.path.getsize(file_path)
    ranges: list[tuple[int, int]] = []
    with open(file_path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        offset = 0
        while offset < size:
            end = min(offset + chunk_size_bytes, size)
            mm.seek(end)
            mm.readline()  # advance to end of line
            end = mm.tell()
            ranges.append((offset, end))
            offset = end
    return ranges


# ——— Pure line-based chunk reader (fallback) ——————
def chunked_line_reader(
    chunk_size: int, file_path: str | None = None, stdin=None
) -> Iterable[list[str]]:
    """Yield batches of up to *chunk_size* lines with trailing newlines removed.

    Opens and closes *file_path* if supplied; otherwise reads from
    the caller's text stream and leaves it open. Raises
    :class:`ValueError` if neither is supplied.
    """
    source = open(file_path) if file_path else stdin  # noqa: SIM115 - caller keeps file open
    if source is None:
        raise ValueError("Need a valid file_path or piped stdin")
    try:
        buf: list[str] = []
        for line in source:
            buf.append(line.rstrip("\n"))
            if len(buf) >= chunk_size:
                yield buf
                buf = []
        if buf:
            yield buf
    finally:
        if file_path:
            source.close()


# ——— multi_cpu that picks the right reader/worker ————
def multi_cpu(
    args: PythonArgs,
    n_cores: int | None = 8,
    file_path: str | None = None,
    # for line-reader
    chunk_size: int = 10_000,
    # for mmap reader
    chunk_size_bytes: int = 100 * 1024 * 1024,
) -> Iterable[Any]:
    """Yield lists of ``--pyreg`` results as workers finish.

    For a real file, search mmap-sliced byte ranges; otherwise use
    batches of *chunk_size* lines. The target *chunk_size_bytes* is
    recalculated from the file size and worker count, overriding the
    supplied value. Results can arrive out of file order.
    """

    # importing here to shave off some mseconds from import time if multi not used
    # ProcessPoolExecutor (not threads): the Rust calls hold the GIL
    # (no allow_threads/detach in src/lib.rs) and the mmap worker
    # relies on per-worker initializer state.
    from concurrent.futures import ProcessPoolExecutor, as_completed

    n_cores = n_cores or os.cpu_count() or 1
    use_mmap = file_path is not None and Path(file_path).is_file()

    if use_mmap:
        assert file_path is not None
        file_size = os.path.getsize(file_path)
        # tasks_per_core = 4
        # n_chunks = max( n_cores * tasks_per_core, 1 )
        n_chunks = n_cores * 20
        chunk_size_bytes = math.ceil(file_size / n_chunks)

    worker_fn: Callable[[Any], list[Any]] = partial(_rygex_worker_dispatch, args)
    tasks: list[Any]

    if use_mmap:
        # Prepare byte-ranges & mmap-worker
        assert file_path is not None
        ranges = _compute_byte_ranges(file_path, chunk_size_bytes)
        tasks = ranges
        executor = ProcessPoolExecutor(
            max_workers=n_cores, initializer=_init_worker, initargs=(file_path,)
        )
    else:
        # Prepare line-reader & line-worker
        reader = partial(
            chunked_line_reader,
            chunk_size,
            file_path,
            sys.stdin if not sys.stdin.isatty() else None,
        )
        tasks = list(reader())
        executor = ProcessPoolExecutor(max_workers=n_cores)

    with executor:
        futures = [executor.submit(worker_fn, t) for t in tasks]
        for fut in as_completed(futures):
            yield fut.result()
