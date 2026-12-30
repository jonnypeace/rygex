#!/bin/bash
# Set up a fine-grained PAT for this repo in the LXD container.
#
# The token is entered interactively and never printed, logged, or
# stored in the repo. It goes only to ~/.git-credentials (mode 600),
# which git's credential helper uses for https://github.com.
#
# Create the token first (GitHub web UI, authenticated as yourself):
#   Settings -> Developer settings -> Personal access tokens
#     -> Fine-grained tokens -> Generate new token
#   Resource owner: jonnypeace, Repository access: ONLY rygex
#   Permissions: Contents = Read and write. Nothing else.
#   (No admin, no workflows, no pull-requests needed for pi/* pushes.)
#   Expiration: 30-90 days, then rotate.
#
# Then run this script from the repo root in the container and paste
# the token when prompted. Do NOT paste the token into Pi chat.
set -euo pipefail

if [[ ! -f .git/config ]]; then
    echo "Run from the repo root." >&2
    exit 1
fi

printf 'Paste the fine-grained PAT (github_pat_...), then Enter: '
read -rs token
echo
case "$token" in
    github_pat_*) ;;
    *) echo "That doesn't look like a fine-grained PAT (expected github_pat_...)." >&2; exit 1 ;;
esac

# Verify against the API first: ls-remote succeeds anonymously on
# public repos, so it proves nothing about the token.
code="$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $token" https://api.github.com/repos/jonnypeace/rygex)"
if [[ "$code" != 200 ]]; then
    echo "Verification failed: API returned HTTP $code for this token." >&2
    unset token
    exit 1
fi

# Store only in the user's credential store, never in the repo.
# GitHub tokens go in the password slot, with x-access-token as the
# username; a bare https://TOKEN@github.com sends an empty password
# and git push fails with "could not read Username".
printf 'https://x-access-token:%s@github.com\n' "$token" > "$HOME/.git-credentials"
chmod 600 "$HOME/.git-credentials"
unset token

git config --local credential.helper store
git remote set-url origin https://github.com/jonnypeace/rygex.git

echo "OK: PAT stored in ~/.git-credentials (mode 600) and origin is HTTPS."
echo "Next: remove the deploy key from the repo (Settings -> Deploy keys)"
echo "      and delete ~/.ssh/id_ed25519* in the container, so the"
echo "      protection-bypassing key is gone. Branch protection now"
echo "      applies to this token, as it acts as a user."
