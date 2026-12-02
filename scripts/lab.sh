#!/usr/bin/env bash
# Reproduce the learning sessions using upstream releases and example data.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
mkdir -p .local/work
case "${1:-}" in
  harness)
    npm install --prefix .local/harness-current --no-audit --no-fund @deepseek-ai/dsh@0.2.2-rc.5
    export DSH_HOME="$root/.local/dsh-current"
    cli="$root/.local/harness-current/node_modules/.bin/dsh"
    "$cli" plugin --profile web add -w dsh-world@0.8.7 dsh-workflow-canvas@1.7.4
    cd .local/work
    exec "$cli" web --no-open
    ;;
  superagent)
    npm install --prefix .local/harness --no-audit --no-fund @deepseek-ai/dsh@0.2.1-rc.3
    (cd projects/dsh-superagent-prototype && pnpm install --frozen-lockfile && pnpm build)
    cli="$root/.local/harness/node_modules/.bin/dsh"
    export DSH_HOME="$root/.local/dsh"
    if [[ ! -f "$DSH_HOME/profiles/superagent/cordis.yml" ]]; then
      "$cli" superagent --from-default-profile web --dump-config >/dev/null
      printf '%s\n' '- id: webserver' '  config:' '    host: 127.0.0.1' '    port: 3082' '- id: dsh-superagent' '  config:' "    stateDir: $DSH_HOME/state/superagent" > "$DSH_HOME/profiles/superagent/cordis.patch.yml"
    fi
    "$cli" plugin --profile superagent add "link:$root/projects/dsh-superagent-prototype"
    cd .local/work
    exec "$cli" --profile superagent --no-open
    ;;
  planweave)
    npm install --prefix .local/plan --no-audit --no-fund @planweave-ai/cli@0.5.0
    cli="$root/.local/plan/node_modules/.bin/planweave"
    mkdir -p .local/example
    if ! "$cli" --project-root .local/example graph inspect --view summary --json 2>/dev/null | python3 -c 'import json,sys;sys.exit(not json.load(sys.stdin)["counts"]["taskCount"])' 2>/dev/null; then
      "$cli" --project-root .local/example init
      "$cli" --project-root .local/example package import --from projects/PlanWeave/examples/basic-plan-package/package --apply --json >/dev/null
    fi
    exec "$cli" --project-root .local/example graph inspect --view summary --json
    ;;
  claude-mem)
    mkdir -p .local/claude-home .local/claude-data
    bun_bin="$(command -v bun || true)"
    [[ -n "$bun_bin" ]] || bun_bin="$HOME/.bun/bin/bun"
    export CLAUDE_MEM_DATA_DIR="$root/.local/claude-data" CLAUDE_MEM_WORKER_PORT=37779 CLAUDE_MEM_WORKER_HOST=127.0.0.1 DO_NOT_TRACK=1
    export HOME="$root/.local/claude-home"
    exec "$bun_bin" -e 'const {WorkerService}=require("./projects/claude-mem/plugin/scripts/worker-service.cjs"); new WorkerService().start().catch(e=>{console.error(e);process.exit(1)})'
    ;;
  html-workbench)
    mkdir -p .local/workbench
    [[ -e .local/workbench/notebook.html ]] || cp docs/examples/notebook.html .local/workbench/notebook.html
    exec python3 projects/html-workbench/skill/html-workbench/scripts/workbench.py open "$root/.local/workbench/notebook.html" --port 18765 --editor-root "$root/.local/workbench"
    ;;
  memorybread)
    [[ "$(uname -s)-$(uname -m)" == Darwin-arm64 ]] || { echo 'This launcher uses the macOS Apple silicon release.' >&2; exit 1; }
    mkdir -p .local/memorybread
    cd .local/memorybread
    if [[ ! -d 记忆面包.app ]]; then
      gh release download v0.4.4 --repo xiaoyao5137/memorybread --pattern MemoryBread_0.4.4_12_aarch64.app.tar.gz --skip-existing
      tar xzf MemoryBread_0.4.4_12_aarch64.app.tar.gz
    fi
    exec open 记忆面包.app
    ;;
  *) echo 'Usage: scripts/lab.sh harness|superagent|planweave|claude-mem|html-workbench|memorybread' >&2; exit 2 ;;
esac
