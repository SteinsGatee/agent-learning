#!/usr/bin/env bash
# Original Rust API and original React client in the Codespace. macOS-only
# desktop permissions and Apple Vision are outside the Linux edition.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
state="$root/.local/cloud"
src="$root/projects/memorybread"
cd "$src/desktop-ui"
if [[ ! -f "$state/memorybread-ui.built" || ! -e dist/index.html ]]; then
  npm ci --no-audit --no-fund
  npm run build
  touch "$state/memorybread-ui.built"
fi
if ! curl -fsS http://127.0.0.1:7070/health >/dev/null 2>&1; then
  cd "$src/core-engine"
  cargo build --locked --bin memory-bread
  nohup target/debug/memory-bread > "$state/memorybread-core.log" 2>&1 </dev/null 9>&- &
fi
if ! curl -fsS http://127.0.0.1:1420/ >/dev/null 2>&1; then
  nohup python3 -m http.server 1420 --bind 127.0.0.1 --directory "$src/desktop-ui/dist" > "$state/memorybread-ui.log" 2>&1 </dev/null 9>&- &
fi
curl -fsS --retry 30 --retry-delay 2 --retry-all-errors http://127.0.0.1:7070/health -o /dev/null
curl -fsS --retry 15 --retry-delay 1 --retry-all-errors http://127.0.0.1:1420/ -o /dev/null
echo '记忆面包原版 React 客户端与 Rust 核心已就绪。Apple 系统采集、OCR 和本地模型服务未启用。'
