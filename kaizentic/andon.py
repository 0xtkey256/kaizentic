"""Andon board: a local web server for the run outputs in `.kaizentic/`.

    kaizentic andon [--port 8765] [--no-browser]

Serves one self-contained page (andon.html, no network access needed) that polls
the JSON files below every second, so lamps flip live while `kaizentic check`,
`repair` or `decide` run in another terminal.

The human can also act from the board: choose the meaning of an ambiguous clause
(runs `kaizentic decide`, then `kaizentic check`) or re-run the check. Those two
POST endpoints need the board key: a random secret made at startup that exists only
in this process and in the link printed to (and opened by) the human who started
the board. It is never in the page, so a coding agent that can fetch the page still
cannot decide for the human; the Stop hook also flags an agent that calls /api/decide.

Routes:  GET  /             -> andon.html
         GET  /data/<name>  -> <data_dir>/<name>, only for the names in DATA_FILES (204 while absent)
         GET  /data/agents/index.json, /data/agents/<run>/<stage>/<name>
                            -> recorded agent runs the board can replay (read-only; names checked)
         GET  /api/status   -> {"busy": bool, "last": {...}} for the board's own actions
         POST /api/decide   -> {"clause", "keep", "note"} + X-Kaizentic-Key header, 202
         POST /api/check    -> X-Kaizentic-Key header, 202
         anything else      -> 404
"""
from __future__ import annotations

import hmac
import json
import re
import secrets
import subprocess
import sys
import threading
import time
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
RUN_PART = re.compile(r"^[a-z0-9][a-z0-9.\-]{0,40}$")   # recorded run and stage names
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


CLAUSE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,39}$")


def _run_kaizentic(args: list[str], cwd: Path, config: str) -> tuple[int, str]:
    """`kaizentic --config <config> <args>` in the project folder; no shell, so no quoting issues."""
    r = subprocess.run([sys.executable, "-m", "kaizentic", "--config", config, *args], cwd=cwd,
                       capture_output=True, text=True, timeout=900)
    return r.returncode, (r.stdout + r.stderr)[-2000:]


class AndonServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port: int, data_dir: Path, project_dir: Path | None = None, config: str = "kaizentic.toml"):
        self.data_dir = Path(data_dir).resolve()
        self.project_dir = Path(project_dir or self.data_dir.parent).resolve()
        self.config = config
        self.key = secrets.token_urlsafe(24)
        self.run_kaizentic = _run_kaizentic          # tests swap this out
        self.job_lock = threading.Lock()
        self.status = {"busy": False, "last": None}
        super().__init__((HOST, port), AndonHandler)

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.server_address[1]}/"

    @property
    def key_url(self) -> str:
        """The link for the human: the key rides in the #fragment, so it never reaches a server log."""
        return f"{self.url}#key={self.key}"

    def start_job(self, action: str, steps: list[list[str]]) -> bool:
        """Run kaizentic commands one after another in a background thread; False if one is running."""
        if not self.job_lock.acquire(blocking=False):
            return False
        self.status = {"busy": True, "action": action, "last": self.status.get("last")}

        def work() -> None:
            out, ok = [], True
            try:
                for args in steps:
                    code, text = self.run_kaizentic(args, self.project_dir, self.config)
                    out.append(text)
                    # `check` exits 1 while a clause is violated: that is a result, not a failure
                    if code != 0 and not (args[0] == "check" and code == 1):
                        ok = False
                        break
            except Exception as e:  # noqa: BLE001 - report anything to the board instead of dying silently
                ok, out = False, out + [f"{type(e).__name__}: {e}"]
            finally:
                self.status = {"busy": False, "last": {"action": action, "ok": ok, "finished": time.time(),
                                                       "output": "".join(out)[-1200:]}}
                self.job_lock.release()

        threading.Thread(target=work, daemon=True).start()
        return True


