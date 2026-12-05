"""Isolated batch test execution in real Daytona cloud sandboxes (with local fallback).

Designed for strict cost discipline: spins up ONE ephemeral Daytona VM per eval
batch, runs every untrusted candidate snippet in its own timed subprocess inside
the VM, and ALWAYS deletes the sandbox in `finally:` so zero idle credits burn.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


_REMOTE_HARNESS = r'''
import json, subprocess, sys, tempfile, time
from pathlib import Path

payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
results = []
for item in payload.get("tasks", []):
    tid = item["id"]
    code = item["script"]
    timeout_s = int(item.get("timeout_s", 6))
    t0 = time.perf_counter()
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tpath = tf.name
    try:
        proc = subprocess.run(
            [sys.executable, tpath],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        ok = proc.returncode == 0
        err = (proc.stderr or proc.stdout or "").strip()[-400:]
    except subprocess.TimeoutExpired:
        ok = False
        err = f"Timed out after {timeout_s}s"
    except Exception as exc:
        ok = False
        err = str(exc)[:300]
    finally:
        try:
            Path(tpath).unlink()
        except OSError:
            pass
    results.append({
        "id": tid,
        "ok": ok,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        "error": "" if ok else err,
    })

print("__KAIZENTIC_BATCH_START__")
print(json.dumps({"results": results}))
print("__KAIZENTIC_BATCH_END__")
'''


def _load_api_key(key_file: str | Path | None = None) -> str | None:
    env_key = os.environ.get("DAYTONA_API_KEY", "").strip()
    if env_key:
        return env_key
    kf = key_file or os.environ.get("DAYTONA_API_KEY_FILE")
    if kf and Path(kf).is_file():
        return Path(kf).read_text(encoding="utf-8").strip() or None
    return None


def _parse_batch_output(raw: str) -> list[dict[str, Any]]:
    start = raw.find("__KAIZENTIC_BATCH_START__")
    end = raw.find("__KAIZENTIC_BATCH_END__")
    if start == -1 or end == -1 or end <= start:
        raise RuntimeError(f"Malformed sandbox runner output: {raw[-300:]}")
    body = raw[start + len("__KAIZENTIC_BATCH_START__") : end].strip()
    data = json.loads(body)
    return list(data.get("results") or [])


def run_batch_isolated(
    tasks: list[dict[str, Any]],
    *,
    prefer_daytona: bool = True,
    key_file: str | Path | None = None,
    label: str = "eval",
) -> dict[str, Any]:
    """Run a batch of isolated Python verification scripts in a Daytona VM (or local sandbox fallback).

    Each task dict must have: `id` (str), `script` (str), optional `timeout_s` (int).
    Returns `{backend, sandbox_id, host_info, elapsed_s, results: [{id, ok, elapsed_ms, error}]}`.
    """
    t0 = time.perf_counter()
    if not tasks:
        return {"backend": "noop", "sandbox_id": None, "host_info": "", "elapsed_s": 0.0, "results": []}

    api_key = _load_api_key(key_file) if prefer_daytona else None
    if api_key:
        try:
            return _run_in_daytona(tasks, api_key=api_key, label=label, t0=t0)
        except Exception as exc:
            # Never crash the whole eval run on transient cloud hiccup; record reason and fall back.
            fallback = _run_local(tasks, t0=t0)
            fallback["daytona_fallback_reason"] = str(exc)[:200]
            return fallback

    return _run_local(tasks, t0=t0)


def _run_in_daytona(
    tasks: list[dict[str, Any]],
    *,
    api_key: str,
    label: str,
    t0: float,
) -> dict[str, Any]:
    import daytona  # lazy import so offline installs without daytona still work

    client = daytona.Daytona(daytona.DaytonaConfig(api_key=api_key))
    sb = client.v0.create()
    sandbox_id = str(getattr(sb, "id", "unknown"))
    try:
        info = sb.process.exec("python3 --version && uname -srm")
        host_info = " · ".join(line.strip() for line in (info.result or "").splitlines() if line.strip())

        payload_b64 = base64.b64encode(json.dumps({"label": label, "tasks": tasks}).encode("utf-8")).decode("ascii")
        harness_b64 = base64.b64encode(_REMOTE_HARNESS.encode("utf-8")).decode("ascii")

        # Chunk-safe write via Python stdin/file inside the VM (handles large multi-model batches cleanly)
        setup_cmd = (
            "python3 -c \""
            "import base64, pathlib; "
            f"pathlib.Path('/tmp/k_harness.py').write_bytes(base64.b64decode('{harness_b64}')); "
            f"pathlib.Path('/tmp/k_payload.json').write_bytes(base64.b64decode('{payload_b64}'))"
            "\" && python3 /tmp/k_harness.py /tmp/k_payload.json"
        )
        # If payload is very large (>60KB), write via Daytona fs API instead of command line
        if len(payload_b64) > 55_000 and hasattr(sb, "fs"):
            sb.fs.upload_file(_REMOTE_HARNESS.encode("utf-8"), "/tmp/k_harness.py")
            sb.fs.upload_file(json.dumps({"label": label, "tasks": tasks}).encode("utf-8"), "/tmp/k_payload.json")
            exec_res = sb.process.exec("python3 /tmp/k_harness.py /tmp/k_payload.json")
        else:
            exec_res = sb.process.exec(setup_cmd)

        results = _parse_batch_output(exec_res.result or "")
        return {
            "backend": "daytona",
            "sandbox_id": sandbox_id,
            "host_info": host_info,
            "elapsed_s": round(time.perf_counter() - t0, 2),
            "results": results,
        }
    finally:
        try:
            client.v0.delete(sb)
        except Exception:
            pass


def _run_local(tasks: list[dict[str, Any]], *, t0: float) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="kaizentic-batch-") as tmp:
        td = Path(tmp)
        harness = td / "k_harness.py"
        payload = td / "k_payload.json"
        harness.write_text(_REMOTE_HARNESS, encoding="utf-8")
        payload.write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(harness), str(payload)],
            capture_output=True,
            text=True,
            timeout=max(30, len(tasks) * 8),
        )
        results = _parse_batch_output(proc.stdout or "")
    return {
        "backend": "local_sandbox",
        "sandbox_id": None,
        "host_info": f"Python {sys.version.split()[0]} · local",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "results": results,
    }
