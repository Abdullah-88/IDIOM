"""Render the public IDIOM module inventory from this checkout."""
from pathlib import Path
import re
root=Path(__file__).resolve().parents[1]
print('# Standard library reference\n')
print('Import a name before declaring routines in the module. Generic calls use explicit type arguments. Follow a module link for its implementation and error paths.\n')
print('```text\n'+(root/'examples/sum.idiom').read_text().rstrip()+'\n```\n')
print('The example prints `42`. Start with [StdText](#stdtext) for strings, [StdIntegerMath](#stdintegermath) for integer lists and [StdTreeEdit](#stdtreeedit) for persistent tree edits.\n')
for path in sorted((root/'compiler/stdlib').glob('*.idiom')):
    lines=path.read_text().splitlines()
    exports=[s.strip().split()[1] for s in lines if s.startswith('    export ')]
    print(f'## {path.stem}\n\n[Source](../compiler/stdlib/{path.name})\n')
    for symbol in exports:
        decl=next((s.strip() for s in lines if re.match(r'    (routine|blueprint|choice|issue) '+re.escape(symbol)+r'\b',s)),symbol)
        print(f'- `{decl.removesuffix(" implements")}`')
    print()
