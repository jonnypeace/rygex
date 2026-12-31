"""Type stub for the ``rygex_ext`` PyO3 extension module.

This is the *only* documentation shipped for the extension's Python API:
the compiled module itself carries no docstrings for most functions, so
editors, ``ty``/``mypy`` and ``help()``-style tooling fall back to this
file. Keep it in sync with ``src/lib.rs`` (see ``RustREADME.md`` for the
prose reference).

Two layers are exposed:

1. An ``re``-compatible layer (``compile``, ``search_re``, ``match``,
   ``PyPattern``, ``PyMatch``, the bytes variants, ...) backed by the
   Rust ``regex`` crate. It mirrors Python's ``re`` for the features it
   supports, with two deliberate deviations, documented where they
   occur: no-match results are *falsy null sentinels* rather than
   ``None``, and only ``IGNORECASE`` / ``MULTILINE`` / ``DOTALL`` flags
   have any effect (all other flag bits are silently ignored).
2. File-scanning helpers used by the ``rygex`` CLI (``FileRegexGen``,
   ``find_joined_matches_*``, ``extract_fixed_*``, ``total_count*``,
   ...), which memory-map files and/or use rayon parallelism.

``pos``/``endpos`` throughout the ``re``-compatible layer are *character*
indices into the haystack (as in ``re``), not byte offsets; spans
reported by matches are likewise character indices.
"""

import mmap
from collections.abc import Callable, Iterable, Iterator
from typing import Any, overload

# ---------------------------------------------------------------------------
# File-scanning helpers
# ---------------------------------------------------------------------------

def findall_captures_str(pattern: str, text: str) -> list[list[str | None]]:
    """Return every match of ``pattern`` in ``text`` as a list of captures.

    Each match is a list ``[full_match, group_1, group_2, ...]``; a group
    that did not participate is ``None``. Unlike ``re.findall``, group 0
    (the whole match) is always included.
    """
    ...

def findall_captures_named_str(pattern: str, text: str) -> list[dict[str, str | None]]:
    """Like :func:`findall_captures_str`, but each match is a dict.

    Keys are ``"full"``, then the numeric group indices as strings
    (``"1"``, ``"2"``, ...), plus any named-group names. Unmatched
    groups map to ``None``.
    """
    ...

def findall_captures_list(pattern: str, texts: Iterable[str]) -> list[list[list[str | None]]]:
    """Sequential version of :func:`findall_captures_str` over many texts.

    Returns one result list per input text, in input order.
    """
    ...

def findall_captures_list_parallel(
    pattern: str, texts: Iterable[str]
) -> list[list[list[str | None]]]:
    """Rayon-parallel version of :func:`findall_captures_list`.

    Results are in the same order as the input ``texts``.
    """
    ...

def findall_captures_named_list_parallel(
    pattern: str, texts: Iterable[str]
) -> list[list[dict[str, str | None]]]:
    """Parallel version of :func:`findall_captures_named_str` over many texts.

    Returns one list of dicts per input text, in input order.
    """
    ...

def find_joined_matches_in_file(
    pattern: str, file_path: str, groups: list[int] | None
) -> list[str]:
    """Scan ``file_path`` line by line (memory-mapped) for ``pattern``.

    If ``groups`` is ``None``, return the whole line for every line that
    matches. Otherwise, for each match on a line, join the selected
    capture groups with a single space (groups that did not participate
    are skipped) and return one string per match.
    """
    ...

def find_joined_matches_in_file_by_line_parallel(
    pattern: str, file_path: str, groups: list[int] | None
) -> list[str]:
    """Parallel (rayon) version of :func:`find_joined_matches_in_file`.

    The file is split at line boundaries across threads, so a match can
    span a line when ``groups`` is given, unlike the line-at-a-time
    variants. ``groups`` behaves as in :func:`find_joined_matches_in_file`.
    """
    ...

def find_joined_matches_in_file_by_line_bytes(
    pattern: str, file_path: str, groups: list[int] | None
) -> list[str]:
    """Byte-oriented, line-at-a-time version of :func:`find_joined_matches_in_file`.

    Matches are searched per line as bytes and decoded lossily
    (invalid UTF-8 becomes U+FFFD). ``groups`` behaves as in
    :func:`find_joined_matches_in_file`.
    """
    ...

