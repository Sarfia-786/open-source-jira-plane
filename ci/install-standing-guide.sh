#!/usr/bin/env bash
set -euo pipefail

REPO="${1:-Sarfia-786/open-source-jira-plane}"
GUIDE_FILE="$(dirname "$0")/standing-guide-issue.md"

if ! command -v gh >/dev/null 2>&1; then
  echo "GitHub CLI (gh) is required. Run: gh auth login" >&2
  exit 1
fi

echo "Syncing standing governance guide to ${REPO} Issue #92..."
gh issue edit 92 --repo "${REPO}" --body-file "${GUIDE_FILE}"
echo "Standing governance guide updated on ${REPO}#92."
