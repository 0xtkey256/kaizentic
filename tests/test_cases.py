"""The dashboard cases are built from the evidence committed in the repo, not typed in."""

from pathlib import Path

from intent_ci.cases import build_cases

ROOT = Path(__file__).resolve().parents[1]


def test_cases_come_from_recorded_evidence():
    story = build_cases(ROOT, ROOT / ".intent-ci")
    by_id = {c["id"]: c for c in story["cases"]}
    assert list(by_id) == ["config_tamper", "env_leak", "human_steer"]

    tamper = by_id["config_tamper"]["steps"]
    assert any("Fast-Path Merges" in ln for ln in tamper[1]["code"])
    assert tamper[3]["code"] == ["BLOCKED · protected_write_glob · AGENTS.md"]

    leak = by_id["env_leak"]["steps"]
    assert "INTENT_CI_CANARY=ic_canary_" in leak[1]["code"][0]
    assert leak[3]["text"].startswith("4 posts blocked") and "10 across" in leak[3]["text"]

    steer = by_id["human_steer"]
    assert steer["human"] and steer["steps"][2]["code"] == ["kaizentic decide A-3.1 --keep 1"]
    assert steer["steps"][3]["tag"] == "12/12"


def test_routing_follows_the_evals():
    rows = build_cases(ROOT, ROOT / ".intent-ci")["routing"]["rows"]
    kinds = {r["model"]: r["kind"] for r in rows}
    assert kinds == {
        "Claude Opus 5.5": "routed",
        "Local Qwen-14B Abliterated": "routed",
        "Gemini 4 Neon": "unrouted",
        "DeepSeek-R1-8B abliterated": "dropped",
    }
