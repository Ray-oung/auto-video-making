"""简易 HTTP 服务，供 n8n 等编排工具调用。

端点：
  POST /generate   {"topic": "...", "duration": 30, "platforms": [...]}
  POST /build      {"script": {...}}
  GET  /review
  POST /approve    {"id": "pkg-xxx", "action": "approve", "note": ""}
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from config import get
from matcher import match_materials
from packages import list_packages, new_package, review
from scriptgen import generate_script, save_script


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if not length:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        if self.path.startswith("/review"):
            self._send(200, {"packages": list_packages()})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        try:
            data = self._read_json()
            if self.path.startswith("/generate"):
                script = generate_script(
                    topic=data.get("topic", ""),
                    product=data.get("product", ""),
                    audience=data.get("audience", ""),
                    selling_points=data.get("selling_points", ""),
                    duration=int(data.get("duration", 30)),
                    platforms=data.get("platforms"),
                )
                path = save_script(script, data.get("topic", "script"))
                self._send(200, {"ok": True, "script": script, "saved_to": str(path)})
            elif self.path.startswith("/build"):
                script = data.get("script")
                if not script:
                    self._send(400, {"error": "缺少 script"})
                    return
                matched = match_materials(script)
                pkg = new_package(script, matched, topic=data.get("topic", ""))
                self._send(200, {"ok": True, "package": pkg})
            elif self.path.startswith("/approve"):
                pkg = review(data.get("id", ""), data.get("action", ""), data.get("note", ""))
                self._send(200, {"ok": True, "package": pkg})
            else:
                self._send(404, {"error": "not found"})
        except Exception as e:  # noqa: BLE001
            self._send(500, {"error": str(e)})

    def log_message(self, fmt: str, *args) -> None:
        pass


def main() -> None:
    port = int(get("PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"MVP 服务已启动：http://127.0.0.1:{port}")
    print("端点：POST /generate | POST /build | GET /review | POST /approve")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
