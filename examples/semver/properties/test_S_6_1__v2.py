# Kaizentic property for S-6.1 (variant 2) — fixture (hand-written seed)
# Edge-case angle: "incremented" read literally, including pre-release versions.
import impl, pytest
from hypothesis import given
from harness import versions

@given(versions)
def test_S_6_1__v2__patch_goes_up_by_one(v):
    try:
        b = impl.parse(impl.bump(v, "patch"))
    except NotImplementedError:
        pytest.skip("bump not supported")
    a = impl.parse(v)
    assert (b["major"], b["minor"], b["patch"]) == (a["major"], a["minor"], a["patch"] + 1), \
        "S-6.1: patch must be incremented by one, major/minor unchanged"
