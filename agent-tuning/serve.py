"""Loopback-only, single-model Agent Atelier server."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from urllib.parse import urlsplit

from corpus import DOMAINS, ROOT, RUNS, dumps
from evaluate import run_once
from scenarios import catalog, scenario

HOST, PORT = "127.0.0.1", 6487
ORIGIN = f"http://{HOST}:{PORT}"
ABOUT = {
    "multi": "两位成员独立取证，查差额，再交付。",
    "personal": "核对笔记、日程和个人偏好。",
    "evolve": "用错例修规则，独立验收后决定去留。",
}
STATIC = {
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/lab.js": ("lab.js", "text/javascript"),
    "/lab.css": ("lab.css", "text/css"),
}


def information():
    path = RUNS / "results.json"
    stats = json.loads(path.read_text()) if path.is_file() else {}
    return {
        "model": "Qwen3 0.6B",
        "engine": "MLX · LoRA",
        "agents": [
            {
                "id": k,
                "name": m.NAME,
                "about": ABOUT[k],
                "cases": catalog(k),
                "stats": stats.get(k),
                "actions": m.ACTIONS,
            }
            for k, m in DOMAINS.items()
        ],
    }


class Engine:
    """One resident backbone. Load only a selected adapter for each request."""

    def __init__(self, policy):
        self.policy = policy

    def run(self, data):
        if not isinstance(data, dict):
            raise ValueError("请选择已提供的场景。")
        key, version = data.get("agent"), data.get("version")
        if not isinstance(key, str) or key not in DOMAINS or version not in ("base", "tuned", "guided"):
            raise ValueError("请核对智能体和模型版本。")
        case = scenario(key, data.get("case"), data.get("values", {}))
        self.policy.use(DOMAINS[key])
        folder = None
        record = RUNS / key / "training.json"
        if not record.is_file():
            raise ValueError("这个智能体尚未完成训练。")
        selection = json.loads(record.read_text())
        memory = selection.get("memory", {}).get("enabled", False)
        edit = data.get("intervention")
        if version == "guided" and not isinstance(edit, dict):
            raise ValueError("手动试跑需要单独指定一步。")
        if version != "guided" and edit is not None:
            raise ValueError("普通运行不能替换工具。")
        if version in ("tuned", "guided"):
            tag = selection["selected"]
            if tag not in ("initial", "repair", "contrast", "calendar", "mixed", "blend"):
                raise ValueError("当前微调结果未超过原模型，尚未启用。")
            folder = record.parent / tag
        self.policy.activate(folder)
        try:
            return {
                **run_once(self.policy, case, avoid_repeats=memory, intervention=edit),
                "version": version,
            }
        finally:
            self.policy.cache.clear()
            self.policy.ids.clear()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data, mime="application/json"):
        body = data if isinstance(data, bytes) else dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != self.server.hostport:
            return self.reply(403, {"error": "请从本机地址打开。"})
        page = urlsplit(self.path).path
        if page == "/api/info":
            return self.reply(200, information())
        if page in STATIC:
            file, mime = STATIC[page]
            return self.reply(200, (ROOT / file).read_bytes(), mime)
        self.reply(404, {"error": "该资源不在本机应用的公开文件中。"})

    def do_POST(self):
        if self.path != "/api/run":
            return self.reply(404, {"error": "请使用运行入口。"})
        if (
            self.headers.get("Host") != self.server.hostport
            or self.headers.get("Origin") != "http://" + self.server.hostport
        ):
            return self.reply(403, {"error": "仅接受本机训练台发出的请求。"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "请提交 JSON。"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 16384:
                raise ValueError("请检查参数长度。")
            data = json.loads(self.rfile.read(n))
            result = self.server.engine.run(data)
        except (ValueError, UnicodeError) as error:
            return self.reply(400, {"error": str(error)})
        except Exception as error:
            print("推理失败", type(error).__name__, str(error), flush=True)
            return self.reply(500, {"error": "推理出错，请检查终端中的提示。"})
        self.reply(200, result)


def server(engine, port=PORT):
    # Run every MLX operation on the same thread and serialize GPU use.
    service = HTTPServer((HOST, port), Handler)
    service.hostport = f"{HOST}:{service.server_port}"
    service.engine = engine
    return service


if __name__ == "__main__":
    from policy import Policy
    import mlx.core as mx

    mx.set_cache_limit(512 * 1024**2)
    with server(Engine(Policy())) as app:
        print(f"Agent Atelier · {ORIGIN}/    Control+C 停止", flush=True)
        try:
            app.serve_forever()
        except KeyboardInterrupt:
            pass
