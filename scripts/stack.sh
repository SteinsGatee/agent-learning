#!/usr/bin/env bash
# Start one upstream stack on loopback. Run from any directory.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
case "${1:-}" in
  multica)
    cd "$root/projects/multica"
    umask 077
    if [[ ! -f .env ]]; then
      printf 'JWT_SECRET=%s\nPOSTGRES_PASSWORD=%s\nDO_NOT_TRACK=1\nMULTICA_IMAGE_TAG=v0.13.0\n' "$(openssl rand -hex 32)" "$(openssl rand -hex 24)" > .env
    fi
    docker compose -p agent-learning-multica -f docker-compose.selfhost.yml up -d
    ;;
  loopforge)
    cd "$root/projects/LoopForge"
    bash scripts/configure.sh
    LOOPFORGE_BIND=127.0.0.1 docker compose -p agent-learning-loopforge --profile platform up -d
    ;;
  *) echo 'Usage: scripts/stack.sh multica|loopforge' >&2; exit 2 ;;
esac
