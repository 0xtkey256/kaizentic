"""Offline tests for kaizentic init / doctor."""
from pathlib import Path

from kaizentic import onboard, split
from kaizentic.cli import load_config

EX = Path(__file__).resolve().parent.parent / "examples"


def test_init_finds_the_spec_and_writes_a_brief(tmp_path):
    brief = onboard.init_brief(EX / "semver", tmp_path)
    assert "`spec_paraphrase.md`" in brief and "kaizentic doctor" in brief and "harness.py" in brief


def test_doctor_passes_on_cityhall(monkeypatch):
    monkeypatch.chdir(EX / "cityhall")
    checks = onboard.doctor(load_config("kaizentic.toml"), split.split_rules)
    assert all(good for good, _ in checks), [m for g, m in checks if not g]
