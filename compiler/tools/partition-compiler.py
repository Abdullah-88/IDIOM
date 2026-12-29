#!/usr/bin/env python3
"""Reversible byte-level source partitioning, not semantic module compilation."""
import argparse
import hashlib
import json
from pathlib import Path

PARTS = ('00-prefix.idiom.part', '10-layout-graph.idiom.part', '20-suffix.idiom.part')
START = b'    blueprint SGEdge defines\n'
END = b'    routine cycle_name of type calculation '

def sha(data):
    return hashlib.sha256(data).hexdigest()

def split(src, directory):
    data = src.read_bytes()
    if data.count(START) != 1 or data.count(END) != 1:
        raise ValueError('expected unique source partition anchors')
    i, j = data.index(START), data.index(END)
    if i >= j:
        raise ValueError('partition anchors out of order')
    directory.mkdir()
    manifest = {'schema': 1, 'source_sha256': sha(data), 'parts': []}
    for name, part in zip(PARTS, (data[:i], data[i:j], data[j:])):
        (directory / name).write_bytes(part)
        manifest['parts'].append({'name': name, 'bytes': len(part), 'sha256': sha(part)})
    (directory / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')

def join(directory, dest):
    m = json.loads((directory / 'manifest.json').read_text())
    if m.get('schema') != 1 or tuple(p['name'] for p in m['parts']) != PARTS:
        raise ValueError('unexpected partition inventory/order')
    data = []
    for p in m['parts']:
        f = directory / p['name']
        if f.is_symlink() or not f.is_file():
            raise ValueError('expected regular partition file')
        b = f.read_bytes()
        if len(b) != p['bytes'] or sha(b) != p['sha256']:
            raise ValueError('partition mismatch: ' + p['name'])
        data.append(b)
    raw = b''.join(data)
    if sha(raw) != m['source_sha256']:
        raise ValueError('assembled compiler mismatch')
    with dest.open('xb') as f:
        f.write(raw)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation', choices=('split', 'join'))
    p.add_argument('first', type=Path)
    p.add_argument('second', type=Path)
    a = p.parse_args()
    (split if a.operation == 'split' else join)(a.first, a.second)
