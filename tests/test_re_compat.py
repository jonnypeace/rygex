"""Differential tests: rygex_ext's re-compatible API vs stdlib `re`.

Every case runs against both implementations and compares results, so a
divergence fails here rather than being baked into a one-sided expectation.

The one intentional difference: a failed search/match/fullmatch returns a
falsy null PyMatch instead of None. Helpers normalise that away.
"""

import re

import pytest

import rygex_ext as rx


def norm_match(m):
    """Normalise a Match (or None / failed PyMatch) to a comparable tuple.

    A failed search is None in `re` but a falsy null PyMatch in rygex;
    both normalise to ("failed",).
    """
    if m is None or not m:
        return ("failed",)
    return (m.group(), m.span(), m.groups(), m.start(), m.end())


def assert_equiv_match(method, pattern, string, flags=0, **kwargs):
    re_m = getattr(re.compile(pattern, flags), method)(string, **kwargs)
    rx_m = getattr(rx.compile(pattern, flags), method)(string, **kwargs)
    assert norm_match(re_m) == norm_match(rx_m)


# ---------------------------------------------------------------------------
# search / match / fullmatch
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,string",
    [
        (r"\d+", "abc 123 def"),
        (r"(\w+)=(\d+)", "a=1 b=2"),
        (r"z+", "no match here"),
        (r"^hello", "hello world"),
        (r"o$", "hello"),
    ],
)
def test_search_equiv(pattern, string):
    assert_equiv_match("search", pattern, string)


def test_search_pos_endpos():
    assert_equiv_match("search", r"\d+", "a1 b22 c333", pos=3)
    assert_equiv_match("search", r"\d+", "a1 b22 c333", pos=3, endpos=6)
    assert_equiv_match("search", r"\d+", "a1 b22 c333", pos=99)
    assert_equiv_match("search", r"\w+", "héllo wörld", pos=1)
    assert_equiv_match("search", r"\w+", "héllo wörld", pos=2)


def test_search_pos_gt_endpos():
    # `re` returns None; rygex raises ValueError (documented divergence).
    assert re.compile(r"\d").search("a1", pos=2, endpos=1) is None
    with pytest.raises(ValueError):
        rx.compile(r"\d").search("a1", pos=2, endpos=1)


def test_failed_search_is_falsy_not_none():
    m = rx.compile(r"\d+").search("no digits")
    assert m is not None  # documented divergence from re
    assert not m
    assert m.span() == (-1, -1)
    assert m.group() is None
    assert m.groups() == ()
    assert m.lastindex is None
    assert repr(m) == '<rygex.Match object; span=(-1, -1); match="">'


@pytest.mark.parametrize(
    "pattern,string",
    [
        (r"\w+", "hello world"),
        (r"\w+", " hello"),  # anchored: leading space defeats it
        (r"(\d+)", "123abc"),
        (r"h", "hello"),
    ],
)
def test_match_equiv(pattern, string):
    assert_equiv_match("match", pattern, string)


def test_match_pos_endpos():
    assert_equiv_match("match", r"\w+", "ab cd", pos=3)
    assert_equiv_match("match", r"\w+", "ab cd", pos=3, endpos=5)
    assert_equiv_match("match", r"\w+", "ab cd", pos=2)


@pytest.mark.parametrize(
    "pattern,string",
    [
        (r"\d+", "123"),
        (r"\d+", "123abc"),  # partial match must be rejected
        (r"\w+", "hello"),
        (r"(\w+)=(\d+)", "a=1"),
    ],
)
def test_fullmatch_equiv(pattern, string):
    assert_equiv_match("fullmatch", pattern, string)


def test_fullmatch_pos_endpos():
    assert_equiv_match("fullmatch", r"\w+", "ab cd", pos=3, endpos=5)
    assert_equiv_match("fullmatch", r"\w+", "ab cd", pos=0, endpos=2)


