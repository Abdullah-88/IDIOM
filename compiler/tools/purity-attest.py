#!/usr/bin/env python3
"""Experimental source-backed, signed purity sidecar for a scalar leaf export.

R28 consumes the legacy unary integer contract; R29 adds an ordered 1–8 scalar parameter signature. Only an explicit trust key authorizes a signer.
R22's bounded interpolation admission is the proof policy, not universal purity.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
POLICY='R22-source-interpolation-admission-unary-integer-v1'
POLICY_V3='source-interpolation-admission-concrete-value-v3'
POLICY_V2='source-interpolation-admission-scalar-v2'
SCALARS={'integer':'1','boolean':'true','string':'"sample"'}
IDENT=re.compile(r'[A-Za-z][A-Za-z0-9_]{0,62}\Z')
TYPE=re.compile(r'(?:(?:list of |optional )?[A-Za-z][A-Za-z0-9_]{0,62})\Z')
def interface_records(text):
    records={};current=None
    for line in text.splitlines():
        m=re.fullmatch(r'    blueprint ([A-Za-z][A-Za-z0-9_]*) defines',line)
        if m:
            current=m[1];records[current]=[];continue
        m=re.fullmatch(r'        property ([A-Za-z][A-Za-z0-9_]*) of type (.+)',line)
        if m and current is not None:
            records[current].append((m[1],m[2]));continue
        current=None
    return records

def witness_source(module,routine,params,result,records):
    # Generate a concrete call witness; never accept arbitrary user-supplied
    # expressions that could omit the target or substitute another routine.
    lines=[];counter=0
    def sample(t,active=()):
        nonlocal counter
        if t in SCALARS:return SCALARS[t]
        if t.startswith('list of ') and t[8:] in (SCALARS|records):return 'empty '+t
        if t.startswith('optional ') and t[9:] in (SCALARS|records):return 'absent of '+t[9:]
        if t not in records or t in active or len(active)>=16:raise ValueError('unsupported witness value type: '+t)
        fields=[(n,sample(ft,active+(t,))) for n,ft in records[t]]
        counter+=1
        if counter>256:raise ValueError('witness construction budget exceeded')
        var='purityLocal'+str(counter)
        lines.append('        create '+var+' of type '+t+' set to build '+t+' providing')
        lines.extend('            '+n+' as '+v for n,v in fields)
        return var
    args=[sample(t) for t in params]
    # The concrete result is checked by the ordinary type checker, and the
    # transitive purity verifier follows this call even if result is unused.
    lines.append('        create purityResult of type '+result+' set to '+routine+' from Provider taking '+' and '.join(args))
    lines.append('        give back 1')
    return ('module PurityWitness contains\n    import '+routine+' from '+module+' as Provider\n'+
            ''.join('    import '+t+' from '+module+'\n' for t in records)+
            '    routine purityProbe of type calculation taking purityDummy of type integer giving back integer implements\n'+
            '\n'.join(lines)+'\n    routine main of type action implements\n        show interpolate "{purityProbe taking 1}"\n')

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def command(args, *, env=None):
    r=subprocess.run(list(map(str,args)),capture_output=True,env=env,timeout=90)
    if r.returncode: raise ValueError(f'{Path(str(args[0])).name}: {r.returncode}: {r.stderr.decode(errors="replace").strip()}')
    return r.stdout

def attest(a):
    for n in (a.module,a.routine):
        if not IDENT.fullmatch(n): raise ValueError('invalid identifier')
    if a.module=='PurityWitness': raise ValueError('reserved witness module')
    params=a.param_types.split(','); result=a.result_type
    if not 1<=len(params)<=8 or any(not TYPE.fullmatch(t) for t in params+[result]): raise ValueError('requires 1–8 concrete value parameters and a concrete result')
    aggregate=any(t not in SCALARS for t in params+[result])
    legacy=params==['integer'] and result=='integer'
    signature='integer -> integer' if legacy else '('+', '.join(params)+') -> '+result
    policy=POLICY if legacy else POLICY_V3 if aggregate else POLICY_V2
    call=None if aggregate else a.routine+' from Provider taking '+' and '.join(SCALARS[t] for t in params)
    compiler=a.compiler.resolve(strict=True); source=a.source.resolve(strict=True); key=a.key.resolve(strict=True); dest=a.output.resolve()
    if dest.exists(): raise ValueError('output exists')
    public_der=command(['openssl','pkey','-in',key,'-pubout','-outform','DER'])
    if len(public_der)!=44 or not public_der.startswith(bytes.fromhex('302a300506032b6570032100')):raise ValueError('Ed25519 signing key required')
    raw=source.read_bytes(); source_hash=hashlib.sha256(raw).hexdigest()
    env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib')}
    # Explicitly bind the toolchain used by interface-pack. No source imports:
    # only one provider source is staged. The leaf packer rejects dependencies.
    env['IDIOM_CC']=str(Path(shutil.which('gcc')).resolve(strict=True))
    for name in list(env):
        if name.startswith('IDIOM_') and name not in ('IDIOM_RUNTIME_DIR','IDIOM_STDLIB_DIR','IDIOM_CC'): env.pop(name)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.purity-attest-',dir=dest.parent) as tmp:
        w=Path(tmp); src=w/'src';src.mkdir();bundle=w/'bundle';provider=src/(a.module+'.idiom');provider.write_bytes(raw)
        main=src/'main.idiom'; header=f'module PurityWitness contains\n    import {a.routine} from {a.module} as Provider\n    routine main of type action implements\n'
        if aggregate:
            main.write_text(header+'        show 0\n')
            command([compiler,'interface-pack',main,bundle],env=env)
        else:
            main.write_text(header+'        show interpolate '+json.dumps('{'+call+'}')+'\n')
            command([compiler,'emit','--ownership-required',main,w/'witness.c'],env=env)
            main.write_text(header+'        show '+call+'\n')
            command([compiler,'interface-pack',main,bundle],env=env)
        iface=bundle/(a.module+'.idiom-interface'); obj=bundle/(a.module+'.o'); receipt=bundle/(a.module+'.receipt')
        text=iface.read_text()
        sigline=f'    routine {a.routine} of type calculation'+''.join(f' {"taking" if i==0 else "and"} e3n_arg{i} of type {t}' for i,t in enumerate(params))+f' giving back {result} implements'
        if sigline not in text.splitlines():raise ValueError('declared signature does not exactly match requested contract')
        if aggregate:
            records=interface_records(text)
            allowed=set(SCALARS)|set(records)
            allowed|={prefix+t for t in tuple(allowed) for prefix in ('list of ','optional ')}
            if any(t not in allowed for t in params+[result]):raise ValueError('unsupported concrete value signature')
            main.write_text(witness_source(a.module,a.routine,params,result,records))
            command([compiler,'emit','--ownership-required',main,w/'witness.c'],env=env)
        witness_hash=digest(w/'witness.c')
        if sorted(p.name for p in bundle.glob('*.receipt'))!=[receipt.name]: raise ValueError('only isolated leaf providers supported')
        provider_copy=bundle/'provider.source.idiom';provider_copy.write_bytes(raw)
        manifest={'schema':1 if legacy else 3 if aggregate else 2,'policy':policy,'module':a.module,'routine':a.routine,'signature':signature,'compiler_sha256':digest(compiler),'source_sha256':source_hash,'witness_c_sha256':witness_hash,'artifacts':{p.name:digest(p) for p in (iface,obj,receipt,provider_copy)},'scope':'One exported routine, source-backed bounded interpolation admission; concrete leaf ABI'}
        m=bundle/'purity.json';m.write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
        command(['openssl','pkeyutl','-sign','-rawin','-inkey',key,'-in',m,'-out',bundle/'purity.sig'])
        # Native leaf contract, with an exact canonical byte layout. The
        # JSON remains a separate audit artifact; it never grants admission.
        native_source=bundle/(a.module+'.purity-source.idiom');native_source.write_bytes(raw)
        native=bundle/(a.module+'.purity')
        native.write_text(('IDIOM-PURITY-LEAF-1\npolicy source-interpolation-admission-unary-integer-v1\n' if legacy else 'IDIOM-PURITY-LEAF-'+('3' if aggregate else '2')+'\npolicy '+policy+'\n')+
            f'module {a.module}\nroutine {a.routine}\nsignature {signature}\ncompiler {digest(compiler)}\n'+
            f'interface {digest(iface)}\nobject {digest(obj)}\nreceipt {digest(receipt)}\nsource {digest(native_source)}\n')
        command(['openssl','pkeyutl','-sign','-rawin','-inkey',key,'-in',native,'-out',bundle/(a.module+'.purity.sig')])
        # Same-filesystem publication; refuse replacing a destination.
        if dest.exists():raise ValueError('output appeared')
        os.rename(bundle,dest)
    print('SIGNED EXPERIMENTAL SIDECAR',dest)

def verify(a):
    d=a.bundle.resolve(strict=True); m=d/'purity.json'; sig=d/'purity.sig'; key=a.public_key.resolve(strict=True)
    command(['openssl','pkeyutl','-verify','-rawin','-pubin','-inkey',key,'-in',m,'-sigfile',sig])
    data=json.loads(m.read_text()); module=data['module']; routine=data['routine']
    legacy=data['schema']==1 and data['policy']==POLICY and data['signature']=='integer -> integer'
    scalar=data['schema']==2 and data['policy']==POLICY_V2 and re.fullmatch(r'\((?:integer|boolean|string)(?:, (?:integer|boolean|string)){0,7}\) -> (?:integer|boolean|string)',data['signature'])
    concrete=data['schema']==3 and data['policy']==POLICY_V3 and re.fullmatch(r'\(([^()]+)\) -> ([^()]+)',data['signature'])
    if concrete:
        types=concrete[1].split(', ')+[concrete[2]]
        concrete=2<=len(types)<=9 and all(TYPE.fullmatch(t) for t in types) and any(t not in SCALARS for t in types)
    if not (legacy or scalar or concrete) or not IDENT.fullmatch(module) or not IDENT.fullmatch(routine):raise ValueError('unsupported contract')
    if module!=a.module or routine!=a.routine:raise ValueError('contract identity mismatch')
    if data['compiler_sha256']!=a.compiler_sha256:raise ValueError('untrusted compiler hash')
    names={module+'.o',module+'.receipt',module+'.idiom-interface','provider.source.idiom'}
    if set(data['artifacts'])!=names:raise ValueError('incomplete artifact binding')
    for name,h in data['artifacts'].items():
        p=d/name
        if not p.is_file() or p.is_symlink() or digest(p)!=h:raise ValueError('artifact mismatch: '+name)
    if data['source_sha256']!=data['artifacts']['provider.source.idiom']:raise ValueError('source mismatch')
    print('VERIFIED SIGNED SIDECAR (not native admission)',module,routine)

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('attest');a.add_argument('--compiler',type=Path,required=True);a.add_argument('--source',type=Path,required=True);a.add_argument('--module',required=True);a.add_argument('--routine',required=True);a.add_argument('--key',type=Path,required=True);a.add_argument('--output',type=Path,required=True);a.add_argument('--param-types',default='integer',help='comma-separated concrete value types, 1–8');a.add_argument('--result-type',default='integer');a.set_defaults(fn=attest)
    v=s.add_parser('verify');v.add_argument('--bundle',type=Path,required=True);v.add_argument('--public-key',type=Path,required=True);v.add_argument('--compiler-sha256',required=True);v.add_argument('--module',required=True);v.add_argument('--routine',required=True);v.set_defaults(fn=verify)
    args=p.parse_args()
    try:args.fn(args)
    except (ValueError,OSError,KeyError,TypeError,subprocess.TimeoutExpired) as e:p.exit(2,f'{e}\n')
if __name__=='__main__':main()
