#!/usr/bin/env python3
"""Contract dispatch, validation, escaping and container bounds via native emitted applications."""
import json,os,subprocess,sys
from pathlib import Path
out=Path(sys.argv[1]); out.mkdir(parents=True,exist_ok=True); exes=[Path(x).resolve() for x in sys.argv[2:]]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
# raw source and expected compact spelling (None denotes invalid or out of bounds).
raws=[(' 42 ','42'),(' -9223372036854775808 ','-9223372036854775808'),('1.2300e+4','1.2300e+4'),(' true ','true'),('null','null'),(' {"x" : [ 1, true ], "x":2} ','{"x":[1,true],"x":2}'),('"a b"','"a b"'),('"\\u0061"','"\\u0061"'),('[]','[]'),('{}','{}'),('',None),('01',None),('1e',None),('{',None),('true false',None),('"\\x"',None),('[1,]',None),('['*33+'0'+']'*33,None)]
# Test outer array/object increasing nesting beyond existing 32-level parser bound.
raws.append(('['*32+'0'+']'*32,'['*32+'0'+']'*32))
raws.append(('"'+'a'*65535+'"',None))
for exe in exes:
    for idx,(raw,compact) in enumerate(raws):
        label=['hello','a"b\\c','line\nbreak','tab\tvalue'][idx%4]
        quote=json.dumps(label,ensure_ascii=False,separators=(',',':'))
        quote=quote.replace("\\n","\\u000a").replace("\\t","\\u0009")
        arr='absent' if compact is None or idx==18 else '['+compact+',null]'
        obj='absent' if compact is None or idx==18 else '{"x":'+compact+',"x":null}'
        want='\n'.join(['42',quote,compact if compact is not None else 'absent','[42,-7]',arr,obj,'[]','{}','absent'])+'\n'
        p=subprocess.run([str(exe),label,raw],env=env,capture_output=True,text=True,timeout=30)
        ok=(p.returncode,p.stdout,p.stderr)==(0,want,'');row={'executable':exe.name,'case':idx,'passed':ok,'returncode':p.returncode};rows.append(row)
        if not ok:print('FAIL',row,repr(p.stdout[:300]),repr(p.stderr[:300]),repr(want[:300]),flush=True)
print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);(out/'generic-summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)
