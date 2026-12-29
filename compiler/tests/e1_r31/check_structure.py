#!/usr/bin/env python3
"""Source elaboration invariants, independent of the native regression."""
import importlib.util
from pathlib import Path
R=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('specialize',R/'tools/purity-specialize.py'); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
source=('module Alpha contains\n    export original\n    routine original of type calculation generic over T taking data of type T giving back T implements\n        give back data\n').encode()
expected=source.replace(b'    export original\n',b'    export specialized\n')+b'    routine specialized of type calculation taking purityArg0 of type integer giving back integer implements\n        give back original taking purityArg0\n'
assert m.specialize(source,'Alpha','original','specialized','integer')==(expected,['integer'],'integer');print('PASS exact source elaboration')
# LF splitting must never reinterpret Unicode separators in original literals.
extra='        create label of type string set to "a\u2028b"\n'.encode()
with_separator=source.replace(b'        give back data\n',extra+b'        give back data\n')
assert extra in m.specialize(with_separator,'Alpha','original','specialized','integer')[0];print('PASS non-LF Unicode preserved')
for name,bad in [('duplicate declaration',source+source[source.index(b'    routine'):]),('no parameter inference',source.replace(b'taking data of type T',b'taking data of type integer')),('CRLF source',source.replace(b'\n',b'\r\n')),('wrong header',source.replace(b'module Alpha',b'module Beta'))]:
 try: m.specialize(bad,'Alpha','original','specialized','integer')
 except ValueError: print('PASS '+name)
 else: raise AssertionError(name)
print('6 / 6')
