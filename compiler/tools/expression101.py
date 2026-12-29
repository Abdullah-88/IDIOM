"""Binary integer expression contracts for IDIOM resource predicate bounds."""
import argparse, hashlib, re, struct, subprocess, tempfile
from pathlib import Path

MAGIC=b'IDEX99\0'
OPS={'plus':2,'minus':3,'times':4,'divided by':5,'modulo':6,'to the power of':7}
def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def encode(text,symbols=None,referenced=None):
    # Postorder nodes. Leaves carry a two-byte integer or binding ordinal.
    pos=0
    def parse(rank,depth):
        nonlocal pos
        def error():
            raise ValueError(f'expected expression at 1:{pos+1}')
        if depth>32:error()
        if text.startswith('(',pos):
            pos+=1
            result=parse(0,depth+1)
            if not text.startswith(')',pos):error()
            pos+=1
        elif symbols is not None and pos<len(text) and text[pos].isalpha():
            name=re.compile(r'[A-Za-z][A-Za-z0-9_]{0,62}').match(text,pos)
            if not name or name[0] not in symbols:error()
            pos=name.end()
            referenced.add(name[0])
            result=symbols[name[0]]
        else:
            token=re.compile(r'(binding )?(0|[1-9][0-9]{0,3})').match(text,pos)
            if not token:error()
            pos=token.end()
            result=struct.pack('>BH',int(bool(token[1])),int(token[2]))
        while True:
            op=next((k for k in OPS if text.startswith(' '+k+' ',pos)),None)
            if not op or (prec:=3 if OPS[op]==7 else 2 if OPS[op]>=4 else 1)<rank:return result
            pos+=len(op)+2
            result+=parse(prec+(OPS[op]!=7),depth+1)+bytes([OPS[op]])
    require(len(text)<=4096,'oversize expression')
    code=MAGIC+parse(0,0)
    require(pos==len(text),f'unexpected token at 1:{pos+1}')
    return code+hashlib.sha256(code).digest()

def specialize(blob,bindings,*,allow_unused=False):
    code=blob[:-32]
    require(len(blob)<=8192 and code.startswith(MAGIC) and hashlib.sha256(code).digest()==blob[-32:],'invalid expression archive')
    stack=[]
    used=set()
    i=len(MAGIC)
    while i<len(code):
        op=code[i]
        i+=1
        if op<2:
            require(i+2<=len(code),'truncated leaf')
            n=int.from_bytes(code[i:i+2],'big')
            i+=2
            if op:
                require(n<len(bindings),'missing binding')
                used.add(n)
                n=bindings[n]
        else:
            require(op in OPS.values() and len(stack)>=2,'invalid operation')
            b,a=stack.pop(),stack.pop()
            require(op not in (5,6) or b!=0,'division by zero')
            n=a+b if op==2 else a-b if op==3 else a*b if op==4 else a//b if op==5 else a%b if op==6 else a**b
        require(type(n)==int and 0<=n<=9999,'integer outside contract range')
        stack.append(n)
    require(len(stack)==1 and (allow_unused or len(used)==len(bindings)),'invalid tree or unused binding')
    return stack[0]

def compile_provider(compiler,path):
    """Validate an explicitly typed provider with a native importing unit."""
    lines=path.read_text().splitlines()
    ident=r'([A-Za-z][A-Za-z0-9_]{0,62})'
    def match(row,pattern):
        m=re.fullmatch(pattern,lines[row]) if row<len(lines) else None
        require(m,f'unsupported provider statement at {row+1}')
        return m.groups()
    module,=match(0,f'module {ident} contains')
    routine,=match(1,f'    export {ident}')
    spec,=match(2,f'    routine {routine} of type calculation taking (.+) giving back integer implements')
    symbols={}
    for parameter in spec.split(' and '):
        m=re.fullmatch(ident+' of type integer',parameter)
        require(m and m[1] not in symbols and len(symbols)<64,'invalid parameter list')
        symbols[m[1]]=struct.pack('>BH',1,len(symbols))
    require(4<=len(lines)<=132,'invalid body size')
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/(module+'.idiom')).write_text('\n'.join(lines)+'\n')
        main=folder/'consumer.idiom'
        main.write_text(f'module Consumer101 contains\n    import {routine} from {module}\n    routine main of type action implements\n        show {routine} taking '+ ' and '.join('1' for _ in symbols)+'\n')
        subprocess.run([compiler,'check',main],check=True)
    referenced=set()
    for i in range(3,len(lines)):
        last=i==len(lines)-1
        if last:
            expr,=match(i,'        give back (.+)')
        else:
            name,expr=match(i,'        create '+ident+' of type integer set to (.+)')
            require(name not in symbols,'shadowed binding')
        blob=encode(expr,symbols,referenced)
        require(len(blob)<=8192,'provider expansion too large')
        if not last:symbols[name]=blob[len(MAGIC):-32]
    require(set(symbols)==referenced,'unused parameter or local')
    return blob

def main():
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest='cmd',required=True)
    provider=commands.add_parser('compile')
    provider.add_argument('compiler')
    provider.add_argument('source',type=Path)
    provider.add_argument('output',type=Path)
    export=commands.add_parser('export')
    export.add_argument('expression')
    export.add_argument('output',type=Path)
    for name in ('generic','borrow'):
        tool=commands.add_parser(name)
        tool.add_argument('compiler')
        tool.add_argument('archive',type=Path)
        tool.add_argument('provider',type=Path)
        tool.add_argument('output',type=Path)
        if name=='generic':tool.add_argument('routine')
        tool.add_argument('bindings',nargs='*',type=int)
    a=p.parse_args()
    try:
        if a.cmd in ('export','compile'):
            blob=encode(a.expression) if a.cmd=='export' else compile_provider(a.compiler,a.source)
            with a.output.open('xb') as f:f.write(blob)
            return
        with a.archive.open('rb') as f:n=specialize(f.read(8193),a.bindings)
        src=a.provider.read_text()
        pattern=r'(?m)^(        if number of arguments (?:greater than|less than|at most|at least|is not|is) )BOUND then$'
        src,count=re.subn(pattern,lambda m:m[1]+str(n)+' then',src)
        require(count==1,'expected one BOUND predicate')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'unit.idiom'
            path.write_text(src)
            cmd=['borrow-export',path,a.output] if a.cmd=='borrow' else ['resource-binary-template',path,a.output,a.routine]
            subprocess.run([a.compiler,*cmd],check=True)
    except (OSError,ValueError,subprocess.CalledProcessError) as e:p.error(str(e))
if __name__=='__main__':main()
