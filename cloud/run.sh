#!/usr/bin/env bash
# Starts upstream software inside one authenticated GitHub Codespace.
set -euo pipefail
umask 077
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
state="$root/.local/cloud"
mkdir -p "$state" "$root/.local/work"
export DISPLAY="${DISPLAY:-:1}" NEXT_TELEMETRY_DISABLED=1 DO_NOT_TRACK=1
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2
export PATH="$root/.local/tools/node_modules/.bin:$HOME/.cargo/bin:$PATH"
slug="${1:-}"
case "$slug" in
 memorybread|multica|deepseek-harness|dsh-world|dsh-workflow-canvas|dsh-superagent-prototype|claude-mem|html-workbench) project="$slug" ;;
 loopforge) project=LoopForge ;;
 planweave) project=PlanWeave ;;
 *) echo '未知项目' >&2; exit 2 ;;
esac
echo "正在准备原版项目 $project"
# Serialize checkout, package setup and launches across browser tabs.
exec 9>"$state/install.lock"
flock 9
git submodule update --init --depth 1 "projects/$project"
bg() {
  local name="$1"; shift
  nohup "$@" > "$state/$name.log" 2>&1 </dev/null 9>&- &
  echo "$!" > "$state/$name.pid"
}
wait_http() {
  local url="$1"
  for attempt in {1..300}; do
    if curl -s -o /dev/null --connect-timeout 2 --max-time 5 -w '%{http_code}' "$url" | grep -Eq '^(2[0-9]{2}|3[0-9]{2}|401)$'; then return; fi
    sleep 2
  done
  echo "服务未就绪，详见 .local/cloud 下对应服务的日志。" >&2; exit 1
}
open_web() {
  echo "正在云桌面中打开原版界面"
  nohup google-chrome-stable --disable-dev-shm-usage --no-first-run --no-default-browser-check --password-store=basic \
    --user-data-dir="$state/chrome" --new-window "$1" </dev/null > "$state/chrome.log" 2>&1 9>&- &
  for attempt in {1..40}; do
    if xwininfo -root -tree | grep -Ei 'google-chrome|Google Chrome|Chromium' >/dev/null; then return; fi
    sleep 1
  done
  echo '服务已启动，但云桌面没有显示 Chromium 窗口。请查看 .local/cloud/chrome.log。' >&2
  return 1
}
ensure_node_tools() {
  if [[ ! -x "$root/.local/tools/node_modules/.bin/pnpm" ]]; then
    npm install --prefix "$root/.local/tools" --no-audit --no-fund pnpm@11.7.0
  fi
}
dsh_url() {
  python3 - "$state/$1.log" <<'PY'
import pathlib,re,sys
text=pathlib.Path(sys.argv[1]).read_text()
links=re.findall(r'http://127\.0\.0\.1:\d+/\?token=[\w-]+',text)
if not links: sys.exit('Harness 未返回登录地址，请查看专用日志。')
print(links[-1])
PY
}
case "$slug" in
 multica|loopforge)
    bash scripts/stack.sh "$slug"
    if [[ "$slug" == multica ]]; then
      wait_http http://127.0.0.1:8080/health
      url=http://localhost:3000
    else
      wait_http http://127.0.0.1:8090/api/health
      url=http://127.0.0.1:8090
    fi
    wait_http "$url"; open_web "$url"
    ;;
 deepseek-harness|dsh-world|dsh-workflow-canvas)
    if ! curl -fsS http://127.0.0.1:3080/dsh-world/worlds >/dev/null 2>&1; then
      ensure_node_tools
      bg harness bash scripts/lab.sh harness
      wait_http http://127.0.0.1:3080/
    fi
    open_web "$(dsh_url harness)"
    ;;
 dsh-superagent-prototype)
    if ! curl -fsS -H 'x-orchestrator-request: 1' http://127.0.0.1:3082/orchestrator/api/state >/dev/null 2>&1; then
      ensure_node_tools
      bg superagent bash scripts/lab.sh superagent
      wait_http http://127.0.0.1:3082/
    fi
    open_web "$(dsh_url superagent)"
    ;;
 claude-mem)
    if ! curl -fsS http://127.0.0.1:37779/api/health >/dev/null 2>&1; then
      [[ -x "$root/.local/tools/node_modules/.bin/bun" ]] || npm install --prefix "$root/.local/tools" --no-audit --no-fund bun@1.3.13
      bg claude-mem bash scripts/lab.sh claude-mem
      wait_http http://127.0.0.1:37779/api/health
    fi
    open_web http://127.0.0.1:37779/
    ;;
 html-workbench)
    bash scripts/lab.sh html-workbench > "$state/workbench.json"
    url="$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['url'])" "$state/workbench.json")"
    wait_http "$url"; open_web "$url"
    ;;
 planweave)
    if [[ ! -f "$state/planweave.exec" ]]; then
        curl -fL --retry 3 'https://github.com/GaosCode/PlanWeave/releases/download/v0.5.0/PlanWeave-0.5.0-linux-amd64.deb' -o "$state/planweave.deb"
        sudo apt-get update -qq
        sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y "$state/planweave.deb"
        pkg="$(dpkg-deb -f "$state/planweave.deb" Package)"
        launcher="$(dpkg -L "$pkg" | grep -E '/share/applications/.*\.desktop$' | head -1)"
        python3 -c 'import pathlib,shlex,sys; text=pathlib.Path(sys.argv[1]).read_text().splitlines(); print(shlex.split(next(s[5:] for s in text if s.startswith("Exec=")))[0])' "$launcher" > "$state/planweave.exec"
    fi
    bin="$(cat "$state/planweave.exec")"
    bg planweave "$bin" --disable-dev-shm-usage
    window_ready=false
    for attempt in {1..90}; do
      # Read the whole X11 window tree. Early grep exit can give xwininfo a
      # SIGPIPE and report a false failure on a busy shared desktop.
      if xwininfo -root -tree | grep -Ei 'PlanWeave Desktop|planweave-ai-desktop' >/dev/null; then
        window_ready=true
        break
      fi
      sleep 1
    done
    if [[ "$window_ready" != true ]]; then
      echo '尚未看到 PlanWeave 主窗口，详见 .local/cloud/planweave.log。' >&2
      exit 1
    fi
    ;;
 memorybread)
    bash cloud/memorybread.sh
    open_web http://127.0.0.1:1420/
    ;;
esac
echo '已就绪，请在云桌面中操作。'
