"""Emit an IDIOM module specialized for a named key and equality routine."""
from pathlib import Path
import argparse,re
parser=argparse.ArgumentParser()
for arg in ('module','provider','key','equals'):
    parser.add_argument(arg)
a=parser.parse_args()
if any(not re.fullmatch('[A-Za-z][A-Za-z0-9_]*',v) for v in vars(a).values()):
    parser.error('Expected simple IDIOM identifiers')
s=(Path(__file__).resolve().parents[1]/'stdlib/StdMap.idiom').read_text()
s=s.replace('module StdMap contains',f'''module {a.module} contains
    import {a.key} from {a.provider}
    import {a.equals} from {a.provider}''')
s=s.replace('of type string','of type '+a.key).replace('list of string','list of '+a.key)
s=s.replace('keyText from entry is wanted',f'{a.equals} taking keyText from entry and wanted')
s=s.replace('keyText from entry is not unwanted',f'not {a.equals} taking keyText from entry and unwanted')
print(s.replace('keyText','entryKey'),end='')
