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
# The model settings and writing pages use these two upstream HTTP services.
# Apple OCR bindings and the optional multi-GB embedding stack are separate.
side="$src/ai-sidecar"
venv="$state/memorybread-python"
if [[ ! -f "$venv/.ready-v1" ]]; then
  python3 -m venv "$venv"
  "$venv/bin/pip" install --disable-pip-version-check "pydantic>=2" requests certifi flask flask-cors fastapi uvicorn httpx psutil numpy scikit-learn qdrant-client openai ollama "$src/shared/ipc-protocol/python"
  touch "$venv/.ready-v1"
fi
cd "$side"
if ! curl -fsS http://127.0.0.1:7071/health >/dev/null 2>&1; then
  nohup "$venv/bin/python" model_api_server.py > "$state/memorybread-models.log" 2>&1 </dev/null 9>&- &
fi
if ! curl -fsS http://127.0.0.1:8001/health >/dev/null 2>&1; then
  nohup "$venv/bin/python" start_creation_service.py > "$state/memorybread-writing.log" 2>&1 </dev/null 9>&- &
fi
if ! curl -fsS http://127.0.0.1:1420/ >/dev/null 2>&1; then
  nohup python3 -m http.server 1420 --bind 127.0.0.1 --directory "$src/desktop-ui/dist" > "$state/memorybread-ui.log" 2>&1 </dev/null 9>&- &
fi
curl -fsS --retry 30 --retry-delay 2 --retry-all-errors http://127.0.0.1:7070/health -o /dev/null
curl -fsS --retry 15 --retry-delay 1 --retry-all-errors http://127.0.0.1:1420/ -o /dev/null
for port in 7071 8001; do
  curl -fsS --retry 12 --retry-delay 2 --retry-all-errors "http://127.0.0.1:$port/health" -o /dev/null
done
echo '记忆面包界面、Rust 核心、模型管理和创作服务已就绪。推理需要你自己的模型。Linux 云电脑不具备 Mac 采集或 Apple Vision OCR。' 
