#!/usr/bin/env bash
# Leaves in the "revisar-datos" issue what someone has to look at, and closes it if nothing is.
# Usage: review_issue.sh <file with the list>
set -euo pipefail

gh label create revisar-datos --color b97a12 --description "Datos que se quedan viejos" --force
open_issue=$(gh issue list --label revisar-datos --state open --limit 1 --json number --jq '.[0].number // empty')
if [ -s "$1" ]; then
  cat "$1"
  if [ -n "$open_issue" ]; then
    gh issue edit "$open_issue" --body-file "$1"
  else
    gh issue create --label revisar-datos --title "Datos por revisar" --body-file "$1"
  fi
elif [ -n "$open_issue" ]; then
  gh issue close "$open_issue" --comment "Todo está al día."
else
  echo "Everything is up to date."
fi
