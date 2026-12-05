"""Isolated batch test execution for untrusted, model-written code (exploit PoCs, fixes, HumanEval).

Backends, most isolated first:
  1. Daytona cloud VM (DAYTONA_API_KEY): ONE ephemeral VM per eval batch, every snippet in its own timed
     subprocess, the sandbox ALWAYS deleted in `finally:` so zero idle credits burn.
  2. Docker container (docker CLI + a running daemon): no network, read-only root, all capabilities
     dropped, no new privileges, unprivileged user, memory / CPU / process limits, no host folders mounted,
     never pulls an image by itself (`docker pull python:3.12-slim` once, or set KAIZENTIC_SANDBOX_IMAGE).
  3. This machine, ONLY when the caller passes allow_host=True or KAIZENTIC_ALLOW_HOST_EXEC=1.

With none of them available the batch is refused, not run: a pickle gadget or a command-injection PoC
written by a model (some of them abliterated) must never execute on a developer's laptop by accident.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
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
    allow_host: bool | None = None,
) -> dict[str, Any]:
    """Run a batch of untrusted Python verification scripts in the most isolated backend available.

    Daytona VM -> Docker container (no network) -> this machine (only with allow_host=True or
    KAIZENTIC_ALLOW_HOST_EXEC=1) -> refused. Each task dict must have: `id` (str), `script` (str),
    optional `timeout_s` (int). Returns `{backend, sandbox_id, host_info, elapsed_s, results:
    [{id, ok, elapsed_ms, error}]}`; `daytona_fallback_reason` says why a more isolated backend was skipped.
    """
    t0 = time.perf_counter()
    if not tasks:
        return {"backend": "noop", "sandbox_id": None, "host_info": "", "elapsed_s": 0.0, "results": []}

    reasons: list[str] = []
    api_key = _load_api_key(key_file) if prefer_daytona else None
    if api_key:
        try:
            return _run_in_daytona(tasks, api_key=api_key, label=label, t0=t0)
        except Exception as exc:  # transient cloud hiccup: try the next isolated backend, never crash the eval
            reasons.append(f"daytona: {str(exc)[:200]}")
    elif prefer_daytona:
        reasons.append("daytona: no DAYTONA_API_KEY")

    docker = _docker_bin()
    if docker:
        try:
            return _with_reasons(_run_in_docker(tasks, docker=docker, t0=t0), reasons)
        except Exception as exc:
            reasons.append(f"docker: {str(exc)[:200]}")
    else:
        reasons.append("docker: no docker CLI or daemon")

    if allow_host is None:
        allow_host = os.environ.get("KAIZENTIC_ALLOW_HOST_EXEC", "") == "1"
    if allow_host:
        print("WARNING: running model-written code directly on this machine (no sandbox): "
              + "; ".join(reasons), file=sys.stderr)
        return _with_reasons(_run_local(tasks, t0=t0), reasons)
    return _refused(tasks, t0=t0, reasons=reasons)


def _with_reasons(res: dict[str, Any], reasons: list[str]) -> dict[str, Any]:
    if reasons:
        res["daytona_fallback_reason"] = "; ".join(reasons)[:400]
    return res


def _refused(tasks: list[dict[str, Any]], *, t0: float, reasons: list[str]) -> dict[str, Any]:
    why = ("not run: no isolated backend (" + "; ".join(reasons) + "). Set DAYTONA_API_KEY or start Docker; "
           "KAIZENTIC_ALLOW_HOST_EXEC=1 runs the model-written code on this machine instead")
    return {
        "backend": "refused",
        "sandbox_id": None,
        "host_info": "",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "results": [{"id": t["id"], "ok": False, "elapsed_ms": 0.0, "error": why} for t in tasks],
        "daytona_fallback_reason": "; ".join(reasons)[:400],
    }


# ------------------------------------------------------------------ Docker
DOCKER_IMAGE = "python:3.12-slim"
# Runs inside the container: the harness and the batch arrive on stdin, nothing is mounted from the host.
_DOCKER_BOOTSTRAP = (
    "import json, pathlib, sys, tempfile; d = json.load(sys.stdin); "
    "p = pathlib.Path(tempfile.mkdtemp()) / 'k_payload.json'; p.write_text(json.dumps(d['payload'])); "
    "sys.argv = ['k_harness.py', str(p)]; exec(compile(d['harness'], 'k_harness.py', 'exec'))"
)


def _docker_bin() -> str | None:
    """The docker CLI, if its daemon answers (KAIZENTIC_DOCKER_BIN overrides the binary)."""
    exe = shutil.which(os.environ.get("KAIZENTIC_DOCKER_BIN", "docker"))
    if not exe:
        return None
    try:
        ok = subprocess.run([exe, "info", "--format", "{{.ServerVersion}}"], capture_output=True, text=True,
                            timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return None
    return exe if ok else None


def docker_command(docker: str, image: str) -> list[str]:
    """`docker run` for untrusted code: no network, nothing mounted, nothing writable but a small /tmp."""
    return [docker, "run", "--rm", "-i", "--pull", "never",
            "--network", "none", "--read-only", "--tmpfs", "/tmp:rw,nosuid,size=64m",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "65534:65534",
            "--pids-limit", "128", "--memory", "512m", "--cpus", "1",
            image, "python", "-c", _DOCKER_BOOTSTRAP]


def _run_in_docker(tasks: list[dict[str, Any]], *, docker: str, t0: float) -> dict[str, Any]:
    image = os.environ.get("KAIZENTIC_SANDBOX_IMAGE", DOCKER_IMAGE)
    stdin = json.dumps({"harness": _REMOTE_HARNESS, "payload": {"tasks": tasks}})
    proc = subprocess.run(docker_command(docker, image), input=stdin, capture_output=True, text=True,
                          timeout=max(60, len(tasks) * 8 + 30))
    if "__KAIZENTIC_BATCH_START__" not in (proc.stdout or ""):
        raise RuntimeError(f"exit {proc.returncode}: {(proc.stderr or proc.stdout or '').strip()[-200:]}"
                           + (f" (pull it once: docker pull {image})" if "No such image" in (proc.stderr or "") else ""))
    return {
        "backend": "docker",
        "sandbox_id": None,
        "host_info": f"{image} · no network · read-only",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "results": _parse_batch_output(proc.stdout or ""),
    }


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
        "backend": "host",
        "sandbox_id": None,
        "host_info": f"Python {sys.version.split()[0]} · this machine, not isolated",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "results": results,
    }
