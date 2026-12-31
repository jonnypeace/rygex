from typing import TypedDict


class RustParsed(TypedDict, total=False):
    """Keyword arguments accepted by the Rust file-search helpers.

    All fields are optional; ``None`` values are dropped before the
    call so the Rust side sees only what was set.
    """
    file_path:           str | None
    start_delim:         str | None
    start_index:         int | None
    end_delim:           str | None
    end_index:           int | None
    omit_first:          int | None
    omit_last:           int | None
    print_line_on_match: bool
    case_insensitive:    bool


def new_rustparsed() -> RustParsed:
    """Return a fresh Rust search options dict with both flags off."""
    return {
        "file_path":           None,
        "start_delim":         None,
        "start_index":         None,
        "end_delim":           None,
        "end_index":           None,
        "omit_first":          None,
        "omit_last":           None,
        "print_line_on_match": False,
        "case_insensitive":    False,
    }