class AndonHandler(BaseHTTPRequestHandler):
    server: AndonServer
    server_version = "KaizenticAndon/0.1"

    def do_GET(self) -> None:
        self._respond(body=True)

    def do_HEAD(self) -> None:
        self._respond(body=False)

    def do_POST(self) -> None:
        if _hostname(self.headers.get("Host", "")) not in LOCAL_HOSTS:
            return self._json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
        origin = self.headers.get("Origin")
        if origin and _hostname(urlsplit(origin).netloc) not in LOCAL_HOSTS:
            return self._json(HTTPStatus.FORBIDDEN, {"error": "forbidden origin"})
        if not hmac.compare_digest(self.headers.get("X-Kaizentic-Key", ""), self.server.key):
            return self._json(HTTPStatus.FORBIDDEN, {"error": "open the board from the link `kaizentic andon` printed"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(min(n, 8192)) or b"{}") if n else {}
        except (ValueError, json.JSONDecodeError):
            return self._json(HTTPStatus.BAD_REQUEST, {"error": "bad JSON"})
        path = urlsplit(self.path).path
        if path == "/api/check":
            steps = [["check"]]
        elif path == "/api/decide":
            clause, keep, note = body.get("clause"), body.get("keep"), body.get("note")
            if not (isinstance(clause, str) and CLAUSE_ID.match(clause)):
                return self._json(HTTPStatus.BAD_REQUEST, {"error": "bad clause id"})
            if not (isinstance(keep, int) and not isinstance(keep, bool) and 1 <= keep <= 9):
                return self._json(HTTPStatus.BAD_REQUEST, {"error": "keep must be a reading number 1-9"})
            note = " ".join(str(note or "").split())[:600]
            if not note:
                return self._json(HTTPStatus.BAD_REQUEST, {"error": "a note is required"})
            steps = [["decide", clause, "--keep", str(keep), "--note", note], ["check"]]
        else:
            return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        if not self.server.start_job(path.rsplit("/", 1)[1], steps):
            return self._json(HTTPStatus.CONFLICT, {"error": "busy: the board is already running a command"})
        self._json(HTTPStatus.ACCEPTED, {"started": path.rsplit("/", 1)[1]})

    def _json(self, status: HTTPStatus, obj: dict, body: bool = True) -> None:
        self._send(status, (json.dumps(obj) + "\n").encode(), "application/json", body)

    def _respond(self, body: bool) -> None:
        if _hostname(self.headers.get("Host", "")) not in LOCAL_HOSTS:
            return self._send(HTTPStatus.FORBIDDEN, b"forbidden\n", "text/plain; charset=utf-8", body)
        path = urlsplit(self.path).path
        if path == "/api/status":
            return self._json(HTTPStatus.OK, self.server.status, body)
        if path in ("/", "/index.html", "/andon.html"):
            return self._send(HTTPStatus.OK, HTML.read_bytes(), "text/html; charset=utf-8", body, csp=True)
        name = path[len("/data/"):] if path.startswith("/data/") else None
        parts = name.split("/") if name else []
        f = None
        if name in DATA_FILES:  # exact names only: no path ever reaches the filesystem
            f = self.server.data_dir / name
        elif parts == ["agents", "index.json"]:
            f = self.server.data_dir / "agents" / "index.json"
        elif (len(parts) == 4 and parts[0] == "agents" and RUN_PART.match(parts[1]) and RUN_PART.match(parts[2])
              and parts[3] in DATA_FILES):
            f = self.server.data_dir / "agents" / parts[1] / parts[2] / parts[3]
        if f is not None:
            ctype = DATA_FILES.get(parts[-1], "application/json")
            try:
                data, mtime = f.read_bytes(), f.stat().st_mtime
            except OSError:  # not written yet: 204 keeps the once-a-second poll out of the console
                return self._send(HTTPStatus.NO_CONTENT, b"", ctype, body)
            return self._send(HTTPStatus.OK, data, ctype, body, mtime=mtime)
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


def make_server(port: int = 8765, data_dir: Path = Path(".kaizentic"), project_dir: Path | None = None,
                config: str = "kaizentic.toml") -> AndonServer:
    """Bound and listening on 127.0.0.1 (port 0 picks a free port); call serve_forever() to run."""
    return AndonServer(port, data_dir, project_dir, config)


def serve(port: int = 8765, data_dir: Path = Path(".kaizentic"), open_browser: bool = True,
          config: str = "kaizentic.toml") -> None:
    try:
        srv = make_server(port, data_dir, Path.cwd(), config)
    except OSError as e:
        raise SystemExit(f"Andon: cannot listen on {HOST}:{port} ({e.strerror or e}); "
                         f"try another port, e.g. `kaizentic andon --port 0`")
    print(f"Andon board  {srv.key_url}", flush=True)
    print(f"             reading {srv.data_dir}/ every second; Ctrl-C to stop", flush=True)
    print(f"             this link lets you decide from the board; {srv.url} alone is view-only", flush=True)
    if not srv.data_dir.exists():
        print("             (nothing there yet: run `kaizentic check` here and the board lights up)", flush=True)
    if open_browser:
        webbrowser.open(srv.key_url)
    try:
        srv.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nAndon board stopped.")
    finally:
        srv.server_close()
