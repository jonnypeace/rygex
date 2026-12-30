# Plan 2 — UV manages the project, and releases

Goal: UV takes over local development, locking, and publishing, while
keeping **Windows + Linux wheels** and the existing tag-based release
flow. No code action yet — this is the agreed plan to implement as
`pi/` tasks.

Decisions already made (2026-12-30):

- **Publish step: Option 0** (keep `pypa/gh-action-pypi-publish`)
  — decided 2026-12-30. UV-only publishing may be revisited on a
  rainy day, but CI/CD handles it for now.
- **UV only** — the pip `dev` extra and `requirements.txt` are
  dropped; no requirements file for now.
- **Version source of truth: `Cargo.toml`** — maturin reads it
  dynamically (`dynamic = ["version"]`); `--version` uses
  `importlib.metadata` with a `Cargo.toml` fallback. `rygex/version.py`
  deleted.
- **`python-packages = ["rygex"]`** in `[tool.maturin]` is
  required: without it, editable installs (`uv sync` /
  `maturin develop`) install only `rygex_ext`, not the `rygex/`
  package.

1. **Windows + Linux wheels are required** — so a UV-only build
   (Linux-only) is not acceptable.
2. **Keep publishing sdist** (see "What is an sdist?" below).
3. **`latest` tag = GitHub Release only, no PyPI** — keep as-is.
   Yes: the `latest` release still gets the `.tar.gz` (and wheels)
   as GitHub Release assets; they just aren't uploaded to PyPI.
4. **PyPI is already set up** via trusted publishing (see below).

---

## 2.1 `pyproject.toml`

- Keep `[build-system]` on **maturin** — UV drives it; it does not
  replace it.
- Move `pytest` from `[project.optional-dependencies]` to
  `[dependency-groups] dev = ["pytest"]` (UV's native mechanism).
  Keep the pip extra as a compatibility shim, or drop it — decide at
  implementation time.
- Pin `maturin` in `requires` (currently `>=0.13`; `requirements.txt`
  already pins 1.8.6 — reconcile to one floor).
- Add `[tool.pytest.ini_options] testpaths = ["tests"]`.
- **Version source of truth:** currently duplicated in
  `pyproject.toml`, `Cargo.toml`, and `rygex/version.py` (all
  `0.1.15`). Recommend making `Cargo.toml` the source and using
  maturin's dynamic version, or a bump script that edits all three.
  *Decision needed at implementation time.*
- Delete `Pipfile`, `Pipfile.lock`, and `requirements.txt` once
  `uv sync` is verified.

## 2.2 `uv.lock`

- Current `uv.lock` is only 78 lines and locks **just the dev
  `pytest` group** — it was generated incidentally and contains no
  build tooling.
- Regenerate properly: `uv lock` after the pyproject changes,
  commit it, and use `uv sync --locked` in CI/local dev.
- Verify `uv sync --group dev` builds the editable install through
  the maturin backend, so `uv run pytest tests/ -q` works without a
  separate `maturin develop` step. Only then delete the old flow.
- Document the new dev loop in `README.md` / `RustREADME.md`:
  `uv sync --group dev && uv run pytest tests/ -q`.

---

## 2.3 Releases

### What is an sdist?

An **sdist** is a *source distribution*: a `.tar.gz` containing the
project's source (Python package, `src/lib.rs`, `pyproject.toml`,
`Cargo.toml`, …) — **not** a compiled extension. When someone
installs from an sdist, their machine compiles the Rust extension
with maturin/Rust at install time. It is the fallback for platforms
with no prebuilt wheel (e.g. macOS, unusual Python versions), and
PyPI requires it as the canonical source record. Keeping it costs
nothing and preserves that fallback.

### How PyPI publishing works today (recovered from the workflow)

`.github/workflows/build.yaml` is triggered by tags `v*` and
`latest`:

1. **build** — `cibuildwheel` builds cp312–314 wheels for Linux
   (manylinux image `ghcr.io/jonnypeace/manylinux_rust:latest`) and
   Windows.
2. **build_sdist** — `pipx run build --sdist` produces the `.tar.gz`.
3. **release** — creates a GitHub Release attaching all wheels +
   the `.tar.gz` (this is where `latest` gets its tarball).
4. **publish** — skipped when the tag is `latest`; otherwise uploads
   the artifacts to PyPI via `pypa/gh-action-pypi-publish`.

PyPI access is **trusted publishing (OIDC)**, not a stored password:

- The workflow sets `permissions: id-token: write`, and the publish
  job runs in the GitHub **environment `owner-env`**.
- On PyPI, the project must have a *trusted publisher* configured
  for: owner `jonnypeace`, repo `rygex`, workflow `build.yaml`,
  environment `owner-env`. GitHub Actions mints a short-lived OIDC
  token; PyPI verifies it matches that configuration and accepts
  the upload. No token secret lives in the repo.
