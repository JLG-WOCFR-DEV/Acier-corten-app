import pytest

from oxypanel import stability
from oxypanel.model import InputError


def test_displacements_require_complete_finite_unique_vectors():
    header = " displacements (vx,vy,vz) for set ALLN and time 1.0\n\n"
    row = "    1   0.0 -2.5 0.5\n"

    def read(block):
        return stability._vectors(header + block, "displacements", "ALLN", {1, 2})

    assert read(row + "    2  0 0 0\n")[1][1] == [0, -2.5, 0.5]
    for block in (row, row + row, row + "    2  NaN 0 0\n", row + "    2  0 0\n"):
        assert not read(block)


@pytest.mark.parametrize("amplitude,shape", [(0, "mode_1"), (float("nan"), "mode_1"), (0.4, "unknown")])
def test_invalid_imperfection_is_refused_before_creating_job(tmp_path, amplitude, shape):
    with pytest.raises(InputError):
        stability.study(tmp_path, tmp_path / "job", amplitude, shape)
    assert not (tmp_path / "job").exists()
