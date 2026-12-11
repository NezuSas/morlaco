#!/usr/bin/env bash
# If the full update is not running, launches it again and says so in "revisar-datos".
set -euo pipefail

runs=$(gh run list --workflow update-data.yml --limit 30 --json createdAt,status,conclusion)
PYTHONPATH=src python -m morlaco.run_watch <<< "$runs" > watch.json
cat watch.json

if [ "$(jq -r .relaunch watch.json)" = "true" ]; then
  gh workflow run update-data.yml -f sources="recoleccion luz farmacias tranvia agua"
fi

alarm=$(jq -r '.alarm // empty' watch.json)
[ -z "$alarm" ] && exit 0
gh label create revisar-datos --color b97a12 --description "Datos que se quedan viejos" --force
open_issue=$(gh issue list --label revisar-datos --state open --limit 1 --json number --jq '.[0].number // empty')
if [ -z "$open_issue" ]; then
  gh issue create --label revisar-datos --title "Datos por revisar" --body "$alarm"
elif ! gh issue view "$open_issue" --json body,comments | jq -e --arg t "$alarm" '[.body, .comments[].body] | any(contains($t))' > /dev/null; then
  gh issue comment "$open_issue" --body "$alarm"
fi
