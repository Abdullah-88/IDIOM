"""Export an integer calculation with a conditional return, or specialize its archive."""
import argparse, hashlib, operator, re, struct, subprocess, tempfile
from pathlib import Path
from expression101 import require, encode, specialize, MAGIC

OPS={'greater than':operator.gt,'less than':operator.lt,'at least':operator.ge,
     'at most':operator.le,'is not':operator.ne,'is':operator.eq}
HEADER=struct.Struct('>4sBB4H')
ID=r'([A-Za-z][A-Za-z0-9_]{0,62})'

def compile_branch(compiler,source):
    lines=source.read_text().splitlines()
    require(7<=len(lines)<=130,'invalid body size')
    def parse(i,pattern):
        m=re.fullmatch(pattern,lines[i])
        require(m,f'invalid declaration or statement at {i+1}')
        return m.groups()
    module,=parse(0,f'module {ID} contains')
    name,=parse(1,f'    export {ID}')
    spec,=parse(2,f'    routine {name} of type calculation taking (.+) giving back integer implements')
    symbols={}
    for arg in spec.split(' and '):
        m=re.fullmatch(ID+' of type integer',arg)
        require(m and m[1] not in symbols and len(symbols)<64,'expected unique integer parameters')
        symbols[m[1]]=struct.pack('>BH',1,len(symbols))
    arity=len(symbols)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/(module+'.idiom')).write_text('\n'.join(lines)+'\n')
        client=folder/'_check.idiom'
        client.write_text(f'module BranchConsumer contains\n    import {name} from {module}\n    routine main of type action implements\n        show {name} taking '+' and '.join(['1']*arity)+'\n')
        subprocess.run([compiler,'check',client],check=True)
    used=set()
    def expr(s):
        b=encode(s,symbols,used)
        require(len(b)<=8192,'expanded expression too large')
        return b
    for i in range(3,len(lines)-4):
        label,body=parse(i,'        create '+ID+' of type integer set to (.+)')
        require(label not in symbols,'duplicate local')
        symbols[label]=expr(body)[len(MAGIC):-32]
    left,op,right=parse(-4,'        if (.+?) ('+'|'.join(OPS)+') (.+) then')
    yes,=parse(-3,'            give back (.+)')
    parse(-2,'        otherwise')
    no,=parse(-1,'            give back (.+)')
    parts=list(map(expr,[left,right,yes,no]))
    require(used==set(symbols),'unused binding')
    data=HEADER.pack(b'IBR1',arity,list(OPS).index(op),*map(len,parts))+b''.join(parts)
    return data+hashlib.sha256(data).digest()

def bind(blob,values):
    data=blob[:-32]
    require(HEADER.size<=len(data)<=HEADER.size+4*8192 and hashlib.sha256(data).digest()==blob[-32:],'invalid archive')
    magic,n,op,*lengths=HEADER.unpack_from(data)
    require(magic==b'IBR1' and 0<n<=64 and n==len(values) and op<len(OPS) and
            all(0<=v<=9999 for v in values) and sum(lengths)+HEADER.size==len(data),'invalid signature')
    at=HEADER.size
    parts=[]
    for length in lengths:
        part=data[at:at+length]
        at+=length
        require(length<=8192 and part.startswith(MAGIC) and hashlib.sha256(part[:-32]).digest()==part[-32:],'invalid subtree')
        parts.append(part)
    def evaluate(i):
        return specialize(parts[i],values,allow_unused=True)
    branch=list(OPS.values())[op](evaluate(0),evaluate(1))
    return encode(str(evaluate(2 if branch else 3)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    cmds=p.add_subparsers(dest='cmd',required=True)
    c=cmds.add_parser('compile')
    c.add_argument('compiler')
    c.add_argument('source',type=Path)
    c.add_argument('archive',type=Path)
    b=cmds.add_parser('bind')
    b.add_argument('archive',type=Path)
    b.add_argument('output',type=Path)
    b.add_argument('values',type=int,nargs='+')
    a=p.parse_args()
    try:
        if a.cmd=='compile':
            out=a.archive
            result=compile_branch(a.compiler,a.source)
        else:
            out=a.output
            with a.archive.open('rb') as f:result=bind(f.read(HEADER.size+4*8192+33),a.values)
        with out.open('xb') as f:f.write(result)
    except (OSError,ValueError,subprocess.CalledProcessError) as exc:p.error(str(exc))
