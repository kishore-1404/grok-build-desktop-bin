#!/usr/bin/env bash
set -euo pipefail

candidate=${1:?Provide the directory containing the authenticated recipe}
repo=${GITHUB_REPOSITORY:?}
current=${GITHUB_SHA:?}
files=(PKGBUILD .SRCINFO provenance/InRelease provenance/Packages.gz)

for file in "${files[@]}"; do
    [[ -f $candidate/$file && ! -L $candidate/$file ]]
done
version=$(sed -nE 's/^pkgver=([0-9]+\.[0-9]+\.[0-9]+)$/\1/p' "$candidate/PKGBUILD")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
if [[ $version == "$(sed -n 's/^pkgver=//p' PKGBUILD)" ]]; then
    echo "An upstream update must change pkgver" >&2
    exit 1
fi
branch="automation/grok-$version"
head_ref="refs/heads/$branch"
title="chore: update Grok Build to $version"

# A changed base must be authenticated again before creating a new proposal.
[[ $(git rev-parse HEAD) == "$current" ]]
[[ $(gh api "repos/$repo/git/ref/heads/main" --jq '.object.sha') == "$current" ]]
owner=${repo%%/*}
pulls=$(gh api --method GET "repos/$repo/pulls" -f state=all -f base=main -f head="$owner:$branch")
[[ $(jq 'length' <<< "$pulls") -le 1 ]]
if [[ $(jq -r '.[0].state // empty' <<< "$pulls") == closed ]]; then
    echo "A previous pull request already records Grok Build $version."
    exit
fi

remote=$(git ls-remote --heads origin "$head_ref")
if [[ -n $remote ]]; then
    # Recover a push interrupted before PR creation without overwriting the existing branch.
    git fetch --no-tags origin "$head_ref"
    head=$(git rev-parse FETCH_HEAD)
    # APT can refresh other channels' index entries while keeping the stable release.
    # Keep the original proof and let the read-only Verify workflow check its signature.
    for file in PKGBUILD .SRCINFO; do
        git show "$head:$file" | cmp - "$candidate/$file"
    done
    git diff --quiet "$head^" "$head" -- . \
        ':(exclude)PKGBUILD' ':(exclude).SRCINFO' ':(exclude)provenance/InRelease' \
        ':(exclude)provenance/Packages.gz'
    git fetch --no-tags origin refs/heads/main
    git merge-base --is-ancestor "$head^" FETCH_HEAD
else
    for file in "${files[@]}"; do
        install -m 644 -- "$candidate/$file" "$file"
    done
    git add -- "${files[@]}"
    git -c user.name='github-actions[bot]' \
        -c user.email='41898282+github-actions[bot]@users.noreply.github.com' commit -m "$title"
    head=$(git rev-parse HEAD)
    git -c credential.helper= -c 'credential.helper=!gh auth git-credential' push origin "HEAD:$head_ref"
fi

if [[ $(jq 'length' <<< "$pulls") -eq 0 ]]; then
    body=$(mktemp)
    trap 'rm -f "$body"' EXIT
    cat > "$body" <<'BODY'
The stable APT metadata signature and package index hash were verified.
The candidate DEB matched the signed SHA-256 and size.

Review the Arch verification run for installation, sandboxed X11 and Wayland, upgrade,
removal and package lint results. Maintainer review is required before publication.
BODY
    gh pr create --repo "$repo" --base main --head "$branch" --title "$title" --body-file "$body"
else
    jq -r '.[0].html_url' <<< "$pulls"
fi

# GitHub can hold PR-triggered runs from GITHUB_TOKEN behind workflow approval.
# Dispatch the read-only verification workflow directly on the exact bot branch.
runs=$(gh api --method GET "repos/$repo/actions/workflows/verify.yml/runs" \
    -f head_sha="$head" -f event=workflow_dispatch --jq '.total_count')
if [[ $runs == 0 ]]; then
    gh workflow run verify.yml --repo "$repo" --ref "$branch"
fi