def find_joined_matches_in_file_by_line_bytes_parallel(
    pattern: str, file_path: str, groups: list[int] | None
) -> list[str]:
    """Parallel version of :func:`find_joined_matches_in_file_by_line_bytes`."""
    ...

def extract_fixed_spans(
    file_path: str,
    start_delim: str,
    start_index: int = 1,
    end_delim: str | None = None,
    end_index: int = 1,
    omit_first: int | None = None,
    omit_last: int | None = None,
    print_line_on_match: bool = False,
    case_insensitive: bool = False,
) -> list[str]:
    """Extract, per line of ``file_path``, the text between two literal delimiters.

    On each line, locate the ``start_index``-th (1-based) occurrence of
    ``start_delim`` and the ``end_index``-th occurrence of ``end_delim``
    and return the inclusive slice between them. ``omit_first`` /
    ``omit_last`` drop that many characters from the start/end of the
    slice (both default to 0). If ``end_delim`` is ``None``, return the
    whole line only when ``print_line_on_match`` is true and
    ``start_delim`` occurs. ``case_insensitive`` compares ASCII-case
    insensitively. Lines are decoded as UTF-8 (undecodable lines are
    skipped).
    """
    ...

def extract_fixed_spans_parallel(
    file_path: str,
    start_delim: str,
    start_index: int = 1,
    end_delim: str | None = None,
    end_index: int = 1,
    omit_first: int | None = None,
    omit_last: int | None = None,
    print_line_on_match: bool = False,
    case_insensitive: bool = False,
) -> list[str]:
    """Rayon-parallel version of :func:`extract_fixed_spans`."""
    ...

def extract_fixed_lines(
    file_path: str, pattern: str, case_insensitive: bool = False
) -> list[str]:
    """Return the lines of ``file_path`` containing the literal ``pattern``.

    This is a fixed-string search (``memchr``-style), *not* a regex.
    ``case_insensitive`` folds ASCII case on both needle and haystack.
    """
    ...

def extract_fixed_lines_parallel(
    file_path: str, pattern: str, case_insensitive: bool = False
) -> list[str]:
    """Rayon-parallel version of :func:`extract_fixed_lines`."""
    ...

def count_string_occurrences(items: Iterable[str]) -> list[tuple[str, int]]:
    """Count occurrences of each string in ``items``.

    Returns ``(value, count)`` pairs sorted by count, descending.
    Ties are in unspecified order.
    """
    ...

def total_count(pattern: str, file_path: str, parallel: bool) -> list[str]:
    """Count non-overlapping regex matches in the whole of ``file_path``.

    Returns a one-element list containing the count as a decimal string,
    e.g. ``["42"]`` — mirroring the CLI's output shape. ``parallel``
    splits the file at line boundaries across rayon threads; the count
    is identical either way.
    """
    ...

def total_count_fixed_str(
    pattern: str, file_path: str, parallel: bool, case_insensitive: bool
) -> list[str]:
    """Like :func:`total_count`, but ``pattern`` is a literal string, not a regex.

    ``case_insensitive`` folds ASCII case. Returns ``[str(count)]``.
    """
    ...

class RustRegexGen:
    """Lazy iterator of matches across an iterable of strings.

    Pulls input strings from ``iterable_of_strings`` one at a time and
    yields one tuple per match: ``(full_match, group_1, group_2, ...)``,
    with ``None`` for groups that did not participate. All matches of
    the current input string are buffered before the next one is pulled.
    """

    def __init__(self, pattern: str, iterable_of_strings: Iterable[str]) -> None: ...
    def __iter__(self) -> Iterator[tuple[str | None, ...]]: ...
    def __next__(self) -> tuple[str | None, ...]: ...

