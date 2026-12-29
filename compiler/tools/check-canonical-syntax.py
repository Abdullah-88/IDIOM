#!/usr/bin/env python3
"""Reject retired IDIOM source spellings in active source, not strings/comments/evidence."""
import re, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
lexer=re.compile(r'"(?:\\.|[^"\\])*"|--[^\n]*|\bshow[ \t]+receive[ \t]+from\b|\bshow[ \t]+join[ \t]+task\b|\bshow[ \t]+cancel[ \t]+task\b|\bcancel[ \t]+task[ \t]+taking\b|\bjoin[ \t]+task[ \t]+taking\b|\breceive[ \t]+channel\b|\botherwise[ \t]+then\b|\b(?:resource|task)[ \t]+scope[ \t]+executes\b|\btask[ \t]+graph[ \t]+(?:of[ \t]+(?:\w+[ \t]+)+)?executes\b|\battempt[ \t]+executes\b|\b[A-Za-z_]\w*[ \t]*::[ \t]*[A-Za-z_]\w*\b')
files=0;bad=[]
for name in ('idiom','tests','examples','stdlib','experiments'):
    for p in sorted((root/name).rglob('*.idiom')):
        files+=1;s=p.read_text(encoding='utf-8')
        for m in lexer.finditer(s):
            if not m.group().startswith(('"','--')):bad.append((str(p.relative_to(root)),1+s[:m.start()].count('\n'),m.group()))
for p,line,form in bad:print(f'{p}:{line}: retired spelling {form}',file=sys.stderr)
print(f'{files} active IDIOM source files; {len(bad)} retired source spellings')
raise SystemExit(bool(bad))
