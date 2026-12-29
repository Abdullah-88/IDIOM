from pathlib import Path
import subprocess as sp,sys,tempfile
base=Path(__file__).resolve().parents[2]
cases=[('critical','moved and entries','moved and indexData'),('critical','taking moved and entries','taking moved'),('failure','set available from content from current to flag','set content from current to second'),('multiple','taking rightFile and leftFile','taking absent and leftFile'),('restore','taking replacement','taking original'),('duplex','index 0','index unknown'),('dns','await','cancel')]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'negative.idiom';out=src.with_suffix('.c')
    expected=['E6C-MUTEX001|6|9','S0-P004|3|9','S0-P001|8|71','E6R-P001|0|0','E6R-P001|0|0','E5-ASYNC001|4|13','E5-ASYNC001|5|13']
    for (name,old,new),code in zip(cases,expected,strict=True):
        raw=(base/'examples/r81'/(name+'.idiom')).read_text()
        assert raw.count(old)==1
        src.write_text(raw.replace(old,new))
        for args in [['check',src],['emit',src,out],['emit','--ownership-required',src,out]]:
            out.write_text('sentinel')
            p=sp.run([sys.argv[1],*args],capture_output=True,timeout=30,text=True)
            assert p.returncode in (2,3) and out.read_text()=='sentinel'
            assert p.stderr.strip().splitlines()[0]=='IDIOM-S1|'+code,p.stderr
        print('PASS',name,code,'check, emit, strict emit')