class FileRegexGen:
    """Lazy iterator of matches over a memory-mapped file.

    The whole file is memory-mapped and must decode as UTF-8. Each
    ``__next__`` yields a tuple ``(full_match, group_1, ...)`` (``None``
    for unmatched groups), advancing past the end of the match found.
    """

    @property
    def start(self) -> int:
        """Byte offset at which scanning started (0, or ``from_file_range``'s start)."""
        ...

    @property
    def end(self) -> int:
        """Byte offset at which scanning stops (file length, or ``from_file_range``'s end)."""
        ...

    @property
    def pos(self) -> int:
        """Current scan position (byte offset), updated as matches are yielded."""
        ...

    def __init__(self, pattern: str, filename: str) -> None: ...
    def __iter__(self) -> FileRegexGen: ...
    def __next__(self) -> tuple[str | None, ...]: ...

def from_file_range(
    pattern: str, filename: str, start: int, end: int
) -> FileRegexGen:
    """Like :class:`FileRegexGen`, but only scan the byte range ``[start, end)``.

    ``start`` and ``end`` are clamped to the file length. The file must
    still decode as UTF-8 in its entirety.
    """
    ...

# ---------------------------------------------------------------------------
# re-compatible drop-in API
# ---------------------------------------------------------------------------

# Flag constants re-exported from the Rust module (mirror re.IGNORECASE etc.).
# Only I/M/S have an effect: they map to the Rust `(?i)` / `(?m)` / `(?s)`
# inline flags. Every other flag bit (VERBOSE, LOCALE, ASCII, ...) is
# silently ignored, so a full `re` flag value can be passed through.
I: int
IGNORECASE: int
M: int
MULTILINE: int
S: int
DOTALL: int

class PyMatch:
    """A ``re.Match``-compatible object returned by search/match/fullmatch/finditer.

    Note: a failed search returns a *falsy null sentinel* (``bool(m)``
    is ``False``, ``m.span()`` is ``(-1, -1)``) instead of ``None``,
    because the underlying PyO3 functions cannot return ``None``. Always
    test ``if m:`` rather than ``if m is not None:``.
    """

    @property
    def string(self) -> str:
        """The haystack string that was searched."""
        ...

    @property
    def pos(self) -> int:
        """Character index at which searching started."""
        ...

    @property
    def endpos(self) -> int:
        """Character index at which searching stopped (``len(string)`` if unset)."""
        ...

    @property
    def lastindex(self) -> int | None:
        """Index of the highest-numbered group that matched, or ``None``."""
        ...

    @property
    def lastgroup(self) -> str | None:
        """Name of the last matched named group, or ``None``."""
        ...

    @property
    def pattern(self) -> str:
        """The source pattern string (``re.Match.re.pattern``)."""
        ...

    @property
    def flags(self) -> int:
        """The flag int the pattern was compiled with (``re.Match.re.flags``)."""
        ...

    def start(self, group: int | str | None = None) -> int:
        """Character index where ``group`` starts, or -1 if it did not match.

        ``group`` defaults to 0 (the whole match) and may be a group
        number or a named group. Negative indices are rejected.
        """
        ...

    def end(self, group: int | str | None = None) -> int:
        """Character index where ``group`` ends, or -1 if it did not match."""
        ...

    def span(self, group: int | str | None = None) -> tuple[int, int]:
        """``(start, end)`` character indices for ``group``, or ``(-1, -1)``."""
        ...

    @overload
    def group(self) -> str | None:
        """Return group 0 (the whole match), or ``None`` for a null match."""
        ...

    @overload
    def group(self, group: int | str) -> str | None:
        """Return the given group, or ``None`` if it did not participate."""
        ...

    @overload
    def group(self, *args: int | str) -> tuple[str | None, ...]:
        """Return a tuple of the given groups."""
        ...

    def groups(self, default: Any = None) -> tuple[str | None, ...]:
        """Tuple of groups 1..N; ``default`` is used for unmatched groups."""
        ...

    def groupdict(self, default: Any = None) -> dict[str, Any]:
        """Dict of *named* groups only; ``default`` for unmatched ones."""
        ...

    def __getitem__(self, key: int | str) -> str | None:
        """``m[0]``, ``m[1]``, or ``m["name"]`` — equivalent to :meth:`group`."""
        ...

    def __bool__(self) -> bool:
        """``True`` for a real match, ``False`` for the null sentinel."""
        ...

    def __len__(self) -> int:
        """Number of capturing groups, excluding group 0."""
        ...

    def __iter__(self) -> PyMatchIter:
        """Iterate over groups 1..N (group 0 excluded), like ``re.Match``."""
        ...

    def __eq__(self, other: object) -> bool:
        """True if ``other`` is a ``PyMatch`` with identical spans and groups."""
        ...

    def __repr__(self) -> str: ...

