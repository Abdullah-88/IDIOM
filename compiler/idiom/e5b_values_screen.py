"""Deterministic value-edge screen for StdNumbers and StdJson (not a full JSON parser)."""
import argparse,json,os,random,re,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rng=random.Random(4128)
    values=['','+','-','0','-0','+0','000','+0007','-0007',' 1','1 ','1_2','1.0','x','é','１２','1x','-+1']
    values.extend(str(n) for n in [-(2**63)-2,-(2**63)-1,-(2**63),-(2**63)+1,2**63-2,2**63-1,2**63,2**63+1,10**22,-10**22])
    values.extend(str(rng.randint(-(2**64),2**64)) for _ in range(160));values.extend(str(rng.randint(-(2**63),2**63-1)) for _ in range(100))
    def expected(s):
        if not re.fullmatch(r'[+-]?[0-9]+',s):return 'invalid'
        n=int(s);return str(n) if -(2**63)<=n<2**63 else 'overflow'
    cases=[expected(s) for s in values]
    src='''module ValuesDemo contains
    import IntegerParse from StdNumbers
    import parseInteger from StdNumbers
    import jsonQuote from StdJson
    routine showResult of type action taking valueText of type string implements
        create parsed of type IntegerParse set to parseInteger taking valueText
        match parsed with
            when ParsedInteger as number then
                show number
            when InvalidInteger then
                show "invalid"
            when IntegerOutOfRange then
                show "overflow"
    routine main of type action implements
'''
    src+=''.join('        perform showResult taking '+json.dumps(s,ensure_ascii=False)+'\n' for s in values)
    src+='''        create mutable controls of type text buffer set to empty text buffer
        create mutable i of type integer set to 1
        while i at most 127 loop
            create nextText of type string set to text of byte i
            append text nextText into controls
            set i to i plus 1
        append text "é🌿" into controls
        create actualText of type string set to contents of controls
        show jsonQuote taking actualText
'''
    expected_text=''.join(chr(i) for i in range(1,128))+'é🌿'
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    results=[]
    with tempfile.TemporaryDirectory(prefix='idiom-value-edges-') as td:
        w=Path(td);p=w/'main.idiom';p.write_text(src);c=w/'main.c'
        q=subprocess.run([str(exe),'emit',str(p),str(c)],env=env,capture_output=True,text=True,timeout=90)
        if q.returncode:raise RuntimeError(q.stderr)
        for cc,flags in [('gcc',[]),('clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            binary=w/cc;q=subprocess.run([cc,*FLAGS,'-O0',*flags,'-I',str(BS/'user_runtime'),str(c),'-o',str(binary)],env=env,capture_output=True,text=True,timeout=90)
            if q.returncode:raise RuntimeError(q.stderr)
            q=subprocess.run([str(binary)],env=env,capture_output=True,text=True,timeout=90);lines=q.stdout.split('\n');actual=lines[:len(values)];tail=lines[len(values):];ok=q.returncode==0 and not q.stderr and actual==cases and len(tail)==2 and json.loads(tail[0])==expected_text
            results.append({'toolchain':cc,'exit':q.returncode,'integer_cases':len(values),'integer_matches':sum(x==y for x,y in zip(actual,cases)),'json_all_ascii_and_unicode_roundtrip':len(tail)==2 and json.loads(tail[0])==expected_text,'passed':ok,'stderr':q.stderr})
    a.output.write_text(json.dumps(results,indent=2)+'\n');print(results);return int(not all(r['passed'] for r in results))
if __name__=='__main__':raise SystemExit(main())
