#!/usr/bin/env python3
"""Verify completed local R40 original-seed bootstrap products; no compilation.

This checks byte equality, declared SHA-256 values, and artifact completeness.
The execution transcript is still needed to establish how the artifacts arose.
"""
import argparse, hashlib, json, pathlib, subprocess, tarfile
p=argparse.ArgumentParser();p.add_argument('chain',type=pathlib.Path);p.add_argument('candidate',type=pathlib.Path);p.add_argument('package',type=pathlib.Path);p.add_argument('receipt',type=pathlib.Path);a=p.parse_args()
root=pathlib.Path(__file__).resolve().parents[1];chain=a.chain.resolve();candidate=a.candidate.resolve();package=a.package.resolve();rows=[]
def digest_stream(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def sha(path):
    with open(path,'rb') as stream:return digest_stream(stream)
def same(first,second,label):
    ha,hb=sha(first),sha(second);assert ha==hb,label;rows.append({'check':label,'sha256':ha});print('PASS',label)
expected={'generation1.c','generation2.c','generation3.c','generation4.c','profile1.c','profile2.c','profile3.c','compiler1','compiler2','compiler3','idiom','compiler.idiom','capacity_transition','capacity_transition.c','capacity_transition_profile.c','capacity_transition_self.c'}
manifest={}
for line in (chain/'SHA256SUMS').read_text().splitlines():
    digest,name=line.split(None,1);assert name in expected and name not in manifest and len(digest)==64;manifest[name]=digest
assert set(manifest)==expected,expected-set(manifest)
for name,digest in sorted(manifest.items()):
    assert sha(chain/name)==digest,name;rows.append({'check':'chain manifest '+name,'sha256':digest})
print('PASS exact chain manifest inventory')
pins=json.loads((root/'idiom/PINS.json').read_text());mapping={'capacity_transition.c':chain/'capacity_transition.c','capacity_transition_profile.c':chain/'capacity_transition_profile.c','compiler_profile.c':chain/'profile1.c','generation1.c':chain/'generation1.c'}
for name,digest in sorted(pins.items()):
    assert sha(mapping.get(name,root/name))==digest,name;rows.append({'check':'source pin '+name,'sha256':digest})
print('PASS all source/runtime/build pins')
same(root/'idiom/compiler.idiom',chain/'compiler.idiom','assembled source identity')
same(chain/'capacity_transition.c',chain/'capacity_transition_self.c','fresh transition self emission')
for n in (2,3,4):same(chain/'generation1.c',chain/f'generation{n}.c',f'generation {n} raw equality')
for n in (2,3):
    same(chain/'profile1.c',chain/f'profile{n}.c',f'generation {n} profile equality')
    same(chain/'compiler1',chain/f'compiler{n}',f'generation {n} executable equality')
same(chain/'compiler3',chain/'idiom','published compiler identity')
same(candidate/'idiom-gcc',chain/'compiler3','independent GCC candidate identity')
same(candidate/'raw.c',chain/'generation1.c','independent raw C equality')
same(candidate/'profile.c',chain/'profile1.c','independent profile equality')
same(candidate/'self.c',chain/'generation4.c','independent self emission equality')
with tarfile.open(package) as tar:
    with tar.extractfile('bin/idiom') as f:pack_sha=digest_stream(f)
assert pack_sha==sha(chain/'idiom');rows.append({'check':'portable package compiler identity','sha256':pack_sha});print('PASS portable compiler identity')
result={'format':'IDIOM-R40-LOCAL-SEED-RECEIPT-1','complete':True,'raw_generations':4,'native_generations':3,'seed_sha256':pins['bootstrap/seed'],'native_sha256':pack_sha,'core_sha256':pins['idiom/compiler.idiom'],'checks':rows,'scope':'Local Linux x86-64 GCC -O0 original-seed chain; not hosted platform qualification or signed release.'}
a.receipt.write_text(json.dumps(result,indent=2)+'\n');print('PASS completed pinned local chain:',len(rows),'integrity/equality checks')