class PyMatchIter:
    """Iterator over a Match's groups (group 0 excluded), as in ``for g in m:``."""

    def __iter__(self) -> PyMatchIter: ...
    def __next__(self) -> str | None: ...

class PyFindIter:
    """Iterator of ``PyMatch`` returned by ``finditer()``/``Pattern.finditer()``.

    Unlike :class:`PyBytesFindIter`, this iterator pre-materialises all
    captures when constructed, so it holds the whole searched slice.
    """

    def __iter__(self) -> PyFindIter: ...
    def __len__(self) -> int:
        """Number of matches remaining in the iterator."""
        ...

    def __next__(self) -> PyMatch: ...

# A callable replacement for ``PyPattern.sub``/``subn``: takes a match,
# returns the replacement string.
MatchRepl = Callable[[PyMatch], str]

class PyPattern:
    """A ``re.Pattern``-compatible compiled regex.

    Only the ``IGNORECASE``/``MULTILINE``/``DOTALL`` flag bits are
    honoured (see the flag constants above). ``pos``/``endpos`` are
    character indices, as in ``re``.
    """

    @property
    def pattern(self) -> str:
        """The source pattern string passed to :func:`compile`."""
        ...

    @property
    def flags(self) -> int:
        """The flag int this pattern was compiled with."""
        ...

    @property
    def groups(self) -> int:
        """Number of capturing groups, excluding group 0."""
        ...

    def groupindex(self) -> dict[str, int]:
        """A fresh dict mapping named groups to their group number.

        A method here, *not* a property (unlike ``re.Pattern``).
        """
        ...

    def search(self, string: str, pos: int = 0, endpos: int | None = None) -> PyMatch:
        """Return the first match in ``string[pos:endpos]``.

        Returns a falsy null :class:`PyMatch` when there is no match
        (never ``None``); test with ``if m:``.
        """
        ...

    def match(self, string: str, pos: int = 0, endpos: int | None = None) -> PyMatch:
        """Like :meth:`search`, but the match must start at ``pos``."""
        ...

    def fullmatch(self, string: str, pos: int = 0, endpos: int | None = None) -> PyMatch:
        """Like :meth:`match`, but the match must also end at ``endpos``."""
        ...

    def findall(self, string: str, pos: int = 0, endpos: int | None = None) -> list[Any]:
        """Return all non-overlapping matches, mirroring ``re.findall``.

        The shape depends on the pattern, as in ``re``: no groups ->
        ``list[str]``; one group -> ``list[str]`` (unmatched group is
        ``""``); N groups -> ``list[tuple[str, ...]]``.
        """
        ...

    def finditer(self, string: str, pos: int = 0, endpos: int | None = None) -> PyFindIter:
        """Return a :class:`PyFindIter` yielding a ``PyMatch`` per match."""
        ...

    def findall_captures(
        self, string: str, pos: int = 0, endpos: int | None = None
    ) -> list[tuple[str | None, ...]]:
        """Each match as a tuple ``(full, group_1, group_2, ...)``.

        Unmatched groups are ``None`` (unlike :meth:`findall`, which
        uses ``""``). Group 0 is always included.
        """
        ...

    def findall_captures_named(self, string: str) -> list[dict[str, str | None]]:
        """Each match as a dict: ``"full"``, ``"0"``/``"1"``/..., plus named groups.

        Unmatched groups map to ``None``. Note this method takes no
        ``pos``/``endpos``.
        """
        ...

    def sub(self, repl: str | MatchRepl, string: str, count: int = 0) -> str:
        """Replace matches in ``string`` and return the new string.

        ``repl`` is either a template using Python-style escapes
        (``\\1``, ``\\g<name>``, ``\\g<1>``, ``\\\\``) or a callable
        taking a :class:`PyMatch` and returning the replacement.
        ``count=0`` (default) replaces all matches.
        """
        ...

    def subn(
        self, repl: str | MatchRepl, string: str, count: int = 0
    ) -> tuple[str, int]:
        """Like :meth:`sub`, but also return the number of substitutions."""
        ...

    def split(self, string: str, maxsplit: int = 0) -> list[str | None]:
        """Split ``string`` on matches, interleaving captured groups.

        As in ``re.split``, captured groups appear between the split
        chunks; unmatched groups appear as ``None``. ``maxsplit=0``
        (default) splits on every match.
        """
        ...

    def is_match(self, string: str, pos: int = 0) -> bool:
        """Cheap boolean check; does not build a :class:`PyMatch`."""
        ...

    def count(self, string: str) -> int:
        """Number of non-overlapping matches in ``string``."""
        ...

    def __repr__(self) -> str: ...

