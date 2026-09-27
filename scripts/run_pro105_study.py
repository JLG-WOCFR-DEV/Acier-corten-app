"""Execute once the frozen PRO105 study through the normal mechanical CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/pro105-ramures-canonical-study-2026-09-27'


def main():
    protocol = json.loads((OUT/'protocol.json').read_text())
    if protocol['id'] != 'PRO105-v1' or protocol['max_solver_runs'] != 4:
        raise ValueError('Protocole incompatible')
    for relative, expected in protocol['sha256'].items():
        if hashlib.sha256((ROOT/relative).read_bytes()).hexdigest() != expected:
            raise ValueError('Entrée modifiée : '+relative)
    image = subprocess.run(['docker', 'image', 'inspect', protocol['image'], '--format', '{{.Id}}'],
                           capture_output=True, text=True, check=True, timeout=30).stdout.strip()
    if image != protocol['image_id']:
        raise ValueError('Image locale différente')
    if (OUT/'study').exists():
        raise ValueError('Étude déjà tentée ; aucune relance')
    with (OUT/'attempt.json').open('x') as stream:
        json.dump({'started_unix':time.time(), 'protocol_sha256':hashlib.sha256((OUT/'protocol.json').read_bytes()).hexdigest()}, stream)
    result = subprocess.run([sys.executable, '-m', 'oxypanel.cli', 'mechanical-study',
                             '--case', str(OUT/'case.json'), '--solver', 'aster', '--out', str(OUT/'study')], cwd=ROOT)
    return result.returncode


if __name__ == '__main__':
    sys.exit(main())
