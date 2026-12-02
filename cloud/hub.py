"""Start the pinned upstream apps from a private Codespaces browser tab."""
import json
import os
import re
import secrets
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'docs' / 'cloud'
STATE = ROOT / '.local' / 'cloud'
PROJECTS = dict(json.loads((ASSETS / 'projects.json').read_text()))
CSRF = secrets.token_urlsafe(32)
NAME = os.getenv('CODESPACE_NAME', '')
DOMAIN = os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN', 'app.github.dev')
LOCAL = {'127.0.0.1:8310', 'localhost:8310'}
PUBLIC = f'{NAME}-8310.{DOMAIN}' if NAME else None
HOSTS = LOCAL | ({PUBLIC} if PUBLIC else set())
DESKTOP = f'https://{NAME}-6080.{DOMAIN}/vnc.html?autoconnect=true&resize=remote' if NAME else 'http://localhost:6080/vnc.html?autoconnect=true&resize=remote'
LOCK = threading.Lock()
jobs = {}


def snapshot(slug):
    job = jobs.get(slug)
    if job is None:
        return {'state': 'idle', 'log': ''}
    code = job.poll()
    path = STATE / (slug + '.launch.log')
    with path.open('rb') as f:
        f.seek(max(0, path.stat().st_size - 4500))
        tail = f.read().decode(errors='replace')
    tail = re.sub(r'(token=)[^&\s]+', r'\1…', tail)
    return {'state': 'starting' if code is None else 'ready' if code == 0 else 'failed', 'log': tail}


class Hub(BaseHTTPRequestHandler):
    def reply(self, status, body, mime='application/json; charset=utf-8'):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') not in HOSTS:
            return self.reply(403, {'error':'来源不匹配'})
        path = urlsplit(self.path).path
        if path == '/health':
            return self.reply(200, {'ok': True})
        if path == '/api/status':
            with LOCK:
                return self.reply(200, {'csrf': CSRF, 'desktop': DESKTOP, 'jobs': {k:snapshot(k) for k in PROJECTS}})
        files = {'/':('hub.html','text/html; charset=utf-8'), '/hub.js':('hub.js','text/javascript; charset=utf-8'), '/cloud.css':('cloud.css','text/css; charset=utf-8'), '/projects.json':('projects.json','application/json; charset=utf-8')}
        if path in files:
            filename, mime = files[path]
            return self.reply(200, (ASSETS / filename).read_bytes(), mime)
        self.reply(404, {})

    def do_POST(self):
        if self.path != '/api/start':
            return self.reply(404, {})
        allowed_origins = {'http://'+h for h in LOCAL} | ({'https://'+PUBLIC} if PUBLIC else set())
        if (self.headers.get('Host') not in HOSTS or self.headers.get('Origin') not in allowed_origins
                or not secrets.compare_digest(self.headers.get('X-Lab-CSRF', ''), CSRF)):
            return self.reply(403, {'error':'请在自己的启动台中操作。'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 1024:
                return self.reply(400, {'error':'请求长度无效'})
            slug = json.loads(self.rfile.read(size))['project']
            if not isinstance(slug,str) or slug not in PROJECTS:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return self.reply(400, {'error':'项目无效'})
        with LOCK:
            previous = jobs.get(slug)
            if previous is None or previous.poll() is not None:
                with (STATE / (slug+'.launch.log')).open('wb') as log:
                    jobs[slug] = subprocess.Popen(['bash', str(ROOT/'cloud/run.sh'), slug], cwd=ROOT,
                        stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
        self.reply(202, {'ok': True})


if __name__ == '__main__':
    os.umask(0o077)
    STATE.mkdir(exist_ok=True, parents=True)
    ThreadingHTTPServer(('127.0.0.1', 8310), Hub).serve_forever()
