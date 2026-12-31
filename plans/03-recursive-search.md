# Plan 3 — Recursive directory search (`grep -rn` style)

Goal: `rygex -p|-rp|-g PATTERN -R <dir>` searches every file under a
directory. `-p`/`-rp` prefix hits with their path; `-g` produces global
counts. No code action yet — this records the options considered and the
recommended path, for implementation as `pi/` tasks.

## Current state (verified)

- No recursion exists. `-f/--file` takes one path, and
  `validation.sense_check` rejects anything that is not a file
  (`args.file.is_file()`).
- `-r` is already taken: it is `--rev` (reverse sort). grep's `-r`
  is **not** available, so a recursive flag needs a different letter.
- The three engines are all single-file, with different shapes:

  | Flag | Engine | Returns | Parallelism today |
  |---|---|---|---|
  | `-p` | `rygex_mmap()` (`rygex/python_regex.py`), mmap + `rx.compile_bytes`; `-m` → `multi_cpu()` | matched lines / joined capture groups | intra-file: `ProcessPoolExecutor` over byte ranges, one mmap per worker |
  | `-rp` | `regex.find_joined_matches_in_file()` (`src/lib.rs`), mmap, line-by-line | matched lines / joined capture groups | intra-file: rayon version `*_by_line_parallel` |
  | `-g` | `regex.FileRegexGen` + `gen_keys()` (`rygex/formatting.py`), counted with `format_counts()`; `-m` → `parallel_bytewise_count()` | **aggregated counts only**, returned early from `main_seq()` before unique/sort/lines | intra-file byte ranges |

- All three mmap paths crash on an empty file (`ValueError: cannot
  mmap an empty file` / `Mmap::map` error) — a recursive walk will
  hit empty files immediately, so skipping them is a prerequisite,
  not an edge case.
- `-g` also requires the whole file to be valid UTF-8
  (`FileRegexGen::new`); `-p`/`-rp` are byte-oriented and tolerant.
  Binary/invalid-UTF-8 files therefore need an explicit policy.
- Post-processing in `main_seq()` (unique, sort, counts, total,
  `-l` slicing) runs once over the final list. Recursive mode must
  aggregate first and post-process once globally, not per file.
- `PythonArgs` is a `NamedTuple`; `get_args()` in `rygex/args.py`
  is the only place flags are defined. `main_seq()` dispatches on
  `args.gen` → `args.start` → `args.fixed_string` → `args.pyreg` →
  `args.rpyreg`.

## Options considered

### A. Python-only orchestration (recommended)

New `rygex/recursive.py` walks the tree (`os.walk`, sorted,
`followlinks=False`), filters files, and calls the **existing**
per-file engines in a loop. No Rust changes, no new dependencies.

- `-p`: per file, `rygex_mmap(args, path)`; prefix each result with
  `relpath:`.
- `-rp`: per file, `find_joined_matches_in_file(...)`; prefix as
  above. `-t` sums per-file counts.
- `-g`: per file, `gen_keys(FileRegexGen, ...)` into a `Counter`,
  merged into one `Counter`, then the existing `format_counts()`
  early return. Counts are naturally global — no path prefix needed.
- `-m`: parallelise **across files** (a `ProcessPoolExecutor` in
  `recursive.py`, worker = one file, sequential engine inside).
  Deliberately *not* nested: `-p -m`'s `multi_cpu()` already
  spawns a process pool per file, and `-rp`'s rayon parallel is
  intra-file; nesting pools would oversubscribe cores.
- Deterministic order: sort the discovered file list, and with
  `-m` collect results keyed by file order (not `as_completed`
  order), so `-u`/`-S`/`-c`/`-l` behave like the single-file case.

Trade-offs: Python walk is fine — discovery is I/O-bound and the
regex work stays in the existing mmap/Rust engines. Loses nothing
except a possible single-pass directory walk in Rust (see B).

### B. Rust walk (not recommended for v1)

Add a `walkdir`/`ignore` dependency and e.g.
`find_joined_matches_in_dir(root, pattern, groups, excludes)` in
`src/lib.rs`, returning `(path, line)` pairs via rayon.

- Only `-rp` maps cleanly onto it: `-p`'s semantics (capture-group
  joining, `rygex_parser` split-int handling) and `-g`'s
  generator/count shape would each need a parallel Rust
  re-implementation, risking drift from the Python engines.
- `-g`'s `FileRegexGen` holds a `'static` transmute of the mmap
  (see `// SAFETY` concerns in `src/lib.rs`); generalising it to
  many files at once touches `unsafe` code for no user-visible gain.
- New dependency + stub/docs churn in `rygex_ext.pyi`/`RustREADME.md`
  for a feature A delivers in pure Python.

Revisit only if profiling shows discovery (not searching) is the
bottleneck — unlikely, since the tree walk is one `stat` per entry
while searching is the expensive part.

### C. Hybrid (defer)

Python discovery + a new Rust `*_in_dir` only for `-rp`. Same
benefits as A, plus one Rust function. Premature: B's cost without
B's completeness. Do A first; if `-rp` on huge trees proves
walk-bound, extract the Rust walk then.

