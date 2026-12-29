"""Binary integer expression contracts for IDIOM resource predicate bounds."""
import argparse, hashlib, re, struct, subprocess, tempfile
from pathlib import Path

MAGIC=b'IDEX99\0'
OPS={'plus':2,'minus':3,'times':4}
def require(ok,reason):
    if not ok:
        raise ValueError(reason)

def encode(text):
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
        else:
            token=re.compile(r'(binding )?(0|[1-9][0-9]{0,3})').match(text,pos)
            if not token:error()
            pos=token.end()
            result=struct.pack('>BH',int(bool(token[1])),int(token[2]))
        while True:
            op=next((k for k in OPS if text.startswith(' '+k+' ',pos)),None)
            if not op or (prec:=2 if op=='times' else 1)<rank:return result
            pos+=len(op)+2
            result+=parse(prec+1,depth+1)+bytes([OPS[op]])
    require(len(text)<=4096,'oversize expression')
    code=MAGIC+parse(0,0)
    require(pos==len(text),f'unexpected token at 1:{pos+1}')
    return code+hashlib.sha256(code).digest()

def specialize(blob,bindings):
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
            n=a+b if op==2 else a-b if op==3 else a*b
        require(type(n)==int and 0<=n<=9999,'integer outside contract range')
        stack.append(n)
    require(len(stack)==1 and len(used)==len(bindings),'invalid tree or unused binding')
    return stack[0]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest='cmd',required=True)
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
        if a.cmd=='export':
            blob=encode(a.expression)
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
