"""Conservative standalone-file navigation backed by native semantic IDs.

The report lacks exact expression spans. Never infer a location for ambiguous
names or for imported/rewritten sources; match only uniquely anchored tokens.
Unsaved standalone buffers use private temporary snapshots. No compiler fallback, execution, or project source writes.
"""
from __future__ import annotations
import json, os, re, subprocess, tempfile
from contextlib import contextmanager
from pathlib import Path
from .__main__ import cap

WORD=re.compile(r'[A-Za-z_][A-Za-z_0-9]*')
LEX=re.compile(r'--.*$|"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z_0-9]*')
ROUTINE=re.compile(r'^    routine ([A-Za-z_][A-Za-z_0-9]*)\b')
KEYWORDS=('create','create mutable','set','show','if','otherwise','while','for every','match','when','attempt','recover','join task','receive from','resources','tasks','graph','give back','perform','integer','boolean','string','optional','list of','from')

def utf16(s):return len(s.encode('utf-16-le'))//2

def words(line):return [m for m in LEX.finditer(line) if WORD.fullmatch(m.group())]

def source_range(lines,row,token):
    return {'start':{'line':row,'character':utf16(lines[row][:token.start()])},'end':{'line':row,'character':utf16(lines[row][:token.end()])}}

@contextmanager
def source_snapshot(path,text,*,standalone=False):
    """Use a verified saved file or a private standalone buffer snapshot.

    Imported dirty buffers are intentionally excluded: an isolated file cannot
    model unsaved cross-module dependency overlays. Never write to the project.
    """
    raw=text.encode('utf-8')
    if len(raw)>4*1024*1024 or '\r' in text or '\0' in text:
        yield None;return
    imports=bool(re.search(r'(?m)^\s*import\b',text))
    if standalone and imports:
        yield None;return
    saved=path.is_file() and path.stat().st_size==len(raw) and path.read_bytes()==raw
    if saved:
        yield path;return
    if imports:
        yield None;return
    with tempfile.TemporaryDirectory(prefix='idiom-buffer-') as td:
        snapshot=Path(td)/path.name
        snapshot.write_bytes(raw)
        yield snapshot

def report(exe,path,text,strict=False):
    raw=text.encode('utf-8')
    with source_snapshot(path,text,standalone=True) as source:
        if source is None:return None
        env=dict(os.environ,IDIOM_MODULE_DIAGNOSTICS='1');env.pop('IDIOM_TIMINGS',None)
        if strict:
            p=subprocess.run([str(exe),'check','--ownership-required',str(source)],cwd=source.parent,env=env,capture_output=True,timeout=15,preexec_fn=cap)
            if p.returncode:return None
        with tempfile.TemporaryDirectory(prefix='idiom-nav-') as td:
            out=Path(td)/'semantic.json'
            p=subprocess.run([str(exe),'semantic','--expressions',str(source),str(out)],cwd=source.parent,env=env,capture_output=True,timeout=15,preexec_fn=cap)
            if p.returncode or not out.is_file() or out.stat().st_size>32*1024*1024 or source.read_bytes()!=raw:return None
            data=json.loads(out.read_text())
    if data.get('format')!='IDIOM-E6A-SEMANTIC-1' or data.get('expression_ir_version')!=1:return None
    if text.count('\n')>10000 or len(data['routines'])+len(data['bindings'])>2048 or len(data['expressions'])>20000:return None
    return data

