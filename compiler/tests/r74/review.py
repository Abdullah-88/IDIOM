"""Evidence annotations and conservative estimates against the last scored baseline."""
import csv,statistics
from pathlib import Path
root=Path(__file__).resolve().parents[2]
entries={}
def mark(key,points,text):
    entries[key]=(points,text)
mark('E0-01',0,'R74 compiler assembled and built with GCC and Clang')
mark('E0-02',0,'Three Clang generations and fourth C emission compared')
mark('E0-03',0,'R73 GCC and Clang seed emissions agree. Seed hashes recorded in tests/r74')
mark('E0-04',0,'Source and archive checksum manifests verified')
mark('E1-12',0,'Six task diagnostic positions and hints pinned. Full grammar freeze remains open')
mark('E2-13',0,'69 depth 4 through 6 cases including missing arms with explicitly typed bindings')
mark('E2-14',1,'Generic set operations and specialized record keys. No unrestricted generic equality constraint')
mark('E3-10',3,'FileResource borrowed modes in separate linker and grouped finite specialization installation')
mark('E4-08',0,'Precommit and postcommit handlers exercised across GCC and Clang objects')
mark('E4-10',0,'Shared-runtime planned cleanup tested on four provider/client combinations')
mark('E4-11',0,'Recovery-visible loan and expired child tested. General handler state open')
mark('E5-06',0,'CSV and JSON examples and native table-json integration')
mark('E5-07',1,'Parallel subprocess capture and deadlines via Python companion')
mark('E5-09',1,'UTF-8 send and cancellation on IPv4 and IPv6 through experimental stream adapter')
mark('E6A-03',0,'Optional strict replay checks loan entry and exceptional exits before emission')
mark('E6A-04',0,'190 differential resource tests across prior and current compiler builds')
mark('E6A-05',3,'Task lifecycle, closure and read order moved into IDIOM. C retains resource and scheduling validation')
mark('E6B-02',0,'Replayed shared field path. General overlapping field rules open')
mark('E6B-05',0,'16 alias cases and four rejected proof mutations. No universal references')
mark('E6B-12',0,'Cross-object cleanup and recovery checks. No general rollback guarantee')
mark('E6C-02',0,'84 producer and 84 receiver sequences checked against R73')
mark('E6C-03',0,'Scoped task lifetime and nested queue regression checks')
mark('E6C-04',0,'Integer, string and integer-list channels tested')
mark('E6C-06',0,'Record snapshot stress at four optimization levels on two toolchains')
mark('E6C-07',3,'R73 overlapping graph lock sets tested. No general mutex type')
mark('E6C-08',0,'50 runs each for locks, recovery and cancellation. Race checking incomplete')
mark('E6D-03',1,'Independent borrowed parameter metadata and rejected consuming alias')
mark('E7-03',1,'Additional syntax hints and six pinned diagnostic fixtures')
mark('E7-05',1,'Native read-only project format checking. Write mode still Python')
mark('E7-06',1,'Single-file task address resolution via DWARF and addr2line')
mark('E7-07',1,'Installed native table-json and documented CLI and standalone tooling')
mark('E7-08',3,'Native recursive Linux lint and format checks without Python')
mark('E8-01',0,'Linux x86-64 GCC 14.2 and Clang 19.1 builds')
mark('E8-04',0,'Address and undefined-behavior checks passed with leak checks disabled due to environment')
mark('E8-05',0,'Focused conformance and differential testing. Full fuzz campaign open')
mark('E8-06',0,'Archive checksums and independent Clang bootstrap. No general cross-host reproducibility guarantee')
rows=list(csv.DictReader((root/'IDIOM_R73_REVIEW.csv').open()))
assert len(rows)==len({r['id'] for r in rows})==114 and set(entries)<={r['id'] for r in rows}
for r in rows:
    points,evidence=entries.get(r['id'],(0,'Carried forward without fresh qualification'))
    old=float(r['r71_estimate'])
    r.update(r74_estimate=min(old+points,99) if points and old<99 else old,r74_status=r['r71_status'],r74_evidence=evidence,reviewed=r['id'] in entries)
with (root/'IDIOM_R74_REVIEW.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(len(entries),'reviewed')
for milestone in [*dict.fromkeys(r['milestone'] for r in rows),'Overall']:
    group=[r for r in rows if milestone in (r['milestone'],'Overall')]
    print(milestone,len(group),sum(r['reviewed'] for r in group),round(statistics.mean(r['r74_estimate'] for r in group),2))
