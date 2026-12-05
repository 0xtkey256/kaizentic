# A typical example-based unit test file, the kind a coding agent writes next to its code.
# Used as the "existing tests" baseline when measuring intent coverage.
import impl


def test_parse_basic():
    assert impl.parse("1.2.3") == {"major": 1, "minor": 2, "patch": 3, "prerelease": [], "build": []}


def test_parse_prerelease():
    assert impl.parse("1.0.0-alpha")["prerelease"] == ["alpha"]


def test_compare_major():
    assert impl.compare("1.0.0", "2.0.0") == -1


def test_compare_equal():
    assert impl.compare("1.2.3", "1.2.3") == 0


def test_prerelease_lower():
    assert impl.compare("1.0.0-alpha", "1.0.0") == -1


def test_bump_patch():
    assert impl.bump("1.2.3", "patch") == "1.2.4"


def test_invalid():
    try:
        impl.parse("not a version")
    except ValueError:
        return
    assert False, "should reject garbage"
