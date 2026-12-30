# Plan 1 — Tidy up `re-to-rust` for merge

Goal: make `re-to-rust` mergeable into `dev` (via PR), then `dev` → `main`
once the differential tests are in. No code action yet — this is the
agreed plan to implement as `pi/` tasks.

Current state (verified): builds cleanly, all 98 tests pass, base is
conflict-free (both `main` and `re-to-rust` descend from `64dffb0`),
but the merge will not be a fast-forward (`main` is a merge commit).

---

## 1.1 Under-tested `str` `re` API

**New file:** `tests/test_re_compat.py` — differential tests: every case
runs against both stdlib `re` and `rygex_ext`, comparing results (not
just asserting one side's expected value).

- **Helper:** `assert_equiv(fn_re, fn_rx, *args)` plus a normaliser for
  the one intentional difference — a failed search returns a falsy
  null `PyMatch` instead of `None` (assert `not m` /
  `m.span() == (-1, -1)`, never `m is None`).
- **Per method:**
  - `match` / `fullmatch`: anchoring at `pos`, `endpos`, no-match,
    partial-match rejection for `fullmatch`.
  - `findall`: 0 groups → `list[str]`, 1 group → `list[str|None]`,
    N groups → tuples; `pos`/`endpos`.
  - `sub` / `subn`: `\1`, `\g<name>`, `\g<1>`, `\\`, `count`,
    callable `repl`, unmatched groups → empty; `subn` count.
  - `split`: captured groups interleaved, `maxsplit`, empty-match
    edge cases.
  - `groupdict` / `groups` / `group(*args)`: named groups, `default=`,
    unmatched → `None`, negative indexing, `m[0]`/`m["name"]`,
    `lastindex`/`lastgroup`.
  - `pos`/`endpos`: including a `pos` landing mid-UTF-8-character
    (tests `snap_to_char_boundary`).
  - Flags: `I`/`M`/`S` individually and combined, plus inline `(?i)`
    merging.
- **Explicit non-goals, tested as errors:** lookahead/lookbehind/
  backreferences → `ValueError` (Rust `regex` crate limitation);
  `X`/`A` flags silently ignored.
- **Both entry points:** `PyPattern` methods *and* module-level
  `search_re`/`findall_re`/`sub_re`/`split_re`/etc., so the `*_re`
  wrappers can't rot.
- Keep the existing 98 tests untouched; target ~40–60 new cases.

## 1.2 `ThreadPoolExecutor` vs `ProcessPoolExecutor`

### Finding (checked, not assumed)

- The container's Python is **3.14.4 with the GIL enabled**
  (`sys._is_gil_enabled() == True`); no free-threaded `3.14t` build
  is installed.
- `src/lib.rs` has **no `allow_threads`/`detach`** — every regex call
  holds the GIL, so threads serialise on the GIL and lose to
  processes for this CPU work.
- `multi_cpu`'s mmap path also relies on per-worker
  `initializer`/`_mm` globals, which are process semantics in spirit.

### Plan

1. Revert both `multi_cpu` (`rygex/python_regex.py`) and
   `parallel_bytewise_count` (`rygex/parallel.py`) to
   `ProcessPoolExecutor`.
2. Add a small benchmark (`scripts/bench_executor.py` or reuse
   `performance_script.py`) comparing thread vs process on
   `ufw.test1` at `n = 1, 2, 4, 8` on the GIL build — expect
   processes to win.
3. **Free-threaded follow-up (optional, gated):**
   `uv python install cpython-3.14t`, build the extension against it
   (PyO3 0.28 free-threaded support needs verification), re-run the
   benchmark. Only if threads ≥ processes on `3.14t` would the
   executor become conditional on `not sys._is_gil_enabled()`.
4. Keep the existing `multi_cpu` tests (they pass under either
   executor, `n_cores=1` and `2`).

---

## Pre-merge checklist

- [ ] Commit the uncommitted `AGENTS.md` + `scripts/` (part of the
      workflow now).
- [ ] 1.1 differential tests in.
- [ ] 1.2 executor decision recorded from the benchmark.
- [ ] Decide on noise: `performance_results.txt` (471 lines of
      benchmark output), `.vscode/launch.json`, and
      `performance_script.py` hardcoding `~/git/...` paths.
- [ ] Version is still `0.1.15` everywhere — fine for a dev merge;
      bump if this becomes a release.
- [ ] Merge `re-to-rust` → `dev` via PR; `dev` → `main` only once
      the differential tests are in. (Note: `dev`'s history now
      includes the lockdown-test commit and its revert; content is
      restored, but the two commits are there.)