# ---------------------------------------------------------------------------
# findall / finditer
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,string",
    [
        (r"\d+", "a1 b22 c333"),
        (r"(\d)", "a1 b22"),
        (r"(\d)|x", "1 x 2"),  # unmatched single group -> ''
        (r"(\d)|(x)", "1 x 2"),  # unmatched groups in tuples -> ''
        (r"(\w+)=(\d+)", "a=1 b=2"),
        (r"\w+", "héllo wörld"),
    ],
)
def test_findall_equiv(pattern, string):
    assert re.compile(pattern).findall(string) == rx.compile(pattern).findall(string)


def test_findall_pos_endpos():
    assert re.compile(r"\d+").findall("a1 b22 c333", pos=3) == rx.compile(r"\d+").findall(
        "a1 b22 c333", pos=3
    )
    assert re.compile(r"\w+").findall("héllo wörld", endpos=5) == rx.compile(r"\w+").findall(
        "héllo wörld", endpos=5
    )
    assert rx.compile(r"\d").findall("a1", pos=99) == []


def test_finditer_equiv():
    for pattern, string, kw in [
        (r"\d+", "a1 b22 c333", {}),
        (r"(\w+)=(\d+)", "a=1 b=2", {}),
        (r"\w+", "héllo wörld", {}),
        (r"\w+", "héllo wörld", {"pos": 1}),
        (r"\w+", "héllo wörld", {"endpos": 5}),
    ]:
        re_spans = [m.span() for m in re.compile(pattern).finditer(string, **kw)]
        rx_spans = [m.span() for m in rx.compile(pattern).finditer(string, **kw)]
        assert re_spans == rx_spans
        assert [m.group() for m in rx.compile(pattern).finditer(string, **kw)] == [
            m.group() for m in re.compile(pattern).finditer(string, **kw)
        ]
    assert len(rx.compile(r"\d+").finditer("a1 b22 c333")) == 3


# ---------------------------------------------------------------------------
# sub / subn
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,repl,string,count",
    [
        (r"(\w)=(\d)", r"\2:\1", "a=1 b=2", 0),
        (r"(?P<k>\w)=(?P<v>\d)", r"\g<v>-\g<k>", "a=1", 0),
        (r"(\w)=(\d)", r"\g<2>:\g<1>", "a=1", 0),
        (r"\d", r"\\", "1 2", 0),
        (r"\d", "X", "1 2 3", 0),
        (r"\d", "X", "1 2 3", 2),
        (r"(\d)|x", r"<\1>", "1 x", 0),  # unmatched group -> empty
        (r"\d+", "X", "no digits", 0),
    ],
)
def test_sub_equiv(pattern, repl, string, count):
    assert re.compile(pattern).sub(repl, string, count=count) == rx.compile(pattern).sub(
        repl, string, count=count
    )


def test_sub_callable_equiv():
    repl = lambda m: str(int(m.group()) * 2)  # noqa: E731
    assert re.compile(r"\d+").sub(repl, "1 2 3") == rx.compile(r"\d+").sub(repl, "1 2 3")


@pytest.mark.parametrize(
    "pattern,string,count",
    [
        (r"\d", "1 2 3", 0),
        (r"\d", "1 2 3", 2),
        (r"\d", "1 2 3", 99),
        (r"x", "abc", 0),
    ],
)
def test_subn_equiv(pattern, string, count):
    assert re.compile(pattern).subn("X", string, count=count) == rx.compile(pattern).subn(
        "X", string, count=count
    )


# ---------------------------------------------------------------------------
# split
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,string,maxsplit",
    [
        (r",", "a,b,c", 0),
        (r",", "a,b,c", 1),
        (r",", "a,b,c", 2),
        (r"(,)", "a,b,c", 0),  # captured group interleaved
        (r"(\s+)", "a b  c", 0),
        (r"\d+", "a1b22c", 0),
    ],
)
def test_split_equiv(pattern, string, maxsplit):
    assert re.compile(pattern).split(string, maxsplit=maxsplit) == rx.compile(pattern).split(
        string, maxsplit=maxsplit
    )


