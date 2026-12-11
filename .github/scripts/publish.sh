#!/usr/bin/env bash
# Publishes to main what changed in datos/. Usage: publish.sh <file with the commit message>
set -euo pipefail

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add datos web/info sitemap.xml
git diff --cached --quiet && exit 0
git commit -q -F "$1"

for attempt in 1 2 3; do
  # If another run, or a person, published meanwhile: theirs stays, with ours on top.
  git pull -q --rebase -X theirs origin main
  # The fingerprints are those of everything together, and every file can still be read.
  morlaco fingerprints
  python .github/scripts/check_json.py
  git add datos/huellas.json
  git diff --cached --quiet || git commit -q --amend --no-edit
  if git push -q origin HEAD:main; then
    exit 0
  fi
  echo "Someone published at the same time; attempt $attempt."
done
exit 1
