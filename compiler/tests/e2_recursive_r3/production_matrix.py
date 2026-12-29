"""Check native source admission and exact C/diagnostic parity over canonical type graphs."""
import concurrent.futures, itertools, json, pathlib, subprocess, sys, tempfile
parent,candidate=(pathlib.Path(x).resolve() for x in sys.argv[1:3]); output=pathlib.Path(sys.argv[3]); cases=[]
for n,codes in [(2,range(81)),(3,[(i*7919)%19683 for i in range(128)])]:
 for code in codes:
  states=[];k=code
  for a in range(n):
   row=[]
   for b in range(n):row.append(k%3);k//=3
   states.append(row)
  residual=[[bool(states[a][b]) and not(a==b and states[a][b]==2) for b in range(n)]for a in range(n)]
  for k in range(n):
   for a in range(n):
    for b in range(n):residual[a][b]|=residual[a][k] and residual[k][b]
  ok=not any(residual[a][a] for a in range(n));src=['module Matrix contains']
  for a in range(n):
   src.extend([f'    blueprint Node{a} defines','        property value of type integer'])
   for b,s in enumerate(states[a]):
    if s:src.append(f'        property field{b} of type '+('list of ' if s==2 else '')+f'Node{b}')
  src+=['    routine main of type action implements','        show "ok"']
  cases.append((f'graph-{n}-{code}', '\n'.join(src)+'\n',ok))
# Unclassified large inventory uses the original traversal and emission path.
for count in [256,257]:
 src=['module Boundary contains']
 for a in range(count):src.extend([f'    blueprint Node{a} defines','        property value of type integer'])
 src+=['    routine main of type action implements','        show "ok"']
 cases.append((f'vertex-boundary-{count}', '\n'.join(src)+'\n',True))
with tempfile.TemporaryDirectory() as td:
 root=pathlib.Path(td)
 def check(c):
  name,src,ok=c;d=root/name;d.mkdir();source=d/'main.idiom';source.write_text(src);old=d/'old.c';new=d/'new.c';old.write_text('KEEP\n');new.write_text('KEEP\n')
  def run(exe,out):
   p=subprocess.run([exe,'emit',source,out],capture_output=True,timeout=90);return (p.returncode,p.stdout,p.stderr)
  try:
   a=run(parent,old);b=run(candidate,new);correct=(a[0]==(0 if ok else 2)) and a==b and old.read_bytes()==new.read_bytes() and (ok or new.read_text()=='KEEP\n')
   return {'case':name,'expected_accept':ok,'parent_exit':a[0],'candidate_exit':b[0],'passed':correct,**({} if correct else {'parent_stderr':a[2].decode(errors='replace'),'candidate_stderr':b[2].decode(errors='replace')})}
  except Exception as e:return {'case':name,'passed':False,'error':str(e)}
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(check,cases))
result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'accepted_expected':sum(c[2] for c in cases),'rows':rows};output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);sys.exit(result['passed']!=len(rows))
