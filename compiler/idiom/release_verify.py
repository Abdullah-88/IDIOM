"""Check a release ZIP without extraction; optionally pin its out-of-band SHA-256."""
from __future__ import annotations
import argparse, hashlib, json, re, stat, sys, zipfile
from pathlib import Path, PurePosixPath

def digest(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def safe(name):
    # Also reject Windows aliases, traversal and drive prefixes.
    p=PurePosixPath(name)
    if not name or '\\' in name or any(c in name for c in ':<>"|?*') or p.is_absolute() or any(x in ('','.','..') or x.endswith((' ','.')) or re.fullmatch(r'(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?',x) for x in name.split('/')) or str(p)!=name or any(ord(c)<32 for c in name):raise ValueError('unsafe member: '+repr(name))
    return name

def verify(path,expected=None):
    with open(path,'rb') as stream:
        archive_hash=digest(stream);stream.seek(0)
        if expected is not None and archive_hash!=expected.lower():raise ValueError('archive SHA-256 mismatch')
        with zipfile.ZipFile(stream) as z:
            infos=z.infolist()
            if len(infos)>100000 or sum(i.file_size for i in infos)>4*1024**3:raise ValueError('archive exceeds verification budget')
            entries={}; folded=set()
            for info in infos:
                if info.orig_filename!=info.filename:raise ValueError('ambiguous member name')
                n=safe(info.filename)
                if n.casefold() in folded or info.is_dir() or info.flag_bits&1:raise ValueError('duplicate, directory, or encrypted member: '+n)
                mode=info.external_attr>>16
                if stat.S_IFMT(mode) not in (0,stat.S_IFREG):raise ValueError('nonregular member: '+n)
                entries[n]=info;folded.add(n.casefold())
            for n in entries:
                if any(str(p).casefold() in folded for p in PurePosixPath(n).parents if str(p)!='.'):raise ValueError('file/directory collision: '+n)
            if 'SHA256SUMS' not in entries or entries['SHA256SUMS'].file_size>16*1024*1024:raise ValueError('missing or oversized manifest')
            manifest={}
            for line in z.read('SHA256SUMS').decode('utf-8').splitlines():
                m=re.fullmatch(r'([a-f0-9]{64})  (.+)',line)
                if not m:raise ValueError('malformed manifest')
                n=safe(m[2]);
                if n in manifest:raise ValueError('duplicate manifest member: '+n)
                manifest[n]=m[1]
            if manifest.keys()!=entries.keys()-{'SHA256SUMS'}:raise ValueError('manifest coverage mismatch')
            for n,h in manifest.items():
                with z.open(entries[n]) as f:
                    if digest(f)!=h:raise ValueError('payload digest mismatch: '+n)
            return {'archive_sha256':archive_hash,'external_pin_verified':expected is not None,'payloads':len(manifest),'uncompressed_bytes':sum(i.file_size for i in entries.values()),'integrity':'pass'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('--sha256');a=p.parse_args()
    try:print(json.dumps(verify(a.archive,a.sha256),sort_keys=True));return 0
    except (OSError,ValueError,KeyError,RuntimeError,zipfile.BadZipFile) as e:print('verification failed: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