class Navigation:
    def __init__(self,text,data):
        self.lines=text.split('\n');self.data=data
        self.routines={r['id']:r for r in data['routines']};self.bindings={b['id']:b for b in data['bindings']};self.blocks={b['id']:b for b in data['blocks']}
        self.ranges={};self.routine_rows=[]
        for rid,r in self.routines.items():
            matches=[(i,m) for i,line in enumerate(self.lines) if (m:=ROUTINE.match(line)) and m.group(1)==r['name']]
            if len(matches)!=1:continue
            row,m=matches[0];token=next(t for t in words(self.lines[row]) if t.start()==m.start(1))
            self.ranges[rid]=source_range(self.lines,row,token);self.routine_rows.append((row,rid))
        self.routine_rows.sort()
        for bid,b in self.bindings.items():
            rid=b['routine'];name=b['name'];row=None;pattern=None
            if b['role']=='parameter' and rid in self.ranges:
                row=self.ranges[rid]['start']['line'];pattern=re.compile(r'\b(?:taking|and)\s+('+re.escape(name)+r')\s+of\s+type\b')
            elif b['role']=='local' and bid in self.blocks and self.blocks[bid]['kind']=='Create':
                row=self.blocks[bid]['line']-1;pattern=re.compile(r'^\s*create\s+(?:mutable\s+)?('+re.escape(name)+r')\s+of\s+type\b')
            if row is None or not 0<=row<len(self.lines) or pattern is None:continue
            matches=list(pattern.finditer(self.lines[row]));tokens=words(self.lines[row])
            if len(matches)!=1:continue
            t=next((t for t in tokens if t.start()==matches[0].start(1)),None)
            if t:self.ranges[bid]=source_range(self.lines,row,t)
    def routine_at(self,row):
        for r,rid in reversed(self.routine_rows):
            if r<=row:
                if any(line.strip() and not line.lstrip().startswith('--') and len(line)-len(line.lstrip())<=4 for line in self.lines[r+1:row+1]):return None
                return rid
        return None
    def token_at(self,row,col):
        if not 0<=row<len(self.lines):return None
        return next((m for m in words(self.lines[row]) if utf16(self.lines[row][:m.start()])<=col<utf16(self.lines[row][:m.end()])),None)
    def label(self,i):
        if i in self.routines:
            r=self.routines[i];params='; '.join(f"{p['name']} of type {p['type']}" for p in r['parameters']);return f"routine {r['name']} ({params}) → {r['result']}"
        b=self.bindings[i];return f"{b['name']} of type {b['type']} ({b['role']})"
    def resolve(self,row,col):
        tok=self.token_at(row,col)
        if not tok:return None
        span=source_range(self.lines,row,tok)
        declarations=[i for i,r in self.ranges.items() if r==span]
        if len(declarations)==1:return declarations[0]
        name=tok.group();rid=self.routine_at(row)
        # Only accept names that native expression/call records anchor on this
        # exact statement line. Decline if there are other same-spelled tokens.
        blocks={i for i,b in self.blocks.items() if b['line']==row+1 and b['routine']==rid}
        hits=[]
        for e in self.data['expressions']:
            b=self.bindings.get(e['binding'])
            if e['block'] in blocks and e['kind']=='Name' and b and b['name']==name:hits.append(b['id'])
        for s in self.data['sites']:
            r=self.routines.get(s['callee'])
            if s['block'] in blocks and r and r['name']==name:hits.append(r['id'])
        matches=[m for m in words(self.lines[row]) if m.group()==name]
        if len(set(hits))==1 and len(hits)==len(matches) and hits[0] in self.ranges:return hits[0]
        return None
    def complete(self,row):
        rid=self.routine_at(row);items=[{'label':k,'kind':14} for k in KEYWORDS]
        for i,r in self.routines.items():
            if i in self.ranges:items.append({'label':r['name'],'kind':3,'detail':self.label(i)})
        for i,b in self.bindings.items():
            if b['routine']!=rid or i not in self.ranges:continue
            line=self.ranges[i]['start']['line']
            # Only parameters and routine-level declarations before cursor;
            # never suggest nested locals beyond their lexical scope.
            if b['role']=='parameter' or (line<row and re.match(r'^ {8}create\b',self.lines[line])):
                items.append({'label':b['name'],'kind':6,'detail':self.label(i)})
        counts={}
        for x in items:counts[x['label']]=counts.get(x['label'],0)+1
        return [x for x in items if counts[x['label']]==1]

    def references(self,i,include_declaration=False):
        if i not in self.ranges:return None
        name=(self.routines[i] if i in self.routines else self.bindings[i])['name']
        result=[];seen=0
        for row,line in enumerate(self.lines):
            for token in words(line):
                if token.group()!=name:continue
                seen+=1
                if seen>256:return None
                span=source_range(self.lines,row,token)
                other=self.resolve(row,span['start']['character'])
                if other is None:return None
                if other==i and (include_declaration or span!=self.ranges[i]):result.append(span)
        return result

