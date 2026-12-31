import json

import pytest

from oxypanel import runtime_identity as runtime
from oxypanel.releases import activate
from test_releases import release


def running(monkeypatch, root, version='0.1.0'):
    monkeypatch.setattr(runtime.sys, 'prefix', str(root/'lib/acier-corten'))
    monkeypatch.setattr(runtime.sys, 'executable', str(root/'lib/acier-corten/bin/python'))
    monkeypatch.setattr(runtime.oxypanel, '__file__', str(root/'package/__init__.py'))
    monkeypatch.setattr(runtime.metadata, 'version', lambda name: version)


def test_running_release_survives_switch_of_current_pointer(tmp_path, monkeypatch):
    first, root = release(tmp_path, 1)
    second, _ = release(tmp_path, 2)
    activate(tmp_path, first)
    running(monkeypatch, root)
    activate(tmp_path, second)
    result = runtime.worker_identity()
    assert result['release_id'] == first
    assert result['state'] == 'verified'
    assert result['executable'] == str(root/'lib/acier-corten/bin/python')


@pytest.mark.parametrize('fault', ['package', 'metadata', 'bytes', 'json', 'manifest_absent'])
def test_bad_or_incomplete_installation_never_claims_verification(tmp_path, monkeypatch, fault):
    _, root = release(tmp_path, 1)
    running(monkeypatch, root)
    if fault == 'package':
        monkeypatch.setattr(runtime.oxypanel, '__file__', str(tmp_path/'checkout/__init__.py'))
    elif fault == 'metadata':
        monkeypatch.setattr(runtime.metadata, 'version', lambda name: '9.0.0')
    elif fault == 'bytes':
        (root/'package/__init__.py').write_text('modified')
    elif fault == 'json':
        (root/'release.json').write_text('{')
    else:
        (root/'release.json').unlink()
    result = runtime.worker_identity()
    assert result['state'] == ('unverified' if fault == 'manifest_absent' else 'invalid')
    assert result['detail']
    assert 'expected_desktop' not in result


def test_absent_package_metadata_and_unversioned_environment(tmp_path, monkeypatch):
    def missing(name):
        raise runtime.metadata.PackageNotFoundError(name)
    monkeypatch.setattr(runtime.metadata, 'version', missing)
    monkeypatch.setattr(runtime.sys, 'prefix', str(tmp_path/'venv'))
    result = runtime.worker_identity()
    assert result['version'] is None
    assert result['state'] == 'unversioned'
    assert result['release_id'] is None


def test_desktop_path_requires_tracked_binary(tmp_path, monkeypatch):
    from oxypanel.mechanical_case import file_digest
    _, root = release(tmp_path, 1)
    running(monkeypatch, root)
    binary = root / 'bin/acier-corten-desktop.bin'
    binary.parent.mkdir()
    binary.write_text('desktop')
    manifest = root/'release.json'
    proof = json.loads(manifest.read_text())
    proof['desktop_binary'] = True
    proof['files']['bin/acier-corten-desktop.bin'] = file_digest(binary)
    manifest.write_text(json.dumps(proof))
    result = runtime.worker_identity()
    assert result['state'] == 'verified'
    assert result['expected_desktop'] == str(binary)
    binary.write_text('changed')
    assert runtime.worker_identity()['state'] == 'invalid'
