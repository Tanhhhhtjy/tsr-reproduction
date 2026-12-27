"""Run the actual worker's final write on CPU, without executing its module-global CUDA startup."""
import ast
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'src'))
from paths import SRC, RUN, HOME, V, SUP, ENG, PIN, save, read, filehash, utc

def exercise(path,folder,payload):
    stmt=ast.parse(path.read_text()).body[-1]
    assert isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call) and stmt.value.func.id=='save'
    ns=dict(save=save,job=folder,result=payload,PIN=PIN,init='fixture-init',os=SimpleNamespace(environ={'CUDA_VISIBLE_DEVICES':'fixture-uuid'}))
    exec(compile(ast.Module(body=[stmt],type_ignores=[]),str(path),'exec'),ns)
    return read(folder/'result.json')

sources=set(SRC.glob('*.py')) | {HOME/'src'/n for n in ('core.py','drift.py','checkpoint.py','evaluate.py','replay.py')} | {
    V/'src/rules.py', V/'src/trace_checks.py', V/'src/power.py', SUP/'src/decision.py', ENG/'judge-qwen-self-20261130/src/design.py'
}
assert all(p.is_file() for p in sources)
def risky(path):
    return [node.lineno for node in ast.walk(ast.parse(path.read_text())) if isinstance(node,ast.Call)
            and isinstance(node.func,ast.Name) and node.func.id=='dict' and len(node.keywords)>1 and any(k.arg is None for k in node.keywords)]
previous={p.name:risky(p) for p in sorted((here/'before/src').glob('*.py')) if risky(p)}
assert sum(map(len,previous.values()))==6,previous
remaining={str(p):risky(p) for p in sources if risky(p)}
assert not remaining,remaining
with TemporaryDirectory(dir=here) as tmp:
    folder=Path(tmp)
    old_failed=False
    try:exercise(here/'before/src/training.py',folder,{'initial':'fixture-init','route':'ANCHORS_PASS'})
    except TypeError as e:
        assert 'initial' in str(e);old_failed=True
    assert old_failed and not (folder/'result.json').exists()
    for route in ('ANCHORS_PASS','STOP_D0_ZERO_FIT','MEASURE_ALL_THREE'):
        for fields in ({},{'initial':'fixture-init'},{'protocol':'fixture-stale','initial':'fixture-stale','uuid':'fixture-stale'}):
            payload={'route':route,'n':120,**fields};copy=dict(payload)
            got=exercise(SRC/'training.py',folder,payload)
            assert got=={'route':route,'n':120,'initial':'fixture-init','protocol':PIN,'uuid':'fixture-uuid'} and payload==copy
save(here/'cpu-tests.json',dict(at=utc(),passed=True,gpu_used=False,old_typeerror_reproduced=True,
     real_write_cases=9,explicit_metadata_wins=True,original_payload_preserved=True,
     before_mixed_calls=previous,remaining_mixed_calls=remaining,scanned_source_files={str(p.relative_to(ENG)):filehash(p) for p in sorted(sources)}))
print('PASS: prior TypeError; 9 real saves; %d source files; 6 vulnerable constructions removed'%len(sources))
