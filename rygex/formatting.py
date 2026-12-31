from collections import Counter
from collections.abc import Callable

from rygex.args import PythonArgs


def format_counts(counts: list[tuple[str, int]], args: PythonArgs) -> list[str]:
    """Format ``(key, count)`` pairs as aligned ``Line-Counts`` lines.

    ``--sort`` sorts ascending by count (in place); ``--sort --rev``
    sorts descending. ``--rev`` alone reverses the input order
    without re-sorting. ``--lines`` is applied after ordering, with
    the column width taken from the full input.

    >>> args = PythonArgs(sort=True, rev=True, lines=0)
    >>> format_counts([("ant", 1), ("bee", 3)], args)
    ['bee    Line-Counts = 3']
    """
    if not counts:
        return []

    # Determine padding
    padding = max(len(k) for k, _ in counts) + 4

    # Python-side sort flag (if you still want Python sort)
    if args.sort and args.rev:
        counts.sort(key=lambda kv: kv[1], reverse=True)
    elif args.sort:
        counts.sort(key=lambda kv: kv[1])
    elif args.rev:
        counts = list(reversed(counts))

    # Apply --lines filtering if requested
    if isinstance(args.lines, slice) or isinstance(args.lines, int):
        counts = counts[args.lines]  # type: ignore converted back to list below in case becomes tuple.

    if not isinstance(counts, list):
        counts = [counts]

    # Format
    return [f"{k:{padding}}Line-Counts = {v}" for k, v in counts]


def counter(pattern_search, args: PythonArgs):
    """Count identical captured-string tuples and format their totals.

    Tuples are joined with spaces for display only, so distinct tuples
    with the same displayed text keep separate counts. Return
    ``['0']`` when there are no matches.
    """
    pattern_search_dict = Counter(pattern_search)
    pattern_search_list = []
    for grp_tuple, cnt in pattern_search_dict.items():
        joined = " ".join(grp_tuple)
        pattern_search_list.append((joined, cnt))
    if pattern_search_list:
        return format_counts(pattern_search_list, args=args)
    else:
        return ["0"]


def gen_keys(func: Callable, pattern: str, file: str, split_int: list[int], *args):
    """Yield a space-joined key for each match from ``func(pattern, file, *args)``.

    *split_int* must be non-empty; index 0 selects the full match and
    groups start at 1. For example, ``[2, 1]`` turns
    ``("blue sky", "blue", "sky")`` into ``"sky blue"``.
    """
    for m in func(pattern, file, *args):
        # Start with the first group
        t = m[split_int[0]]
        # For each subsequent group, prefix with a space
        for idx in split_int[1:]:
            t = t + " " + m[idx]
        yield t
