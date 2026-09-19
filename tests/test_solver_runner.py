"""Replay the actual Code_Aster 18 diagnostic at the container-result boundary."""
import io
import subprocess
import tarfile
import pytest
from scripts import run_solvers


@pytest.mark.parametrize('diagnostic,code,with_tables,expected', [
    ('OK', 0, True, True),
    ('<I>_OK', 0, True, True),
    ('<S>_ERROR', 1, True, False),
    ('<A>_ALARM', 0, True, False),
    ('OK', 0, False, False),
])
def test_aster_diagnostic_and_output_tables(tmp_path, monkeypatch, diagnostic, code, with_tables, expected):
    for name in ('panel.comm', 'panel.mail', 'panel.export'):
        (tmp_path / name).write_text('benchmark input\n')
    files = {'aster.log':f'execution ended (command file #1): {diagnostic}\n--- DIAGNOSTIC JOB : {diagnostic}\n',
             'process-exit.txt':str(code)}
    if with_tables:
        files.update({'aster-displacements.txt':'NOEUD DZ\nN1 0.021\n',
                      'aster-reactions.txt':'NOEUD DZ\nN2 -0.09\n'})
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as archive:
        for name, value in files.items():
            data = value.encode()
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    def fake_docker(args, **kwargs):
        if args[1] == 'info':
            return subprocess.CompletedProcess(args, 0, stdout='x86_64\n', stderr='')
        return subprocess.CompletedProcess(args, 0, stdout=stream.getvalue(), stderr=b'')
    monkeypatch.setattr(run_solvers.subprocess, 'run', fake_docker)
    assert run_solvers.run(tmp_path, 'aster') is expected
