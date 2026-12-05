"""Andon board server: serves the page and whitelisted data files only (offline, ephemeral port)."""
import http.client
import json
import threading

from kaizentic import andon


def test_andon_server(tmp_path):
    report = {"spec": "spec.md", "verdicts": [], "inbox": [], "coverage": None}
    (tmp_path / "report.json").write_text(json.dumps(report))
    (tmp_path / "other.json").write_text("{}")
    srv = andon.make_server(0, tmp_path)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    def get(path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", path, headers={"Host": host} if host else {})
        r = c.getresponse()
        out = r.status, r.read(), r.getheader("Cache-Control")
        c.close()
        return out

    try:
        status, body, cache = get("/")
        assert status == 200 and b"Kaizentic" in body and cache == "no-store"
        status, body, cache = get("/data/report.json")
        assert status == 200 and json.loads(body) == report and cache == "no-store"
        assert get("/data/../pyproject.toml")[0] == 404
        assert get("/data/%2e%2e/pyproject.toml")[0] == 404
        assert get("/data/other.json")[0] == 404
        assert get("/data/kaizen.jsonl")[0] == 204          # whitelisted, not written yet
        assert get("/data/report.json", host="evil.test")[0] == 403
        # recorded runs for the board's agent menu: read-only, names checked, nothing outside runs/
        run = tmp_path / "agents" / "haiku-5-5-1" / "decided-1"
        run.mkdir(parents=True)
        (run / "report.json").write_text(json.dumps(report))
        (run / "secret.txt").write_text("no")
        (tmp_path / "agents" / "index.json").write_text('{"runs": []}')
        assert get("/data/agents/index.json")[:2] == (200, b'{"runs": []}')
        assert json.loads(get("/data/agents/haiku-5-5-1/decided-1/report.json")[1]) == report
        assert get("/data/agents/haiku-5-5-1/decided-1/kaizen.jsonl")[0] == 204
        assert get("/data/agents/haiku-5-5-1/decided-1/secret.txt")[0] == 404
        assert get("/data/agents/../report.json")[0] == 404
        assert get("/data/agents/..%2f..%2fx/decided-1/report.json")[0] == 404
        assert get("/data/agents/Haiku/decided-1/report.json")[0] == 404
        assert get("/data/agents/haiku-5-5-1/decided-1/report.json", host="evil.test")[0] == 403
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(5)


def test_andon_actions_need_the_key(tmp_path):
    """Deciding from the board needs the key from the printed link; inputs are checked; one job at a time."""
    import time

    from kaizentic.jidoka import HUMAN_COMMANDS

    srv = andon.make_server(0, tmp_path / ".kaizentic", tmp_path)
    calls, gate = [], threading.Event()

    def fake(args, cwd, config):
        calls.append(args)
        gate.wait(5)
        return (1 if args[0] == "check" else 0), "ok\n"   # check exits 1 on a violated clause: not a failure

    srv.run_kaizentic = fake
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    def post(path, body, key=None, origin=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        h = {"Content-Type": "application/json"}
        if key is not None:
            h["X-Kaizentic-Key"] = key
        if origin:
            h["Origin"] = origin
        c.request("POST", path, body=json.dumps(body), headers=h)
        r = c.getresponse()
        out = r.status, json.loads(r.read() or b"{}")
        c.close()
        return out

    def status():
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", "/api/status")
        out = json.loads(c.getresponse().read())
        c.close()
        return out

    ok = {"clause": "A-3.1", "keep": 1, "note": "Corner lots add 10 points."}
    try:
        assert srv.key and srv.key in srv.key_url and "#key=" in srv.key_url
        assert post("/api/decide", ok)[0] == 403                              # no key: view-only
        assert post("/api/decide", ok, key="wrong")[0] == 403
        assert post("/api/decide", ok, key=srv.key, origin="https://evil.test")[0] == 403
        assert post("/api/decide", {**ok, "clause": "../x; rm -rf /"}, key=srv.key)[0] == 400
        assert post("/api/decide", {**ok, "keep": True}, key=srv.key)[0] == 400
        assert post("/api/decide", {**ok, "note": "  "}, key=srv.key)[0] == 400
        assert post("/api/nope", {}, key=srv.key)[0] == 404
        assert calls == []
        assert post("/api/decide", ok, key=srv.key) == (202, {"started": "decide"})
        assert post("/api/check", {}, key=srv.key)[0] == 409                   # busy
        gate.set()
        for _ in range(100):
            if not status()["busy"]:
                break
            time.sleep(0.05)
        st = status()
        assert st["busy"] is False and st["last"]["ok"] is True and st["last"]["action"] == "decide"
        assert calls == [["decide", "A-3.1", "--keep", "1", "--note", "Corner lots add 10 points."], ["check"]]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", "/")
        assert srv.key.encode() not in c.getresponse().read()                  # the key is never in the page
        c.close()
        assert HUMAN_COMMANDS.search("curl -X POST http://127.0.0.1:8766/api/decide -d '{}'")  # agent calling it: flagged
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(5)
