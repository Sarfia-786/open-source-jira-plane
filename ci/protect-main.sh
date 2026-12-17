#!/usr/bin/env bash
# Fail closed. Never replace existing rulesets, bypasses or protection settings.
set -euo pipefail
repo="Sarfia-786/open-source-jira-plane"
api="repos/$repo/rulesets"
gh auth status --hostname github.com
gh api "repos/$repo" --jq '.permissions.admin' | grep -qx true
id=$(gh api "$api" --paginate --jq '.[] | select(.name == "Plane main verification") | .id')
if [[ -z "$id" ]]; then
  id=$(gh api --method POST "$api" --input ci/main-rules.json --jq .id)
fi
gh api "$api/$id" | jq -e --slurpfile want ci/main-rules.json '
  .enforcement=="active" and .target=="branch" and .bypass_actors==[] and
  .conditions.ref_name==$want[0].conditions.ref_name and
  (.rules | contains($want[0].rules))'
gh api "repos/$repo/rules/branches/main" | jq -e --argjson id "$id" '
  [ .[] | select(.ruleset_id==$id) | .type ] | contains(["required_status_checks","pull_request","deletion","non_fast_forward"])'