# R11: saved cross-module navigation for explicit routine imports and qualified
# calls. The native module graph and typed-interface report are authoritative;
# source anchors are restricted to unambiguous grammar positions. No project
# overlay, unqualified-use inference, global reference inventory or rename.
IMPORT=re.compile(r'^ {4}import ([A-Za-z_][A-Za-z_0-9]*) from ([A-Za-z_][A-Za-z_0-9]*)(?: as ([A-Za-z_][A-Za-z_0-9]*))?\s*(?:--.*)?$')

def module_navigation(exe,path,text,docs,row,col,method,strict=False,*,environment=None,include_declaration=False):
    import hashlib
    raw=text.encode('utf-8');lines=text.split('\n')
    if len(raw)>4*1024*1024 or len(lines)>10000 or row>=len(lines) or '\r' in text or '\0' in text:return None
    imports=[(i,m) for i,line in enumerate(lines) if (m:=IMPORT.fullmatch(line))]
    if not imports or len(imports)>256 or not path.is_file() or path.stat().st_size!=len(raw) or path.read_bytes()!=raw:return None
    env=dict(environment if environment is not None else os.environ,IDIOM_MODULE_DIAGNOSTICS='1');env.pop('IDIOM_TIMINGS',None)
    def native(*args):
        p=subprocess.run([str(exe),*args,str(path)],cwd=path.parent,env=env,capture_output=True,timeout=15,preexec_fn=cap)
        return p.stdout if p.returncode==0 and len(p.stdout)<=32*1024*1024 else None
    if strict and native('check','--ownership-required') is None:return None
    graph=native('graph');typed=native('typed-interfaces')
    if graph is None or typed is None:return None
    data=json.loads(typed)
    if data.get('format')!='IDIOM-E3D-TYPED-SOURCE-1':return None
    paths={}
    for line in graph.decode('utf-8').splitlines():
        parts=line.split('\t')
        if len(parts)!=2 or parts[0] in paths:return None
        paths[parts[0]]=Path(parts[1])
    modules=data.get('modules',[])
    if len(modules)>128 or len(paths)!=len(modules):return None
    exports={};snapshots={};total=0;root=path.resolve()
    for module in modules:
        name=module['module'];p=paths.get(name)
        if p is None or not p.is_absolute() or not p.is_file():return None
        size=p.stat().st_size;total+=size
        if total>4*1024*1024:return None
        b=p.read_bytes()
        if len(b)!=size or hashlib.sha256(b).hexdigest()!=module['source_sha256']:return None
        # LSP clients may use file://localhost or equivalent escaped URIs.
        # Compare the physical source identity rather than the URI spelling.
        from urllib.parse import urlsplit, unquote
        for uri,opened in docs.items():
            u=urlsplit(uri)
            if u.scheme=='file' and u.netloc in ('','localhost') and Path(unquote(u.path)).resolve()==p.resolve():
                if opened[0].encode('utf-8')!=b:return None
        if p.resolve()==root and b!=raw:return None
        snapshots[name]=(p,b.decode('utf-8').split('\n'),b)
        for e in module['exports']:
            key=(name,e['name'])
            if key in exports:return None
            exports[key]=e
    if not any(p.resolve()==root for p,_,_ in snapshots.values()):return None
    def typename(t,depth=0):
        if depth>16:raise ValueError('type depth')
        if t is None:return 'action'
        return t['name']+(' of '+typename(t['element'],depth+1) if t.get('element') is not None else '')
    def describe(module,name):
        e=exports.get((module,name))
        if not e:return None
        s=e['signature'];category=e.get('category')
        if category=='blueprint':
            return f"blueprint {module}.{name} ("+'; '.join(x['name']+' of type '+typename(x['type']) for x in s['properties'])+')'
        if category=='choices':
            variants=[]
            for variant in s['variants']:
                variants.append(variant['name']+(' taking '+'; '.join(typename(x['type']) for x in variant['payload']) if variant['payload'] else ''))
            return f"choices {module}.{name} ("+'; '.join(variants)+')'
        if category!='routine':return None
        params='; '.join(x['name']+' of type '+typename(x['type']) for x in s['parameters'])
        return f"{module}.{name} ({params}) → {typename(s['result'])}"
    # Explicit source import qualifier is the only namespace witness.
    def unchanged():return all(p.stat().st_size==len(b) and p.read_bytes()==b for p,_,b in snapshots.values())
    def variants_at(line,source_imports=None):
        if source_imports is None:source_imports=imports
        ts=words(line);found=[]
        for j in range(1,len(ts)-4):
            if ts[j-1].group() not in ('choice','when') or ts[j+1].group()!='from' or ts[j+3].group()!='from':continue
            span=ts[j-1:j+5]
            if not all(line[a.end():b.start()].isspace() for a,b in zip(span,span[1:])):continue
            ms=[]
            for _,m in source_imports:
                name,module,alias=m.groups()
                if name!=ts[j+2].group() or (alias or module)!=ts[j+4].group():continue
                e=exports.get((module,name),{})
                if e.get('category')!='choices':continue
                for v in e['signature']['variants']:
                    if v['name']==ts[j].group():ms.append((module,name,v))
            if len(ms)==1:found.append((ts[j],ms[0]))
        return found
    if method.endswith('completion'):
        result=[]
        # On a valid snapshot, a prefix at a constructor or match arm is a
        # bounded completion context. Do not suggest variant names elsewhere.
        prefix=lines[row].encode('utf-16-le')[:col*2].decode('utf-16-le',errors='ignore')
        last=words(prefix);context=None;partial=''
        if last and last[-1].group() in ('choice','when') and prefix[last[-1].end():].isspace():context=last[-1].group()
        elif len(last)>1 and last[-2].group() in ('choice','when') and prefix[last[-2].end():last[-1].start()].isspace() and last[-1].end()==len(prefix):
            context=last[-2].group();partial=last[-1].group()
        for _,m in imports:
            name,module,alias=m.groups();label=describe(module,name)
            if not label:continue
            e=exports[(module,name)]
            if context and e['category']=='choices':
                for v in e['signature']['variants']:
                    if not v['name'].startswith(partial):continue
                    spelling=f"{v['name']} from {name} from {alias or module}"
                    result.append({'label':spelling,'kind':20,'detail':f"choice {module}.{name}.{v['name']}"+(' taking '+'; '.join(typename(x['type']) for x in v['payload']) if v['payload'] else '')})
            elif not context and e['category']=='routine':result.append({'label':name+' from '+(alias or module),'kind':3,'detail':label})
        if len({x['label'] for x in result})!=len(result) or not unchanged():return None
        return result
    tokens=words(lines[row]);token=next((t for t in tokens if utf16(lines[row][:t.start()])<=col<utf16(lines[row][:t.end()])),None)
    if token is None:return None
    matches=[]
    variant_matches=[v for t,v in variants_at(lines[row]) if t.start()==token.start()]
    if variant_matches:
        if len(variant_matches)!=1:return None
        module,name,v=variant_matches[0];target,target_lines,b=snapshots[module]
        heads=[i for i,l in enumerate(target_lines) if re.match(r'^ {4}choices '+re.escape(name)+r'\b',l)]
        if len(heads)!=1:return None
        start=heads[0]+1;end=next((i for i in range(start,len(target_lines)) if re.match(r'^ {4}[^ ]',target_lines[i])),len(target_lines))
        pattern=re.compile(r'^ {8}choice ('+re.escape(v['name'])+r')\b')
        candidates=[(i,m) for i in range(start,end) if (m:=pattern.match(target_lines[i]))]
        if len(candidates)!=1:return None
        target_row,m=candidates[0];target_tok=next((t for t in words(target_lines[target_row]) if t.start()==m.start(1)),None)
        if target_tok is None or any(p.stat().st_size!=len(b) or p.read_bytes()!=b for p,_,b in snapshots.values()):return None
        label=f"choice {module}.{name}.{v['name']}"+(' taking '+'; '.join(typename(x['type']) for x in v['payload']) if v['payload'] else '')
        if method.endswith('hover'):return {'contents':{'kind':'plaintext','value':label}}
        if method.endswith('references'):
            refs=[]
            # Search only native-verified reachable modules. Each file uses its
            # own explicit imports, never the root's aliases.
            for _,(ref_path,ref_lines,_) in sorted(snapshots.items()):
                ref_imports=[(i,im) for i,l in enumerate(ref_lines) if (im:=IMPORT.fullmatch(l))]
                if len(ref_imports)>256 or len(ref_lines)>10000:return None
                for ri,line in enumerate(ref_lines):
                    for tok,(m,n,var) in variants_at(line,ref_imports):
                        if (m,n,var['name'])==(module,name,v['name']):
                            refs.append({'uri':ref_path.as_uri(),'range':source_range(ref_lines,ri,tok)})
                            if len(refs)>256:return None
            if include_declaration:refs.insert(0,{'uri':target.as_uri(),'range':source_range(target_lines,target_row,target_tok)})
            return refs if unchanged() else None
        return {'uri':target.as_uri(),'range':source_range(target_lines,target_row,target_tok)}
    if method.endswith('references'):return None
    for ir,m in imports:
        name,module,alias=m.groups();qual=alias or module
        if ir==row and token.start()==m.start(1):matches.append((module,name));continue
        # Qualified routine occurrence: exact three adjacent word tokens and
        # native-accepted explicit call position. No substring/string/comment guesses.
        if token.group()!=name:continue
        category=exports.get((module,name),{}).get('category')
        if category not in ('routine','blueprint','choices'):continue
        j=tokens.index(token)
        if j+2>=len(tokens) or tokens[j+1].group()!='from' or tokens[j+2].group()!=qual:continue
        if not lines[row][token.end():tokens[j+1].start()].isspace() or not lines[row][tokens[j+1].end():tokens[j+2].start()].isspace():continue
        after=j+3<len(tokens) and tokens[j+3].group()=='taking' and lines[row][tokens[j+2].end():tokens[j+3].start()].isspace()
        before=j>0 and tokens[j-1].group()=='perform' and lines[row][tokens[j-1].end():token.start()].isspace()
        if category=='routine' and (after or before):matches.append((module,name))
        # Restrict nominal anchors to explicit qualified type/constructor positions.
        # Do not infer bare names or arbitrary expression uses.
        if category in ('blueprint','choices') and j>0 and lines[row][tokens[j-1].end():token.start()].isspace():
            prev=tokens[j-1].group();prior=tokens[j-2].group() if j>1 else ''
            if (prev=='type' and prior=='of') or (prev=='back' and prior=='giving') or prev=='build' or (prev=='of' and prior in ('list','present','absent','optional')) or prev=='optional':
                matches.append((module,name))
    if len(matches)!=1:return None
    module,name=matches[0];label=describe(module,name)
    if label is None:return None
    target,target_lines,b=snapshots[module]
    category=exports[(module,name)]['category']
    declaration={'routine':ROUTINE,'blueprint':re.compile(r'^ {4}blueprint ([A-Za-z_][A-Za-z_0-9]*)\b'),'choices':re.compile(r'^ {4}choices ([A-Za-z_][A-Za-z_0-9]*)\b')}[category]
    candidates=[(i,m) for i,line in enumerate(target_lines) if (m:=declaration.match(line)) and m.group(1)==name]
    if len(candidates)!=1:return None
    target_row,m=candidates[0];target_tok=next((t for t in words(target_lines[target_row]) if t.start()==m.start(1)),None)
    # Verify all snapshots again before returning a location.
    if target_tok is None or any(p.stat().st_size!=len(b) or p.read_bytes()!=b for p,_,b in snapshots.values()):return None
    if method.endswith('hover'):return {'contents':{'kind':'plaintext','value':label}}
    return {'uri':target.as_uri(),'range':source_range(target_lines,target_row,target_tok)}
