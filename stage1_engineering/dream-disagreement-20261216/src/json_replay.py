"""CPU recheck of sealed JSON outputs; compare exact serialized bytes, including integer keys."""
import sys,runpy,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'src'))
import common_d
def compare_bytes(p,z,immutable=True):
 p=Path(p);assert p.is_file() and p.resolve().is_relative_to(root) and immutable
 expected=(json.dumps(z,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=1)+'\n').encode()
 assert p.read_bytes()==expected,p
 print('matched serialized',p.relative_to(root),hashlib.sha256(expected).hexdigest())
common_d.write=compare_bytes
script=sys.argv[1];assert script in ('robust','merge','availability','measure','lex_control','overlap_audit','instrument','selection')
runpy.run_path(str(root/'src'/(script+'.py')),run_name='__main__')
