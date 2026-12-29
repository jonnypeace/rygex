from typing import Iterable, Literal, TypedDict, Any, Generator
import re, mmap, os, math, sys, gc
from pathlib import Path
from rygex.args import PythonArgs
from functools import partial
from rygex.utils import getting_slice, print_err
from dataclasses import dataclass


def grouped_iter(file_data: Iterable[str],test_reg: re.Pattern, int_list: list):
    """Return one space-joined selection per matching input line.

    For multiple capture groups, select from the first match on each line.
    With zero or one group, select from all strings returned by findall.
    Positions in int_list are one-based. A zero selects all values.
    Values retain their original order.

    >>> grouped_iter(["x=12 y=34", "skip"], re.compile("([a-z])=([0-9]+)"), [2])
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
            temp_list.append(' '.join(reg_match))
        else:
            temp_list.append(' '.join([found for num, found in enumerate(reg_match, 1) if num in int_list]))

    return temp_list


def rygex_search(args: PythonArgs, func_search: Iterable[str] = None)-> list:
    """Apply --pyreg to the text lines supplied in func_search.

    A pattern alone returns each matching line once. A second argument
    selects values with grouped_iter using space-separated positions.
    """
    parsed = rygex_parser(args)
    match parsed.pygen_length:
        case 1: # defaults to printing full line if regular expression matches
            for line in func_search:
                reg_match = parsed.test_reg.findall(line)
                if reg_match:
                    parsed.pyreg_last_list.append(line)
        case 2:
            parsed.pyreg_last_list = grouped_iter(
                file_data=func_search,
                test_reg=parsed.test_reg,
                int_list=parsed.split_int
                )

    return parsed.pyreg_last_list



def mmap_reader(file_path: str, regex_pattern: str,
                criteria: Literal['line', 'match'], insensitive: bool = False) -> Generator[tuple[bytes], Any, Any]: # single threaded
    """Yield one tuple per regex match in a nonempty memory-mapped file.

    The pattern is encoded as UTF-8 and matched against bytes. With 'line',
    each tuple contains the enclosing line without its trailing LF, so a
    line may repeat. With 'match', yield the capture groups as bytes, with
    None for unmatched groups. A pattern without groups yields empty tuples.
    """

    with open(file_path, 'rb', buffering=0) as file:
        with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            # Compile the regular expression pattern
            pattern = re.compile(regex_pattern.encode('utf-8'), re.IGNORECASE) if insensitive else re.compile(regex_pattern.encode('utf-8'))
            # Search using the pattern, yielding match objects
            match criteria:
                case 'line':
                    for match in pattern.finditer(mm):
                        start = max(0, mm.rfind(b'\n', 0, match.start())+1)
                        end = mm.find(b'\n', match.end())
                        if end == -1:
                            end = len(mm)  # Handle case where the match is in the last line
                        # Append the whole line encoded as a tuple to match generator return type.
                        yield mm[start:end], 
                case 'match':
                    for match in pattern.finditer(mm):
                        yield match.groups() # type: ignore match.groups is returning tuple[bytes, Any]
                
                case _:
                    print_err('Internal error with criteria matching')

@dataclass
class ParserPyReg:
    test_reg: re.Pattern
    pygen_length: int
    group_num: int
    split_int: list[int]
    pyreg_last_list: list


def rygex_parser(args: PythonArgs):
    """Compile args.pyreg and return a fresh ParserPyReg for the search.

    Honor args.insensitive and parse the optional space-separated positions.
    Invalid patterns raise re.error and invalid positions raise ValueError.
    """

    test_reg: re.Pattern = re.compile(args.pyreg[0], re.IGNORECASE) if args.insensitive else re.compile(args.pyreg[0])
    # Splitting the arg for capture groups into a list
    split_int = getting_slice(args.pyreg)

    return ParserPyReg(
        test_reg = test_reg,
        split_int = split_int,
        pygen_length = len(args.pyreg),
        group_num = test_reg.groups,
        pyreg_last_list = []
    )

class ReaderArgs(TypedDict):
    file_path: str
    regex_pattern: str
    criteria: Literal['line', 'match']
    insensitive: bool

def reader_args_parser(file_path, args: PythonArgs):
    """Build keyword arguments for mmap_reader in capture-group mode."""
    return ReaderArgs(
        file_path=file_path,
        regex_pattern=args.pyreg[0],
        criteria='match',
        insensitive=args.insensitive
    )


def rygex_mmap(args: PythonArgs, file_path): # single threaded
    """Return one UTF-8 string per match in a nonempty memory-mapped file.

    A pattern alone returns whole lines. With a second --pyreg argument,
    join the selected one-based capture groups in pattern order, skipping
    unmatched groups. Zero selects all groups. Invalid UTF-8 in selected
    bytes raises UnicodeDecodeError.
    """
    parsed = rygex_parser(args)
    reader_args: ReaderArgs = reader_args_parser(file_path, args)
    
    if parsed.pygen_length == 1:
        reader_args['criteria'] = 'line'
    
    if 0 not in parsed.split_int and parsed.pygen_length > 1:
        for line in mmap_reader(**reader_args):
            parsed.pyreg_last_list.append(
                ' '.join(
                    [found.decode() for num, found in enumerate(line, 1)
                     if num in parsed.split_int and isinstance(found, bytes)])
                    )
    else:
        for line in mmap_reader(**reader_args):
            parsed.pyreg_last_list.append(' '.join(found.decode() for found in line if isinstance(found, bytes)))

    return parsed.pyreg_last_list

# ——— Globals for worker processes ——————————————
_mm: mmap.mmap

def _init_worker(mmap_path: str):
    """Map the input file once per worker and disable cyclic garbage collection."""
    global _mm
    f = open(mmap_path, 'rb')
    _mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    gc.disable()

def _rygex_worker_lines(args: Any, lines: list[str]) -> list[Any]:
    """Return the --pyreg results for a batch of decoded lines."""
    return rygex_search(args=args, func_search=lines)

def _rygex_worker_range(args: Any, byte_range: tuple[int,int]) -> list[Any]:
    """Search lines in a half-open byte range, ignoring invalid UTF-8 bytes."""
    start, end = byte_range
    chunk = _mm[start:end]
    lines = [ln.decode('utf8', 'ignore') for ln in chunk.splitlines()]
    return rygex_search(args=args, func_search=lines)

def _compute_byte_ranges(file_path: str, chunk_size_bytes: int) -> list[tuple[int,int]]:
    """Split a nonempty file into half-open byte ranges ending at LF or EOF.

    Each range extends from its target size through the next newline so a
    worker can search complete lines.
    """
    size = os.path.getsize(file_path)
    ranges: list[tuple[int,int]] = []
    with open(file_path, 'rb') as f, \
         mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        offset = 0
        while offset < size:
            end = min(offset + chunk_size_bytes, size)
            mm.seek(end)
            mm.readline()        # advance to end of line
            end = mm.tell()
            ranges.append((offset, end))
            offset = end
    return ranges

# ——— Pure line-based chunk reader (fallback) ——————
def chunked_line_reader(
    chunk_size: int,
    file_path: str | None = None,
    stdin=None
) -> Iterable[list[str]]:
    """Yield batches of up to chunk_size lines with trailing newlines removed.

    Open and close file_path if supplied. Otherwise read from the caller's
    text stream and leave it open. Raise ValueError if neither is supplied.
    """
    source = open(file_path, 'r') if file_path else stdin
    if source is None:
        raise ValueError("Need a valid file_path or piped stdin")
    try:
        buf: list[str] = []
        for line in source:
            buf.append(line.rstrip('\n'))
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
    chunk_size_bytes: int = 100 * 1024 * 1024
) -> Iterable[Any]:
    """Yield lists of --pyreg results as worker processes finish.

    Supply a path with a readable size and a positive n_cores. For a regular
    file, the target chunk_size_bytes is calculated from the file size and
    worker count, overriding the supplied value. Other paths use batches
    of chunk_size lines. Results can arrive out of file order.
    """
    
    # importing here to shave off some mseconds from import time if multi not used
    from concurrent.futures import ProcessPoolExecutor, as_completed
    # n_cores = n_cores or os.cpu_count() or 1
    use_mmap = bool(file_path and Path(file_path).is_file())

    file_size = os.path.getsize(file_path)
    #tasks_per_core = 4
    #n_chunks = max( n_cores * tasks_per_core, 1 )
    n_chunks = n_cores * 20
    chunk_size_bytes = math.ceil( file_size / n_chunks )


    if use_mmap:
        # Prepare byte-ranges & mmap-worker
        ranges = _compute_byte_ranges(file_path, chunk_size_bytes)
        worker_fn = partial(_rygex_worker_range, args)
        executor_kwargs = {
            'initializer': _init_worker,
            'initargs': (file_path,)
        }
        tasks = ranges
    else:
        # Prepare line-reader & line-worker
        reader = partial(chunked_line_reader,
                         chunk_size,
                         file_path,
                         sys.stdin if not sys.stdin.isatty() else None)
        worker_fn = partial(_rygex_worker_lines, args)
        executor_kwargs = {}
        tasks = list(reader())

    with ProcessPoolExecutor(max_workers=n_cores, **executor_kwargs) as executor:
        futures = [executor.submit(worker_fn, t) for t in tasks]
        for fut in as_completed(futures):
            yield fut.result()