@pytest.mark.xfail(strict=True, reason="empty-match handling in split diverges from re")
def test_split_empty_match_equiv():
    assert re.compile(r"x*").split("abxcd") == rx.compile(r"x*").split("abxcd")


# ---------------------------------------------------------------------------
# Match accessors
# ---------------------------------------------------------------------------


def test_group_accessors_equiv():
    re_m = re.compile(r"(?P<name>\w+)=(\d+)").search("a=1")
    assert re_m is not None
    rx_m = rx.compile(r"(?P<name>\w+)=(\d+)").search("a=1")
    assert re_m.group(0) == rx_m.group(0)
    assert re_m.group(1, 2) == rx_m.group(1, 2)
    assert re_m.group("name") == rx_m.group("name")
    assert re_m[0] == rx_m[0] and re_m[2] == rx_m[2] and re_m["name"] == rx_m["name"]
    assert re_m.groups() == rx_m.groups()
    assert re_m.groupdict() == rx_m.groupdict()
    assert re_m.start(1) == rx_m.start(1) and re_m.end(2) == rx_m.end(2)
    assert re_m.span("name") == rx_m.span("name")
    assert list(rx_m) == ["a", "1"]  # re.Match is not iterable; rygex adds it
    assert len(rx_m) == 2  # re.Match has no __len__; rygex adds it
    assert re_m.string == rx_m.string
    assert re_m.pos == rx_m.pos == 0
    assert re_m.endpos == rx_m.endpos == 3


def test_unmatched_group_accessors_equiv():
    re_m = re.compile(r"(?P<a>\d)|x").search("x")
    assert re_m is not None
    rx_m = rx.compile(r"(?P<a>\d)|x").search("x")
    assert re_m.group(1) == rx_m.group(1) is None
    assert re_m.groups() == rx_m.groups() == (None,)
    assert re_m.groups(default="?") == rx_m.groups(default="?") == ("?",)
    assert re_m.groupdict() == rx_m.groupdict() == {"a": None}
    assert re_m.groupdict(default="?") == rx_m.groupdict(default="?") == {"a": "?"}
    assert re_m.span(1) == rx_m.span(1) == (-1, -1)
    assert re_m.lastindex == rx_m.lastindex is None
    assert re_m.lastgroup == rx_m.lastgroup is None


def test_lastindex_lastgroup_equiv():
    for pattern, string in [
        (r"(\d)|(\w)", "a"),
        (r"(?P<n>\d)|(?P<w>\w)", "a"),
        (r"(\w)=(\d)", "a=1"),
    ]:
        re_m = re.compile(pattern).search(string)
        assert re_m is not None
        rx_m = rx.compile(pattern).search(string)
        assert re_m.lastindex == rx_m.lastindex
        assert re_m.lastgroup == rx_m.lastgroup


def test_negative_group_index_raises():
    for fn in (lambda m: m[-1], lambda m: m.group(-1), lambda m: m.start(-1)):
        with pytest.raises(IndexError):
            fn(re.compile(r"(\w)=(\d)").search("a=1"))
        with pytest.raises(IndexError):
            fn(rx.compile(r"(\w)=(\d)").search("a=1"))


def test_bad_group_raises():
    with pytest.raises(IndexError):
        rx.compile(r"(a)").search("a").start("nope")
    with pytest.raises(IndexError):
        rx.compile(r"(a)").search("a").start(5)


def test_non_ascii_spans_are_char_indices():
    s = "héllo wörld"
    for pos, endpos in [(0, None), (1, None), (2, None), (0, 5), (6, None)]:
        kw = {} if endpos is None else {"pos": pos, "endpos": endpos}
        if pos:
            kw.setdefault("pos", pos)
        re_m = re.compile(r"\w+").search(s, **kw)
        assert re_m is not None
        rx_m = rx.compile(r"\w+").search(s, **kw)
        assert rx_m.span() == re_m.span()
        assert rx_m.group() == re_m.group()
    assert rx.compile(r"\w+").search(s).endpos == len(s) == 11


