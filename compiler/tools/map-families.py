"""Generate explicit key specializations from the common IDIOM map template."""
from pathlib import Path
import re
lib=Path(__file__).resolve().parents[1]/'stdlib'
source=(lib/'StdMap.idiom').read_text()
for family,typ in [('Int','integer'),('Bool','boolean')]:
    text=source.replace('StdMap','Std'+family+'Map').replace('of type string','of type '+typ).replace('list of string','list of '+typ)
    text=text.replace('keyText','entryKey')
    for name in re.findall(r'^    export (\w+)',source,re.M):
        text=re.sub(r'\b'+name+r'\b',family+'Entry' if name=='KeyValue' else name+family,text)
    (lib/('Std'+family+'Map.idiom')).write_text(text)
