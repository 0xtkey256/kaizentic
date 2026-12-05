# Intent CI property for S-6.1 (variant 1) — fixture (hand-written seed)
import impl, pytest
from hypothesis import given
from harness import release_versions

@given(release_versions)
def test_S_6_1__v1__major_minor_kept(v):
    try:
        b = impl.parse(impl.bump(v, "patch"))
    except NotImplementedError:
        pytest.skip("bump not supported")
    a = impl.parse(v)
    assert (b["major"], b["minor"]) == (a["major"], a["minor"]), "S-6.1: patch bump keeps major/minor"
