# Plan 4 — Performance testing (corrected)

Goal: a benchmark that can be run from this checkout, proves every
number means the same thing, and reports one honest metric (wall time)
plus clearly-labelled extras. **Planning only.** This replaces the
deleted `pi/performance-testing` / `pi/all-matches` branches, which
assumed semantics that were never agreed.

Branch: `pi/plan-performance-testing` (from `dev`).

## The one rule everything hangs on: line vs all matches

There are two different things a regex search can return, and they
must never be conflated:

- **Line approach (default, and the intent):** first match per line.
  One hit per line. This is what firewall monitoring cares about.
- **All matches:** every match on a line, one result per match.

Today the engines disagree silently: `-p` sequential returns all
matches (`finditer`), `-p -m` returns first-only (`grouped_iter`),
`-rp` returns all (`captures_iter`), `-g` is all-matches by design,
and `-t` counts matches, not lines. No flag distinguishes them.

**Decision required before any implementation:** add an explicit
`-a/--all-matches` flag (default: first match per line) for `-p` and
`-rp`; `-g` stays all-matches (counting is its purpose); `-t` stays a
match total. Until that flag exists, the bench oracle must be
first-match-per-line and all-match engines are expected to fail
verification on multi-match patterns — that is a finding, not a bug
in the bench.

## What the old benchmark got right, and wrong

`performance_script.py` (restored on `dev`) lined up because its
patterns were field-anchored (`DST=…`, `SRC=…SPT=…`, one specific IP
prefix) — at most one match per line, so line counts, match counts,
and Perl's `/ 2` / `/ 3` all coincided. It is **not** evidence that
`grep -coP` (lines) and `rygex -t` (matches) are interchangeable.
Its other flaws: no correctness check, one run in fixed order,
`shell=True` with full-output buffering, a `free -k` system-wide
memory poller, `RUSAGE_CHILDREN` for process pools, and pipelines
hiding upstream failures.

## Principles

1. **Prove it, then time it.** Verify against an independent Python
   `re` oracle (first match per line) before timing. A case that
   fails verification is skipped, never ranked.
2. **No Python post-processing of grep/ripgrep output, ever.** If a
   tool cannot produce the same output natively, it is excluded from
   that benchmark — not given a harness advantage. Grep appears only
   where it can produce the output itself: `grep -Po | sort | uniq -c`
   (whole match is the single group) and `grep -c` (line totals).
   `rg` selects groups natively with `-r`, so it stays.
3. **Wall time is the ranking metric.** Memory is peak summed RSS of
   the whole process group, polled during timed runs — for every
   adapter, parallel or not. CPU is reported only when cleanly
   measurable, otherwise `n/a`.
4. **No shell, ever.** Argument lists only; pipelines chained in
   Python with every stage's exit status checked. Timed stdout goes
   to a real temp file, never `DEVNULL` (GNU grep short-circuits
   there and returns instantly).
5. **Missing things are skipped loudly**, never crashed on or ranked.

## Case matrix (line approach)

| Family | Patterns | Stresses |
|---|---|---|
| grouped | 1 IP group (several matches/line) | first-match vs all-match divergence |
| grouped | 2 groups `SRC=….*DST=…` | greedy spanning |
| grouped | 3 groups, lazy `.*?Invalid.*?from` | lazy backtracking |
| grouped | `Accepted password …` | sparse hits |
| grouped | `ZZZQQQ` | pure scan cost, empty results |
| counts | same patterns, pre-aggregated | `rygex -Sc`, `perl_counter.pl`, `rg -r \| sort \| uniq -c`, `grep -Po \| sort \| uniq -c` |
| total | 1 IP group, one integer | **line** totals: `grep -c`, `rg -c` |
| fixed | `SRC=`, `LEN 100` | fixed-string scan |

Every section of the report shows the pattern, selected groups, kind,
expected count, and an output-samples table (first 3 lines of each
adapter's verification run + full line count) so the human can judge
fairness before trusting the timing.

## Fixtures

- Deterministic, seeded generator (`make_big_file.py` rewritten:
  `--seed/--size/--out`, plain `.log`). Sizes: 10 MiB smoke,
  100 MiB dev, 1 GiB / 10 GiB manual only. Record size + sha256.
- `ufw.test1`: extract from `ufw.test1.tar.xz` as a documented step;
  never assume present.

## Implementation phases

1. **`-a/--all-matches` flag** (separate branch, after this plan is
   approved): first-match default for `-p` (sequential + `-m`) and
   `-rp` (Rust, sequential + parallel); `-g` and `-t` unchanged.
   Tests: first vs all on a two-match line, `-m` parity.
2. **Harness** (`scripts/bench.py`): executable resolution, verify-
   then-time (1 warm-up + 3 shuffled reps, median/min/max), timeouts,
   process-group peak RSS in MiB, Markdown + JSON output. Unit tests
   with a fake executable; no large files.
3. **Tier 0** (rygex only): `-p`, `-rp`, `-g`, `-F`, with/without
   `-m` at `--threads N`, plus `-a` variants verified against an
   all-matches oracle.
4. **Tier 1** (opt-in, never CI): `rg`, `grep` (native only, as
   above), single-process Perl, `perl_counter.pl` at `--threads N`.
5. **Cleanup/docs**: retire `performance_script.py` (keep
   `performance_results*.txt` history), document in
   `docs/performance.md`. Never run 10 GiB in CI.

## Decisions to confirm

1. Default = first match per line for `-p`/`-rp`, `-a` opts into
   all-matches? (Recommended: yes.)
2. `-g` stays all-matches, `-t` stays a match total?
   (Recommended: yes.)
3. Grep excluded from any case it cannot do natively?
   (Recommended: yes — no harness extraction, ever.)
4. Flag name `-a/--all-matches`? (Recommended: yes.)