# --- Minimal bytes API -----------------------------------------------------
# Mirrors `re.compile(bytes)` over `bytes`-like haystacks (bytes, bytearray,
# memoryview, mmap). Designed for `mmap_reader` so the mmap is searched in
# place without a UTF-8 -> str decode. Subset of the str API: enough for the
# file-scan path -- search, finditer, findall_captures, count, is_match.
#: Any 1-D, byte-sized buffer-protocol object (``bytes``, ``bytearray``,
#: ``memoryview``, ``mmap.mmap``). Non-byte-sized or multi-dimensional
#: buffers are rejected at runtime. The alias is closed over the four
#: common types for readability; any other byte buffer also works.
BytesLike = bytes | bytearray | memoryview | mmap.mmap

class PyBytesMatch:
    """A ``re.Match``-compatible object for bytes haystacks.

    A failed search returns a falsy null sentinel (``bool(m)`` is
    ``False``, ``m.span()`` is ``(-1, -1)``), not ``None``. Spans and
    indices are *byte* offsets. Unlike :class:`PyMatch`, negative group
    indices are allowed.
    """

    @property
    def pos(self) -> int:
        """Byte offset at which searching started (always 0 via :meth:`PyBytesPattern.search`)."""
        ...

    @property
    def endpos(self) -> int:
        """Byte offset at which searching stopped (the haystack length)."""
        ...

    @property
    def lastindex(self) -> int | None:
        """Index of the highest-numbered group that matched, or ``None``."""
        ...

    @property
    def pattern(self) -> bytes:
        """The source pattern bytes passed to :func:`compile_bytes`."""
        ...

    @property
    def flags(self) -> int:
        """The flag int the pattern was compiled with."""
        ...

    def start(self, group: int = 0) -> int:
        """Byte offset where ``group`` starts, or -1 if it did not match."""
        ...

    def end(self, group: int = 0) -> int:
        """Byte offset where ``group`` ends, or -1 if it did not match."""
        ...

    def span(self, group: int = 0) -> tuple[int, int]:
        """``(start, end)`` byte offsets for ``group``, or ``(-1, -1)``."""
        ...

    @overload
    def group(self) -> bytes | None:
        """Return group 0 (the whole match), or ``None`` for a null match."""
        ...

    @overload
    def group(self, group: int) -> bytes | None:
        """Return the given group, or ``None`` if it did not participate."""
        ...

    @overload
    def group(self, *args: int) -> tuple[bytes | None, ...]:
        """Return a tuple of the given groups."""
        ...

    def groups(self, default: Any = None) -> tuple[bytes | None, ...]:
        """Tuple of groups 1..N; ``default`` is used for unmatched groups."""
        ...

    def __len__(self) -> int:
        """Number of capturing groups, excluding group 0."""
        ...

    def __bool__(self) -> bool:
        """``True`` for a real match, ``False`` for the null sentinel."""
        ...

    def __repr__(self) -> str: ...

class PyBytesFindIter:
    """Lazy iterator of ``PyBytesMatch`` returned by ``PyBytesPattern.finditer()``.

    Each ``__next__`` advances a cursor via ``captures_at``, so peak
    memory is one match at a time plus the caller's buffer. The caller's
    buffer is kept alive by the iterator, so it may be dropped by the
    caller as long as the iterator is still in use.
    """

    def __iter__(self) -> PyBytesFindIter: ...
    def __next__(self) -> PyBytesMatch: ...

