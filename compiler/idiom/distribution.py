"""Build and gate reproducible Linux x86-64 native install ZIPs from a trusted checkout.
No production authorization, signature, or external dependency-complete SBOM claim.
"""
from __future__ import annotations
import argparse, hashlib, json, os, stat, sys, zipfile
from pathlib import Path
from .__main__ import ROOT, select, sha
from .release_verify import verify

MODULES='StdMath StdText StdCollections StdFiles StdNumbers StdPaths StdJson StdJsonQuery StdCheckedFiles StdSystem StdIntTree StdJsonTree StdSafeInts'.split()
def canonical(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()

def payload(build):
    exe,receipt=select(build,'gcc');raw=exe.read_bytes()
    if raw[:6]!=b'\x7fELF\x02\x01' or raw[18:20]!=b'\x3e\x00':raise ValueError('distribution profile requires Linux x86-64 ELF')
    files={'bin/idiom':(raw,0o755),'share/idiom/runtime/idiom_stage0_runtime.h':((ROOT/'bootstrap/user_runtime/idiom_stage0_runtime.h').read_bytes(),0o644)}
    for name in MODULES:files[f'share/idiom/stdlib/{name}.idiom']=((ROOT/'stdlib'/f'{name}.idiom').read_bytes(),0o644)
    files['README.txt']=(b'IDIOM development checkpoint, Linux x86-64. Extract to a new prefix, preserve executable mode on bin/idiom, and add bin to PATH. No IDIOM 1.0 authorization. System C compiler and POSIX runtime are external prerequisites.\n',0o644)
    files['PROVENANCE.json']=(canonical({'schema':1,'release_class':'development-checkpoint','production_ready':False,'target':'linux-x86_64','compiler_sha256':sha(exe),'compiler_source_sha256':receipt['source_sha256'],'receipt_sha256':sha(Path(build)/'receipt.json'),'bootstrap':'authenticated-existing-receipt','toolchains':receipt['toolchains'],'external_prerequisites':['POSIX Linux userspace','system C compiler and pthread support'],'publisher_signature':None}),0o644)
    # File-level CycloneDX inventory. Does not assert licenses or identify all
    # dynamically linked/system dependencies; those remain release gates.
    files['SBOM.cdx.json']=(canonical({'bomFormat':'CycloneDX','specVersion':'1.5','version':1,'components':[{'type':'file','name':n,'bom-ref':n,'hashes':[{'alg':'SHA-256','content':digest(b)}]} for n,(b,_) in sorted(files.items())]}),0o644)
    files['SHA256SUMS']=(b''.join(f'{digest(b)}  {n}\n'.encode() for n,(b,_) in sorted(files.items())),0o644)
    return files

def create(out,build):
    files=payload(build)
    with open(out,'xb') as f:
        with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name,(data,mode) in sorted(files.items()):
                i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.create_system=3;i.external_attr=(stat.S_IFREG|mode)<<16;i.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(i,data,compresslevel=9)
    return gate(out,build)

def gate(archive,build):
    report=verify(archive);expected=payload(build)
    with zipfile.ZipFile(archive) as z:
        if set(z.namelist())!=set(expected):raise ValueError('distribution inventory differs from trusted checkout')
        for n,(data,mode) in expected.items():
            i=z.getinfo(n)
            if z.read(i)!=data or stat.S_IMODE(i.external_attr>>16)!=mode:raise ValueError('distribution payload or mode differs: '+n)
    return {'development_package_gate':'pass','production_ready':False,'production_blockers':['language conformance','authoritative ownership and cleanup','structured concurrency','general independent ABI','independent security review','supported Linux x86-64 environments and toolchain conformance','license and external dependency inventory','publisher signing and authorization'],**report}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['create','gate']);p.add_argument('archive',type=Path);p.add_argument('--build',type=Path,default=ROOT/'build/native');a=p.parse_args()
    try:print(json.dumps((create if a.action=='create' else gate)(a.archive,a.build),sort_keys=True));return 0
    except (OSError,ValueError,RuntimeError,KeyError,zipfile.BadZipFile) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
