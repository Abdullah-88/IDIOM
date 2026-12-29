#!/usr/bin/env python3
"""Translate an installed NTP leap-seconds.list into a v4 leap table and test lookup.
The list is not a TZif file. Its historical TAI-UTC baseline is 10 seconds.
This optional differential test is skipped when the local data is unavailable.
"""
from pathlib import Path
import struct,json,subprocess,sys
O=Path(sys.argv[1]).resolve();p=Path(sys.argv[2]) if len(sys.argv)>2 else Path('/usr/share/zoneinfo/leap-seconds.list')
if not p.is_file():raise SystemExit('SKIP: no local leap-seconds.list')
rows=[];expiry=None
for l in p.read_text().splitlines():
 if l.startswith('#@'):expiry=int(l.split()[1])-2208988800
 if l and l[0].isdigit():t,c=map(int,l.split()[:2]);rows.append((t-2208988800,c-10))
assert rows[0][1]==0 and expiry and len(rows)>1
assert all(b[1]==a[1]+1 for a,b in zip(rows,rows[1:])), 'bounded positive-leap NTP profile'
expiry += rows[-1][1]  # NTP/POSIX expiration -> UNIX-leap time
ls=[(t+c-1,c) for t,c in rows[1:]]+[(expiry,rows[-1][1])]
def block(w,ls):return b'TZif4'+b'\0'*15+struct.pack('>6I',0,0,len(ls),0,1,4)+struct.pack('>iBB',0,0,0)+b'UTC\0'+b''.join(struct.pack('>ii' if w==4 else '>qi',t,c) for t,c in ls)
f=O/'ntp-derived-v4.tzif';f.write_bytes(block(4,[])+block(8,ls)+b'\nUTC0\n');out=[]
for exe in ['gcc','clang']:
 for t,w in [(1500000000,b'27\n'),(expiry-1,str(rows[-1][1]).encode()+b'\n'),(expiry,b'absent\n')]:
  q=subprocess.run([str(O/exe),str(f),str(t)],capture_output=True,timeout=30);ok=q.returncode==0 and q.stdout==w and not q.stderr;out.append(dict(lane=exe,timestamp=t,expected=w.decode(),actual=q.stdout.decode(),passed=ok));assert ok,out[-1]
(O/'ntp-derived.json').write_text(json.dumps(out,indent=2)+'\n');print('NTP data tests',len(out))
