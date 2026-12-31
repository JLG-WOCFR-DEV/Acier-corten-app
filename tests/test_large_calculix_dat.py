"""Keep the larger integration-point export opt-in and limited to CalculiX DAT."""

import io
import subprocess
import tarfile

import pytest

from oxypanel import solver_runner


@pytest.mark.parametrize(
    ("name", "mib", "enabled", "accepted"),
    (
        ("panel.dat", 150, False, False),
        ("panel.dat", 150, True, True),
        ("panel.dat", 193, True, False),
        ("panel.frd", 150, True, False),
    ),
)
def test_result_archive_keeps_file_caps(tmp_path, monkeypatch, name, mib, enabled, accepted):
    (tmp_path / "panel.inp").write_text("benchmark input")
    content = {"calculix.log": b"Job finished", "process-exit.txt": b"0", "panel.dat": b"data", name: b"data"}
    output = io.BytesIO()
    original_open = tarfile.open
    with original_open(fileobj=output, mode="w") as archive:
        for path, data in content.items():
            member = tarfile.TarInfo(path)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))

    def open_archive(*args, **kwargs):
        archive = original_open(*args, **kwargs)
        if kwargs["mode"] == "r:":
            # Exercise the metadata boundary without allocating a large output file.
            archive.extractfile = lambda member: io.BytesIO(content[member.name])
            members = archive.getmembers()
            for member in members:
                if member.name == name:
                    member.size = mib * 1024**2
        return archive

    def fake_docker(args, **kwargs):
        stdout, stderr = ("test-image\n", "") if args[1] == "image" else (output.getvalue(), b"")
        return subprocess.CompletedProcess(args, 0, stdout=stdout, stderr=stderr)

    monkeypatch.setattr(solver_runner.tarfile, "open", open_archive)
    monkeypatch.setattr(solver_runner.subprocess, "run", fake_docker)
    result = solver_runner.execute(tmp_path, "calculix", large_calculix_dat=enabled)
    assert (result["execution_status"] == "completed") is accepted
    assert (tmp_path / "calculix" / name).is_file() is accepted
