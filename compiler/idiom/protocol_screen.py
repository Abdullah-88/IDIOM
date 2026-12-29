"""Check native adapter protocol, including fail-closed publication. No user program runs."""
import argparse,json,pathlib,subprocess,tempfile,os
from .__main__ import ROOT,select,cap

def run(exe,out):
    rows=[];hello=(ROOT/'examples/positive/01_hello.idiom').read_bytes()
    def probe(name,args,code,diag,unchanged):
        q=subprocess.run([str(exe),*map(str,args)],capture_output=True,timeout=15,preexec_fn=cap)
        row={'case':name,'exit':q.returncode,'stdout':q.stdout.decode(errors='replace'),'stderr':q.stderr.decode(errors='replace'),'passed':q.returncode==code and not q.stdout and q.stderr==diag and unchanged()};rows.append(row)
    with tempfile.TemporaryDirectory() as td:
        w=pathlib.Path(td);src=w/'input.idiom';dst=w/'out.c';src.write_bytes(hello);dst.write_bytes(b'KEEP\n');keep=lambda:dst.read_bytes()==b'KEEP\n';source_kept=lambda:src.read_bytes()==hello
        probe('arity',[],2,b'IDIOM-S1|S1-CLI001|0|0\n',keep)
        probe('same-path',[src,src],2,b'IDIOM-S1|S1-CLI002|0|0\n',source_kept)
        alias=w/'alias';os.link(src,alias);probe('hardlink-alias',[src,alias],2,b'IDIOM-S1|S1-CLI002|0|0\n',source_kept);alias.unlink()
        probe('missing-input',[w/'missing',dst],3,b'IDIOM-S1|S1-IO001|0|0\n',keep)
        fifo=w/'fifo';os.mkfifo(fifo);probe('fifo',[fifo,dst],3,b'IDIOM-S1|S1-IO001|0|0\n',keep)
        for name,raw,diag in [('oversize',b'x'*4194305,b'IDIOM-S1|S1-LIM001|0|0\n'),('cr-precedence',b'\r\xff',b'IDIOM-S1|S1-FMT001|0|0\n'),('invalid-utf8',b'\x00\xff',b'IDIOM-S1|S1-ENC001|0|0\n'),('nul',b'\x00',b'IDIOM-S1|S0-L001|1|1\n')]:
            src.write_bytes(raw);probe(name,[src,dst],2,diag,keep)
        src.write_bytes(hello);probe('missing-output-directory',[src,w/'absent'/'out.c'],3,b'IDIOM-S1|S1-IO001|0|0\n',lambda:not(w/'absent').exists())
        probe('success-replaces-existing-target',[src,dst],0,b'',lambda:dst.is_file() and dst.read_bytes()!=b'KEEP\n' and dst.read_bytes().endswith(b'\n'))
    out.write_text(json.dumps(rows,indent=2)+'\n');return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--compiler',choices=['gcc','clang'],default='gcc');a=p.parse_args();exe,_=select(a.build,a.compiler);rows=run(exe,a.output);assert all(x['passed'] for x in rows);print(len(rows),'protocol controls passed')
if __name__=='__main__':main()
