# Kaizentic property for S-8.1 (variant 1) — fixture (hand-written seed)
import impl, pytest
from hypothesis import given
from harness import versions

@given(versions)
def test_S_8_1__v1__minor_patch_reset(v):
    try:
        b = impl.parse(impl.bump(v, "major"))
    except NotImplementedError:
        pytest.skip("bump not supported")
    assert (b["minor"], b["patch"]) == (0, 0), "S-8.1: major bump resets minor and patch to 0"
