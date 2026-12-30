#!/bin/bash
# Export the current pi/* branch from the LXD container as a git bundle,
# for review on the host in VSCode. Run inside the container, from the
# repo root, on the pi/* branch you want to export.
#
# Usage: ./scripts/export-pi-branch.sh [base-branch]
#   base-branch defaults to main. Pass the branch you branched from
#   (e.g. re-to-rust) so the bundle only contains your new commits.
#
# On the host afterwards:
#   lxc file pull pi-ai:/tmp/<repo>-<branch>.bundle ~/
#   cd ~/git/<repo> && git fetch ~/pi-*.bundle '<branch>:refs/heads/<branch>'
#   git switch '<branch>'   # open in VSCode, compare against the base
set -euo pipefail

base="${1:-main}"
branch="$(git branch --show-current)"

if [[ ! "$branch" == pi/* ]]; then
    echo "Refusing: current branch '$branch' is not a pi/* branch." >&2
    echo "Switch to a pi/<task> branch first (see AGENTS.md)." >&2
    exit 1
fi

if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    echo "Working tree has uncommitted changes to tracked files." >&2
    echo "Commit your pi/* work first: git add -A && git commit -m '...'" >&2
    exit 1
fi

repo="$(basename "$PWD")"
safe_branch="${branch//\//-}"
out="/tmp/${repo}-${safe_branch}.bundle"

# Bundle only the commits on this branch since it diverged from base,
# so the host can fetch it without needing the container's history.
git bundle create "$out" "$branch" "^$base"

echo "Exported: $out"
echo "Commits since $base:"
git log --oneline "$base".."$branch"
echo
echo "Next (on the host):"
echo "  lxc file pull pi-ai:$out ~/$(basename "$out")"
echo "  cd ~/git/$repo && git fetch ~/$(basename "$out") '$branch:refs/heads/$branch'"
echo "  git switch '$branch'   # review in VSCode against $base"