class PyBytesPattern:
    """A subset of ``re.Pattern[bytes]`` sufficient for the file-scan CLI path."""

    @property
    def pattern(self) -> bytes:
        """The source pattern bytes passed to :func:`compile_bytes`."""
        ...

    @property
    def flags(self) -> int:
        """The flag int this pattern was compiled with."""
        ...

    @property
    def groups(self) -> int:
        """Number of capturing groups, excluding group 0."""
        ...

    def search(self, haystack: BytesLike) -> PyBytesMatch:
        """Return the first match in ``haystack``, or a falsy null sentinel."""
        ...

    def finditer(self, haystack: BytesLike) -> PyBytesFindIter:
        """Return a lazy :class:`PyBytesFindIter` over ``haystack``."""
        ...

    def findall_captures(self, haystack: BytesLike) -> list[tuple[bytes | None, ...]]:
        """Each match as a tuple ``(full, group_1, ...)``; unmatched groups are ``None``."""
        ...

    def count(self, haystack: BytesLike) -> int:
        """Number of non-overlapping matches in ``haystack``."""
        ...

    def is_match(self, haystack: BytesLike) -> bool:
        """Cheap boolean check; does not build a :class:`PyBytesMatch`."""
        ...

    def __repr__(self) -> str: ...

# Module-level functions mirroring re.search/match/fullmatch/findall/
# finditer/sub/subn/split/compile. Each compiles a fresh pattern on
# every call; for repeated use, prefer :func:`compile`.
def compile(pattern: str, flags: int = 0) -> PyPattern:
    """Compile ``pattern`` into a reusable :class:`PyPattern`."""
    ...

def compile_bytes(pattern: bytes, flags: int = 0) -> PyBytesPattern:
    """Compile a bytes ``pattern`` into a :class:`PyBytesPattern`."""
    ...

def search_re(
    pattern: str, string: str, pos: int = 0, endpos: int | None = None, flags: int = 0
) -> PyMatch:
    """Return the first match of ``pattern`` in ``string[pos:endpos]``.

    Returns a falsy null :class:`PyMatch` when there is no match.
    """
    ...

def match(
    pattern: str, string: str, pos: int = 0, endpos: int | None = None, flags: int = 0
) -> PyMatch:
    """Like :func:`search_re`, but the match must start at ``pos``."""
    ...

def fullmatch_re(
    pattern: str, string: str, pos: int = 0, endpos: int | None = None, flags: int = 0
) -> PyMatch:
    """Like :func:`match`, but the match must also end at ``endpos``."""
    ...

def findall_re(
    pattern: str, string: str, pos: int = 0, endpos: int | None = None, flags: int = 0
) -> list[Any]:
    """All non-overlapping matches, mirroring ``re.findall`` (see :meth:`PyPattern.findall`)."""
    ...

def finditer_re(
    pattern: str, string: str, pos: int = 0, endpos: int | None = None, flags: int = 0
) -> PyFindIter:
    """Return a :class:`PyFindIter` yielding a ``PyMatch`` per match."""
    ...

def sub_re(
    pattern: str, repl: str | MatchRepl, string: str, count: int = 0, flags: int = 0
) -> str:
    """Replace matches of ``pattern`` in ``string`` (see :meth:`PyPattern.sub`)."""
    ...

def subn_re(
    pattern: str, repl: str | MatchRepl, string: str, count: int = 0, flags: int = 0
) -> tuple[str, int]:
    """Like :func:`sub_re`, but also return the substitution count."""
    ...

def split_re(
    pattern: str, string: str, maxsplit: int = 0, flags: int = 0
) -> list[str | None]:
    """Split ``string`` on ``pattern``, interleaving captured groups
    (see :meth:`PyPattern.split`)."""
    ...

def purge() -> bool:
    """No-op kept for ``re`` API parity: there is no pattern cache to clear.

    Always returns ``True``.
    """
    ...