## Recommended design (Option A, v1)

### CLI

- `-R DIR` / `--recursive DIR` (not `-r`: `--rev`). `DIR` is a required
  directory argument, validated with `is_dir()`. `-f/--file` remains the
  single-file source and cannot be combined with `-R`.
  `rygex -rp '\w+@\w+' -R .`
- `--exclude GLOB` (repeatable). This is a shell-style `fnmatch` glob,
  not a regex, applied to each component of the path relative to the
  `-R` root, including directory names. For example, `--exclude '*.pyc'`
  excludes matching filenames, and `--exclude '.git'` prunes any `.git`
  directory. Patterns are matched per component, not against the whole
  relative path. Dotfiles have no special handling: hidden files and
  directories, including `.git`, are included unless an explicit exclude
  matches them. Symlinked directories are not followed
  (`followlinks=False`).
- `--max-depth N` (optional, v1.1): limit descent from the root.
- Non-goals for v1: `-s/-e`, `-F` (fixed-string), piped stdin,
  multiple roots, `--include`, `.gitignore` support, `-n`
  line numbers (see below).

### File filtering (shared by all three engines)

- Skip empty files (size 0) — avoids the mmap crash above.
- Skip binary files: NUL byte in the first 8192 bytes (grep's
  heuristic). One warning-free silent skip, matching grep's
  default behaviour of not searching binary files here; `-g`'s
  strict UTF-8 decode makes this load-bearing, not cosmetic.
- Skip unreadable files with a stderr warning, continue with the
  rest; exit status stays as today (`No Pattern Found` / exit 0
  when nothing matches anywhere).

### Output

- `-p` / `-rp`: each result prefixed `relative/path:` (path
  relative to the `-R` root, like `grep -rn` without `-n`).
  Post-processing (unique/sort/counts/total/lines) applies once
  to the combined, prefixed list.
- `-g`: global `Counter` → existing `format_counts()`; no prefix.
- Line numbers are **deferred**: none of the three engines return
  them today (`find_joined_matches_in_file` and `mmap_reader`
  discard position). Adding `-n` means threading line numbers
  through `mmap_reader` and the Rust `find_joined_matches_*`
  functions — a separate task, not part of the recursive loop.

### `-m` semantics in recursive mode

- `-m N`: N worker processes, one file per task, sequential engine
  per file. `-p -m` must **not** call `multi_cpu()` (nested pools);
  `-rp -m` must use the non-parallel `find_joined_matches_in_file`.
  A single huge file in a tree is searched slower than `-f file -m`
  would — acceptable; document it. Reconsider intra-file `-m`
  only if a benchmark shows it matters.

## Implementation phases

1. **Discovery + validation** (`pi/recursive-walk`): `PythonArgs`
   gains `recursive: Path | None`, `exclude: tuple[str, ...]` (and
   `max_depth` if taken); `args.py` adds `-R/--recursive DIR` with a
   required directory value, plus `--exclude`; `sense_check` validates
   `args.recursive.is_dir()` when supplied and `args.file.is_file()` for
   single-file mode, rejects `-R` with `-f` or stdin, and rejects `-R`
   with `-s`/`-F` in v1. `rygex/recursive.py`: `iter_files(root, excludes,
   max_depth)`, using `args.recursive` as the root, with the filtering
   above; unit tests on a `tmp_path` tree (nested dirs, dotfiles/`.git`,
   symlink, empty, binary, excluded glob).
2. **Engines, sequential** (`pi/recursive-engines`): dispatch in
   `main_seq()` — when `args.recursive`, loop `iter_files` and
   aggregate per engine as above (`-g` early-return path merged
   into one `Counter`). Tests: differential against running the
   single-file mode per file and concatenating (with prefixes).
3. **Parallel** (`pi/recursive-multi`): file-level
   `ProcessPoolExecutor` in `recursive.py`, order-preserving
   collection, `-m` tests at `n=1,2` mirroring `multi_cpu` tests.
4. **Docs**: README usage + roadmap tick, `RustREADME.md` only if
   any Rust surface changes (none expected in A).

## Decisions (confirmed)

1. Use `-R <dir>` with a required directory argument; `-f` remains
   single-file and cannot be combined with `-R`. No separate `-d` flag
   in v1.
2. `-g` uses one global `Counter` across the tree and prints counts
   without path prefixes.
3. `--exclude` uses shell-style `fnmatch` globs against each path
   component relative to the root, including directory components.
4. Dotfiles receive no special treatment; there is no implicit `.git`
   or hidden-file exclusion. Explicit `--exclude` patterns can still
   exclude them.

## `-g` follow-up (separate from recursive v1)

Review and characterise the existing `-g` path before building on it.
It is lazy and avoids materialising every match, but it is a count-only
path with different capture-group and output semantics from `-p`/`-rp`.
Inspection also reveals edge cases around pattern-only index selection,
zero-length matches, strict UTF-8, and option handling. Do not silently
change those semantics as part of the recursive change. Reuse the current
engine for v1; consider a shared streaming engine only as a separate
refactor if broader memory or capability improvements are wanted.
