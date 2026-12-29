import re,pathlib,collections
root=pathlib.Path(__file__).resolve().parents[2]
counts=collections.Counter()
miss=[]
for folder in ('idiom','tests','examples','stdlib','experiments'):
 for p in (root/folder).rglob('*.idiom'):
  for n,line in enumerate(p.read_text().splitlines(),1):
   line=line.strip()
   for k,patt in [('create',r'create (?:mutable )?\w+ '),('iterator',r'for (?:every )?\w+ '),('property',r'property \w+ '),('handler',r'recover taking \w+ '),('routine',r'routine \w+ '),('index',r'for every .* with index \w+ '),('binding',r'when .*? as \w+ ')]:
    m=re.match(patt,line)
    if m:
     counts[k]+=1
     if not line[m.end():].startswith('of type '):miss.append((str(p.relative_to(root)),n,line[:70]))
print(counts,len(miss));print(*miss[:9],sep='\n')
assert len(miss)==1 and miss[0][0]=='examples/negative/23_for_missing_every_type.idiom'
