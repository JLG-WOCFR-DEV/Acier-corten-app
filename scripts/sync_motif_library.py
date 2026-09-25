"""Check packaged sources against the reference corpus, or explicitly refresh them."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

from oxypanel.motif_catalog import validate_catalog

ROOT = Path(__file__).resolve().parents[1]
LIBRARY = ROOT/'src'/'oxypanel'/'data'/'motifs'


def synchronize(update=False):
    path = LIBRARY/'catalog.json'
    catalog = validate_catalog(json.loads(path.read_text(encoding='utf-8')))
    changed = []
    for row in catalog['entries']:
        row_changed = False
        for key, hash_key in [('source', 'sourceSha256'), ('thumbnail', 'thumbnailSha256')]:
            name = row[key]
            source = ROOT/'examples'/name
            target = LIBRARY/'sources'/name
            checksum = sha256(source.read_bytes()).hexdigest()
            if (row[hash_key] != checksum or not target.is_file()
                    or sha256(target.read_bytes()).hexdigest() != checksum):
                changed.append(row['id']+':'+key)
                row_changed |= row[hash_key] != checksum
                if update:
                    shutil.copyfile(source, target)
                    row[hash_key] = checksum
        if update and row_changed:
            row['version'] += 1
    if changed and update:
        path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2)+'\n')
    return changed


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--update', action='store_true', help='Copy changed reference files and increment affected motif versions')
    args = parser.parse_args()
    changes = synchronize(args.update)
    print(json.dumps({'updated':args.update, 'differences':changes}, ensure_ascii=False))
    raise SystemExit(1 if changes and not args.update else 0)
