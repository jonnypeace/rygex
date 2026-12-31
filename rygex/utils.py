import sys


def print_err(msg):
    """Print *msg* in red to stderr and exit with status 1."""
    colours = {"fail": "\033[91m", "end": "\033[0m"}
    print(f"{colours['fail']}{msg}{colours['end']}", file=sys.stderr)
    sys.exit(1)


def getting_slice(args_field: list[str]):
    """Parse the optional group numbers following a search pattern.

    The second item in *args_field* holds integers separated by
    single spaces. Return an empty list when it is absent. Invalid
    integers raise :class:`ValueError`.

    >>> getting_slice(["(cat) (dog)", "2 1"])
    [2, 1]
    >>> getting_slice(["cat"])
    []
    """
    try:
        split_str: list = args_field[1].split(" ")
    # IndexError occurs when entire lines are required
    except IndexError:
        split_str = []
    split_int = [int(i) for i in split_str]
    return split_int
