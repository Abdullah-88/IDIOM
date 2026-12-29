"""Experimental E3 independent scalar/list DAG backend.

This is a developer orchestration experiment, NOT the normal idiom CLI. All
IDIOM parsing, checking and code generation use the same native compiler. Only
scalar, single-level scalar-list, own acyclic nested plain record, or bounded list-indirect recursive families and scalar/own unrenamed record optionals (acyclic or bounded list-mediated SCCs), non-generic exported routines cross object boundaries; libraries form a bounded acyclic graph in one source directory. Consumer source is compiled against validated signature stubs,
whose native bodies are removed before compilation. The exact pinned user
runtime is linked once with external function linkage and private shared state.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, stat, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS

SCALAR={'integer':'0','boolean':'false','string':'""'}
IDENT=re.compile(r'[A-Za-z_][A-Za-z_0-9]*\Z')
IMPORT=re.compile(rb'^    import ([A-Za-z_][A-Za-z_0-9]*) from ([A-Za-z_][A-Za-z_0-9]*)(?: as [A-Za-z_][A-Za-z_0-9]*)?[ \t]*(?:--[^\n]*)?$',re.M)
FUNC=re.compile(r'^([^\n;{}]+?)\b(idiom_r_[A-Za-z_0-9]+|main)\([^;\n{}]*\)[ \t]*\{\n',re.M)
RUNTIME_FUNC=re.compile(r'^static ([^\n{};=]*?\b[A-Za-z_][A-Za-z_0-9]*\([^{}\n;]*\))[ \t]*(?=[{;])',re.M)
STUB_MAIN=b'    routine main of type action implements\n        show ""\n'


def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def file_sha(p:Path)->str:return sha(p.read_bytes())
def canonical(x)->bytes:return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def fail(msg):raise ValueError(msg)
def invoke(args,cwd=None):
    r=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,timeout=180)
    if r.returncode:raise RuntimeError(f'{args[0]} exit {r.returncode}: {r.stderr.decode(errors="replace")}')
    if r.stderr:raise RuntimeError(f'unexpected stderr: {r.stderr.decode(errors="replace")}')
    return r.stdout

def read_source(p:Path)->bytes:
    if p.is_symlink() or not p.is_file():fail(f'not a regular source: {p}')
    b=p.read_bytes()
    if len(b)>1048576 or b'\x00' in b or b'\r' in b:fail('source outside prototype bounds')
    b.decode('utf8')
    return b

def checked_interface(compiler:Path,p:Path,library=False):
    args=[compiler,'typed-interfaces']+(['--library'] if library else [])+[p]
    d=json.loads(invoke(args));
    if d.get('format')!='IDIOM-E3D-TYPED-SOURCE-1':fail('unexpected interface schema')
    return d

# Versioned, source-level identities are independent of either optional lowering.
ABI_CONTRACT_FORMAT='IDIOM-E3D-NOMINAL-ABI-1'
OPTIONAL_NAMES={f'e2internal_Optional{p.title()}':p for p in SCALAR}
OPTIONAL_NAMES.update({f'e2internal_Optional__mono__{p}':p for p in SCALAR})
C_SCALAR={'integer':'int64_t','boolean':'bool','string':'const char *'}
C_LIST={'integer':'idiom_list_int','boolean':'idiom_list_bool','string':'idiom_list_str'}

def optional_names(records=()):
    names=dict(OPTIONAL_NAMES)
    for name in records:
        if not IDENT.fullmatch(name) or name in SCALAR:fail('invalid optional record identity')
        names['e2internal_OptionalType_'+str(len(name))+'_'+name]=name
        names['e2internal_Optional__mono__'+name]=name
    return names

def optional_payload(t,records=()):
    return optional_names(records).get(t.get('name')) if isinstance(t,dict) and t.get('element') is None else None

def optional_record_inventory(module):
    # Restrict to own, exported, unrenamed records. Represent recursive SCCs
    # as finite named families; the ordinary validator checks actual fields.
    groups=recursive_record_groups(module)
    pending={e['identity']:e for e in module['exports'] if e['category']=='blueprint'
             and e['identity']==e['name'] and e['identity'] not in groups
             and e['signature']['type_parameter']=='null'}
    result={}
    own={e['identity']:e for e in module['exports'] if e['category']=='blueprint'}
    for name,group in groups.items():
        family=[]
        for member in sorted(group):
            fields=[]
            for prop in own[member]['signature']['properties']:
                t=prop['type'];target=indirect_group_target(t,group)
                if target:shape={'indirect_list_of':target}
                elif t.get('element') is None and t.get('name') in group:shape={'value_record':t['name']}
                else:shape={'type':abi_type(t)[0]}
                fields.append({'name':prop['name'],'type':shape})
            family.append({'name':member,'fields':fields})
        result[name]={'module':module['module'],'name':name,'recursive_family':family}
    def visit(name,depth=0):
        if name in result:return result[name]
        if name not in pending or depth>=16:fail('unsupported optional record dependency')
        fields=[]
        for prop in pending[name]['signature']['properties']:
            t=prop['type']
            if t.get('element') is None and t.get('name') in pending:
                shape=visit(t['name'],depth+1)
            else:
                typ,_=abi_type(t);shape={'type':typ}
            fields.append({'name':prop['name'],'type':shape})
        result[name]={'module':module['module'],'name':name,'fields':fields}
        return result[name]
    # Skip unsupported unrelated blueprints, rather than widening their ABI.
    for name in pending:
        try:visit(name)
        except ValueError:pass
    return result

def abi_type(t,records=None,allow_optional=False):
    if not isinstance(t,dict):fail('invalid ABI type')
    payload=optional_payload(t,records or {}) if allow_optional else None
    if payload:
        return 'optional '+payload,'absent of '+payload
    if t.get('element') is None and t.get('name') in SCALAR:
        name=t['name'];return name,SCALAR[name]
    if t.get('name')=='list' and isinstance(t.get('element'),dict):
        e=t['element']
        if e.get('element') is None and e.get('name') in SCALAR:
            name='list of '+e['name'];return name,'empty '+name
    if records and t.get('element') is None and t.get('name') in records:
        name,properties=records[t['name']]
        return name,'build '+name+' providing\n'+'\n'.join('            '+field+' as '+default.replace('\n','\n    ') for field,_,default in properties)
    fail('unsupported cross-object ABI type (scalars, scalar lists, own exported plain records only)')


def recursive_record_groups(module):
    """Own exported SCCs with finite by-value layout and list-mediated cycles.

    Reject renamed, foreign, nested nominal-list or generic fields. The native
    compiler remains responsible for layout/copy/tracing code generation.
    """
    records={e['identity']:e for e in module['exports'] if e['category']=='blueprint'}
    if len(records)>64:fail('separate record inventory limit')
    def edge(t):
        if t.get('element') is None and t.get('name') in records:return t['name'],False
        if t.get('name')=='list' and isinstance(t.get('element'),dict):
            e=t['element']
            if e.get('element') is None and e.get('name') in records:return e['name'],True
        return None
    links={n:[v for p in e['signature']['properties'] if (v:=edge(p['type'])) is not None] for n,e in records.items()}
    def reachable(n):
        seen=set();work=[target for target,_ in links[n]]
        while work:
            k=work.pop()
            if k in seen:continue
            seen.add(k);work.extend(target for target,_ in links[k])
        return seen
    reach={n:reachable(n) for n in records};groups={}
    for n in records:
        if n not in reach[n]:continue
        group=frozenset(k for k in reach[n] if n in reach[k]);groups[n]=group
        e=records[n]
        if e['identity']!=e['name'] or e['signature']['type_parameter']!='null':fail('recursive record ABI requires unrenamed concrete nominal identity')
        for p in e['signature']['properties']:
            v=edge(p['type'])
            if v and v[0] in group:continue
            abi_type(p['type']) # only scalar and scalar-list leaves
    # A direct by-value cycle has no finite layout, even if the SCC also has
    # an indirect edge. Do not rely on a later host C compiler to detect it.
    visiting=set();done=set()
    def visit(n):
        if n in visiting:fail('infinite recursive record ABI layout')
        if n in done:return
        visiting.add(n)
        for target,indirect in links[n]:
            if not indirect:visit(target)
        visiting.remove(n);done.add(n)
    for n in records:visit(n)
    return groups


def indirect_group_target(t,group):
    if t.get('name')=='list' and isinstance(t.get('element'),dict):
        e=t['element']
        if e.get('element') is None and e.get('name') in group:return e['name']
    return None


def stub_source(module):
    name=module['module']
    if not IDENT.fullmatch(name):fail('bad module identity')
    lines=[f'module {name} contains'];exports=module['exports']
    if not any(e['category']=='routine' for e in exports):fail('module must export at least one routine')
    records={}; pending={};groups=recursive_record_groups(module)
    for e in exports:
        if not IDENT.fullmatch(e['name']) or e['category'] not in ('routine','blueprint','issue'):fail('unsupported export category')
        lines.append('    export '+e['name'])
        if e['category']=='blueprint':
            sig=e['signature'];ident=e['identity']
            if sig['type_parameter']!='null' or not sig['properties']:fail('generic or empty record ABI not supported')
            if not IDENT.fullmatch(ident) or ident in pending:fail('invalid or duplicate record identity')
            pending[ident]=e
    # By-value dependency graph remains acyclic. List-mediated SCC edges use
    # finite empty-list defaults; validate every participating C tag.
    if len(pending)>64:fail('separate record inventory limit')
    visiting=set();expanded=0
    def resolve(ident,depth=0):
        nonlocal expanded
        if ident in records:return
        if ident in visiting or depth>=16:fail('cyclic or too deep separate record ABI')
        if ident not in pending:fail('foreign record ABI not supported')
        visiting.add(ident);e=pending[ident];properties=[];fields=set();group=groups.get(ident,())
        for prop in e['signature']['properties']:
            field=prop['name'];t=prop['type']
            if not IDENT.fullmatch(field) or field in fields:fail('bad or duplicate record field identity')
            fields.add(field)
            if t.get('element') is None and t.get('name') in pending:resolve(t['name'],depth+1)
            target=indirect_group_target(t,group)
            if target:
                typ='list of '+target;default='empty '+typ
            else:typ,default=abi_type(t,records)
            expanded+=len(default)
            if expanded>262144:fail('separate stub expansion limit')
            properties.append((field,typ,default))
        visiting.remove(ident);records[ident]=(e['name'],properties)
    for ident in pending:resolve(ident)
    for name,properties in records.values():
        lines.append('    blueprint '+name+' defines')
        lines.extend('        property '+field+' of type '+typ for field,typ,_ in properties)
    for e in exports:
        if e['category']!='issue':continue
        sig=e['signature'];props=sig['properties']
        if sig['type_parameter']!='null' or not 1<=len(props)<=32:fail('unsupported separate issue identity or payload')
        if len(props)==1 and props[0]['name']!='message':fail('unsupported separate issue identity or payload')
        lines.append('    issue '+e['name']+' carries');fields=set()
        for prop in props:
            field=prop['name']
            if not IDENT.fullmatch(field) or field in fields:fail('invalid issue field identity')
            fields.add(field)
            payload,_=abi_type(prop['type'],records if len(props)==1 else None)
            lines.append('        property '+field+' of type '+payload)
    allowed_optional_records=optional_record_inventory(module)
    for e in exports:
        if e['category']!='routine':continue
        s=e['signature'];kind=s['kind']
        for t in [p['type'] for p in s['parameters']]+[s['result']]:
            payload=optional_payload(t,records)
            if payload and payload not in SCALAR and payload not in allowed_optional_records:fail('unsupported aggregate optional ABI payload')
        if s['type_parameter']!='null' or s['bound']!='null' or kind not in ('action','calculation'):fail('generic or nonordinary export not supported')
        params=[]
        for p in s['parameters']:
            if not IDENT.fullmatch(p['name']):fail('bad parameter identity')
            params.append(p['name']+' of type '+abi_type(p['type'],records,allow_optional=True)[0])
        line=f'    routine {e["name"]} of type {kind}'+(' taking '+' and '.join(params) if params else '')
        if kind=='calculation':
            result,default=abi_type(s['result'],records,allow_optional=True);line+=' giving back '+result;body='give back '+default
        else:
            if s['result'] not in (None,{'name':'action','element':None}):fail('invalid action result')
            body='show ""'
        lines.extend([line+' implements','        '+body])
    return ('\n'.join(lines)+'\n').encode()

def optional_c_type(text,actual,payload,records=()):
    allowed={'idiom_record_'+name for name,base in optional_names(records).items() if base==payload}
    if actual not in allowed:fail('optional ABI signature mismatch: '+payload)
    recursive=payload not in SCALAR and 'recursive_family' in records[payload]
    if recursive:
        if text.count(f'typedef struct {actual} {actual};')!=1:fail('optional recursive forward tag mismatch: '+payload)
        pat=r'^struct '+re.escape(actual)+r' \{\n([^{}]*?)^\};$'
    else:pat=r'^typedef struct \{\n([^{}]*?)^\} '+re.escape(actual)+r';$'
    found=re.findall(pat,text,re.M)
    slot=C_LIST.get(payload,'idiom_list_rec_'+payload)
    if payload not in SCALAR:
        rec='idiom_record_'+payload
        if text.count(f'typedef struct {{ {rec} *data; size_t len; size_t cap; }} {slot};')!=1:
            fail('optional aggregate slot ABI mismatch: '+payload)
    expected=['int64_t f_e2internal_tag;',slot+' f_e2internal_slot_1;']
    if len(found)!=1 or [x.strip() for x in found[0].splitlines()]!=expected:
        fail('optional ABI layout mismatch: '+payload)

def optional_routine(e,records=()):
    sig=e['signature']
    return e['category']=='routine' and (optional_payload(sig.get('result'),records) or any(optional_payload(p['type'],records) for p in sig['parameters']))

def canonical_abi_type(t,records=None):
    records=records or {}
    payload=optional_payload(t,records)
    if payload:return {'family':'idiom.optional','version':1,'payload':records.get(payload,payload),'layout':['tag:int64','slot:list of '+payload]}
    if t.get('element') is None and t.get('name') in records:
        return {'record':records[t['name']]}
    # Existing scalar and scalar-list ABI; no foreign or generic records mixed
    # with optional signatures until those have independently checked contracts.
    name,_=abi_type(t)
    return {'type':name}

def nominal_abi_contract(module):
    """Stable source identities with versioned shape; no compiler typedef spelling."""
    entries=[];groups=recursive_record_groups(module);records=optional_record_inventory(module)
    for e in module['exports']:
        if e['category']=='blueprint' and e['identity'] in groups:
            fields=[]
            for p in e['signature']['properties']:
                t=p['type']
                group=groups[e['identity']];target=indirect_group_target(t,group)
                if target:
                    shape={'indirect_list_of':{'module':module['module'],'name':target}}
                elif t.get('element') is None and t.get('name') in group:
                    shape={'value_record':{'module':module['module'],'name':t['name']}}
                else:shape=canonical_abi_type(t)
                fields.append({'name':p['name'],'type':shape})
            entries.append({'kind':'recursive-record','name':e['name'],'fields':fields,'family':sorted(groups[e['identity']]),'version':1})
        elif e['category']=='routine' and optional_routine(e,records):
            sig=e['signature']
            entries.append({'kind':'routine','name':e['name'],'parameters':[canonical_abi_type(p['type'],records) for p in sig['parameters']],
                            'result':{'type':'action'} if sig['kind']=='action' else canonical_abi_type(sig['result'],records),'version':1})
    return {'format':ABI_CONTRACT_FORMAT,'module':module['module'],'entries':sorted(entries,key=lambda x:(x['kind'],x['name']))}

def verify_optional_routines(text,modules):
    # The native emitter is authoritative. Validate the actual exported and
    # imported-stub function definitions, not merely the interface parser.
    for module in modules:
        records=optional_record_inventory(module)
        for e in module['exports']:
            if e['category']!='routine' or not optional_routine(e,records):continue
            sig=e['signature'];name='idiom_r_'+e['identity']
            defs=[m for m in FUNC.finditer(text) if m.group(2)==name]
            if len(defs)!=1:fail('missing or duplicate optional ABI definition: '+name)
            m=defs[0];header=m.group(0);start=header.index('(',header.index(name));end=header.index(')',start)
            args=header[start+1:end].strip();parts=[] if args in ('','void') else args.split(',')
            if len(parts)!=len(sig['parameters']):fail('optional ABI parameter count mismatch: '+name)
            def check(t,actual):
                actual=' '.join(actual.split());payload=optional_payload(t,records)
                if payload:optional_c_type(text,actual,payload,records);return
                canonical_abi_type(t,records)
                expected=('idiom_record_'+t['name'] if t['name'] in records else C_SCALAR[t['name']]) if t['element'] is None else C_LIST[t['element']['name']]
                if actual!=expected:fail('ordinary type in optional ABI signature mismatch: '+name)
            for p,part in zip(sig['parameters'],parts):
                decl=re.fullmatch(r'(.+?)\s+([A-Za-z_][A-Za-z_0-9]*)',part.strip())
                if not decl:fail('unsupported optional ABI parameter declaration')
                check(p['type'],decl.group(1))
            result=m.group(1).strip()
            if sig['kind']=='action':
                if result!='void':fail('optional ABI action result mismatch')
            else:check(sig['result'],result)
            # Native C emission also declares prototypes. Reject disagreement
            # before invoking the C compiler, rather than trusting the definition.
            protos=re.findall(r'^([A-Za-z_][A-Za-z_0-9 \t*]*[ \t*])'+re.escape(name)+r'\(([^;\n{}]*)\)[ \t]*;$',text,re.M)
            if len(protos)!=1:fail('missing or duplicate optional ABI prototype: '+name)
            proto_result,proto_args=protos[0]
            if proto_result.strip()!=result or proto_args.strip()!=args:
                fail('optional ABI prototype disagrees with definition: '+name)

def verify_record_layouts(text,modules):
    """Check actual anonymous C record declarations against validated ordered fields.

    Only scalar/scalar-list fields cross these prototype object boundaries.
    Names of typedefs can differ due to module collision rewriting; corresponding
    anonymous structure members must retain identical names, order and C types.
    """
    modules=list(modules)
    verify_optional_routines(text,modules)
    c_scalar={'integer':'int64_t','boolean':'bool','string':'const char *'}
    c_list={'integer':'idiom_list_int','boolean':'idiom_list_bool','string':'idiom_list_str'}
    for module in modules:
        own_records={e['identity'] for e in module['exports'] if e['category']=='blueprint'}
        groups=recursive_record_groups(module)
        for e in module['exports']:
            if e['category'] not in ('blueprint','issue'):continue
            ident=e['identity'];expected=[]
            if not IDENT.fullmatch(ident):fail('bad record layout identity')
            group=groups.get(ident,()) if e['category']=='blueprint' else ()
            recursive=bool(group)
            for prop in e['signature']['properties']:
                t=prop['type']
                target=indirect_group_target(t,group)
                if target:
                    typ='idiom_list_rec_'+target
                elif t['element'] is None and t['name'] in own_records:
                    typ='idiom_record_'+t['name']
                else:
                    abi_type(t)
                    typ=c_scalar[t['name']] if t['element'] is None else c_list[t['element']['name']]
                expected.append(typ+' f_'+prop['name']+';')
            if recursive:
                rec='idiom_record_'+ident;lst='idiom_list_rec_'+ident
                forward=f'typedef struct {rec} {rec};'
                list_decl=f'typedef struct {{ {rec} *data; size_t len; size_t cap; }} {lst};'
                if text.count(forward)!=1 or text.count(list_decl)!=1:fail('recursive record ABI indirect layout mismatch: '+ident)
                pattern=r'^struct '+re.escape(rec)+r' \{\n([^{}]*?)^\};$'
            else:
                pattern=r'^typedef struct \{\n([^{}]*?)^\} idiom_record_'+re.escape(ident)+r';$'
            found=re.findall(pattern,text,re.M)
            if len(found)!=1 or [line.strip() for line in found[0].splitlines()]!=expected:
                fail('record ABI layout mismatch: '+module['module']+'::'+e['name'])


def shared_runtime(raw:bytes):
    """Linkage-only transformation of one exact known runtime header."""
    text=raw.decode();typedefs=[];lines=text.splitlines();i=0
    while i<len(lines):
        if not lines[i].startswith('typedef '):i+=1;continue
        part=[lines[i]];depth=lines[i].count('{')-lines[i].count('}');i+=1
        while depth or not part[-1].rstrip().endswith(';'):
            if i>=len(lines):fail('unexpected runtime typedef')
            part.append(lines[i]);depth+=lines[i].count('{')-lines[i].count('}');i+=1
        typedefs.append('\n'.join(part))
    funcs=list(dict.fromkeys(m.group(1) for m in RUNTIME_FUNC.finditer(text)))
    if len(typedefs)!=16 or len(funcs)<60 or not any(t.endswith("} idiom_file_token;") for t in typedefs):fail('unexpected runtime declaration inventory')
    decls=['#ifndef IDIOM_SHARED_RUNTIME_H','#define IDIOM_SHARED_RUNTIME_H','#ifndef _POSIX_C_SOURCE','#define _POSIX_C_SOURCE 200809L','#endif',*[x for x in lines if x.startswith('#include ')],*typedefs,'struct idiom_runtime_context;','struct idiom_resource;','struct idiom_issue_frame;','struct idiom_process_resource;','struct idiom_file_resource;','struct idiom_buffer_resource;','struct idiom_custom_resource;','struct idiom_lang_task_control;','struct idiom_lang_task_state;']
    decls.extend('extern '+x+';' for x in funcs)
    for tag in ('int','bool','str'):
        outer='idiom_list_list_'+tag;inner='idiom_list_'+tag
        decls.extend([f'typedef struct {{ {inner} *data; size_t len; size_t cap; }} {outer};',f'{outer} {outer}_empty(void);',f'void {outer}_append({outer} *s,{inner} value);',f'{outer} {outer}_single({inner} value);',f'{outer} {outer}_copy({outer} src);',f'{inner} {outer}_get({outer} s,int64_t i);',f'void {outer}_set({outer} *s,int64_t i,{inner} value);',f'void idiom_gc_trace_list_list_{tag}(const void *slot);'])
    decls.append('#endif')
    impl=RUNTIME_FUNC.sub(lambda m:m.group(1),text)
    impl=re.sub(r'^ static (?=[A-Za-z_])',' ',impl,flags=re.M)
    if RUNTIME_FUNC.search(impl):fail('unconverted runtime linkage')
    return ('\n'.join(decls)+'\n').encode(),impl.encode()

def function_names(text):return [m.group(2) for m in FUNC.finditer(text)]
def remove_bodies(text,names):
    spans=[];found=set()
    for m in FUNC.finditer(text):
        name=m.group(2)
        if name not in names:continue
        if name in found:fail('duplicate emitted function: '+name)
        end=text.find('\n}\n',m.end())
        if end<0:fail('unrecognized C function boundary')
        spans.append((m.start(),end+3));found.add(name)
    if found!=set(names):fail('missing generated stub definitions: '+str(set(names)-found))
    for a,b in reversed(spans):text=text[:a]+text[b:]
    if set(function_names(text))&set(names):fail('stub definition survived removal')
    return text

def stable(module,name,private=False):
    if not IDENT.fullmatch(module) or not IDENT.fullmatch(name):fail('bad native identity')
    return f'idiom_e3d_{"private" if private else "export"}_{len(module)}_{module}_{name}'

# Token-aware translation of the nominal string operand of compiler-emitted
# exception runtime calls. Never rewrite arbitrary user literals or comments.
C_TOKEN=re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_][A-Za-z_0-9]*',re.S)
ISSUE_CALLS={'idiom_issue_raise','idiom_issue_raise_int','idiom_issue_raise_bool','idiom_issue_raise_box','idiom_issue_take','idiom_issue_take_int','idiom_issue_take_bool','idiom_issue_take_box','idiom_issue_matches'}
ISSUE_OPERAND=re.compile(r'\s*\(\s*"([A-Za-z_][A-Za-z_0-9]*)"')

def qualify_issue_calls(text,modules):
    identities={}
    for m in modules:
        owner=m['module']
        for e in m['exports']:
            if e['category']!='issue':continue
            name=e['name'];ident=e['identity']
            if not all(IDENT.fullmatch(x) for x in (owner,name,ident)):fail('invalid typed issue identity')
            canonical=owner+'::'+name
            if ident in identities and identities[ident]!=canonical:fail('ambiguous emitted issue identity')
            identities[ident]=canonical
    spans=[]
    for token in C_TOKEN.finditer(text):
        if token.group() not in ISSUE_CALLS:continue
        operand=ISSUE_OPERAND.match(text,token.end())
        if not operand:fail('unexpected emitted issue runtime operand')
        old=operand.group(1)
        if old in identities:spans.append((operand.start(1),operand.end(1),identities[old]))
    for start,end,value in reversed(spans):text=text[:start]+value+text[end:]
    return text


def canonical_optional_tags(text,modules):
    # Keep internal typedefs and functions intact. Only named optional struct
    # tags at the independent-object boundary need cross-TU reconciliation.
    # Called after layout/signature validation, with exactly two declarations.
    seen={}
    for module in modules:
        records=optional_record_inventory(module)
        for e in module['exports']:
            if e['category']!='routine':continue
            sig=e['signature']
            for t in [p['type'] for p in sig['parameters']]+[sig['result']]:
                payload=optional_payload(t,records)
                if payload not in records or 'recursive_family' not in records[payload]:continue
                tag=f"idiom_abi_optional_{len(module['module'])}_{module['module']}_{payload}"
                for name,base in optional_names(records).items():
                    if base!=payload:continue
                    old='idiom_record_'+name
                    forward=f'typedef struct {old} {old};';definition=f'struct {old} {{'
                    if old in seen:
                        if seen[old]!=tag:fail('ambiguous recursive optional ABI tag')
                        continue
                    if forward not in text:continue
                    if text.count(forward)!=1 or text.count('\n'+definition+'\n')!=1:fail('unexpected recursive optional ABI tag declarations')
                    if re.search(r'\b'+re.escape(tag)+r'\b',text):fail('recursive optional ABI tag collision')
                    text=text.replace(forward,f'typedef struct {tag} {old};',1).replace('\n'+definition+'\n',f'\nstruct {tag} {{\n',1)
                    seen[old]=tag
    return text


def transform(text,remove,mapping,modules=()):
    text=canonical_optional_tags(text,modules)
    text=qualify_issue_calls(remove_bodies(text,remove),modules)
    include='#include "idiom_stage0_runtime.h"'
    if text.count(include)!=1:fail('unrecognized runtime include')
    replacement='#include "idiom_shared_runtime.h"\n'+'\n'.join(f'#define {a} {b}' for a,b in sorted(mapping.items()))
    return text.replace(include,replacement,1)


class Cache:
    def __init__(self,root):
        self.root=root.resolve() if root else None
        if self.root:
            self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
            if not self.root.is_dir():fail('invalid cache directory')
    def stage(self,key,where,names,builder):
        where.mkdir();entry=self.root/key if self.root else None
        if entry and entry.is_dir() and not entry.is_symlink():
            try:
                meta=entry/'hashes.json'
                if not meta.is_file() or meta.is_symlink():fail('cache metadata unavailable')
                digests=json.loads(meta.read_text())
                if not isinstance(digests,dict) or set(digests)!=set(names):fail('cache inventory mismatch')
                for name in names:
                    p=entry/name
                    if not p.is_file() or p.is_symlink() or file_sha(p)!=digests[name]:fail('cache digest mismatch')
                for name in names:shutil.copyfile(entry/name,where/name)
                return True
            except (OSError,ValueError,TypeError,KeyError):pass
        builder(where)
        if not all((where/n).is_file() for n in names):fail('incomplete build stage')
        if entry and not entry.exists():
            tmp=Path(tempfile.mkdtemp(prefix='.cache-',dir=self.root))
            try:
                for name in names:shutil.copyfile(where/name,tmp/name)
                (tmp/'hashes.json').write_text(json.dumps({n:file_sha(tmp/n) for n in names},sort_keys=True)+'\n')
                try:tmp.rename(entry)
                except OSError:pass # concurrent cache publication; never replace contents
            finally:
                if tmp.exists():shutil.rmtree(tmp)
        return False


def build(compiler:Path,entry:Path,dest:Path,cache:Path|None,cc:str,sanitize:bool,optimization:str="0"):
    if optimization not in ("0","1","2"):fail("unsupported experimental optimization level")
    compiler=compiler.resolve();entry=entry.absolute();dest=dest.absolute();tool=Path(shutil.which(cc) or fail('C compiler unavailable')).resolve()
    if dest.exists() or dest.is_symlink():fail('destination already exists')
    raw=read_source(entry)
    def direct(b):
        matches=list(IMPORT.finditer(b))
        if len(matches)>64:fail('prototype import limit')
        return sorted({m.group(2).decode() for m in matches})
    names=direct(raw)
    if not names:fail('prototype requires direct imports')
    libs={};dependencies={};visiting=set();order=[]
    def visit(n,depth):
        if n in visiting:fail('prototype cyclic imports')
        if n in libs:return
        if depth>16 or len(libs)+len(visiting)>=16:fail('prototype graph limit')
        if n in ('main','original','unit','stub') or n==entry.stem:fail('reserved prototype staging module filename')
        visiting.add(n)
        path=entry.parent/(n+'.idiom');b=read_source(path);deps=direct(b)
        for d in deps:visit(d,depth+1)
        visiting.remove(n);libs[n]=b;dependencies[n]=deps;order.append(n)
    for n in names:visit(n,1)
    # Exported issue identities are stable module::name strings. Keep the
    # original fail-closed restriction for duplicate private issues until the
    # interface inventory exposes all private nominal identities too.
    issue_names={}
    for owner,source in [('application',raw),*libs.items()]:
        exported={m.group(1).decode() for m in re.finditer(rb'^    export[ \t]+([A-Za-z_][A-Za-z_0-9]*)[ \t]*(?:--[^\n]*)?$',source,re.M)}
        for match in re.finditer(rb'^    issue[ \t]+([A-Za-z_][A-Za-z_0-9]*)[ \t]+carries(?:[ \t]*(?:--[^\n]*)?)$',source,re.M):
            issue=match.group(1).decode()
            public=issue in exported
            if issue in issue_names and (not public or not issue_names[issue]):fail('separate exception ABI requires globally distinct issue names for private issues: '+issue)
            issue_names[issue]=public
    rt=(BS/'user_runtime/idiom_stage0_runtime.h').read_bytes();pins=json.loads((ROOT/'idiom/PINS.json').read_text())
    if sha(rt)!=pins['bootstrap/user_runtime/idiom_stage0_runtime.h']:fail('unrecognized user runtime')
    header,impl=shared_runtime(rt)
    # One resource ABI implementation, in the same object as the GC and issue TLS.
    # Preserve the original runtime header: no second per-object context.
    abi_paths = ('bootstrap/user_runtime/idiom_resource_abi.h',
                 'bootstrap/user_runtime/idiom_resource_abi_impl.h')
    abi = [(ROOT / name).read_bytes() for name in abi_paths]
    for name, data in zip(abi_paths, abi):
        if sha(data) != pins.get(name): fail('unrecognized resource ABI header: '+name)
    if not header.endswith(b'#endif\n'): fail('unexpected shared runtime guard')
    header = header[:-7] + b'#include "idiom_resource_abi.h"\n#endif\n'
    # The transformed base runtime is already present above this definition.
    include = b'#include "idiom_stage0_runtime.h"\n'
    if abi[1].count(include)!=1: fail('unexpected resource ABI implementation include')
    impl += b'\n' + abi[1].replace(include,b'',1)
    flags=[*FLAGS,'-O'+optimization]+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if sanitize else [])
    common={'compiler':file_sha(compiler),'runtime':sha(rt),'resource_abi':{name:sha(data) for name,data in zip(abi_paths,abi)},'helper':file_sha(Path(__file__)),'cc':str(tool),'cc_sha256':file_sha(tool),'cc_version':invoke([tool,'--version']).decode(),'flags':flags}
    key=lambda x:sha(canonical([common,x]));store=Cache(cache);records=[]
    with tempfile.TemporaryDirectory(prefix='.idiom-separate-',dir=dest.parent) as td:
        work=Path(td);publish=work/'publish';publish.mkdir()
        def cc_object(w,source):
            invoke([tool,*flags,'-I',publish/'runtime','-c',w/source,'-o',w/'module.o'])
        def runtime_stage(w):
            (w/'idiom_shared_runtime.h').write_bytes(header);(w/'runtime.c').write_bytes(impl);(w/'idiom_resource_abi.h').write_bytes(abi[0])
            invoke([tool,*flags,'-c',w/'runtime.c','-o',w/'module.o'])
        runtime=publish/'runtime';rk=key(['runtime',sha(header),sha(impl),sha(abi[0])])
        hit=store.stage(rk,runtime,['idiom_shared_runtime.h','idiom_resource_abi.h','runtime.c','module.o'],runtime_stage)
        records.append({'stage':'runtime','key':rk,'cache_hit':hit,'object_sha256':file_sha(runtime/'module.o')})
        leaf_stubs={};objects=[runtime/'module.o'];nominal_contracts={}
        for n in order:
            b=libs[n];deps=dependencies[n];depstubs={d:leaf_stubs[d] for d in deps}
            stage=('leaf-' if not deps else 'module-')+n
            where=publish/stage;lk=key(['library',n,sha(b),[(d,sha(v)) for d,v in depstubs.items()]])
            def leaf_stage(w,n=n,b=b,depstubs=depstubs):
                orig=w/'original.idiom';orig.write_bytes(b)
                for d,stub in depstubs.items():(w/(d+'.idiom')).write_bytes(stub)
                doc=checked_interface(compiler,orig,True)
                mods={m['module']:m for m in doc['modules']}
                if set(mods)!={n,*depstubs}:fail('library interface does not match direct dependency graph')
                mod=mods[n];stub=stub_source(mod);(w/'interface.json').write_bytes(canonical(doc)+b'\n');(w/'stub.idiom').write_bytes(stub)
                body=w/'unit.idiom';clean=re.sub(rb'^    export [A-Za-z_][A-Za-z_0-9]*[ \t]*(?:--[^\n]*)?$',b'',b,flags=re.M);body.write_bytes(clean.rstrip(b'\n')+b'\n'+STUB_MAIN)
                invoke([compiler,body,w/'emitted.c']);text=(w/'emitted.c').read_text()
                verify_record_layouts(text,mods.values())
                defs=set(function_names(text));exports={'idiom_r_'+e['identity']:stable(n,e['name']) for e in mod['exports'] if e['category']=='routine'}
                if not set(exports)<=defs:fail('exported definition missing')
                imported={'idiom_r_'+e['identity']:stable(d,e['name']) for d in depstubs for e in mods[d]['exports'] if e['category']=='routine'}
                if set(imported)&set(exports):fail('overlapping imported and exported native identities')
                mapping=dict(exports,**imported)
                mapping.update({x:stable(n,x[len('idiom_r_'):],True) for x in defs if x.startswith('idiom_r_') and x!='idiom_r_main' and x not in mapping})
                (w/'native.c').write_text(transform(text,{'main','idiom_r_main',*imported},mapping,mods.values()));cc_object(w,'native.c')
            inventory=['interface.json','stub.idiom','emitted.c','native.c','module.o','original.idiom','unit.idiom',*[d+'.idiom' for d in deps]]
            hit=store.stage(lk,where,inventory,leaf_stage)
            doc=json.loads((where/'interface.json').read_text())
            observed={m['module']:nominal_abi_contract(m) for m in doc['modules']}
            for dep in deps:
                if observed[dep]!=nominal_contracts[dep]:fail('nominal ABI contract mismatch: '+dep)
            nominal_contracts[n]=observed[n]
            leaf_stubs[n]=(where/'stub.idiom').read_bytes();objects.append(where/'module.o')
            records.append({'stage':('leaf:' if not deps else 'module:')+n,'key':lk,'cache_hit':hit,'source_sha256':sha(b),'interface_stub_sha256':sha(leaf_stubs[n]),'object_sha256':file_sha(where/'module.o')})
        leaf_stubs={n:leaf_stubs[n] for n in names}
        where=publish/'application';ak=key(['application',sha(raw),[(n,sha(b)) for n,b in leaf_stubs.items()]])
        def application_stage(w):
            (w/'main.idiom').write_bytes(raw)
            for n,b in leaf_stubs.items():(w/(n+'.idiom')).write_bytes(b)
            doc=checked_interface(compiler,w/'main.idiom');(w/'interface.json').write_bytes(canonical(doc)+b'\n')
            mapping={}
            for mod in doc['modules']:
                n=mod['module']
                if n not in leaf_stubs:continue
                for e in mod['exports']:
                    if e['category']!='routine':continue
                    ident='idiom_r_'+e['identity'];mapping[ident]=stable(n,e['name'])
            if not mapping:fail('no imported interfaces')
            invoke([compiler,w/'main.idiom',w/'emitted.c']);text=(w/'emitted.c').read_text()
            verify_record_layouts(text,[m for m in doc['modules'] if m['module'] in leaf_stubs])
            (w/'native.c').write_text(transform(text,set(mapping),mapping,doc['modules']));cc_object(w,'native.c')
        hit=store.stage(ak,where,['main.idiom',*[n+'.idiom' for n in leaf_stubs],'interface.json','emitted.c','native.c','module.o'],application_stage)
        app_doc=json.loads((where/'interface.json').read_text())
        for m in app_doc['modules']:
            if m['module'] in leaf_stubs and nominal_abi_contract(m)!=nominal_contracts[m['module']]:fail('nominal ABI contract mismatch: '+m['module'])
        objects.append(where/'module.o');records.append({'stage':'application','key':ak,'cache_hit':hit,'object_sha256':file_sha(where/'module.o')})
        invoke([tool,*flags,*objects,'-o',publish/'program'])
        receipt={'format':'IDIOM-E3D-DAG-SEPARATE-EXPERIMENT-2','scope':'bounded acyclic sibling modules; scalar, single-level scalar-list, own acyclic nested plain records, bounded unrenamed finite list-indirect recursive families, and scalar or own unrenamed record optional (acyclic or bounded list-mediated SCC) nongeneric exported routines; scalar, scalar-list and own exported acyclic plain-record exception payloads; module-qualified exported issue identities; globally distinct private issue names; shared runtime','inputs':common,'stages':records,'program_sha256':file_sha(publish/'program'),'program_executed':False,'nominal_abi_contracts':{n:{'contract':c,'sha256':sha(canonical(c))} for n,c in nominal_contracts.items()}}
        (publish/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        if dest.exists() or dest.is_symlink():fail('destination appeared')
        publish.rename(dest)
    return receipt


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--entry',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--cache',type=Path);p.add_argument('--cc',choices=['gcc','clang'],default='gcc');p.add_argument('--sanitize',action='store_true');p.add_argument('--optimization',choices=['0','1','2'],default='0',help='experimental C99 optimization level, part of every object cache key');a=p.parse_args()
    try:
        receipt=build(a.compiler,a.entry,a.output,a.cache,a.cc,a.sanitize,a.optimization)
        for s in receipt['stages']:print(s['stage'], 'cache hit' if s['cache_hit'] else 'built')
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:print('E3D separate prototype:',e,file=__import__('sys').stderr);return 2
    return 0
if __name__=='__main__':raise SystemExit(main())
