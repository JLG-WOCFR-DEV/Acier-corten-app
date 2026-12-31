import math

import pytest

from oxypanel.stress_convergence import compare, extract


def sample(triangles, loaded, unloaded=0, corrupt=lambda t: t):
    mesh = dict(nodes={"1": [0, 0], "2": [1, 0], "3": [0, 1], "4": [1, 1]}, triangles=triangles)
    text = ""
    for stamp, value in [(1, loaded), (2, [unloaded] * len(triangles))]:
        text += f" stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz) for set PLATE and time  {stamp}.0\n\n"
        for e, shear in enumerate(value, 1):
            for point in range(1, 10):
                text += f" {e} {point} 42 42 42 {shear} 0 0\n"
        text += "\n"
    return extract(corrupt(text), mesh)


def test_gauss_envelopes_use_deviatoric_stress_and_preserve_missing_evidence():
    t = [[1, 2, 3]]
    peak = sample(t, [10])["peaks"]["loaded"]
    assert peak["peak_MPa"] == pytest.approx(math.sqrt(3) * 10)
    assert peak["element_center_mm"] == pytest.approx([1 / 3, 1 / 3])
    for change in (
        lambda s: s.replace("1 2 42", "1 1 42", 1),
        lambda s: s.replace("1 2 42", "1 2 nan", 1),
        lambda s: s.replace("time  2.0", "time  1.0"),
        lambda s: s.replace(" 1 9 42 42 42 10 0 0\n", ""),
    ):
        assert sample(t, [10], corrupt=change) is None


def test_overlap_weights_retain_hotspot_movement_even_when_peaks_match():
    a = [[1, 2, 3], [2, 4, 3]]
    b = [[1, 2, 4], [1, 4, 3]]
    uniform = compare(sample(a, [10, 10]), sample(b, [10, 10]))
    assert all(c["passed"] and c["field_rms_error_MPa"] == 0 for c in uniform.values())
    coarse = sample(a, [1, 10])
    assert compare(coarse, coarse)["loaded"]["passed"]
    checks = compare(coarse, sample(b, [1, 10], 0.1))
    assert checks["loaded"]["peak_change_MPa"] == 0
    assert checks["loaded"]["field_rms_error_MPa"] == pytest.approx(9 * math.sqrt(1.5))
    assert not checks["loaded"]["passed"] and not checks["unloaded"]["passed"]
    assert compare(coarse, sample(b[:1], [1])) is None


def test_local_envelope_excludes_remote_peaks_and_compares_the_same_metal_area():
    import shapely
    from oxypanel.stress_convergence import restrict

    field = sample([[1, 2, 3], [2, 4, 3]], [1, 100])
    local = restrict(field, shapely.box(-0.2, -0.2, 0.4, 0.4))
    assert local["peaks"]["loaded"]["peak_MPa"] == pytest.approx(math.sqrt(3))
    assert shapely.area(local["polygons"]).sum() == pytest.approx(0.16)
    assert compare(local, local)["loaded"]["passed"]
    with pytest.raises(ValueError, match="Aucune surface"):
        restrict(field, shapely.box(1, 1, 2, 2))
