"""Local build receipt: prevent installing an old desktop with current sources.

This is a consistency check, not a signature or a claim of UI acceptance.
"""
import argparse
import json
from pathlib import Path
from .mechanical_case import file_digest
from .model import InputError


def input_files(source):
    source = Path(source)
    paths = []
    for folder in ('desktop/src', 'desktop/public', 'desktop/src-tauri/src',
                   'desktop/src-tauri/capabilities', 'desktop/src-tauri/icons', 'src/oxypanel/data/motifs'):
        paths.extend(path for path in (source/folder).rglob('*') if path.is_file())
    # Rust crates shared by the shells (crates/acier-worker): their sources are build inputs too.
    paths.extend(path for path in (source/'crates').rglob('*')
                 if path.is_file() and 'target' not in path.relative_to(source/'crates').parts)
    for name in ('index.html', 'package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts', 'bundlePlugins.ts',
                 'src-tauri/Cargo.toml', 'src-tauri/Cargo.lock', 'src-tauri/tauri.conf.json', 'src-tauri/build.rs'):
        path = source/'desktop'/name
        if not path.is_file():
            raise InputError(f'Entrée de construction absente : {path}')
        paths.append(path)
    return {str(path.relative_to(source)): file_digest(path) for path in sorted(paths)}


def receipt_path(binary):
    return Path(str(binary)+'.build.json')


def record(source, binary, before):
    current = input_files(source)
    if current != before:
        raise InputError('Sources modifiées pendant la construction ; reconstruire l’interface.')
    if not Path(binary).is_file():
        raise InputError('Binaire compilé absent.')
    dist = Path(source)/'desktop'/'dist'
    if not (dist/'index.html').is_file():
        raise InputError('Interface compilée absente.')
    evidence = {'schema_version': 1, 'kind': 'DesktopBuildReceipt', 'inputs': current,
                'binary_sha256': file_digest(binary),
                'frontend': {str(p.relative_to(dist)): file_digest(p) for p in sorted(dist.rglob('*')) if p.is_file()},
                'command': 'scripts/build-desktop.sh (custom-protocol)',
                'native_ui_tested': False}
    receipt_path(binary).write_text(json.dumps(evidence, ensure_ascii=False, indent=2)+'\n')
    return evidence


def verify(source, binary):
    try:
        evidence = json.loads(receipt_path(binary).read_text())
        if not isinstance(evidence, dict) or evidence.get('schema_version') != 1 or evidence.get('kind') != 'DesktopBuildReceipt':
            raise ValueError('format de preuve non reconnu')
        if evidence['binary_sha256'] != file_digest(binary):
            raise ValueError('binaire différent de celui construit')
        if evidence['inputs'] != input_files(source):
            raise ValueError('sources plus récentes ou différentes du binaire')
        return evidence
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise InputError(f'Interface non vérifiée : {exc}. Exécuter scripts/build-desktop.sh avant l’installation.') from exc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=['snapshot', 'record'])
    parser.add_argument('--source', required=True)
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--binary')
    args = parser.parse_args()
    if args.operation == 'snapshot':
        Path(args.snapshot).write_text(json.dumps(input_files(args.source)))
    else:
        if not args.binary:
            parser.error('--binary requis')
        record(args.source, args.binary, json.loads(Path(args.snapshot).read_text()))


if __name__ == '__main__':
    main()
