# Intent CI property for S-7.1 (variant 1) — fixture (hand-written seed)
import impl, pytest
from hypothesis import given
from harness import versions

@given(versions)
def test_S_7_1__v1__patch_reset(v):
    try:
        b = impl.parse(impl.bump(v, "minor"))
    except NotImplementedError:
        pytest.skip("bump not supported")
    assert b["patch"] == 0, "S-7.1: minor bump resets patch to 0"
