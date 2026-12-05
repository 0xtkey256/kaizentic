"""Adapter: semantic_version (pip install semantic_version)."""
import semantic_version as sv


def _v(s: str) -> sv.Version:
    if not isinstance(s, str):
        raise ValueError("not a string")
    return sv.Version(s)  # raises ValueError on invalid input


def parse(s: str) -> dict:
    v = _v(s)
    return {"major": v.major, "minor": v.minor, "patch": v.patch,
            "prerelease": list(v.prerelease), "build": list(v.build)}


def compare(a: str, b: str) -> int:
    x, y = _v(a), _v(b)
    return (x > y) - (x < y)


def bump(s: str, part: str) -> str:
    v = _v(s)
    return str({"major": v.next_major, "minor": v.next_minor, "patch": v.next_patch}[part]())
