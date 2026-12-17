"""Lightweight optional LAN Companion HTTP server for phones without KDE Connect."""

from __future__ import annotations

import html
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse


def get_local_ip() -> str:
    """Best-effort LAN IPv4 address for displaying to the user."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("10.255.255.255", 1))
        return str(sock.getsockname()[0])
    except Exception:
        return "127.0.0.1"
    finally:
        sock.close()


_MOBILE_PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Nexor — Мобильный компаньон</title>
<style>
  body { margin:0; font-family: -apple-system, BlinkMacSystemFont, Inter, sans-serif;
         background:#14161a; color:#f2f4f8; padding:20px; }
  .card { background:rgba(255,255,255,0.07); border:1px solid rgba(255,255,255,0.14);
          border-radius:20px; padding:18px; margin-bottom:14px; }
  h1 { font-size:20px; margin:0 0 12px; font-weight:600; }
  input, button { width:100%; box-sizing:border-box; padding:12px 14px; border-radius:12px;
                  border:1px solid rgba(255,255,255,0.18); background:rgba(255,255,255,0.08);
                  color:#fff; font-size:15px; margin-top:8px; }
  button { background:#e8eef7; color:#111; border:none; font-weight:600; cursor:pointer; }
  a { color:#8ab4f8; text-decoration:none; display:block; padding:8px 0; border-bottom:1px solid rgba(255,255,255,0.08); }
  .muted { opacity:0.65; font-size:13px; }
</style>
</head>
<body>
  <h1>Nexor Companion</h1>
  <div class="card">
    <div class="muted">Отправить статус батареи на ПК</div>
    <input id="devName" placeholder="Название телефона" value="Мой смартфон"/>
    <input id="batt" type="number" min="0" max="100" placeholder="Заряд (%)" value="85"/>
    <button onclick="sendStatus()">Обновить на ПК</button>
    <div id="status" class="muted" style="margin-top:8px;"></div>
  </div>
  <div class="card">
    <div class="muted">Загрузить файл в общее хранилище</div>
    <form method="post" action="/upload" enctype="multipart/form-data">
      <input type="file" name="file" required/>
      <button type="submit">Отправить на ПК</button>
    </form>
  </div>
  <div class="card">
    <div class="muted">Общие файлы ПК</div>
    __FILES__
  </div>
<script>
async function sendStatus() {
  const name = document.getElementById('devName').value || 'Смартфон LAN';
  const battery = parseInt(document.getElementById('batt').value || '0', 10);
  const res = await fetch('/api/status', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body: JSON.stringify({name, battery, charging:false})
  });
  document.getElementById('status').textContent = res.ok ? 'Передано на ПК!' : 'Ошибка';
}
</script>
</body>
</html>
"""


class CompanionServer:
    """Zero-dependency HTTP bridge for local-network mobile file drop & battery push."""

    def __init__(
        self,
        shared_folder: str,
        port: int = 48721,
        on_update: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.shared_folder = Path(shared_folder)
        self.port = port
        self.on_update = on_update
        self.devices: dict[str, dict[str, Any]] = {}
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._server is not None

    @property
    def url(self) -> str:
        return f"http://{get_local_ip()}:{self.port}"

    def start(self) -> bool:
        if self._server is not None:
            return True
        self.shared_folder.mkdir(parents=True, exist_ok=True)
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                if parsed.path == "/":
                    files_html = []
                    for entry in sorted(owner.shared_folder.iterdir()):
                        if entry.is_file():
                            safe = html.escape(entry.name)
                            files_html.append(f'<a href="/files/{safe}">{safe}</a>')
                    body = _MOBILE_PAGE.replace(
                        "__FILES__",
                        "".join(files_html) if files_html else '<div class="muted" style="margin-top:8px;">Пока пусто</div>',
                    ).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if parsed.path.startswith("/files/"):
                    fname = Path(parsed.path.split("/files/", 1)[1]).name
                    target = owner.shared_folder / fname
                    if target.exists() and target.is_file():
                        data = target.read_bytes()
                        self.send_response(200)
                        self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                        return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                if parsed.path == "/api/status":
                    try:
                        length = int(self.headers.get("Content-Length", "0"))
                        raw = self.rfile.read(min(length, 8192))
                        payload = json.loads(raw.decode("utf-8"))
                        ip = self.client_address[0]
                        cid = ip.replace(".", "_")
                        entry = {
                            "name": str(payload.get("name", f"Телефон ({ip})"))[:40],
                            "battery": max(0, min(100, int(payload["battery"])))
                            if payload.get("battery") is not None
                            else None,
                            "charging": bool(payload.get("charging", False)),
                            "ip": ip,
                            "ts": time.time(),
                        }
                        owner.devices[cid] = entry
                        if owner.on_update:
                            owner.on_update(entry)
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(b'{"ok":true}')
                    except Exception:
                        self.send_response(400)
                        self.end_headers()
                    return

                if parsed.path == "/upload":
                    try:
                        ctype = self.headers.get("Content-Type", "")
                        if "multipart/form-data" in ctype:
                            length = int(self.headers.get("Content-Length", "0"))
                            body = self.rfile.read(min(length, 200 * 1024 * 1024))
                            boundary = ctype.split("boundary=", 1)[1].strip().strip('"').encode("utf-8")
                            parts = body.split(b"--" + boundary)
                            for part in parts:
                                if b"filename=" in part and b"\r\n\r\n" in part:
                                    head, data = part.split(b"\r\n\r\n", 1)
                                    data = data.rstrip(b"\r\n")
                                    head_str = head.decode("utf-8", errors="ignore")
                                    fname = head_str.split('filename="', 1)[1].split('"', 1)[0]
                                    safe_name = Path(fname).name
                                    if safe_name:
                                        (owner.shared_folder / safe_name).write_bytes(data)
                        self.send_response(303)
                        self.send_header("Location", "/")
                        self.end_headers()
                    except Exception:
                        self.send_response(500)
                        self.end_headers()
                    return

                qs = parse_qs(parsed.query)
                if parsed.path == "/api/ping" and qs:
                    self.send_response(200)
                    self.end_headers()
                    return

                self.send_response(404)
                self.end_headers()

        try:
            self._server = ThreadingHTTPServer(("0.0.0.0", self.port), Handler)
            self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._thread.start()
            return True
        except Exception:
            self._server = None
            return False

    def stop(self) -> None:
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None
            self._thread = None
