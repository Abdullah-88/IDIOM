#!/usr/bin/env python3
"""Transport a trusted provider in a versioned binary envelope and specialize locally."""
import argparse
import hashlib
import re
import struct
import subprocess
import tempfile
from pathlib import Path

MAGIC = b'IDIOMGT1'
HEADER = struct.Struct('>8sI32s')
LIMIT = 2**20
SIGNATURE = re.compile(rb'^    routine ([A-Za-z][A-Za-z0-9_]*) of type (?:action|calculation) generic over [A-Z](?: and [A-Z]){0,25} taking ', re.M)

def provider(data):
    data.decode('utf8')
    match = SIGNATURE.search(data)
    if (not match or b'\0' in data or b'\r' in data or
            len(re.findall(rb'^    routine ', data, re.M)) != 1):
        raise ValueError('expected one generic resource routine')
    return match[1].decode('ascii')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    export = commands.add_parser('export')
    export.add_argument('source',type=Path)
    export.add_argument('template',type=Path)
    use = commands.add_parser('specialize')
    use.add_argument('compiler',type=Path)
    use.add_argument('template',type=Path)
    use.add_argument('store',type=Path)
    use.add_argument('family',help='comma-separated resource families in declaration order')
    use.add_argument('dependencies',nargs='*')
    args = parser.parse_args()
    if args.command == 'export':
        with args.source.open('rb') as stream:
            data = stream.read(LIMIT+1)
        if len(data)>LIMIT:
            raise ValueError('template too large')
        provider(data)
        with args.template.open('xb') as stream:
            stream.write(HEADER.pack(MAGIC,len(data),hashlib.sha256(data).digest())+data)
        return
    with args.template.open('rb') as stream:
        magic,size,digest = HEADER.unpack(stream.read(HEADER.size))
        if magic != MAGIC or size>LIMIT:
            raise ValueError('invalid template header')
        data = stream.read(size+1)
    if size != len(data) or digest != hashlib.sha256(data).digest():
        raise ValueError('template integrity failure')
    name = provider(data)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)/'provider.idiom'
        source.write_bytes(data)
        subprocess.run([args.compiler.resolve(),'resource-pack',source,args.store,name,
                        '--type='+args.family,*args.dependencies],check=True)

if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, struct.error, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
