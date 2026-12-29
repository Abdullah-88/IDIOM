"""Portable borrowed FileResource constructor contracts. Field origins are zero-based."""
import json,re
from pathlib import Path
ID=r'[A-Za-z][A-Za-z0-9_]{0,62}'
def require(ok):
    if not ok:
        raise ValueError('invalid borrowed record contract')

def render(data):
    require(type(data)==dict and set(data)=={'version','routine','record','arity','fields'})
    v,r,t,n,fields=(data[k] for k in ('version','routine','record','arity','fields'))
    require(type(v)==str and v=='file-borrow-1' and type(n)==int and 1<=n<=32)
    require(type(fields)==list and 1<=len(fields)<=32)
    require(all(type(x)==str and re.fullmatch(ID,x) for x in (r,t)) and r!='main')
    for pair in fields:
        require(type(pair)==list and len(pair)==2 and type(pair[0])==str and re.fullmatch(ID,pair[0]))
        require(type(pair[1])==int and 0<=pair[1]<n)
    require(len({k for k,i in fields})==len(fields) and {i for k,i in fields}==set(range(n)))
    args=' and '.join(f'origin{i} of type borrowed FileResource' for i in range(n))
    return '\n'.join([f'    blueprint {t} defines',
        *(f'        property {k} of type borrowed FileResource' for k,i in fields),
        f'    routine {r} of type calculation taking {args} giving back {t} implements',
        f'        give back build {t} providing',*(f'            {k} as origin{i}' for k,i in fields)])+'\n'

def export(source):
    lines=source.splitlines()
    def parse(pattern):
        require(lines)
        match=re.fullmatch(pattern,lines.pop(0))
        require(match)
        return match.groups()
    parse(f'module {ID} contains')
    t,=parse(f'    blueprint ({ID}) defines')
    fields=[]
    while lines and lines[0].startswith('        property '):
        fields.append(parse(f'        property ({ID}) of type borrowed FileResource')[0])
    r,args=parse(f'    routine ({ID}) of type calculation taking (.+) giving back {t} implements')
    names=[]
    for arg in args.split(' and '):
        m=re.fullmatch(f'({ID}) of type borrowed FileResource',arg)
        require(m and m[1] not in names)
        names.append(m[1])
    parse(f'        give back build {t} providing')
    origins=[]
    for k in fields:
        name,=parse(f'            {k} as ({ID})')
        require(name in names)
        origins.append([k,names.index(name)])
    require(not lines)
    data=dict(version='file-borrow-1',routine=r,record=t,arity=len(names),fields=origins)
    render(data)
    return json.dumps(data,sort_keys=True)+'\n'

def expand(source,path):
    require(path.stat().st_size<=16384)
    head,sep,body=source.partition('\n')
    require(sep and re.fullmatch(f'module {ID} contains',head))
    return head+sep+render(json.loads(path.read_text()))+body

if __name__=='__main__':
    import sys
    print(export(Path(sys.argv[1]).read_text()),end='')
