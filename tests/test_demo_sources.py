"""A demo must inspect shipped inputs, not regenerate the source collection."""
import json
from pathlib import Path
import shutil
import subprocess
import sys


def test_demo_reads_manifest_and_leaves_reference_sources_unchanged(tmp_path):
    root = Path(__file__).resolve().parents[1]
    scripts = tmp_path/'scripts'
    scripts.mkdir()
    for name in ('run_demo.py', 'create_corpus.py'):
        shutil.copyfile(root/'scripts'/name, scripts/name)
    examples = tmp_path/'examples'
    examples.mkdir()
    # A valid, deliberately different reference must not be replaced by a generator.
    (examples/'07-dense.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 1800">'
        '<path d="M0 0H900V1800H0Z"/></svg>')
    manifest = [{'name': '07-dense', 'source': '07-dense.svg', 'panels': 1,
                 'expected_geometry': 'checked_in_supported_scope'}]
    (examples/'manifest.json').write_text(json.dumps(manifest))
    before = {p.name: p.read_bytes() for p in examples.iterdir()}
    result = subprocess.run([sys.executable, str(scripts/'run_demo.py'), '--out', str(tmp_path/'report')],
                            capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stderr
    assert {p.name: p.read_bytes() for p in examples.iterdir()} == before
    rows = json.loads((tmp_path/'report/summary.json').read_text())
    assert [row['case'] for row in rows] == ['07-dense']
    assert rows[0]['passed_expected_checks']
    assert (tmp_path/'report/07-dense/panel-01.dxf').is_file()
