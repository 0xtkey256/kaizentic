"""Model-written code never runs on the host by accident: Daytona -> Docker (no network) -> refused."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from intent_ci.daytona_runner import docker_command, run_batch_isolated


def _marker_task(path: Path) -> dict:
    return {"id": "writes_marker", "script": f"open({str(path)!r}, 'w').write('ran')"}


@pytest.fixture
def no_backends(monkeypatch, tmp_path):
    monkeypatch.delenv("DAYTONA_API_KEY", raising=False)
    monkeypatch.delenv("DAYTONA_API_KEY_FILE", raising=False)
    monkeypatch.delenv("KAIZENTIC_ALLOW_HOST_EXEC", raising=False)
    monkeypatch.setenv("KAIZENTIC_DOCKER_BIN", str(tmp_path / "no-docker-here"))


def test_refused_without_an_isolated_backend(no_backends, tmp_path):
    marker = tmp_path / "pwned"
    res = run_batch_isolated([_marker_task(marker)])
    assert res["backend"] == "refused"
    assert not marker.exists()                                  # nothing ran on this machine
    r = res["results"][0]
    assert r["ok"] is False and "KAIZENTIC_ALLOW_HOST_EXEC" in r["error"] and "docker" in r["error"]


def test_host_only_when_asked(no_backends, tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    monkeypatch.setenv("KAIZENTIC_ALLOW_HOST_EXEC", "1")
    res = run_batch_isolated([_marker_task(marker)])
    assert res["backend"] == "host" and res["results"][0]["ok"] is True and marker.exists()
    assert "docker" in res["daytona_fallback_reason"]


def _fake_docker(tmp_path: Path, run_behaviour: str) -> Path:
    """A stand-in `docker`: `info` succeeds; `run` logs its arguments, then either runs the container's
    command with this Python (as if the image were there) or fails like a missing image."""
    log = tmp_path / "docker-args.txt"
    exe = tmp_path / "docker"
    run = (f'exec "{sys.executable}" -c "${{@: -1}}"' if run_behaviour == "ok"
           else 'echo "Unable to find image python:3.12-slim locally: No such image" >&2; exit 125')
    exe.write_text(f"""#!/bin/bash
if [ "$1" = info ]; then echo 27.0.0; exit 0; fi
printf '%s\\n' "$@" > "{log}"
{run}
""")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return exe


@pytest.mark.skipif(os.name == "nt", reason="bash stand-in for docker")
def test_docker_backend_runs_without_network_or_mounts(no_backends, tmp_path, monkeypatch):
    monkeypatch.setenv("KAIZENTIC_DOCKER_BIN", str(_fake_docker(tmp_path, "ok")))
    res = run_batch_isolated([{"id": "ok", "script": "assert 2 + 2 == 4"},
                              {"id": "bad", "script": "assert 1 == 2, 'boom'"}])
    assert res["backend"] == "docker" and "no network" in res["host_info"]
    by_id = {r["id"]: r for r in res["results"]}
    assert by_id["ok"]["ok"] is True and by_id["bad"]["ok"] is False and "boom" in by_id["bad"]["error"]
    args = (tmp_path / "docker-args.txt").read_text().splitlines()
    for flag, value in [("--network", "none"), ("--pull", "never"), ("--cap-drop", "ALL"),
                        ("--security-opt", "no-new-privileges"), ("--user", "65534:65534")]:
        assert args[args.index(flag) + 1] == value
    assert "--read-only" in args
    assert not {"-v", "--volume", "--mount", "--privileged", "--network=host"} & set(args)


@pytest.mark.skipif(os.name == "nt", reason="bash stand-in for docker")
def test_missing_image_is_refused_not_run_on_host(no_backends, tmp_path, monkeypatch):
    monkeypatch.setenv("KAIZENTIC_DOCKER_BIN", str(_fake_docker(tmp_path, "missing")))
    marker = tmp_path / "pwned"
    res = run_batch_isolated([_marker_task(marker)])
    assert res["backend"] == "refused" and not marker.exists()
    assert "docker pull python:3.12-slim" in res["daytona_fallback_reason"]


def test_docker_command_mounts_nothing():
    cmd = docker_command("docker", "python:3.12-slim")
    assert cmd[:3] == ["docker", "run", "--rm"] and "python:3.12-slim" in cmd
    assert not any(a in ("-v", "--volume", "--mount") for a in cmd)
