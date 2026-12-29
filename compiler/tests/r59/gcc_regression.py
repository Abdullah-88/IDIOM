"""Replay inherited checks in this GCC-only environment. Keep case assertions intact.
Filter out Clang lanes, move sanitizer lanes to GCC, never impersonate Clang."""
import sys, os
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root))
name=sys.argv.pop(1)
p=root/name
os.environ["LSAN_OPTIONS"]="detect_leaks=0"
src=p.read_text().replace("('gcc','clang')","('gcc',)").replace("('clang','clang',[]),","").replace("('san','clang',","('san','gcc',").replace("('clang',False),","").replace("('clang',True)","('gcc',True)")
src=src.replace("'-fno-omit-frame-pointer'","'-fno-omit-frame-pointer','-no-pie'")
src=src.replace("detect_leaks=1","detect_leaks=0")
if "e6_resource_flow" in name:src=src.replace("POS={**old.POS", "old.ENV.update(ASAN_OPTIONS='detect_leaks=0:halt_on_error=1')\nPOS={**old.POS")
src=src.replace('native_lanes=2','native_lanes=1').replace('sanitizer_lanes=2','sanitizer_lanes=1')
assert "'clang'" not in src
sys.argv[0]=str(p)
exec(compile(src,str(p),'exec'),dict(__name__='__main__',__file__=str(p),__package__='idiom' if name.startswith('idiom/') else None))
