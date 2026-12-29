#!/usr/bin/env bash
# Passes if one of the pull requests that are merged here (since commit $1), or that of this commit itself, has the label "performance reviewed", set after its last commit.
set -euo pipefail
repo=${GITHUB_REPOSITORY:?}
label="performance reviewed"
merged=$(git log --first-parent --format=%s "$1..HEAD" | grep -oE '#[0-9]+' | tr -d '#' || true)
own=$(gh api "repos/$repo/commits/$(git rev-parse HEAD)/pulls" --jq '.[] | select(.state == "open") | .number')  # tests that were started by hand
for n in $(printf '%s\n' $merged $own | sort -un); do
  head=$(gh api "repos/$repo/pulls/$n" --jq .head.sha 2>/dev/null) || continue  # the number of an issue
  committed=$(gh api "repos/$repo/commits/$head" --jq .commit.committer.date)
  now=$(gh api "repos/$repo/issues/$n/labels" --jq ".[] | select(.name == \"$label\") | .name")
  set_at=$(gh api --paginate "repos/$repo/issues/$n/events?per_page=100" \
    --jq ".[] | select(.event == \"labeled\" and .label.name == \"$label\") | .created_at + \" \" + .actor.login" | sort | tail -n 1)
  if [[ -n "$now" && "${set_at%% *}" > "$committed" ]]; then
    echo "Pull request #$n: reviewed by ${set_at#* }, ${set_at%% *}."
    exit 0
  fi
  echo "Pull request #$n: the label \"$label\" is not set, or was set before its last commit ($committed)."
done
echo "::error::pyRIS got much slower (see the table in the summary of this run). A person has to look at it and either have it changed," \
  "or set the label \"$label\" on the pull request and start the tests again."
exit 1
