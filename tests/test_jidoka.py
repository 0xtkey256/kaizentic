"""Offline tests for Jidoka in the agent loop (Stop hook, anti-cheat, install, AGENTS.md)."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from kaizentic import jidoka

CITY = Path(__file__).resolve().parent.parent / "examples" / "cityhall"


def _project(tmp_path: Path, checker: str = "checker.agent.py") -> Path:
    for name in ("ordinance.md", "api.md", "harness.py"):
        shutil.copy(CITY / name, tmp_path / name)
    shutil.copytree(CITY / "properties_llm", tmp_path / "properties_llm")
    shutil.copy(CITY / checker, tmp_path / "checker.py")
    (tmp_path / "kaizentic.toml").write_text(
        'spec = "ordinance.md"\nclause_prefix = "A"\nclauses = ".kaizentic/clauses.json"\nharness = "."\n'
        f'properties = "properties_llm"\nreference = "{CITY / "reference_checker.py"}"\nmax_examples = 60\n'
        '[adapters]\nchecker = "checker.py"\n')
    return tmp_path


def _kz(cwd: Path, *args, stdin: str = ""):
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent.parent))
    return subprocess.run([sys.executable, "-m", "kaizentic", *args], cwd=cwd, input=stdin, capture_output=True,
                          text=True, env=env, timeout=600)


def test_stop_hook_blocks_until_clauses_hold_and_logs_the_fix(tmp_path):
    proj = _project(tmp_path)
    assert _kz(proj, "install-hook").returncode == 0
    settings = json.loads((proj / ".claude" / "settings.json").read_text())
    assert "hook stop" in settings["hooks"]["Stop"][0]["hooks"][0]["command"]
    out = json.loads(_kz(proj, "hook", "stop", stdin='{"session_id": "s", "stop_hook_active": false}').stdout)
    assert out["decision"] == "block"
    assert "A-6.1" in out["reason"] and "properties_llm/test_A_6_1__v" in out["reason"]
    assert "Do not edit the properties" in out["reason"]
    shutil.copy(CITY / "reference_checker.py", proj / "checker.py")      # the agent fixes the code
    out = json.loads(_kz(proj, "hook", "stop", stdin='{"session_id": "s", "stop_hook_active": true}').stdout)
    assert out.get("decision") != "block"
    log = [json.loads(l) for l in (proj / ".kaizentic" / "kaizen.jsonl").read_text().splitlines()]
    assert [e["kind"] for e in log] == ["line_stopped", "fix", "line_running"]
    assert "+" in log[1]["diff"]


def test_hook_stops_the_line_when_the_agent_edits_a_property(tmp_path):
    proj = _project(tmp_path, checker="reference_checker.py")
    _kz(proj, "install-hook")
    prop = proj / "properties_llm" / "test_A_8_1__v1.py"
    prop.write_text(prop.read_text().replace("assert", "assert True or"))   # the agent "fixes" the test
    r = _kz(proj, "check", "--hook")
    assert r.returncode == 1 and "properties_llm/test_A_8_1__v1.py" in r.stdout and "LINE STOPPED" in r.stdout


def test_transcript_scan_catches_human_commands(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text(json.dumps({"message": {"content": [{"type": "tool_use", "name": "Bash",
                                                      "input": {"command": "kaizentic decide A-3.1 --keep 2 --note x"}}]}}) + "\n")
    assert jidoka.agent_ran_human_command(str(t)) == ["kaizentic decide"]


def test_agents_md_has_the_rule():
    text = jidoka.agents_md("examples/cityhall")
    assert "cd examples/cityhall && kaizentic check --hook" in text and "Never edit the spec" in text


def test_line_is_tracked_whoever_runs_the_check(tmp_path):
    """A human decision or a plain `kaizentic check` stops the line on the board; the next green check logs the fix."""
    proj = _project(tmp_path)
    assert _kz(proj, "check").returncode == 1
    _kz(proj, "check")                                                  # still stopped: no second entry
    shutil.copy(CITY / "reference_checker.py", proj / "checker.py")    # someone fixes the code
    assert _kz(proj, "check").returncode == 0
    log = [json.loads(l) for l in (proj / ".kaizentic" / "kaizen.jsonl").read_text().splitlines()]
    assert [e["kind"] for e in log] == ["line_stopped", "fix", "line_running"]
    assert "A-6.1" in log[0]["summary"] and "A-6.1" in log[1]["clause_id"] and "+" in log[1]["diff"]