# ---------------------------------------------------------------------------
# Flags
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pattern,string,flags",
    [
        (r"abc", "ABC", re.IGNORECASE),
        (r"^b", "a\nb", re.MULTILINE),
        (r"a.b", "a\nb", re.DOTALL),
        (r"abc", "ABC", re.IGNORECASE | re.MULTILINE | re.DOTALL),
    ],
)
def test_flags_equiv(pattern, string, flags):
    re_m = re.compile(pattern, flags).search(string)
    rx_m = rx.compile(pattern, flags).search(string)
    assert norm_match(re_m) == norm_match(rx_m)


def test_inline_flags_equiv():
    for pattern, string in [(r"(?i)abc", "ABC"), (r"(?ms)^a.b$", "a\nb"), (r"(?i)(?s)a.b", "A\nB")]:
        assert norm_match(re.compile(pattern).search(string)) == norm_match(
            rx.compile(pattern).search(string)
        )


def test_pattern_attributes():
    p = rx.compile(r"(?P<x>\d)(?P<y>\w)", rx.I)
    assert p.pattern == r"(?P<x>\d)(?P<y>\w)"
    assert p.flags == rx.I
    assert p.groups == 2
    assert p.groupindex() == {"x": 1, "y": 2}
    assert p.is_match("1a")
    assert p.count("1a 2b") == 2
    # re.Pattern.groupindex is a property; rygex exposes it as a method.
    assert re.compile(r"(?P<x>\d)(?P<y>\w)", re.IGNORECASE).groupindex == p.groupindex()


# ---------------------------------------------------------------------------
# Module-level *_re functions
# ---------------------------------------------------------------------------


def test_module_level_equiv():
    assert rx.search_re(r"\d+", "a12 b3").group() == "12"
    assert norm_match(rx.search_re(r"\d+", "a12 b3", pos=3)) == norm_match(
        re.compile(r"\d+").search("a12 b3", pos=3)
    )
    assert norm_match(rx.match(r"\w+", "hello")) == norm_match(re.match(r"\w+", "hello"))
    assert bool(rx.fullmatch_re(r"\d+", "12a")) is False
    assert rx.findall_re(r"\d+", "a1 b22") == re.findall(r"\d+", "a1 b22")
    assert [m.group() for m in rx.finditer_re(r"\d+", "a1 b22")] == ["1", "22"]
    assert rx.sub_re(r"\d", "X", "1 2 3", count=1) == "X 2 3"
    assert rx.subn_re(r"\d", "X", "1 2 3", count=2) == ("X X 3", 2)
    assert rx.split_re(r",", "a,b,c", maxsplit=1) == ["a", "b,c"]
    assert rx.split_re(r"(,)", "a,b") == ["a", ",", "b"]
    assert rx.sub_re(r"abc", "X", "ABC", flags=rx.I) == "X"


# ---------------------------------------------------------------------------
# Explicit non-goals: Rust `regex` crate limitations
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("pattern", [r"a(?=b)", r"a(?!b)", r"(?<=a)b", r"(a)\1"])
def test_unsupported_constructs_raise_value_error(pattern):
    # Supported by `re`, but the Rust `regex` crate rejects them.
    re.compile(pattern)  # sanity: stdlib accepts these
    with pytest.raises(ValueError):
        rx.compile(pattern)


def test_x_and_a_flags_silently_ignored():
    # Documented divergence: re interprets X (verbose) and A (ASCII);
    # rygex accepts the flag values but ignores them.
    assert rx.compile(r"a", flags=8).search("a").group() == "a"
    assert rx.compile(r"a", flags=256).search("a").group() == "a"
