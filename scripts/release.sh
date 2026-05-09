#!/usr/bin/env bash
# aethon/infra/ci-templates/scripts/release.sh
#
# Universal release script — single interface for all aethon repo types.
# Single source of truth: every repo calls this script. No repo has its own release logic.
#
# Usage (run from any aethon repo root):
#   ./scripts/release.sh [major|minor|patch] [--yes]
#
# The script auto-detects the repo type from what files are present:
#   Python service  — pyproject.toml exists → bumps [project].version
#   Infra / docs    — VERSION file only     → bumps VERSION file
#
# If multiple pyproject.toml files exist (monorepo, e.g. base-templates),
# all are bumped to the same next version. The git tag = that version.
#
# Versioning rules (CLAUDE.global.md §9):
#   MAJOR — breaking change: API removed/renamed, schema migration, env var renamed
#   MINOR — new feature (backward-compatible): new module, endpoint, optional env var
#   PATCH — bug fix, config, docs, test-only, dependency patch
#
# Add --yes / -y to skip confirmation (CI use).
#
# Installation:
#   Copy or symlink this file to scripts/release.sh in any aethon repo.
#   Canonical source: aethon/infra/ci-templates/scripts/release.sh

set -euo pipefail

BUMP="${1:-}"
YES=false
for arg in "$@"; do
  [[ "$arg" == "--yes" || "$arg" == "-y" ]] && YES=true
done

if [[ -z "$BUMP" || ! "$BUMP" =~ ^(major|minor|patch)$ ]]; then
  echo "Usage: ./scripts/release.sh [major|minor|patch] [--yes]"
  echo ""
  echo "  MAJOR — breaking change (API removed, env var renamed, schema migration)"
  echo "  MINOR — new feature, new module, new endpoint"
  echo "  PATCH — bug fix, config change, docs, test-only"
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

# ── Detect repo type ─────────────────────────────────────────────────────────
PYPROJECTS=()
while IFS= read -r -d '' f; do
  PYPROJECTS+=("$f")
done < <(find . -maxdepth 3 -name "pyproject.toml" -not -path "./.git/*" -print0 2>/dev/null)

if [[ ${#PYPROJECTS[@]} -gt 0 ]]; then
  REPO_TYPE="service"
elif [[ -f "VERSION" ]]; then
  REPO_TYPE="infra"
else
  echo "Error: cannot detect repo type. Expected pyproject.toml or VERSION file."
  exit 1
fi

echo ""
echo "  Repo type: ${REPO_TYPE}"
echo "  Bump:      ${BUMP}"
echo ""

# ── Fetch remote tags — source of truth ──────────────────────────────────────
git fetch --tags 2>/dev/null || true
CURRENT_TAG="$(git describe --tags --abbrev=0 2>/dev/null || echo 'v0.0.0')"
CURRENT="${CURRENT_TAG#v}"
echo "  Last tag: ${CURRENT_TAG}"

# ── Calculate next version ────────────────────────────────────────────────────
IFS='.' read -r MAJ MIN PAT <<< "${CURRENT}"
case "$BUMP" in
  major) MAJ=$((MAJ + 1)); MIN=0; PAT=0 ;;
  minor) MIN=$((MIN + 1)); PAT=0 ;;
  patch) PAT=$((PAT + 1)) ;;
esac
NEXT="${MAJ}.${MIN}.${PAT}"
TAG="v${NEXT}"
echo "  Next tag: ${TAG}"
echo ""

# ── Update version file(s) ────────────────────────────────────────────────────
STAGED_FILES=()

if [[ "$REPO_TYPE" == "service" ]]; then
  for pyproject in "${PYPROJECTS[@]}"; do
    OLD=$(grep '^version = ' "$pyproject" | head -1 | sed 's/version = "\(.*\)"/\1/')
    sed -i.bak "s/^version = \"${OLD}\"/version = \"${NEXT}\"/" "$pyproject"
    rm -f "${pyproject}.bak"
    echo "  updated: ${pyproject} (${OLD} → ${NEXT})"
    STAGED_FILES+=("$pyproject")
  done
else
  echo "${NEXT}" > VERSION
  echo "  updated: VERSION (${CURRENT} → ${NEXT})"
  STAGED_FILES+=("VERSION")
fi

# ── Confirm ───────────────────────────────────────────────────────────────────
echo ""
if [[ "$YES" == false ]]; then
  read -r -p "Commit, tag ${TAG}, and push? [y/N] " CONFIRM
  if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
    echo "Aborted. Version file(s) updated but not committed."
    exit 0
  fi
fi

# ── Commit, tag, push ─────────────────────────────────────────────────────────
git add "${STAGED_FILES[@]}"
git commit -m "[BIZ-000] chore(release): bump to ${TAG}"
git tag "${TAG}"
git push origin HEAD --tags
echo ""
echo "✓ ${TAG} tagged and pushed."
