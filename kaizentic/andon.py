"""Andon board: a read-only local web server for the run outputs in `.kaizentic/`.

    kaizentic andon [--port 8765] [--no-browser]

Serves one self-contained page (andon.html, no network access needed) that polls
the JSON files below every second, so lamps flip live while `kaizentic check`,
`repair` or `decide` run in another terminal. There are no write endpoints: the
board shows the `kaizentic decide ...` command to run instead.

Routes:  /             -> andon.html
         /data/<name>  -> <data_dir>/<name>, only for the names in DATA_FILES (204 while absent)
         anything else -> 404
"""
from __future__ import annotations

import webbrowser
from email.utils import formatdate
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HOST = "127.0.0.1"
HTML = Path(__file__).with_name("andon.html")
DATA_FILES = {
    "report.json": "application/json",
    "kaizen.jsonl": "application/x-ndjson",
    "decisions.json": "application/json",
    "repairs.json": "application/json",
    "coverage.json": "application/json",
}
# Only answer requests addressed to this machine by name (blocks DNS-rebinding reads).
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]", ""}
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
       "connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'")


def _hostname(host_header: str) -> str:
    """'127.0.0.1:8765' -> '127.0.0.1', '[::1]:8765' -> '[::1]'."""
    h = host_header.strip().lower()
    if h.startswith("["):
        return h.split("]", 1)[0] + "]"
    return h.rsplit(":", 1)[0]


class AndonServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, data_dir: Path):
        self.data_dir = Path(data_dir).resolve()
        super().__init__((HOST, port), AndonHandler)

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.server_address[1]}/"


class AndonHandler(BaseHTTPRequestHandler):
    server: AndonServer
    server_version = "KaizenticAndon/0.1"

    def do_GET(self) -> None:
        self._respond(body=True)

    def do_HEAD(self) -> None:
        self._respond(body=False)

    def _respond(self, body: bool) -> None:
        if _hostname(self.headers.get("Host", "")) not in LOCAL_HOSTS:
            return self._send(HTTPStatus.FORBIDDEN, b"forbidden\n", "text/plain; charset=utf-8", body)
        path = urlsplit(self.path).path
        if path in ("/", "/index.html", "/andon.html"):
            return self._send(HTTPStatus.OK, HTML.read_bytes(), "text/html; charset=utf-8", body, csp=True)
        name = path[len("/data/"):] if path.startswith("/data/") else None
        if name in DATA_FILES:  # exact names only: no path ever reaches the filesystem
            f = self.server.data_dir / name
            try:
                data, mtime = f.read_bytes(), f.stat().st_mtime
            except OSError:  # not written yet: 204 keeps the once-a-second poll out of the console
                return self._send(HTTPStatus.NO_CONTENT, b"", DATA_FILES[name], body)
            return self._send(HTTPStatus.OK, data, DATA_FILES[name], body, mtime=mtime)
        self._send(HTTPStatus.NOT_FOUND, b"not found\n", "text/plain; charset=utf-8", body)

    def _send(self, status: HTTPStatus, data: bytes, ctype: str, body: bool,
              mtime: float | None = None, csp: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if mtime is not None:
            self.send_header("Last-Modified", formatdate(mtime, usegmt=True))
        if csp:
            self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        if body:
            self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:  # the board polls every second: stay quiet
        pass


def make_server(port: int = 8765, data_dir: Path = Path(".kaizentic")) -> AndonServer:
    """Bound and listening on 127.0.0.1 (port 0 picks a free port); call serve_forever() to run."""
    return AndonServer(port, data_dir)


def serve(port: int = 8765, data_dir: Path = Path(".kaizentic"), open_browser: bool = True) -> None:
    try:
        srv = make_server(port, data_dir)
    except OSError as e:
        raise SystemExit(f"Andon: cannot listen on {HOST}:{port} ({e.strerror or e}); "
                         f"try another port, e.g. `kaizentic andon --port 0`")
    print(f"Andon board  {srv.url}", flush=True)
    print(f"             reading {srv.data_dir}/ every second; Ctrl-C to stop", flush=True)
    if not srv.data_dir.exists():
        print("             (nothing there yet: run `kaizentic check` here and the board lights up)", flush=True)
    if open_browser:
        webbrowser.open(srv.url)
    try:
        srv.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nAndon board stopped.")
    finally:
        srv.server_close()
