# AGENTS.md — instructions for Pi (and other agents) in this repo

## Branching / git rules (hard rules)

- Work ONLY on a branch named `pi/<task>` (e.g. `pi/fix-finditer`, `pi/bytes-sub`).
  Create it with `git checkout -b pi/<task>` before making changes.
- NEVER commit directly to `main`, `dev`, `re-to-rust`, or any other
  pre-existing branch. NEVER check out, reset, or rebase those branches.
- Push ONLY your `pi/*` branch (`git push -u origin pi/<task>`).
  NEVER push to `main`, `dev`, `re-to-rust`, or any other pre-existing
  branch — those are protected and only merged by the human via PR.
  NEVER run `git push --force`, `git reset --hard`, `git checkout -- .`,
  or `git clean`. NEVER modify remotes or credentials.
- Committing locally on your `pi/*` branch is allowed and preferred:
  small, well-described commits, so the human can review commit-by-commit.
- NEVER use `--no-verify` or bypass git hooks.
- When finished: stop, run the tests, push your `pi/*` branch, and
  report the branch name and `git log --oneline <base>..HEAD` /
  `git diff --stat <base>...HEAD`. The human reviews in VSCode on
  the host, opens a PR, and merges into `main`/`dev` — you do not
  merge. (The bundle in `scripts/export-pi-branch.sh` is only a
  fallback for local-only work.)

## Auth (container)

- GitHub access uses a fine-grained PAT stored in `~/.git-credentials`
  (set up by `scripts/setup-pat.sh`), scoped to this repo only, with
  `Contents: read/write`. The remote is HTTPS, `credential.helper=store`,
  and the credential uses the `x-access-token:<token>` form (a bare
  `https://<token>@github.com` sends an empty password and push fails).
  Branch protection on `main`/`dev` applies to this token, as it acts
  as a user. Verified: a `pi/*` push succeeds; the token is never
  pasted into chat or written into the repo.
- Do NOT use the deploy key: deploy keys bypass branch protection
  (verified by a test push to `dev`). The deploy key was removed and
  SSH now returns `Permission denied (publickey)` — that is expected.
  If a deploy key is re-added, remove it again.

## Build & test

```bash
maturin develop --release   # build the Rust extension (PyO3)
python -m pytest tests/ -q  # full suite; all 98 tests must pass
```

Do not claim a change works unless the tests actually ran and passed.

## Rust (`src/lib.rs`)

- Prefer the safe APIs. Touching `unsafe` (lifetime transmutes, raw
  pointers, `SyncBytePtr`, `from_raw_parts`) requires explaining the
  invariant being relied on, in a `// SAFETY:` comment, before changing it.
- Keep the public Python API in `rygex_ext.pyi` and the docs in
  `RustREADME.md` in sync with any API change.
- When in doubt about `re` semantics, write a differential test against
  Python's stdlib `re` first, then make it pass.

## General

- Small, reviewable steps. One task per branch and per session.
- If a requirement is ambiguous, ask — don't guess at regex semantics.
