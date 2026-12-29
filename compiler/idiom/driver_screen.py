"""Exercise the promoted build receipt and primary developer compile path."""
import argparse,json,pathlib,os,tempfile,shutil,subprocess
from .__main__ import compile_unit,select,ROOT

def run(build,out):
    rows=[]
    def test(name,fn):
        try: passed=bool(fn());detail=''
        except Exception as e:passed=False;detail=repr(e)
        rows.append({'case':name,'passed':passed,'detail':detail})
    def rejects(fn):
        try:fn()
        except (OSError,RuntimeError,ValueError,KeyError):return True
        return False
    with tempfile.TemporaryDirectory() as td:
        w=pathlib.Path(td);good=ROOT/'examples/positive/01_hello.idiom';bad=ROOT/'tests/cases/b1/append_bad.idiom'
        def valid():
            r=compile_unit(good,w/'good',build);return r['status']=='compiled' and not r['generated_program_executed'] and set(r['objects'])=={'gcc','clang'} and set(r['executables'])=={'program','program-clang'}
        test('native gcc build and dual objects/executables',valid)
        test('linked user executables produce expected output',lambda:all(subprocess.check_output([w/'good'/f])==b'Hello, IDIOM\n' for f in ('program','program-clang')))
        def clang():
            r=compile_unit(good,w/'clang',build,False,'clang');return r['status']=='compiled' and (w/'clang/program.c').read_bytes()==(w/'good/program.c').read_bytes()
        test('native clang build output equality',clang)
        def negative():
            r=compile_unit(bad,w/'bad',build,False);return r['status']=='rejected' and not (w/'bad').exists()
        test('negative no published bundle',negative)
        test('existing destination refusal',lambda:rejects(lambda:compile_unit(good,w/'good',build,False)))
        fifo=w/'fifo';os.mkfifo(fifo);test('fifo rejected without blocking',lambda:rejects(lambda:compile_unit(fifo,w/'badfifo',build,False)) and not(w/'badfifo').exists())
        big=w/'big';big.write_bytes(b'x'*4194305)
        def oversize():
            r=compile_unit(big,w/'bigout',build,False);return r['status']=='rejected' and r['stderr']=='IDIOM-S1|S1-LIM001|0|0\n' and r['input_hash_scope']=='first-4194305-bytes' and not(w/'bigout').exists()
        test('native size diagnostic with bounded wrapper read',oversize)
        altered=w/'altered';shutil.copytree(build,altered);r=json.loads((altered/'receipt.json').read_text());r['source_sha256']='0'*64;(altered/'receipt.json').write_text(json.dumps(r));test('stale receipt rejected',lambda:rejects(lambda:select(altered)))
        shutil.copy2(build/'receipt.json',altered/'receipt.json');r=json.loads((altered/'receipt.json').read_text());r['platform_sha256']['bootstrap/modules.h']='0'*64;(altered/'receipt.json').write_text(json.dumps(r));test('stale platform receipt rejected',lambda:rejects(lambda:select(altered)))
        test('multi-file test helper directs to native CLI',lambda:rejects(lambda:compile_unit(ROOT/'tests/e3/shop/src/main.idiom',w/'module-test',build,False)) and not (w/'module-test').exists())
        shutil.copy2(build/'receipt.json',altered/'receipt.json');(altered/'idiom').write_bytes(b'corrupted');test('corrupt compiler rejected',lambda:rejects(lambda:select(altered)))
        shutil.copy2(build/'idiom',altered/'idiom');(altered/'generation2.c').write_bytes(b'corrupted');test('corrupt fixed point rejected',lambda:rejects(lambda:select(altered)))
    out.write_text(json.dumps(rows,indent=2)+'\n');return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args();rows=run(a.build,a.output);print(len(rows),sum(r['passed'] for r in rows));assert all(r['passed'] for r in rows),rows
if __name__=='__main__':main()
