#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p .local/cloud
if curl -fsS http://127.0.0.1:8310/health >/dev/null 2>&1; then exit 0; fi
nohup python3 cloud/hub.py > .local/cloud/hub.log 2>&1 </dev/null &
for attempt in {1..15}; do
  if curl -fsS http://127.0.0.1:8310/health >/dev/null 2>&1; then exit 0; fi
  sleep 1
done
cat .local/cloud/hub.log >&2
exit 1
