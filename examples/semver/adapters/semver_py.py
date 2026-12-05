"""Adapter: python-semver (pip install semver)."""
import semver


def _v(s: str) -> semver.Version:
    if not isinstance(s, str):
        raise ValueError("not a string")
    return semver.Version.parse(s)  # raises ValueError on invalid input


def parse(s: str) -> dict:
    v = _v(s)
    return {
        "major": v.major, "minor": v.minor, "patch": v.patch,
        "prerelease": v.prerelease.split(".") if v.prerelease else [],
        "build": v.build.split(".") if v.build else [],
    }


def compare(a: str, b: str) -> int:
    return _v(a).compare(_v(b))


def bump(s: str, part: str) -> str:
    v = _v(s)
    return str({"major": v.bump_major, "minor": v.bump_minor, "patch": v.bump_patch}[part]())
