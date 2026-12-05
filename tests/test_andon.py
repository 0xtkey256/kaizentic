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
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(5)
