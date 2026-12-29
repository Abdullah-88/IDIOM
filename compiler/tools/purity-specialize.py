#!/usr/bin/env python3
"""Export one explicitly specialized public generic calculation as a signed concrete leaf.

This is source elaboration, not an open generic ABI. The native compiler checks
and specializes the retained generic body; no user-provided witness is accepted.
"""
import argparse
import hashlib
import importlib.util
from pathlib import Path
import re
import tempfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('purity_attest', HERE / 'purity-attest.py')
attest = importlib.util.module_from_spec(spec)
spec.loader.exec_module(attest)
ID = r'[A-Za-z][A-Za-z0-9_]{0,62}'
DECL = re.compile(rf'    routine ({ID}) of type calculation generic over ({ID}) taking (.+) giving back (.+) implements')
PARAM = re.compile(rf'({ID}) of type (.+)')

def specialize(raw, module, routine, public, argument):
    """Generate an ordinary exported wrapper from a canonical one-variable template."""
    if any(not attest.IDENT.fullmatch(n) for n in (module,routine,public)) or routine == public:
        raise ValueError('distinct valid template and export names required')
    if not attest.IDENT.fullmatch(argument):
        raise ValueError('type argument must be a scalar or nominal value type')
    text=raw.decode('utf-8',errors='strict')
    if '\r' in text or '\x00' in text:
        raise ValueError('canonical LF source required')
    lines=text.split('\n')
    if lines and lines[-1]=='':lines.pop()
    if not lines or lines[0] != f'module {module} contains':
        raise ValueError('expected canonical provider module header')
    matches=[m for line in lines if (m:=DECL.fullmatch(line)) and m[1]==routine]
    if len(matches)!=1:
        raise ValueError('exactly one canonical single-variable generic calculation required')
    match=matches[0];var=match[2]
    if lines.count(f'    export {routine}')!=1:
        raise ValueError('template must have exactly one explicit export')
    if any(re.match(rf'    (?:routine|blueprint|choice|export) {re.escape(public)}(?:\s|$)',l) for l in lines):
        raise ValueError('specialization export name already exists')
    if argument==var:
        raise ValueError('type argument must be concrete')
    # Check the restricted grammar first; do not interpolate arbitrary syntax.
    types=[];names=[]
    for p in match[3].split(' and '):
        q=PARAM.fullmatch(p)
        if not q or not attest.TYPE.fullmatch(q[2]):
            raise ValueError('unsupported generic parameter declaration')
        names.append(q[1]);types.append(q[2])
    if not 1<=len(types)<=8 or len(set(names))!=len(names) or not attest.TYPE.fullmatch(match[4]):
        raise ValueError('unsupported generic signature')
    def subst(t):
        return re.sub(rf'\b{re.escape(var)}\b',argument,t)
    if not any(re.search(rf'\b{re.escape(var)}\b',t) for t in types):
        raise ValueError('type variable must occur in a parameter')
    concrete=[subst(t) for t in types];result=subst(match[4])
    params=' and '.join(f'purityArg{i} of type {t}' for i,t in enumerate(concrete))
    args=' and '.join(f'purityArg{i}' for i in range(len(concrete)))
    lines[lines.index(f'    export {routine}')]=f'    export {public}'
    # The full template remains present, private and unchanged. The only
    # source edits are the export selection and a mechanically generated call.
    lines.extend([f'    routine {public} of type calculation taking {params} giving back {result} implements',
                  f'        give back {routine} taking {args}'])
    return ('\n'.join(lines)+'\n').encode(),concrete,result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ('compiler','source','key','output'):p.add_argument('--'+flag,type=Path,required=True)
    for flag in ('module','routine','export-as','type-argument'):p.add_argument('--'+flag,required=True)
    a=p.parse_args()
    try:
        raw=a.source.read_bytes()
        generated,params,result=specialize(raw,a.module,a.routine,a.export_as,a.type_argument)
        with tempfile.TemporaryDirectory(prefix='idiom-specialize-') as td:
            source=Path(td)/(a.module+'.idiom');source.write_bytes(generated)
            # The existing attester signs the exact generated provider source,
            # typed interface, compiler hash, receipt and object. Publication
            # is atomic; failed specialization leaves no bundle.
            attest.attest(argparse.Namespace(compiler=a.compiler,source=source,module=a.module,routine=a.export_as,
                          key=a.key,output=a.output,param_types=','.join(params),result_type=result))
        print('SPECIALIZED',a.routine,a.type_argument,'AS',a.export_as)
        print('ORIGINAL SOURCE SHA256',hashlib.sha256(raw).hexdigest())
    except (ValueError,OSError,KeyError,TypeError,attest.subprocess.TimeoutExpired) as e:p.exit(2,f'{e}\n')
if __name__=='__main__':main()
