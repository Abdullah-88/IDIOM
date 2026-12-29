"""Reversible source-partition controls (no semantic module admission)."""
import subprocess, tempfile, pathlib, json, sys
root=pathlib.Path(__file__).resolve().parents[2];tool=root/'tools/partition-compiler.py';source=root/'idiom/compiler.idiom';rows=[]
with tempfile.TemporaryDirectory() as td:
    w=pathlib.Path(td);p=w/'parts';out=w/'joined.idiom'
    def call(name,op,a,b,success):
        q=subprocess.run([sys.executable,str(tool),op,str(a),str(b)],capture_output=True);ok=(q.returncode==0)==success;rows.append({'case':name,'passed':ok,'exit':q.returncode});assert ok
    call('split','split',source,p,True);call('join','join',p,out,True);assert out.read_bytes()==source.read_bytes();rows.append({'case':'exact reconstructed bytes','passed':True});call('refuse overwrite','join',p,out,False);assert out.read_bytes()==source.read_bytes()
    part=p/'10-layout-graph.idiom.part';original=part.read_bytes();part.write_bytes(original+b'--tamper');call('reject altered fragment','join',p,w/'bad.idiom',False);assert not (w/'bad.idiom').exists();part.write_bytes(original)
    m=p/'manifest.json';d=json.loads(m.read_text());d['parts'].reverse();m.write_text(json.dumps(d));call('reject changed order','join',p,w/'bad-order.idiom',False);assert not (w/'bad-order.idiom').exists()
pathlib.Path(sys.argv[1]).write_text(json.dumps(rows,indent=2)+'\n');print(f'{len(rows)}/{len(rows)} passed')