- **To verify it's still set:** PyPI → project `rygex` → *Manage →
  Publishing* → Trusted Publishers. If it's missing, re-add it with
  the values above — no code change needed.

### Publish step: DEFERRED — review at execution time

**Decision (2026-12-30): do not switch to `uv publish` now.**
The current `pypa/gh-action-pypi-publish` step works, and swapping
it for marginal gain risks breaking the one step that matters on
release day. This must be **reviewed again at the time this plan
is executed**, not decided in advance.

At execution time, revisit:

- **Keep cibuildwheel** for the wheel matrix (Windows + manylinux,
  cp312–314) — this is the part UV cannot do alone, regardless of
  the publish decision.
- **Option A (hybrid):** replace only the publish step with
  `uv publish` (`--trusted-publishing automatic`, the default in
  GitHub Actions). UV supports the same OIDC trusted publishing,
  so the existing PyPI trusted-publisher configuration should
  carry over unchanged (same workflow file, same `owner-env`
  environment). Only adopt if tested on a throwaway tag first.
- **Option 0 (status quo):** keep `pypa/gh-action-pypi-publish`.
  Battle-tested, handles retries/attestations, and the `latest`
  skip logic already works.
- Keep the `latest` → skip-PyPI behaviour either way, and the
  sdist build (switch `pipx run build --sdist` to `uv build
  --sdist` as part of the same change).
- `uv publish` would upload `dist/*` (wheels + sdist), replacing
  `pypa/gh-action-pypi-publish`.

Rejected alternatives:

- **B. UV only** — `uv build` on the runner loses Windows wheels
  and manylinux guarantees (Linux-only distribution).
- **C. `maturin-action`** — similar matrix to cibuildwheel, but a
  second tool to learn for no clear gain.

## 2.4 Lint / type-check: ruff + ty (added 2026-12-30)

Add to the `dev` dependency group, replacing the old `mypy` in the
`Pipfile`:

```toml
[dependency-groups]
dev = ["pytest", "ruff", "ty"]
```

### Baseline measured on `re-to-rust` (before any tidy-up)

- **ruff:** 61 errors, 45 auto-fixable. Mostly mechanical:
  `UP045`/`UP006`/`UP007` (PEP 604/585 annotations — safe on
  Python ≥3.12), `I001` unsorted imports, `UP035` deprecated
  imports, plus a handful of `SIM`/`F401` clean-ups.
- **ruff format:** 14 of 15 files would be reformatted — treat
  formatting as a separate, one-off commit, not mixed with fixes.
- **ty:** 9 diagnostics, several real: the `multi_cpu` union
  `worker_fn`/`tasks` (`tuple[int, int] | list[str]`) passed to
  `Executor.submit`, `getsize(file_path)` with `file_path=None`,
  `finditer` argument types, and an `Iterable[str] = None` default.
  These need proper signatures, not suppression.

### Tidy-up order (phased, one `pi/` task each)

1. **Config first:** `[tool.ruff]` (line-length, selected rule
   sets — start with defaults + `I`, `UP`, `F`, `SIM`; do not
   enable `ALL` at once) and `[tool.ty]` in `pyproject.toml`.
2. **Safe autofix:** `uv run ruff check --fix` then `ruff format`
   (separate commits), verify the 98 tests still pass.
3. **Manual ruff fixes:** remaining ~16 non-auto-fixable items
   (SIM117 nested `with`, SIM115 file handling, etc.), one file
   at a time.
4. **ty fixes:** fix the 9 diagnostics properly — mostly
   `multi_cpu` needs a typed union or split into two executor
   paths; do not silence with `type: ignore` without a reason.
5. **Code tidy (judgement, not tooling):** dead code (`legacy.py`
   is still live — check before touching), duplicated helpers,
   stale comments (e.g. `multi_cpu`'s "worker processes" wording
   now that it uses `ThreadPoolExecutor` — see Plan 1.2), and
   type hints where `ty` is silent but the code is unclear.
6. **Gate:** `uv run ruff check && uv run ty check && uv run pytest`
   must pass before the tidy-up merges. Consider a CI job once
   the workflow is migrated (see 2.3).

### Implementation steps (when approved)

1. Verify the PyPI trusted publisher entry (above); re-add if
   missing.
2. `pi/` branch: **first review the publish-step decision above**
   (Option A vs Option 0). Switch sdist build to `uv build
   --sdist`; keep `latest` skip either way.
3. If Option A is chosen: test on a throwaway tag
   (`v0.1.15-test` or a `latest` run first — `latest` exercises
   build + GitHub Release without touching PyPI).
4. Only then cut a real `v*` release.
