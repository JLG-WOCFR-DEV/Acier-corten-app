import io
import json

import pytest

from oxypanel import desktop_worker as worker
from oxypanel.model import InputError


@pytest.mark.parametrize('error,code,exit_code', [
    (InputError('Version future', code='future_schema'), 'future_schema', 2),
    (InputError('Chemin SVG ouvert'), None, 2),
    (KeyboardInterrupt(), 'cancelled', 130),
    (FileNotFoundError('source.png'), 'file_missing', 2),
    (PermissionError('Accès refusé'), 'permission_denied', 2),
])
def test_error_protocol_keeps_cause_code_and_operation(monkeypatch, capsys, error, code, exit_code):
    monkeypatch.setattr(worker.sys, 'stdin', io.StringIO('{"operation":"analyze"}'))
    def fail(request):
        raise error
    monkeypatch.setattr(worker, 'dispatch', fail)
    assert worker.main() == exit_code
    event = json.loads(capsys.readouterr().out)
    assert event['event'] == 'error'
    assert event['data']['operation'] == 'analyze'
    assert event['data'].get('code') == code
    assert event['data']['message']


def test_bad_json_still_emits_an_error(monkeypatch, capsys):
    monkeypatch.setattr(worker.sys, 'stdin', io.StringIO('{broken'))
    assert worker.main() == 2
    assert json.loads(capsys.readouterr().out)['data']['operation'] is None
